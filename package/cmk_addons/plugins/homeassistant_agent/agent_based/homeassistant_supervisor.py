#!/usr/bin/env python3
# Copyright (C) 2026 Christian Wirtz <doc@snowheaven.de>
# License: GPL-2.0-only, see LICENSE in the repository root.
"""Check plug-ins for the section homeassistant_supervisor.

The section is written by the "Checkmk Agent" Home Assistant app: one line per Supervisor
API endpoint, "<endpoint> <JSON of the response's data>".
"""

import json
import time
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from cmk.agent_based.v2 import (
    AgentSection,
    Attributes,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    HostLabel,
    HostLabelGenerator,
    InventoryPlugin,
    InventoryResult,
    Metric,
    TableRow,
    render,
    Result,
    Service,
    State,
    StringTable,
    check_levels,
)

Section = Mapping[str, Any]


def parse_homeassistant_supervisor(string_table: StringTable) -> Section:
    parsed: dict[str, Any] = {}
    for line in string_table:
        if not line:
            continue
        endpoint, _, payload = line[0].partition(" ")
        try:
            parsed[endpoint] = json.loads(payload)
        except ValueError:
            continue
    return parsed


def host_label_homeassistant_supervisor(section: Section) -> HostLabelGenerator:
    """Host labels, e.g. for rules or views that apply to every Home Assistant machine.

    homeassistant/installation: os | supervised
    homeassistant/machine:      machine type, e.g. raspberrypi5-64, generic-x86-64, qemux86-64
    homeassistant/channel:      update channel: stable | beta | dev
    """
    info = section.get("info") or {}
    if not info and not section.get("core/info"):
        return
    yield HostLabel("homeassistant/installation", "os" if info.get("hassos") else "supervised")
    if info.get("machine"):
        yield HostLabel("homeassistant/machine", str(info["machine"]))
    if info.get("channel"):
        yield HostLabel("homeassistant/channel", str(info["channel"]))


agent_section_homeassistant_supervisor = AgentSection(
    name="homeassistant_supervisor",
    parse_function=parse_homeassistant_supervisor,
    host_label_function=host_label_homeassistant_supervisor,
)


def _resource_metrics(stats: Mapping[str, Any] | None) -> CheckResult:
    if not stats:
        return
    if (cpu := stats.get("cpu_percent")) is not None:
        yield Metric("homeassistant_cpu_percent", float(cpu))
    if (mem := stats.get("memory_usage")) is not None:
        yield Metric("homeassistant_memory_usage", float(mem))


# --- Home Assistant (overall) -------------------------------------------------------


def discover_homeassistant(section: Section) -> DiscoveryResult:
    if "info" in section or "core/info" in section:
        yield Service()


def check_homeassistant(section: Section) -> CheckResult:
    info = section.get("info", {})
    core = section.get("core/info", {})
    supervisor = section.get("supervisor/info", {})
    parts = [f"Core {core.get('version') or info.get('homeassistant', '?')}"]
    if info.get("operating_system"):
        parts.append(info["operating_system"])
    if supervisor.get("version") or info.get("supervisor"):
        parts.append(f"Supervisor {supervisor.get('version') or info.get('supervisor')}")
    yield Result(state=State.OK, summary=", ".join(parts))

    if supervisor.get("healthy") is False:
        yield Result(state=State.CRIT, summary="Supervisor reports the system as unhealthy")
    if supervisor.get("supported") is False or info.get("supported") is False:
        yield Result(state=State.WARN, summary="Installation is not supported")
    if info.get("machine"):
        yield Result(state=State.OK, notice=f"Machine: {info['machine']}")

    stats = section.get("core/stats")
    if stats:
        if (cpu := stats.get("cpu_percent")) is not None:
            yield Result(state=State.OK, notice=f"Core CPU: {render.percent(float(cpu))}")
        if (mem := stats.get("memory_usage")) is not None:
            yield Result(state=State.OK, notice=f"Core memory: {render.bytes(float(mem))}")
        yield from _resource_metrics(stats)


check_plugin_homeassistant = CheckPlugin(
    name="homeassistant",
    sections=["homeassistant_supervisor"],
    service_name="Home Assistant",
    discovery_function=discover_homeassistant,
    check_function=check_homeassistant,
)


# --- Updates ------------------------------------------------------------------------


def _pending_updates(section: Section) -> list[str]:
    pending = []
    for endpoint, label in (
        ("core/info", "Core"),
        ("os/info", "OS"),
        ("supervisor/info", "Supervisor"),
    ):
        data = section.get(endpoint) or {}
        if data.get("update_available"):
            pending.append(f"{label} {data.get('version')} -> {data.get('version_latest')}")
    for app in (section.get("addons") or {}).get("addons", []):
        if app.get("update_available"):
            pending.append(
                f"App {app.get('name')} {app.get('version')} -> {app.get('version_latest')}"
            )
    return pending


def discover_homeassistant_updates(section: Section) -> DiscoveryResult:
    if "core/info" in section:
        yield Service()


def check_homeassistant_updates(params: Mapping[str, Any], section: Section) -> CheckResult:
    pending = _pending_updates(section)
    yield Metric("homeassistant_updates", len(pending))
    if not pending:
        yield Result(state=State.OK, summary="No updates available")
        return
    yield Result(
        state=State(params["state_updates"]),
        summary=f"{len(pending)} update{'s' if len(pending) != 1 else ''} available",
        details="\n".join(pending),
    )


check_plugin_homeassistant_updates = CheckPlugin(
    name="homeassistant_updates",
    sections=["homeassistant_supervisor"],
    service_name="Home Assistant Updates",
    discovery_function=discover_homeassistant_updates,
    check_function=check_homeassistant_updates,
    check_default_parameters={"state_updates": 1},
    check_ruleset_name="homeassistant_updates",
)


# --- Repairs (Supervisor resolution center) -----------------------------------------


def discover_homeassistant_repairs(section: Section) -> DiscoveryResult:
    if "resolution/info" in section:
        yield Service()


def _fmt(entry: Mapping[str, Any]) -> str:
    text = str(entry.get("type", "?"))
    if entry.get("reference"):
        text += f" ({entry['reference']})"
    return text


def check_homeassistant_repairs(section: Section) -> CheckResult:
    res = section.get("resolution/info") or {}
    unhealthy = res.get("unhealthy") or []
    unsupported = res.get("unsupported") or []
    issues = res.get("issues") or []
    suggestions = res.get("suggestions") or []
    yield Metric("homeassistant_issues", len(issues))
    if unhealthy:
        yield Result(state=State.CRIT, summary=f"Unhealthy: {', '.join(map(str, unhealthy))}")
    if unsupported:
        yield Result(state=State.WARN, summary=f"Unsupported: {', '.join(map(str, unsupported))}")
    if issues:
        yield Result(
            state=State.WARN,
            summary=f"{len(issues)} issue{'s' if len(issues) != 1 else ''}: "
            + ", ".join(_fmt(i) for i in issues),
        )
    if suggestions:
        yield Result(
            state=State.OK,
            notice="Suggestions: " + ", ".join(_fmt(s) for s in suggestions),
        )
    if not (unhealthy or unsupported or issues):
        yield Result(state=State.OK, summary="No issues")


check_plugin_homeassistant_repairs = CheckPlugin(
    name="homeassistant_repairs",
    sections=["homeassistant_supervisor"],
    service_name="Home Assistant Repairs",
    discovery_function=discover_homeassistant_repairs,
    check_function=check_homeassistant_repairs,
)


# --- Backup -------------------------------------------------------------------------


def _backup_time(backup: Mapping[str, Any]) -> float | None:
    try:
        return datetime.fromisoformat(str(backup["date"]).replace("Z", "+00:00")).timestamp()
    except (KeyError, ValueError):
        return None


def discover_homeassistant_backup(section: Section) -> DiscoveryResult:
    if "backups" in section:
        yield Service()


def check_homeassistant_backup(params: Mapping[str, Any], section: Section) -> CheckResult:
    backups = (section.get("backups") or {}).get("backups") or []
    # A backup counts if it contains the Home Assistant configuration (full backups and
    # the automatic backups of the Home Assistant backup integration both do).
    usable = [
        (ts, b)
        for b in backups
        if (b.get("type") == "full" or (b.get("content") or {}).get("homeassistant"))
        and (ts := _backup_time(b)) is not None
    ]
    if not usable:
        yield Result(
            state=State(params["state_no_backup"]),
            summary="No backup containing the Home Assistant configuration found",
        )
        return
    ts, newest = max(usable, key=lambda x: x[0])
    yield from check_levels(
        max(time.time() - ts, 0.0),
        levels_upper=params["age"],
        metric_name="homeassistant_backup_age",
        render_func=render.timespan,
        label="Newest backup",
    )
    yield Result(state=State.OK, summary=f"{newest.get('name')} ({newest.get('type')})")
    if (size := newest.get("size_bytes")) is not None:
        yield Result(state=State.OK, notice=f"Size: {render.bytes(float(size))}")
    yield Result(state=State.OK, notice=f"Backups total: {len(backups)}")


check_plugin_homeassistant_backup = CheckPlugin(
    name="homeassistant_backup",
    sections=["homeassistant_supervisor"],
    service_name="Home Assistant Backup",
    discovery_function=discover_homeassistant_backup,
    check_function=check_homeassistant_backup,
    check_default_parameters={
        "age": ("fixed", (2 * 86400.0, 7 * 86400.0)),
        "state_no_backup": 1,
    },
    check_ruleset_name="homeassistant_backup",
)


# --- Apps (formerly add-ons) --------------------------------------------------------


def _apps(section: Section) -> dict[str, Mapping[str, Any]]:
    return {
        a["name"]: a for a in (section.get("addons") or {}).get("addons", []) if a.get("name")
    }


def discover_homeassistant_app(section: Section) -> DiscoveryResult:
    for name, app in _apps(section).items():
        if app.get("state") == "started":
            yield Service(item=name)


def check_homeassistant_app(item: str, section: Section) -> CheckResult:
    app = _apps(section).get(item)
    if app is None:
        yield Result(state=State.UNKNOWN, summary="App is no longer installed")
        return
    state = app.get("state", "unknown")
    yield Result(
        state=State.OK if state == "started" else State.CRIT,
        summary=f"State: {state}",
    )
    yield Result(state=State.OK, summary=f"Version {app.get('version')}")
    if app.get("update_available"):
        yield Result(state=State.OK, notice=f"Update available: {app.get('version_latest')}")
    stats = section.get(f"addons/{app.get('slug')}/stats")
    if stats:
        if (cpu := stats.get("cpu_percent")) is not None:
            yield Result(state=State.OK, summary=f"CPU: {render.percent(float(cpu))}")
        if (mem := stats.get("memory_usage")) is not None:
            yield Result(state=State.OK, summary=f"Memory: {render.bytes(float(mem))}")
        yield from _resource_metrics(stats)


check_plugin_homeassistant_app = CheckPlugin(
    name="homeassistant_app",
    sections=["homeassistant_supervisor"],
    service_name="Home Assistant App %s",
    discovery_function=discover_homeassistant_app,
    check_function=check_homeassistant_app,
)


# --- HW/SW inventory ----------------------------------------------------------------


def _clean(attrs: Mapping[str, Any]) -> dict[str, str | int | float | bool]:
    return {k: v for k, v in attrs.items() if v not in (None, "", [], {})}


def inventory_homeassistant(section: Section) -> InventoryResult:
    info = section.get("info") or {}
    core = section.get("core/info") or {}
    os_info = section.get("os/info") or {}
    host = section.get("host/info") or {}
    supervisor = section.get("supervisor/info") or {}
    hw = section.get("hardware") or {}

    if info.get("hassos") or os_info.get("version"):
        yield Attributes(
            path=["software", "os"],
            inventory_attributes=_clean(
                {
                    "name": "Home Assistant OS",
                    "version": os_info.get("version") or info.get("hassos"),
                    "vendor": "Home Assistant",
                    "type": "Linux",
                    "kernel_version": host.get("kernel"),
                    "arch": hw.get("machine") or info.get("arch"),
                }
            ),
        )

    yield Attributes(
        path=["hardware", "system"],
        inventory_attributes=_clean(
            {
                "manufacturer": hw.get("vendor"),
                "product": hw.get("dt_model") or hw.get("product"),
                "model": hw.get("product_version"),
                "serial": hw.get("serial"),
                "type": host.get("chassis"),
            }
        ),
    )
    if hw.get("cpu_model") or hw.get("cpus"):
        yield Attributes(
            path=["hardware", "cpu"],
            inventory_attributes=_clean(
                {
                    "model": hw.get("cpu_model"),
                    "cpus": int(hw["cpus"]) if str(hw.get("cpus", "")).isdigit() else None,
                    "arch": hw.get("machine"),
                }
            ),
        )
    if hw.get("bios_vendor") or hw.get("bios_version"):
        yield Attributes(
            path=["software", "bios"],
            inventory_attributes=_clean(
                {
                    "vendor": hw.get("bios_vendor"),
                    "version": hw.get("bios_version"),
                    "date": hw.get("bios_date"),
                }
            ),
        )

    boot_ts = host.get("boot_timestamp")
    yield Attributes(
        path=["software", "applications", "homeassistant"],
        inventory_attributes=_clean(
            {
                "installation": "Home Assistant OS" if info.get("hassos") else "Supervised",
                "core_version": core.get("version") or info.get("homeassistant"),
                "core_version_latest": core.get("version_latest"),
                "supervisor_version": supervisor.get("version") or info.get("supervisor"),
                "os_version": os_info.get("version") or info.get("hassos"),
                "os_version_latest": os_info.get("version_latest"),
                "docker_version": info.get("docker"),
                "os_agent_version": host.get("agent_version"),
                "machine": info.get("machine"),
                "board": os_info.get("board"),
                "boot_slot": os_info.get("boot"),
                "data_disk": os_info.get("data_disk"),
                "disk_total_gb": host.get("disk_total"),
                "channel": info.get("channel") or supervisor.get("channel"),
                "hostname": host.get("hostname") or info.get("hostname"),
                "timezone": info.get("timezone") or host.get("timezone"),
                "virtualization": host.get("virtualization"),
                "deployment": host.get("deployment"),
                "boot_time": int(boot_ts / 1_000_000) if isinstance(boot_ts, (int, float)) else None,
                "supported": info.get("supported"),
                "healthy": supervisor.get("healthy"),
                "auto_update": supervisor.get("auto_update"),
            }
        ),
    )

    for app in (section.get("addons") or {}).get("addons", []):
        if not app.get("slug"):
            continue
        yield TableRow(
            path=["software", "applications", "homeassistant", "apps"],
            key_columns={"slug": app["slug"]},
            inventory_columns=_clean(
                {
                    "name": app.get("name"),
                    "version": app.get("version"),
                    "version_latest": app.get("version_latest"),
                    "update_available": app.get("update_available"),
                    "state": app.get("state"),
                    "repository": app.get("repository"),
                    "url": app.get("url"),
                }
            ),
        )

    for backup in (section.get("backups") or {}).get("backups", []):
        if not backup.get("slug"):
            continue
        yield TableRow(
            path=["software", "applications", "homeassistant", "backups"],
            key_columns={"slug": backup["slug"]},
            inventory_columns=_clean(
                {
                    "name": backup.get("name"),
                    "date": _backup_time(backup),
                    "type": backup.get("type"),
                    "size": backup.get("size_bytes"),
                    "protected": backup.get("protected"),
                    "with_homeassistant": bool((backup.get("content") or {}).get("homeassistant")),
                }
            ),
        )


inventory_plugin_homeassistant = InventoryPlugin(
    name="homeassistant",
    sections=["homeassistant_supervisor"],
    inventory_function=inventory_homeassistant,
)
