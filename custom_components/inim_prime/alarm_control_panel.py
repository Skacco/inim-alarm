from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .flow.const import OptionsKey
from .entities.alarm_panel import (
    ScenarioAlarmPanel,
    PartitionAlarmPanel,
    HybridAlarmPanel,
    ScenarioAlarmPanelPin,
    PartitionAlarmPanelPin,
    HybridAlarmPanelPin,
)
from .models.partitions import UnifiedArmingStatus
from .runtime_data import InimPrimeConfigEntry

# Native-panel mode key -> the partition arming status it applies.
_MODE_STATUS = {
    "total": UnifiedArmingStatus.ARM_AWAY,
    "stay": UnifiedArmingStatus.ARM_STAY,
    "instant": UnifiedArmingStatus.ARM_INSTANT,
}


def _native_arm_map(options) -> dict[str, dict[int, UnifiedArmingStatus]]:
    """Build each Native command's target: {partition_id: arming mode}.

    Options shape: {command: {mode: [partition_ids]}}. A later mode wins if a
    partition is listed under more than one mode for the same command.
    """
    raw = options.get(OptionsKey.ALARM_PANEL_NATIVE) or {}
    result: dict[str, dict[int, UnifiedArmingStatus]] = {}
    for command in OptionsKey.AlarmPanel.NATIVE_ARMS:
        per_mode = raw.get(command) or {}
        target: dict[int, UnifiedArmingStatus] = {}
        for mode in OptionsKey.AlarmPanel.NATIVE_MODES:
            status = _MODE_STATUS[mode]
            for pid in per_mode.get(mode) or []:
                if str(pid).strip() != "":
                    target[int(pid)] = status
        if target:
            result[command] = target
    return result


def _native_output_map(options) -> dict[str, list[int]]:
    """Outputs each Native command (disarm included) also switches on."""
    raw = options.get(OptionsKey.ALARM_PANEL_NATIVE) or {}
    result: dict[str, list[int]] = {}
    for command in OptionsKey.AlarmPanel.NATIVE_OUTPUT_COMMANDS:
        outputs = (raw.get(command) or {}).get(OptionsKey.AlarmPanel.NATIVE_OUTPUT) or []
        ids = [int(o) for o in outputs if str(o).strip() != ""]
        if ids:
            result[command] = ids
    return result


def _drop_entities(hass, entry, unique_ids: list[str]) -> None:
    registry = er.async_get(hass)
    for unique_id in unique_ids:
        entity_id = registry.async_get_entity_id("alarm_control_panel", DOMAIN, unique_id)
        if entity_id:
            registry.async_remove(entity_id)


async def async_setup_entry(hass, entry: InimPrimeConfigEntry, async_add_entities):
    coordinators = entry.runtime_data.coordinators
    options = entry.options
    # SmartLiving arms by areas like Native.
    has_native = bool(entry.data.get("native") or entry.data.get("smartliving"))
    # SmartLiving and Native have their scenarios too: they get the hybrid
    # panel, like Native + PrimeLAN (each command a scenario or a set of areas).
    has_primelan = bool(entry.data.get("primelan") or entry.data.get("smartliving"))
    native_only = bool(entry.data.get("native")) and not has_primelan
    has_primelan = has_primelan or native_only

    # Optional extra panel protected by a PIN (code required to disarm only),
    # created alongside the normal one for a wall tablet in a free-access room.
    pin = str(options.get(OptionsKey.ALARM_PIN) or "").strip()
    want_pin = bool(options.get(OptionsKey.ALARM_PIN_PANEL)) and pin != ""

    # Which panel to build:
    #   - both backends: one hybrid panel routing per command (a command with a
    #     scenario uses it; without one it arms its partitions directly);
    #   - Native only: partitions (scenarios aren't available);
    #   - PrimeLAN only: scenarios.
    if has_native and has_primelan:
        if coordinators.scenarios is None or coordinators.partitions is None:
            return
        args = (
            coordinators.scenarios,
            coordinators.partitions,
            dict(options.get(OptionsKey.ALARM_PANEL) or {}),
            _native_arm_map(options),
            _native_output_map(options),
        )
        entities = [HybridAlarmPanel(*args)]
        if want_pin:
            entities.append(HybridAlarmPanelPin(*args, pin=pin))
        if native_only and not entry.data.get("primelan_unused"):
            # same entities as the areas-only panel it replaces (kept ids)
            for entity in entities:
                entity._attr_unique_id = entity._attr_unique_id.replace(
                    "_alarm_panel", "_alarm_panel_native", 1,
                )
        elif native_only:
            # was Native + PrimeLAN (2.3 migration): keep that panel's ids, so
            # its entity ids, history and dashboards stay; drop the copies a
            # first build of 2.3 created under the Native-only ids
            _drop_entities(hass, entry, [e._attr_unique_id.replace("_alarm_panel", "_alarm_panel_native", 1) for e in entities])
        async_add_entities(entities)
        return

    if has_native:
        # Native panel: needs the partitions. Arm commands are offered only for
        # the states with a partition set; disarm and state always work.
        if coordinators.partitions is None:
            return
        args = (
            coordinators.partitions,
            _native_arm_map(options),
            _native_output_map(options),
        )
        entities = [PartitionAlarmPanel(*args)]
        if want_pin:
            entities.append(PartitionAlarmPanelPin(*args, pin=pin))
        async_add_entities(entities)
        return

    # Scenario panel (PrimeLAN only): needs scenarios + at least a disarm scenario.
    commands = dict(options.get(OptionsKey.ALARM_PANEL) or {})
    if coordinators.scenarios is None or coordinators.partitions is None or "disarm" not in commands:
        return

    args = (coordinators.scenarios, coordinators.partitions, commands)
    entities = [ScenarioAlarmPanel(*args)]
    if want_pin:
        entities.append(ScenarioAlarmPanelPin(*args, pin=pin))
    async_add_entities(entities)
