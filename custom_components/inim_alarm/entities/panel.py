import asyncio

from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from homeassistant.components.button import ButtonEntity
from homeassistant.components.event import EventEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from ..const import INIM_PRIME_DEVICE_MANUFACTURER, DOMAIN
from ..coordinators import InimPrimePanelLogEventsCoordinator, InimPrimeSystemFaultsUpdateCoordinator, \
    InimPrimeZonesUpdateCoordinator, InimPrimePartitionsUpdateCoordinator
from ..models.log_events import UnifiedLogEvent
from ..models.partitions import UnifiedPartitionState
from ..models.system_faults import UnifiedSystemFault


def create_panel_device_info(
        serial_number: str,
        domain: str = DOMAIN,
) -> DeviceInfo:
    return DeviceInfo(
        identifiers = {(domain, serial_number)},
        name = "Centrale Inim",
        # model set at setup: "Centrale Inim Prime" or "Centrale Inim SmartLiving"
        manufacturer = INIM_PRIME_DEVICE_MANUFACTURER,
        serial_number = serial_number,
    )


# seconds between two updates of the 'ultimo_ok' attribute
LAST_OK_MIN_INTERVAL = 60.0


def _reachable(coordinator) -> bool:
    """Real link state, also during a short drop that the entities ride
    through (see InimPrimeBaseCoordinator). Used for the last-poll time."""
    return bool(getattr(coordinator, "backend_reachable", coordinator.last_update_success))


class BackendConnectivityBinarySensor(CoordinatorEntity, RestoreEntity, BinarySensorEntity):
    """Connectivity of one backend (Native or PrimeLAN), from whether its
    coordinator's last poll succeeded.

    Stays visible (never "unavailable") when the link drops, so you can see it is
    off, and records the last successful poll time in the 'ultimo_ok' attribute.
    Like every other entity it rides through a short drop (it turns off only
    past the grace period); the last drop is still reported, for diagnostics,
    in the 'ultima_caduta' and 'durata_ultima_caduta' attributes, which survive
    a restart of Home Assistant (until the next drop replaces them).
    Lives on the panel device as a diagnostic entity."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, serial_number: str, name: str, suffix: str) -> None:
        super().__init__(coordinator)
        self._attr_name = name
        self._attr_unique_id = f"{serial_number}_{suffix}"
        self._attr_device_info = create_panel_device_info(serial_number)
        self._last_ok = dt_util.utcnow() if _reachable(coordinator) else None
        self._restored_drop: str | None = None
        self._restored_drop_duration: float | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state is None:
            return
        drop = last_state.attributes.get("ultima_caduta")
        if isinstance(drop, str) and dt_util.parse_datetime(drop) is not None:
            self._restored_drop = drop
            duration = last_state.attributes.get("durata_ultima_caduta")
            if isinstance(duration, (int, float)) and not isinstance(duration, bool):
                self._restored_drop_duration = float(duration)

    @property
    def available(self) -> bool:
        # Report on/off even when the backend is down (don't inherit the
        # coordinator's availability, which would hide the sensor on failure).
        return True

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.last_update_success)

    @callback
    def _handle_coordinator_update(self) -> None:
        # 'ultimo_ok' moves at most once a minute: a new value at every poll
        # would write a new state to the recorder every second or two.
        if _reachable(self.coordinator):
            now = dt_util.utcnow()
            if (
                self._last_ok is None
                or (now - self._last_ok).total_seconds() >= LAST_OK_MIN_INTERVAL
            ):
                self._last_ok = now
        super()._handle_coordinator_update()

    @property
    def extra_state_attributes(self) -> dict:
        last_drop = getattr(self.coordinator, "last_drop_at", None)
        if last_drop is not None:
            drop = last_drop.isoformat()
            duration = getattr(self.coordinator, "last_drop_duration", None)
        else:
            # no drop since Home Assistant started: keep showing the last one
            # recorded before the restart
            drop, duration = self._restored_drop, self._restored_drop_duration
        return {
            "ultimo_ok": self._last_ok.isoformat() if self._last_ok else None,
            "ultima_caduta": drop,
            "durata_ultima_caduta": duration,
        }


SYSTEM_FAULT_NAMES: dict[UnifiedSystemFault, str] = {
    UnifiedSystemFault.LOW_BATTERY: "Batteria scarica",
    UnifiedSystemFault.NETWORK_FAULT: "Guasto rete",
    UnifiedSystemFault.NO_TELEPHONE_LINE: "Linea telefonica assente",
    UnifiedSystemFault.RADIO_JAMMING: "Disturbo radio",
    UnifiedSystemFault.LOW_BATTERY_WIRELESS: "Batteria dispositivo wireless scarica",
    UnifiedSystemFault.WIRELESS_DEVICE_DISAPPEARANCE: "Dispositivo wireless assente",
    UnifiedSystemFault.GSM_FAULT: "Guasto GSM",
    UnifiedSystemFault.SENSOR_DIRTY: "Sensore sporco",
    UnifiedSystemFault.ZONE_FAULT: "Guasto zona",
    UnifiedSystemFault.SIRENS_FAULT: "Guasto sirene",
    UnifiedSystemFault.POWER_SUPPLY_FAULT: "Guasto alimentazione",
    UnifiedSystemFault.RADIO_KEYBOARDS_FAULT: "Guasto tastiere radio",
    UnifiedSystemFault.SABOTAGE_FAULT: "Sabotaggio",
    UnifiedSystemFault.INTERNET_FAULT: "Guasto Internet",
}

SYSTEM_FAULT_ICONS: dict[UnifiedSystemFault, str] = {
    UnifiedSystemFault.LOW_BATTERY: "mdi:battery-alert",
    UnifiedSystemFault.NETWORK_FAULT: "mdi:lan-disconnect",
    UnifiedSystemFault.NO_TELEPHONE_LINE: "mdi:phone-off",
    UnifiedSystemFault.RADIO_JAMMING: "mdi:signal-off",
    UnifiedSystemFault.LOW_BATTERY_WIRELESS: "mdi:battery-alert-variant",
    UnifiedSystemFault.WIRELESS_DEVICE_DISAPPEARANCE: "mdi:access-point-off",
    UnifiedSystemFault.GSM_FAULT: "mdi:signal-off",
    UnifiedSystemFault.SENSOR_DIRTY: "mdi:spray",
    UnifiedSystemFault.ZONE_FAULT: "mdi:map-marker-alert",
    UnifiedSystemFault.SIRENS_FAULT: "mdi:alarm-light-outline",
    UnifiedSystemFault.POWER_SUPPLY_FAULT: "mdi:flash-alert",
    UnifiedSystemFault.RADIO_KEYBOARDS_FAULT: "mdi:keyboard-off",
    UnifiedSystemFault.SABOTAGE_FAULT: "mdi:alert-octagon",
    UnifiedSystemFault.INTERNET_FAULT: "mdi:web-off",
}


class SystemFaultBinarySensor(
    CoordinatorEntity[InimPrimeSystemFaultsUpdateCoordinator],
    BinarySensorEntity,
):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
            self,
            coordinator: InimPrimeSystemFaultsUpdateCoordinator,
            fault: UnifiedSystemFault,
            log_coordinator: InimPrimePanelLogEventsCoordinator | None = None,
    ):
        super().__init__(coordinator)

        self._fault = fault
        self._log = log_coordinator

        self._attr_name = SYSTEM_FAULT_NAMES.get(
            self._fault,
            self._fault.name.replace("_", " ").title()
        )

        self._attr_unique_id = f"{self.coordinator.serial_number}_panel_system_fault_{self._fault.name.lower()}"

        self._attr_icon = SYSTEM_FAULT_ICONS.get(
            self._fault,
            "mdi:alert-circle",
        )

        self._attr_device_info = create_panel_device_info(self.coordinator.serial_number)

    @property
    def is_on(self) -> bool | None:
        system_faults = self.coordinator.gateway.system_faults
        return system_faults.has_fault(self._fault) if system_faults else None

    @property
    def extra_state_attributes(self) -> dict | None:
        # The panel keeps a fault on until its memories are cleared; whether it
        # is still going on comes from the log (its start and "Fine" events).
        if self._log is None or not self.is_on:
            return None
        in_progress = self._log.faults_in_progress.get(self._fault.name)
        return None if in_progress is None else {"in_corso": in_progress}

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._log is not None:
            self.async_on_remove(self._log.async_add_listener(self._handle_coordinator_update))


class PanelSupplyVoltageSensor(
    CoordinatorEntity[InimPrimeSystemFaultsUpdateCoordinator],
    SensorEntity,
):
    _attr_name = "Tensione alimentazione"
    _attr_device_class = SensorDeviceClass.VOLTAGE
    _attr_native_unit_of_measurement = "V"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_suggested_display_precision = 1

    def __init__(
            self,
            coordinator: InimPrimeSystemFaultsUpdateCoordinator,
    ):
        super().__init__(coordinator)
        self._attr_unique_id = f"{self.coordinator.serial_number}_panel_supply_voltage"
        self._attr_device_info = create_panel_device_info(self.coordinator.serial_number)

    @property
    def native_value(self) -> float | None:
        """Return the supply voltage."""
        system_faults = self.coordinator.gateway.system_faults
        return system_faults.supply_voltage if system_faults else None


class PanelLogEventsEvent(
    CoordinatorEntity[InimPrimePanelLogEventsCoordinator],
    EventEntity,
):
    _attr_name = "Registro eventi"
    _attr_event_types = ["generic"]
    # The full list is shown in the UI but not written to the recorder on
    # every event (it would duplicate the whole log in the database).
    _unrecorded_attributes = frozenset({"events"})

    def __init__(
            self,
            coordinator: InimPrimePanelLogEventsCoordinator,
    ):
        super().__init__(coordinator)

        self._attr_unique_id = f"{self.coordinator.serial_number}_panel_log_events"
        self._attr_device_info = create_panel_device_info(self.coordinator.serial_number)

    @property
    def extra_state_attributes(self) -> dict:
        """Last N panel log events (N = panel_log_events_fetch_limit), newest first."""
        limit = self.coordinator.panel_log_events_fetch_limit
        events = list(self.coordinator.last_panel_log_events)[-limit:]
        return {
            "events": [
                {
                    "timestamp": e.timestamp.isoformat(),
                    "type": e.type,
                    "location": e.location,
                    "agent": e.agent,
                }
                for e in reversed(events)
            ]
        }

    async def handle_events(self, log_events: list[UnifiedLogEvent]) -> None:
        for log_event in log_events:
            self._trigger_event(
                event_type = "generic",
                event_attributes = {
                    "timestamp": log_event.timestamp.isoformat(),
                    "type": log_event.type,
                    "agent": log_event.agent,
                    "location": log_event.location,
                }
            )
            # Multiple events fired at the same time are only visible if self.async_write_ha_state() is triggered each time after waiting some time.
            self.async_write_ha_state()
            await asyncio.sleep(0.01)


class BypassedZonesCountSensor(
    CoordinatorEntity[InimPrimeZonesUpdateCoordinator],
    SensorEntity,
):
    _attr_name = "Zone escluse"
    _attr_icon = "mdi:cancel"

    def __init__(
            self,
            coordinator: InimPrimeZonesUpdateCoordinator,
    ):
        super().__init__(coordinator)
        self._attr_unique_id = f"{self.coordinator.serial_number}_count_bypassed_zones"
        self._attr_device_info = create_panel_device_info(self.coordinator.serial_number)

    @property
    def native_value(self) -> int:
        return self.coordinator.gateway.count_bypassed_zones


class DisableAllZoneBypassesButton(
    CoordinatorEntity[InimPrimeZonesUpdateCoordinator],
    ButtonEntity,
):
    _attr_name = "Annulla esclusioni zone"
    _attr_icon = "mdi:check-all"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
            self,
            coordinator: InimPrimeZonesUpdateCoordinator,
    ):
        super().__init__(coordinator)

        self._attr_unique_id = f"{self.coordinator.serial_number}_disable_all_zone_bypasses"

        self._attr_device_info = create_panel_device_info(
            serial_number = self.coordinator.serial_number,
        )

    async def async_press(self) -> None:
        await self.coordinator.gateway.set_all_zone_bypasses(False)
        await self.coordinator.async_request_refresh()


class ResetAllPartitionMemoriesButton(
    CoordinatorEntity[InimPrimePartitionsUpdateCoordinator],
    ButtonEntity,
):
    _attr_name = "Cancella memorie aree"
    _attr_icon = "mdi:alarm-light-off"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
            self,
            coordinator: InimPrimePartitionsUpdateCoordinator,
    ):
        super().__init__(coordinator)

        self._attr_unique_id = f"{self.coordinator.serial_number}_reset_all_partition_memories"

        self._attr_device_info = create_panel_device_info(
            serial_number = self.coordinator.serial_number,
        )

    async def async_press(self) -> None:
        await self.coordinator.gateway.reset_all_partition_memories()
        await self.coordinator.async_request_refresh()


class ZonesAlarmMemoryCountSensor(
    CoordinatorEntity[InimPrimeZonesUpdateCoordinator],
    SensorEntity,
):
    _attr_name = "Memorie allarme zone"
    _attr_icon = "mdi:alarm-light"

    def __init__(
            self,
            coordinator: InimPrimeZonesUpdateCoordinator,
    ):
        super().__init__(coordinator)

        self._attr_unique_id = f"{self.coordinator.serial_number}_count_zone_alarm_memories"
        self._attr_device_info = create_panel_device_info(self.coordinator.serial_number)

    @property
    def native_value(self) -> int:
        return self.coordinator.gateway.count_zone_alarm_memories


class PartitionsAlarmMemoryCountSensor(
    CoordinatorEntity[InimPrimePartitionsUpdateCoordinator],
    SensorEntity,
):
    _attr_name = "Memorie allarme aree"
    _attr_icon = "mdi:alarm-light"

    def __init__(
            self,
            coordinator: InimPrimePartitionsUpdateCoordinator,
    ):
        super().__init__(coordinator)

        self._attr_unique_id = f"{self.coordinator.serial_number}_count_partition_alarm_memories"
        self._attr_device_info = create_panel_device_info(self.coordinator.serial_number)

    @property
    def native_value(self) -> int:
        return self.coordinator.gateway.count_partition_alarm_memories


class TamperMemoryBinarySensor(
    CoordinatorEntity[InimPrimePartitionsUpdateCoordinator],
    BinarySensorEntity,
):
    """An area or a zone was tampered with: on until the memories are cleared,
    also when it is over (Prime, native link)."""
    _attr_name = "Memoria sabotaggio"
    _attr_icon = "mdi:shield-alert"
    _attr_device_class = BinarySensorDeviceClass.TAMPER

    def __init__(
            self,
            coordinator: InimPrimePartitionsUpdateCoordinator,
            zones_coordinator: InimPrimeZonesUpdateCoordinator | None,
    ):
        super().__init__(coordinator)
        self._zones_coordinator = zones_coordinator
        self._attr_unique_id = f"{self.coordinator.serial_number}_tamper_memory"
        self._attr_device_info = create_panel_device_info(self.coordinator.serial_number)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self._zones_coordinator is not None:
            self.async_on_remove(self._zones_coordinator.async_add_listener(self._handle_coordinator_update))

    def _names(self, of_areas, of_zones) -> tuple[dict[int, str], dict[int, str]]:
        """({area: name}, {zone: name}) of those for which the conditions hold."""
        gateway = self.coordinator.gateway

        def names(items, holds) -> dict[int, str]:
            return {i: (x.label or "").replace("\x00", "").strip() or str(i)
                    for i, x in (items or {}).items() if holds(x)}
        return names(gateway.all_partitions, of_areas), names(gateway.zones, of_zones)

    def _in_memory(self) -> tuple[dict[int, str], dict[int, str]]:
        return self._names(lambda area: area.tamper_memory, lambda zone: zone.tamper_memory)

    @property
    def is_on(self) -> bool:
        return any(self._in_memory())

    @property
    def extra_state_attributes(self) -> dict:
        areas, zones = self._in_memory()
        gateway = self.coordinator.gateway
        areas_now, zones_now = self._names(
            lambda area: gateway.partition_state(area.partition_id) is UnifiedPartitionState.TAMPER,
            lambda zone: zone.tampered,
        )
        return {"aree": list(areas.values()), "zone": list(zones.values()),
                "aree_in_corso": list(areas_now.values()), "zone_in_corso": list(zones_now.values()),
                "partition_ids": list(areas), "zone_ids": list(zones)}


# Panel flags (native link): tampers of the panel and of its devices, service
# jumper and programming mode, as Prime/STUDIO's System page shows them.
PANEL_FLAG_INFO: dict[str, tuple[str, str, BinarySensorDeviceClass | None]] = {
    "panel_dislodged": ("Antistrappo centrale", "mdi:wall", BinarySensorDeviceClass.TAMPER),
    "panel_open": ("Antiapertura centrale", "mdi:package-variant", BinarySensorDeviceClass.TAMPER),
    "tamper_readers": ("Sabotaggio lettori", "mdi:nfc-variant", BinarySensorDeviceClass.TAMPER),
    "tamper_keypads": ("Sabotaggio tastiere", "mdi:dialpad", BinarySensorDeviceClass.TAMPER),
    "tamper_expansions": ("Sabotaggio espansioni", "mdi:expansion-card", BinarySensorDeviceClass.TAMPER),
    "tamper_nexus": ("Sabotaggio Nexus", "mdi:cellphone-wireless", BinarySensorDeviceClass.TAMPER),
    "service_jumper": ("Ponticello di servizio", "mdi:wrench", BinarySensorDeviceClass.PROBLEM),
    "programming": ("Centrale in programmazione", "mdi:cog", BinarySensorDeviceClass.PROBLEM),
    # from the power supply page (read with the status)
    "battery_disconnected": ("Batteria non presente", "mdi:battery-off-outline", BinarySensorDeviceClass.PROBLEM),
    "battery_inefficient": ("Batteria inefficiente", "mdi:battery-alert-variant-outline", BinarySensorDeviceClass.PROBLEM),
}
# SmartLiving only (its "Stato centrale"); not created for the Prime
SMARTLIVING_FLAG_INFO: dict[str, tuple[str, str, BinarySensorDeviceClass | None]] = {
    "zone_fuse": ("Fusibile zone interrotto", "mdi:fuse-alert", BinarySensorDeviceClass.PROBLEM),
    "ibus_fuse": ("Fusibile I-BUS interrotto", "mdi:fuse-alert", BinarySensorDeviceClass.PROBLEM),
}


class PanelFlagBinarySensor(
    CoordinatorEntity[InimPrimeSystemFaultsUpdateCoordinator],
    BinarySensorEntity,
):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: InimPrimeSystemFaultsUpdateCoordinator, flag: str):
        super().__init__(coordinator)
        self._flag = flag
        name, icon, device_class = PANEL_FLAG_INFO.get(flag) or SMARTLIVING_FLAG_INFO[flag]
        self._attr_name = name
        self._attr_icon = icon
        self._attr_device_class = device_class
        self._attr_unique_id = f"{self.coordinator.serial_number}_panel_flag_{flag}"
        self._attr_device_info = create_panel_device_info(self.coordinator.serial_number)

    @property
    def is_on(self) -> bool | None:
        system_faults = self.coordinator.gateway.system_faults
        flags = system_faults.flags if system_faults else None
        return flags.get(self._flag) if flags else None


class _PanelBatterySensor(
    CoordinatorEntity[InimPrimeSystemFaultsUpdateCoordinator],
    SensorEntity,
):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _field = ""

    def __init__(self, coordinator: InimPrimeSystemFaultsUpdateCoordinator):
        super().__init__(coordinator)
        self._attr_unique_id = f"{self.coordinator.serial_number}_panel_{self._field}"
        self._attr_device_info = create_panel_device_info(self.coordinator.serial_number)

    @property
    def native_value(self):
        system_faults = self.coordinator.gateway.system_faults
        return getattr(system_faults, self._field, None) if system_faults else None


class PanelBatteryVoltageSensor(_PanelBatterySensor):
    _attr_name = "Tensione batteria"
    _attr_device_class = SensorDeviceClass.VOLTAGE
    _attr_native_unit_of_measurement = "V"
    _attr_suggested_display_precision = 1
    _field = "battery_voltage"


class PanelBatteryTemperatureSensor(_PanelBatterySensor):
    _attr_name = "Temperatura batteria"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = "°C"
    _field = "battery_temperature"


class PanelBatteryResistanceSensor(_PanelBatterySensor):
    _attr_name = "Resistenza interna batteria"
    _attr_icon = "mdi:battery-heart-variant"
    _attr_native_unit_of_measurement = "mΩ"
    _field = "battery_resistance"


# Power supply values (Prime/STUDIO's Power page), besides the battery ones above:
# {value: (name, unit, device class)}
_V, _A, _T = SensorDeviceClass.VOLTAGE, SensorDeviceClass.CURRENT, SensorDeviceClass.TEMPERATURE
PANEL_POWER_INFO: dict[str, tuple[str, str, SensorDeviceClass]] = {
    "charger_temperature": ("Temperatura caricabatterie", "°C", _T),
    "diode_temperature": ("Temperatura diodo", "°C", _T),
    "battery_current_out": ("Corrente erogata dalla batteria", "mA", _A),
    "battery_charge_current": ("Corrente di carica batteria", "mA", _A),
    "output_voltage": ("Tensione di uscita", "V", _V),
    "output_current": ("Corrente di uscita", "mA", _A),
    "switching_voltage": ("Tensione uscita switching", "V", _V),
    "aux1_voltage": ("Tensione AUX1", "V", _V),
    "aux1_current": ("Corrente AUX1", "mA", _A),
    "aux2_voltage": ("Tensione AUX2", "V", _V),
    "aux2_current": ("Corrente AUX2", "mA", _A),
    "aux3_voltage": ("Tensione AUX3", "V", _V),
    "aux3_current": ("Corrente AUX3", "mA", _A),
    "bus_voltage": ("Tensione bus", "V", _V),
    "bus_current": ("Corrente bus", "mA", _A),
}


class PanelPowerSensor(
    CoordinatorEntity[InimPrimeSystemFaultsUpdateCoordinator],
    SensorEntity,
):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: InimPrimeSystemFaultsUpdateCoordinator, key: str):
        super().__init__(coordinator)
        self._key = key
        name, unit, device_class = PANEL_POWER_INFO[key]
        self._attr_name = name
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = device_class
        if unit == "V":
            self._attr_suggested_display_precision = 1
        self._attr_unique_id = f"{self.coordinator.serial_number}_panel_power_{key}"
        self._attr_device_info = create_panel_device_info(self.coordinator.serial_number)

    @property
    def native_value(self):
        system_faults = self.coordinator.gateway.system_faults
        power = system_faults.power if system_faults else None
        return power.get(self._key) if power else None
