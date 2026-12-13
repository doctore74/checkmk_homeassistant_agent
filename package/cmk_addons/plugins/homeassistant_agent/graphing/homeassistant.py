#!/usr/bin/env python3
# Copyright (C) 2026 Christian Wirtz <dev@snowheaven.de>
# License: GPL-2.0-only, see LICENSE in the repository root.
"""Metrics and graphs of the Home Assistant check plug-ins."""

from cmk.graphing.v1 import Title
from cmk.graphing.v1.graphs import Graph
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

metric_homeassistant_api_response_time = Metric(
    name="homeassistant_api_response_time",
    title=Title("Core API response time"),
    unit=Unit(TimeNotation()),
    color=Color.CYAN,
)

metric_homeassistant_integrations_failed = Metric(
    name="homeassistant_integrations_failed",
    title=Title("Integrations not loaded"),
    unit=Unit(DecimalNotation(""), StrictPrecision(0)),
    color=Color.RED,
)

metric_homeassistant_entities_total = Metric(
    name="homeassistant_entities_total",
    title=Title("Entities"),
    unit=Unit(DecimalNotation(""), StrictPrecision(0)),
    color=Color.BLUE,
)

metric_homeassistant_entities_unavailable = Metric(
    name="homeassistant_entities_unavailable",
    title=Title("Unavailable entities"),
    unit=Unit(DecimalNotation(""), StrictPrecision(0)),
    color=Color.ORANGE,
)

metric_homeassistant_entities_unknown = Metric(
    name="homeassistant_entities_unknown",
    title=Title("Entities with unknown state"),
    unit=Unit(DecimalNotation(""), StrictPrecision(0)),
    color=Color.GRAY,
)

graph_homeassistant_entities_state = Graph(
    name="homeassistant_entities_state",
    title=Title("Unavailable and unknown entities"),
    simple_lines=["homeassistant_entities_unavailable", "homeassistant_entities_unknown"],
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
