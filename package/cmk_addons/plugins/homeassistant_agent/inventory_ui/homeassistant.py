#!/usr/bin/env python3
# Copyright (C) 2026 Christian Wirtz <dev@snowheaven.de>
# License: GPL-2.0-only, see LICENSE in the repository root.
"""Display of the Home Assistant nodes in the HW/SW inventory."""

from cmk.inventory_ui.v1_unstable import (
    BoolField,
    DecimalNotation,
    IECNotation,
    Node,
    NumberField,
    StrictPrecision,
    Table,
    TextField,
    Title,
    Unit,
    View,
)

UNIT_BYTES = Unit(IECNotation("B"))
UNIT_GB = Unit(DecimalNotation("GB"), StrictPrecision(1))


def _render_date(value: int | float) -> str:
    import time

    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(value))


node_software_applications_homeassistant = Node(
    name="software_applications_homeassistant",
    path=["software", "applications", "homeassistant"],
    title=Title("Home Assistant"),
    attributes={
        "installation": TextField(Title("Installation")),
        "core_version": TextField(Title("Core version")),
        "core_version_latest": TextField(Title("Core version available")),
        "supervisor_version": TextField(Title("Supervisor version")),
        "os_version": TextField(Title("OS version")),
        "os_version_latest": TextField(Title("OS version available")),
        "docker_version": TextField(Title("Docker version")),
        "os_agent_version": TextField(Title("OS Agent version")),
        "machine": TextField(Title("Machine type")),
        "board": TextField(Title("Board")),
        "boot_slot": TextField(Title("Boot slot")),
        "data_disk": TextField(Title("Data disk")),
        "disk_total_gb": NumberField(Title("Data disk size"), render=UNIT_GB),
        "channel": TextField(Title("Update channel")),
        "hostname": TextField(Title("Host name")),
        "timezone": TextField(Title("Time zone")),
        "virtualization": TextField(Title("Virtualization")),
        "deployment": TextField(Title("Deployment")),
        "boot_time": NumberField(Title("Booted"), render=_render_date),
        "supported": BoolField(Title("Supported")),
        "healthy": BoolField(Title("Healthy")),
        "auto_update": BoolField(Title("Supervisor auto update")),
        "backup_schedule": TextField(Title("Automatic backups")),
        "backup_targets": TextField(Title("Backup targets")),
        "backup_retention": TextField(Title("Backup retention")),
        "backup_last_automatic": NumberField(Title("Last automatic backup"), render=_render_date),
        "backup_next_automatic": NumberField(Title("Next automatic backup"), render=_render_date),
    },
)

node_software_applications_homeassistant_apps = Node(
    name="software_applications_homeassistant_apps",
    path=["software", "applications", "homeassistant", "apps"],
    title=Title("Apps"),
    table=Table(
        view=View(name="invhomeassistantapps", title=Title("Home Assistant apps")),
        columns={
            "name": TextField(Title("Name")),
            "slug": TextField(Title("Slug")),
            "version": TextField(Title("Version")),
            "version_latest": TextField(Title("Latest version")),
            "update_available": BoolField(Title("Update available")),
            "state": TextField(Title("State")),
            "repository": TextField(Title("Repository")),
            "url": TextField(Title("URL")),
        },
    ),
)

node_software_applications_homeassistant_backups = Node(
    name="software_applications_homeassistant_backups",
    path=["software", "applications", "homeassistant", "backups"],
    title=Title("Backups"),
    table=Table(
        view=View(name="invhomeassistantbackups", title=Title("Home Assistant backups")),
        columns={
            "name": TextField(Title("Name")),
            "slug": TextField(Title("Slug")),
            "date": NumberField(Title("Date"), render=_render_date),
            "type": TextField(Title("Type")),
            "size": NumberField(Title("Size"), render=UNIT_BYTES),
            "protected": BoolField(Title("Password protected")),
            "with_homeassistant": BoolField(Title("Contains configuration")),
        },
    ),
)
