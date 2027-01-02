from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .entities.peripheral import setup_peripheral_entities
from .runtime_data import InimPrimeConfigEntry
from .models.system_faults import UNIFIED_EXPOSED_SYSTEM_FAULTS

from .entities.panel import SystemFaultBinarySensor, BackendConnectivityBinarySensor, PanelFlagBinarySensor, \
    TamperMemoryBinarySensor, PANEL_FLAG_INFO
from .entities.partition import PartitionAlarmMemoryBinarySensor, PartitionTamperMemoryBinarySensor
from .entities.timer import TimerActiveBinarySensor, TimerEnabledBinarySensor
from .entities.zone import ZoneStateBinarySensor, ZoneAlarmMemoryBinarySensor
from .entities.deferred import add_when_read


def _first(*coordinators):
    """First non-None coordinator (a representative poller of a backend)."""
    return next((c for c in coordinators if c is not None), None)


async def async_setup_entry(hass, entry: InimPrimeConfigEntry, async_add_entities) -> None:
    """Set up INIM Prime binary sensors from a config entry."""
    zones_coordinator = entry.runtime_data.coordinators.zones
    partitions_coordinator = entry.runtime_data.coordinators.partitions
    system_faults_coordinator = entry.runtime_data.coordinators.system_faults

    entities = []

    if zones_coordinator is not None:
        for zone in zones_coordinator.gateway.zones.values():
            entities.append(ZoneStateBinarySensor(zones_coordinator, zone))
            entities.append(ZoneAlarmMemoryBinarySensor(zones_coordinator, zone))

    if partitions_coordinator is not None:
        for partition in partitions_coordinator.gateway.partitions.values():
            entities.append(PartitionAlarmMemoryBinarySensor(partitions_coordinator, partition))
        if partitions_coordinator.gateway.native_adapter is not None:
            entities.append(TamperMemoryBinarySensor(partitions_coordinator, zones_coordinator))
            for partition in partitions_coordinator.gateway.partitions.values():
                entities.append(PartitionTamperMemoryBinarySensor(partitions_coordinator, partition))

    if system_faults_coordinator is not None:
        known = system_faults_coordinator.gateway.system_faults_known
        for exposedSystemFault in UNIFIED_EXPOSED_SYSTEM_FAULTS:
            if known is not None and exposedSystemFault not in known:
                continue
            entities.append(
                SystemFaultBinarySensor(system_faults_coordinator, exposedSystemFault, entry.runtime_data.coordinators.panel_log_events)
            )
        # panel flags: native link only
        if system_faults_coordinator.gateway.native_adapter is not None:
            for flag in PANEL_FLAG_INFO:
                entities.append(PanelFlagBinarySensor(system_faults_coordinator, flag))
        # SmartLiving 6.x: the flags of its "Stato centrale"
        for flag in system_faults_coordinator.gateway.smartliving_panel_flags:
            entities.append(PanelFlagBinarySensor(system_faults_coordinator, flag))

    timers_coordinator = entry.runtime_data.coordinators.timers
    if timers_coordinator is not None:
        # the timers are read after setup
        def _timer_entities() -> list:
            new = []
            for timer in (timers_coordinator.gateway.timers or {}).values():
                new.append(TimerActiveBinarySensor(timers_coordinator, timer))
                if not timers_coordinator.gateway.supports_timer_control:
                    new.append(TimerEnabledBinarySensor(timers_coordinator, timer))
            return new
        add_when_read(entry, timers_coordinator, _timer_entities, async_add_entities)

    # One connectivity sensor per configured backend: two when both are set up,
    # otherwise just the one in use. Each tracks a representative coordinator of
    # that backend (zones/outputs/... are Native when Native is configured;
    # faults/scenarios/GSM are PrimeLAN-only).
    serial_number = entry.data["serial_number"]
    coordinators = entry.runtime_data.coordinators
    if entry.data.get("native"):
        native_coordinator = _first(
            coordinators.zones, coordinators.partitions, coordinators.outputs,
            coordinators.timers, coordinators.thermostats,
        )
        if native_coordinator is not None:
            entities.append(BackendConnectivityBinarySensor(
                native_coordinator, serial_number, "Connessione Native", "connectivity_native",
            ))
    if entry.data.get("smartliving"):
        smartliving_coordinator = _first(coordinators.zones, coordinators.partitions)
        if smartliving_coordinator is not None:
            entities.append(BackendConnectivityBinarySensor(
                smartliving_coordinator, serial_number, "Connessione SmartLiving", "connectivity_smartliving",
            ))
    if entry.data.get("primelan"):
        # Scenarios block setup (fresh at startup); faults/GSM are deferred, so
        # prefer scenarios as the PrimeLAN health signal.
        primelan_coordinator = _first(
            coordinators.scenarios, coordinators.system_faults,
            coordinators.gsm, coordinators.panel_log_events,
        )
        if primelan_coordinator is not None:
            entities.append(BackendConnectivityBinarySensor(
                primelan_coordinator, serial_number, "Connessione PrimeLAN", "connectivity_primelan",
            ))

    elif entry.data.get("primelan_unused"):
        # was Native + PrimeLAN (2.3): its PrimeLAN connectivity sensor is gone
        registry = er.async_get(hass)
        if entity_id := registry.async_get_entity_id(
                "binary_sensor", DOMAIN, f"{serial_number}_connectivity_primelan"):
            registry.async_remove(entity_id)

    async_add_entities(entities)  # coordinators already refreshed before setup
    setup_peripheral_entities(hass, entry, async_add_entities, "binary_sensor")
