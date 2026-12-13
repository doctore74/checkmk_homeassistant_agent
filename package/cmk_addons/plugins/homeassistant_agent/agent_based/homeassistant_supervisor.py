#!/usr/bin/env python3
# Copyright (C) 2026 Christian Wirtz <dev@snowheaven.de>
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

    api = section.get("core/api")
    if api is not None:
        if api.get("status") == 200:
            seconds = float(api.get("time_ms") or 0) / 1000
            yield Result(state=State.OK, notice=f"Core API: {render.timespan(seconds)}")
            yield Metric("homeassistant_api_response_time", seconds)
        else:
            yield Result(
                state=State.CRIT,
                summary=f"Core API not reachable (HTTP {api.get('status') or 'no answer'})",
            )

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


def _parse_time(value: Any) -> float | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _backup_config(section: Section) -> Mapping[str, Any]:
    return (section.get("core/backup_config") or {}).get("config") or {}


def _backup_agent_names(section: Section, agent_ids: list[str]) -> list[str]:
    names = {
        a.get("agent_id"): a.get("name")
        for a in (section.get("core/backup_config") or {}).get("agents") or []
    }
    return [str(names.get(i) or i) for i in agent_ids]


def discover_homeassistant_backup(section: Section) -> DiscoveryResult:
    if "backups" in section or "core/backup_config" in section:
        yield Service()


def check_homeassistant_backup(params: Mapping[str, Any], section: Section) -> CheckResult:
    backups = (section.get("backups") or {}).get("backups") or []
    # Backups the Supervisor knows (stored on this machine) count if they contain the Home
    # Assistant configuration: full backups and the automatic backups of Home Assistant.
    candidates = [
        (ts, f"{b.get('name')} ({b.get('type')})", b.get("size_bytes"))
        for b in backups
        if (b.get("type") == "full" or (b.get("content") or {}).get("homeassistant"))
        and (ts := _backup_time(b)) is not None
    ]
    # Automatic backups of the backup integration, also those stored only on a NAS or in
    # the cloud, which the Supervisor does not list.
    cfg = _backup_config(section)
    targets = _backup_agent_names(section, list((cfg.get("create_backup") or {}).get("agent_ids") or []))
    if (auto_ts := _parse_time(cfg.get("last_completed_automatic_backup"))) is not None:
        candidates.append(
            (
                auto_ts,
                "automatic backup" + (f" to {', '.join(targets)}" if targets else ""),
                cfg.get("last_completed_automatic_backup_size"),
            )
        )

    if not candidates:
        yield Result(
            state=State(params["state_no_backup"]),
            summary="No backup containing the Home Assistant configuration found",
        )
    else:
        ts, label, size = max(candidates, key=lambda x: x[0])
        yield from check_levels(
            max(time.time() - ts, 0.0),
            levels_upper=params["age"],
            metric_name="homeassistant_backup_age",
            render_func=render.timespan,
            label="Newest backup",
        )
        yield Result(state=State.OK, summary=label)
        if size is not None:
            yield Result(state=State.OK, notice=f"Size: {render.bytes(float(size))}")

    if cfg:
        attempted = _parse_time(cfg.get("last_attempted_automatic_backup"))
        if attempted is not None and (auto_ts is None or attempted > auto_ts + 300):
            yield Result(
                state=State(params.get("state_failed_attempt", 1)),
                summary="Last automatic backup attempt failed "
                f"({render.datetime(attempted)})",
            )
        schedule = cfg.get("schedule") or {}
        recurrence = schedule.get("recurrence") or "never"
        if not cfg.get("automatic_backups_configured") or recurrence == "never":
            yield Result(
                state=State(params.get("state_no_schedule", 0)),
                summary="No automatic backups scheduled",
            )
        else:
            text = f"Automatic backups: {recurrence}"
            if recurrence == "custom_days" and schedule.get("days"):
                text += f" ({', '.join(schedule['days'])})"
            if targets:
                text += f", to {', '.join(targets)}"
            yield Result(state=State.OK, notice=text)
            if (nxt := _parse_time(cfg.get("next_automatic_backup"))) is not None:
                yield Result(state=State.OK, notice=f"Next automatic backup: {render.datetime(nxt)}")
        retention = cfg.get("retention") or {}
        if retention.get("copies") or retention.get("days"):
            keep = (
                f"{retention['copies']} copies"
                if retention.get("copies")
                else f"{retention['days']} days"
            )
            yield Result(state=State.OK, notice=f"Retention: {keep}")
    yield Result(state=State.OK, notice=f"Backups on this machine: {len(backups)}")


check_plugin_homeassistant_backup = CheckPlugin(
    name="homeassistant_backup",
    sections=["homeassistant_supervisor"],
    service_name="Home Assistant Backup",
    discovery_function=discover_homeassistant_backup,
    check_function=check_homeassistant_backup,
    check_default_parameters={
        "age": ("fixed", (2 * 86400.0, 7 * 86400.0)),
        "state_no_backup": 1,
        "state_failed_attempt": 1,
        "state_no_schedule": 0,
    },
    check_ruleset_name="homeassistant_backup",
)


# --- Integrations (config entries) ---------------------------------------------------

_INTEGRATION_STATE_PARAMS = {
    "setup_error": "state_setup_error",
    "setup_retry": "state_setup_retry",
    "migration_error": "state_migration_error",
    "failed_unload": "state_failed_unload",
}


def discover_homeassistant_integrations(section: Section) -> DiscoveryResult:
    if "core/config_entries" in section:
        yield Service()


def check_homeassistant_integrations(params: Mapping[str, Any], section: Section) -> CheckResult:
    data = section.get("core/config_entries") or {}
    ignored = {d.strip().lower() for d in params.get("ignore_domains", []) if d.strip()}
    problems = [
        p for p in data.get("problems") or [] if str(p.get("domain", "")).lower() not in ignored
    ]
    states = data.get("states") or {}
    yield Metric("homeassistant_integrations_failed", len(problems))
    if not problems:
        yield Result(
            state=State.OK,
            summary=f"{data.get('total', 0)} integrations, all loaded "
            f"({states.get('loaded', 0)} active, {states.get('not_loaded', 0)} disabled or not set up)",
        )
    else:
        worst = State.worst(
            *(
                State(params.get(_INTEGRATION_STATE_PARAMS.get(str(p.get("state")), ""), 1))
                for p in problems
            )
        )
        yield Result(
            state=worst,
            summary=f"{len(problems)} of {data.get('total', 0)} integrations not loaded: "
            + ", ".join(f"{p.get('title')} ({p.get('domain')}, {p.get('state')})" for p in problems),
            details="\n".join(
                f"{p.get('title')} ({p.get('domain')}): {p.get('state')}"
                + (f" - {p['reason']}" if p.get("reason") else "")
                for p in problems
            ),
        )
    if ignored:
        yield Result(state=State.OK, notice=f"Ignored integrations: {', '.join(sorted(ignored))}")


check_plugin_homeassistant_integrations = CheckPlugin(
    name="homeassistant_integrations",
    sections=["homeassistant_supervisor"],
    service_name="Home Assistant Integrations",
    discovery_function=discover_homeassistant_integrations,
    check_function=check_homeassistant_integrations,
    check_default_parameters={
        "state_setup_error": 2,
        "state_setup_retry": 1,
        "state_migration_error": 2,
        "state_failed_unload": 1,
        "ignore_domains": [],
    },
    check_ruleset_name="homeassistant_integrations",
)


# --- Entities ----------------------------------------------------------------------


def discover_homeassistant_entities(section: Section) -> DiscoveryResult:
    if "core/entities" in section:
        yield Service()


def check_homeassistant_entities(params: Mapping[str, Any], section: Section) -> CheckResult:
    data = section.get("core/entities") or {}
    total = int(data.get("total") or 0)
    unavailable = int(data.get("unavailable") or 0)
    yield Result(state=State.OK, summary=f"Entities: {total}")
    yield Metric("homeassistant_entities_total", total)
    yield from check_levels(
        unavailable,
        levels_upper=params.get("unavailable", ("no_levels", None)),
        metric_name="homeassistant_entities_unavailable",
        render_func=lambda v: str(int(v)),
        label="Unavailable",
    )
    if total:
        yield from check_levels(
            unavailable * 100.0 / total,
            levels_upper=params.get("unavailable_percent", ("no_levels", None)),
            render_func=render.percent,
            label="Unavailable share",
        )
    yield Result(state=State.OK, notice=f"Unknown state: {int(data.get('unknown') or 0)}")
    yield Metric("homeassistant_entities_unknown", int(data.get("unknown") or 0))
    by_domain = data.get("unavailable_by_domain") or {}
    if by_domain:
        yield Result(
            state=State.OK,
            notice="Unavailable by domain: "
            + ", ".join(f"{d} {n}" for d, n in sorted(by_domain.items(), key=lambda x: -x[1])),
        )


check_plugin_homeassistant_entities = CheckPlugin(
    name="homeassistant_entities",
    sections=["homeassistant_supervisor"],
    service_name="Home Assistant Entities",
    discovery_function=discover_homeassistant_entities,
    check_function=check_homeassistant_entities,
    check_default_parameters={
        "unavailable": ("no_levels", None),
        "unavailable_percent": ("no_levels", None),
    },
    check_ruleset_name="homeassistant_entities",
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


def _backup_inventory(section: Section) -> dict[str, Any]:
    cfg = _backup_config(section)
    if not cfg:
        return {}
    schedule = cfg.get("schedule") or {}
    retention = cfg.get("retention") or {}
    agent_ids = list((cfg.get("create_backup") or {}).get("agent_ids") or [])
    return {
        "backup_schedule": (schedule.get("recurrence") or "never")
        if cfg.get("automatic_backups_configured")
        else "not configured",
        "backup_targets": ", ".join(_backup_agent_names(section, agent_ids)) or None,
        "backup_retention": (
            f"{retention['copies']} copies"
            if retention.get("copies")
            else f"{retention['days']} days" if retention.get("days") else None
        ),
        "backup_last_automatic": _parse_time(cfg.get("last_completed_automatic_backup")),
        "backup_next_automatic": _parse_time(cfg.get("next_automatic_backup")),
    }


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
                **_backup_inventory(section),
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
