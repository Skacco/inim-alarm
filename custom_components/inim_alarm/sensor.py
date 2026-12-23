from .entities.peripheral import setup_peripheral_entities
from .entities.gsm import GSMSupplyVoltageSensor, GSMOperatorSensor, GSMSignalStrengthSensor, GSMCreditSensor
from .entities.panel import PanelSupplyVoltageSensor, BypassedZonesCountSensor, ZonesAlarmMemoryCountSensor, \
    PartitionsAlarmMemoryCountSensor, PanelBatteryVoltageSensor, PanelBatteryTemperatureSensor, \
    PanelBatteryResistanceSensor, PanelPowerSensor, PANEL_POWER_INFO
from .entities.partition import PartitionStateSensor
from .entities.zone import ZoneStateSensor
from .entities.scenario import ActiveScenarioSensor
from .entities.thermostat import ThermostatTemperatureSensor
from .entities.line_resistance import LineConfigurationSensor, LineResistanceSensor, LineValueSensor
from .entities.radio import RadioBatterySensor, RadioFieldSensor
from .runtime_data import InimPrimeConfigEntry
from .entities.deferred import add_when_read


async def async_setup_entry(hass, entry: InimPrimeConfigEntry, async_add_entities):
    setup_peripheral_entities(hass, entry, async_add_entities, "sensor")
    zones_coordinator = entry.runtime_data.coordinators.zones
    partitions_coordinator = entry.runtime_data.coordinators.partitions
    gsm_coordinator = entry.runtime_data.coordinators.gsm
    system_faults_coordinator = entry.runtime_data.coordinators.system_faults
    scenarios_coordinator = entry.runtime_data.coordinators.scenarios

    entities = []

    if zones_coordinator is not None:
        for zone in zones_coordinator.gateway.zones.values():
            entities.append(ZoneStateSensor(zones_coordinator, zone))

        entities.append(BypassedZonesCountSensor(zones_coordinator))
        entities.append(ZonesAlarmMemoryCountSensor(zones_coordinator))

    if partitions_coordinator is not None:
        for partition in partitions_coordinator.gateway.partitions.values():
            entities.append(PartitionStateSensor(partitions_coordinator, partition))

        entities.append(PartitionsAlarmMemoryCountSensor(partitions_coordinator))

    if system_faults_coordinator is not None and system_faults_coordinator.gateway.smartliving_panel_flags:
        # SmartLiving 6.x: battery voltage only (no supply measure)
        entities.append(PanelBatteryVoltageSensor(system_faults_coordinator))
    elif system_faults_coordinator is not None:
        entities.append(PanelSupplyVoltageSensor(system_faults_coordinator))
        # native link only. Temperature and internal resistance: added when the
        # panel first reports them (the system status is read after setup, and
        # panels without the power supply page never do)
        if system_faults_coordinator.gateway.native_adapter is not None:
            entities.append(PanelBatteryVoltageSensor(system_faults_coordinator))
            _add_power_sensors_when_known(entry, system_faults_coordinator, async_add_entities)

    if gsm_coordinator is not None:
        gsm_entities = [
            GSMSupplyVoltageSensor(gsm_coordinator), GSMOperatorSensor(gsm_coordinator),
            GSMSignalStrengthSensor(gsm_coordinator), GSMCreditSensor(gsm_coordinator),
        ]
        if gsm_coordinator.gateway.primelan_adapter is not None:
            entities.extend(gsm_entities)
        else:
            # native only: added once the panel shows it has a Nexus
            _add_gsm_sensors_when_known(entry, gsm_coordinator, gsm_entities, async_add_entities)

    if scenarios_coordinator is not None:
        entities.append(ActiveScenarioSensor(scenarios_coordinator))

    thermostats_coordinator = entry.runtime_data.coordinators.thermostats
    if thermostats_coordinator is not None:
        for thermostat in thermostats_coordinator.gateway.thermostats.values():
            entities.append(ThermostatTemperatureSensor(
                thermostats_coordinator, thermostat.index, thermostat.name,
            ))

    lines_coordinator = entry.runtime_data.coordinators.line_resistances
    if lines_coordinator is not None:
        # the line resistances are read after setup
        def _line_entities() -> list:
            gateway = lines_coordinator.gateway
            new = []
            if gateway.native_adapter is None:
                # SmartLiving: {zone: line value %}
                for zone_id in gateway.line_resistances:
                    zone = gateway.get_zone(zone_id)
                    new.append(LineValueSensor(lines_coordinator, zone_id, zone.label if zone else ""))
                return new
            for line in gateway.line_resistances.values():
                labels = [
                    zone.label for zone in (gateway.get_zone(zone_id) for zone_id in line.zone_ids)
                    if zone is not None
                ]
                new.append(LineResistanceSensor(lines_coordinator, line, labels))
                new.append(LineConfigurationSensor(lines_coordinator, line, labels))
            return new
        add_when_read(entry, lines_coordinator, _line_entities, async_add_entities)

    radio_coordinator = entry.runtime_data.coordinators.radio
    if radio_coordinator is not None:
        gateway = radio_coordinator.gateway
        for terminal_id in gateway.radio:
            zone = gateway.get_zone(terminal_id)
            label = zone.label if zone is not None and zone.label else f"Terminale {terminal_id}"
            entities.append(RadioFieldSensor(radio_coordinator, terminal_id, label))
            entities.append(RadioBatterySensor(radio_coordinator, terminal_id, label))

    async_add_entities(entities)  # coordinators already refreshed before setup


def _add_power_sensors_when_known(entry, coordinator, async_add_entities) -> None:
    from homeassistant.core import callback

    added = False

    @callback
    def _check() -> None:
        nonlocal added
        faults = coordinator.gateway.system_faults
        if added or faults is None:
            return
        new = []
        if faults.battery_temperature is not None:
            new.append(PanelBatteryTemperatureSensor(coordinator))
        if faults.battery_resistance is not None:
            new.append(PanelBatteryResistanceSensor(coordinator))
        new.extend(PanelPowerSensor(coordinator, key) for key in PANEL_POWER_INFO if key in (faults.power or {}))
        if new:
            # keep listening until the power supply page has been read once
            # (it can fail at startup and be read a minute later)
            added = True
            remove()
            async_add_entities(new)

    unsubscribe = coordinator.async_add_listener(_check)

    def remove() -> None:
        nonlocal unsubscribe
        if unsubscribe is not None:
            unsubscribe()
            unsubscribe = None

    entry.async_on_unload(remove)
    _check()


def _add_gsm_sensors_when_known(entry, coordinator, new, async_add_entities) -> None:
    from homeassistant.core import callback

    unsubscribe = None

    @callback
    def _check() -> None:
        nonlocal unsubscribe
        if coordinator.gateway.gsm is None or unsubscribe is None:
            return
        unsubscribe()
        unsubscribe = None
        async_add_entities(new)

    unsubscribe = coordinator.async_add_listener(_check)

    def _remove() -> None:
        nonlocal unsubscribe
        if unsubscribe is not None:
            unsubscribe()
            unsubscribe = None

    entry.async_on_unload(_remove)
