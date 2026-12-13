#!/usr/bin/env python3
# Copyright (C) 2026 Christian Wirtz <dev@snowheaven.de>
# License: GPL-2.0-only, see LICENSE in the repository root.
"""Rulesets for the Home Assistant check plug-ins."""

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue,
    DictElement,
    Dictionary,
    Float,
    Integer,
    LevelDirection,
    List,
    ServiceState,
    SimpleLevels,
    String,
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
            "the automatic backups of Home Assistant, also those stored only on a NAS or in "
            "the cloud (needs app version 0.4.0 or newer)."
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
            "state_failed_attempt": DictElement(
                parameter_form=ServiceState(
                    title=Title("State if the last automatic backup attempt failed"),
                    prefill=DefaultValue(ServiceState.WARN),
                ),
            ),
            "state_no_schedule": DictElement(
                parameter_form=ServiceState(
                    title=Title("State if no automatic backups are scheduled"),
                    prefill=DefaultValue(ServiceState.OK),
                ),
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


def _integrations_form() -> Dictionary:
    def state(title: Title, default: ServiceState) -> DictElement:
        return DictElement(
            parameter_form=ServiceState(title=title, prefill=DefaultValue(default)),
        )

    return Dictionary(
        help_text=Help(
            "Integrations (config entries) that Home Assistant could not load. Disabled "
            "integrations are not counted."
        ),
        elements={
            "state_setup_error": state(Title("State on a setup error"), ServiceState.CRIT),
            "state_setup_retry": state(
                Title("State while Home Assistant retries the setup (device or service not reachable)"),
                ServiceState.WARN,
            ),
            "state_migration_error": state(Title("State on a migration error"), ServiceState.CRIT),
            "state_failed_unload": state(Title("State if unloading failed"), ServiceState.WARN),
            "ignore_domains": DictElement(
                parameter_form=List(
                    title=Title("Ignore these integrations"),
                    help_text=Help("Integration domains as shown in the service, e.g. brother."),
                    element_template=String(),
                ),
            ),
        },
    )


rule_spec_homeassistant_integrations = CheckParameters(
    name="homeassistant_integrations",
    title=Title("Home Assistant integrations"),
    topic=Topic.APPLICATIONS,
    parameter_form=_integrations_form,
    condition=HostCondition(),
)


def _entities_form() -> Dictionary:
    return Dictionary(
        help_text=Help(
            "Entities in the state unavailable. Many installations always have some, e.g. "
            "devices that are switched off, so there are no levels by default."
        ),
        elements={
            "unavailable": DictElement(
                parameter_form=SimpleLevels(
                    title=Title("Maximum number of unavailable entities"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Integer(),
                    prefill_fixed_levels=DefaultValue((50, 100)),
                ),
            ),
            "unavailable_percent": DictElement(
                parameter_form=SimpleLevels(
                    title=Title("Maximum share of unavailable entities"),
                    level_direction=LevelDirection.UPPER,
                    form_spec_template=Float(unit_symbol="%"),
                    prefill_fixed_levels=DefaultValue((10.0, 20.0)),
                ),
            ),
        },
    )


rule_spec_homeassistant_entities = CheckParameters(
    name="homeassistant_entities",
    title=Title("Home Assistant entities"),
    topic=Topic.APPLICATIONS,
    parameter_form=_entities_form,
    condition=HostCondition(),
)
