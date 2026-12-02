#!/usr/bin/env python3
# Copyright (C) 2026 Christian Wirtz <doc@snowheaven.de>
# License: GPL-2.0-only, see LICENSE in the repository root.
"""Metrics and graphs of the Home Assistant check plug-ins."""

from cmk.graphing.v1 import Title
from cmk.graphing.v1.metrics import (
    Color,
    DecimalNotation,
    IECNotation,
    Metric,
    StrictPrecision,
    TimeNotation,
    Unit,
)
from cmk.graphing.v1.perfometers import Closed, FocusRange, Open, Perfometer

metric_homeassistant_cpu_percent = Metric(
    name="homeassistant_cpu_percent",
    title=Title("CPU usage"),
    unit=Unit(DecimalNotation("%")),
    color=Color.BLUE,
)

metric_homeassistant_memory_usage = Metric(
    name="homeassistant_memory_usage",
    title=Title("Memory usage"),
    unit=Unit(IECNotation("B")),
    color=Color.GREEN,
)

metric_homeassistant_updates = Metric(
    name="homeassistant_updates",
    title=Title("Available updates"),
    unit=Unit(DecimalNotation(""), StrictPrecision(0)),
    color=Color.ORANGE,
)

metric_homeassistant_issues = Metric(
    name="homeassistant_issues",
    title=Title("Repair issues"),
    unit=Unit(DecimalNotation(""), StrictPrecision(0)),
    color=Color.RED,
)

metric_homeassistant_backup_age = Metric(
    name="homeassistant_backup_age",
    title=Title("Age of the newest backup"),
    unit=Unit(TimeNotation()),
    color=Color.PURPLE,
)

perfometer_homeassistant_cpu_percent = Perfometer(
    name="homeassistant_cpu_percent",
    focus_range=FocusRange(Closed(0), Closed(100)),
    segments=["homeassistant_cpu_percent"],
)

perfometer_homeassistant_backup_age = Perfometer(
    name="homeassistant_backup_age",
    focus_range=FocusRange(Closed(0), Open(7 * 86400)),
    segments=["homeassistant_backup_age"],
)
