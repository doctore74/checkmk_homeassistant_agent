#!/usr/bin/env python3
# Copyright (C) 2026 Christian Wirtz <doc@snowheaven.de>
# License: GPL-2.0-only, see LICENSE in the repository root.
"""Runs the check plug-ins against a synthetic section (inside the build site)."""

import json
import time
from datetime import datetime, timezone

from cmk.agent_based.v2 import Attributes, HostLabel, Result, Service, State, TableRow

from cmk_addons.plugins.homeassistant_agent.agent_based import homeassistant_supervisor as m


def line(endpoint, data):
    return [f"{endpoint} {json.dumps(data)}"]


now = time.time()
iso = lambda ts: datetime.fromtimestamp(ts, timezone.utc).isoformat()
table = [
    line("info", {"homeassistant": "2026.11.2", "supervisor": "2026.11.0", "hassos": "18.4",
                  "operating_system": "Home Assistant OS 18.4", "machine": "qemux86-64",
                  "channel": "stable", "supported": True}),
    line("host/info", {"kernel": "6.18.58-haos", "chassis": "vm", "disk_total": 30.8,
                       "boot_timestamp": 1795298351760891}),
    line("hardware", {"vendor": "QEMU", "product": "Standard PC", "cpu_model": "KVM", "cpus": "2",
                      "machine": "x86_64", "bios_vendor": "", "dt_model": ""}),
    line("core/info", {"version": "2026.11.2", "version_latest": "2026.11.3", "update_available": True}),
    line("core/stats", {"cpu_percent": 3.5, "memory_usage": 1089662976}),
    line("os/info", {"version": "18.4", "version_latest": "18.4", "update_available": False}),
    line("supervisor/info", {"version": "2026.11.0", "version_latest": "2026.11.0",
                             "update_available": False, "healthy": True, "supported": True}),
    line("resolution/info", {"unsupported": [], "unhealthy": [], "suggestions": [],
                             "issues": [{"type": "no_current_backup", "reference": None}]}),
    line("backups", {"backups": [
        {"name": "old partial", "type": "partial", "date": iso(now - 3600),
         "content": {"homeassistant": False}},
        {"name": "Automatic backup", "type": "partial", "date": iso(now - 3 * 86400),
         "size_bytes": 1000, "content": {"homeassistant": True}},
    ]}),
    line("addons", {"addons": [
        {"slug": "core_mosquitto", "name": "Mosquitto broker", "version": "6.5",
         "version_latest": "6.6", "update_available": True, "state": "started"},
        {"slug": "x_stopped", "name": "Stopped app", "version": "1", "state": "stopped"},
    ]}),
    line("addons/core_mosquitto/stats", {"cpu_percent": 0.2, "memory_usage": 15077376}),
    ["garbage line without json"],
]

s = m.parse_homeassistant_supervisor(table)


def states(results):
    return [r.state for r in results if isinstance(r, Result)]


assert list(m.discover_homeassistant(s)) == [Service()]
assert State.worst(*states(m.check_homeassistant(s))) == State.OK

upd = list(m.check_homeassistant_updates({"state_updates": 1}, s))
assert State.WARN in states(upd), upd
assert any("2 updates" in r.summary for r in upd if isinstance(r, Result)), upd

assert State.worst(*states(m.check_homeassistant_repairs(s))) == State.WARN

bk = list(m.check_homeassistant_backup({"age": ("fixed", (2 * 86400.0, 7 * 86400.0)), "state_no_backup": 1}, s))
assert State.worst(*states(bk)) == State.WARN, bk  # 3 days > 2 days, partial without HA ignored
assert any("Automatic backup" in r.summary for r in bk if isinstance(r, Result)), bk
none = list(m.check_homeassistant_backup({"age": ("no_levels", None), "state_no_backup": 2},
                                         m.parse_homeassistant_supervisor([line("backups", {"backups": []})])))
assert states(none) == [State.CRIT], none

assert list(m.discover_homeassistant_app(s)) == [Service(item="Mosquitto broker")]
assert State.worst(*states(m.check_homeassistant_app("Mosquitto broker", s))) == State.OK
assert states(m.check_homeassistant_app("Stopped app", s))[0] == State.CRIT
assert states(m.check_homeassistant_app("Gone", s)) == [State.UNKNOWN]
labels = list(m.host_label_homeassistant_supervisor(s))
assert HostLabel("homeassistant/installation", "os") in labels, labels
assert HostLabel("homeassistant/machine", "qemux86-64") in labels, labels
assert HostLabel("homeassistant/channel", "stable") in labels, labels

inv = list(m.inventory_homeassistant(s))
attrs = {tuple(a.path): a.inventory_attributes for a in inv if isinstance(a, Attributes)}
assert attrs[("software", "os")]["name"] == "Home Assistant OS", attrs
assert attrs[("software", "os")]["version"] == "18.4", attrs
assert attrs[("hardware", "system")]["manufacturer"] == "QEMU", attrs
assert attrs[("hardware", "cpu")]["cpus"] == 2, attrs
assert ("software", "bios") not in attrs, attrs  # empty values are left out
app = attrs[("software", "applications", "homeassistant")]
assert app["core_version"] == "2026.11.2" and app["boot_time"] == 1795298351, app
rows = [r for r in inv if isinstance(r, TableRow)]
assert {r.key_columns["slug"] for r in rows if r.path[-1] == "apps"} == {"core_mosquitto", "x_stopped"}
assert len([r for r in rows if r.path[-1] == "backups"]) == 0  # synthetic backups have no slug
print("OK")
