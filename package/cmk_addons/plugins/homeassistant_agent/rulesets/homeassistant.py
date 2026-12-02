#!/usr/bin/env python3
# Copyright (C) 2026 Christian Wirtz <doc@snowheaven.de>
# License: GPL-2.0-only, see LICENSE in the repository root.
"""Rulesets for the Home Assistant check plug-ins."""

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue,
    DictElement,
    Dictionary,
    LevelDirection,
    ServiceState,
    SimpleLevels,
    TimeMagnitude,
    TimeSpan,
)
from cmk.rulesets.v1.rule_specs import CheckParameters, HostCondition, Topic


def _updates_form() -> Dictionary:
    return Dictionary(
        elements={
            "state_updates": DictElement(
                parameter_form=ServiceState(
                    title=Title("State if updates are available"),
                    prefill=DefaultValue(ServiceState.WARN),
                ),
                required=True,
            ),
        }
    )


rule_spec_homeassistant_updates = CheckParameters(
    name="homeassistant_updates",
    title=Title("Home Assistant updates"),
    topic=Topic.APPLICATIONS,
    parameter_form=_updates_form,
    condition=HostCondition(),
)


def _backup_form() -> Dictionary:
    return Dictionary(
        help_text=Help(
            "Counts backups that contain the Home Assistant configuration: full backups and "
            "the automatic backups of Home Assistant."
        ),
        elements={
            "age": DictElement(
                parameter_form=SimpleLevels(
                    title=Title("Maximum age of the newest backup"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=TimeSpan(
                        displayed_magnitudes=[TimeMagnitude.DAY, TimeMagnitude.HOUR]
                    ),
                    prefill_fixed_levels=DefaultValue((2 * 86400.0, 7 * 86400.0)),
                ),
                required=True,
            ),
            "state_no_backup": DictElement(
                parameter_form=ServiceState(
                    title=Title("State if there is no backup"),
                    prefill=DefaultValue(ServiceState.WARN),
                ),
                required=True,
            ),
        },
    )


rule_spec_homeassistant_backup = CheckParameters(
    name="homeassistant_backup",
    title=Title("Home Assistant backup"),
    topic=Topic.APPLICATIONS,
    parameter_form=_backup_form,
    condition=HostCondition(),
)
