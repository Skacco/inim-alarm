from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorDeviceClass
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.components.switch import SwitchEntity, SwitchDeviceClass
from homeassistant.const import EntityCategory
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.core import callback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from ..helpers.zone_changes import ZoneChanges, async_get_zone_changes, async_seed_from_recorder
from ..models.terminal_map import zone_positions
from ..const import INIM_PRIME_DEVICE_MANUFACTURER, DOMAIN
from ..coordinators import InimPrimeZonesUpdateCoordinator
from ..models.zones import UnifiedZone, UnifiedZoneState


_ZONE_STATE_LABELS = {
    UnifiedZoneState.STANDBY: "Chiuso",
    UnifiedZoneState.ALARM: "Aperto",
    UnifiedZoneState.TAMPER: "Sabotaggio",
    UnifiedZoneState.SHORT_CIRCUIT: "Corto",
    UnifiedZoneState.UNKNOWN: "Sconosciuto",
}


def create_zone_device_info(
        serial_number: str,
        domain: str = DOMAIN,
) -> DeviceInfo:
    # All zones share one "Zona" device (like Timers / Thermostats); the device
    # name prefixes each entity ("Zona Basculante"), so keep it singular.
    return DeviceInfo(
        identifiers = {(domain, f"{serial_number}_zones")},
        name = "Zone",
        model = "Inim Zone",
        manufacturer = INIM_PRIME_DEVICE_MANUFACTURER,
    )


class ZoneStateBinarySensor(
    CoordinatorEntity[InimPrimeZonesUpdateCoordinator],
    BinarySensorEntity,
):
    # Named after the zone; the grouping device name ("Zona") is prefixed by HA.
    def __init__(
            self,
            coordinator: InimPrimeZonesUpdateCoordinator,
            zone: UnifiedZone,
    ):
        super().__init__(coordinator)

        self.zone_id = zone.zone_id
        self._attr_name = zone.label
        self._attr_unique_id = f"{self.coordinator.serial_number}_zone_{self.zone_id}_triggered"

        self._attr_device_info = create_zone_device_info(
            serial_number = self.coordinator.serial_number,
        )
        self._changes: ZoneChanges | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        changes = await async_get_zone_changes(self.hass, self.platform.config_entry.entry_id)
        if changes.get(self.zone_id) is None:
            # first time: the last open/close in the recorder's history
            when, state = await async_seed_from_recorder(self.hass, self.entity_id)
            if state and changes.get(self.zone_id) is None:
                changes.set(self.zone_id, state, when)
        self._changes = changes
        self._track_change()
        self.async_write_ha_state()

    def _track_change(self) -> None:
        on = self.is_on
        if on is None or self._changes is None:
            return
        state = "on" if on else "off"
        saved = self._changes.get(self.zone_id)
        if saved is None:
            self._changes.set(self.zone_id, state, None)            # since when: unknown
        elif saved[1] != state:
            self._changes.set(self.zone_id, state, dt_util.utcnow())

    @callback
    def _handle_coordinator_update(self) -> None:
        self._track_change()
        super()._handle_coordinator_update()

    @property
    def is_on(self) -> bool | None:
        zone = self.coordinator.gateway.get_zone(self.zone_id)

        if zone and zone.state is not None:
            if zone.state == UnifiedZoneState.ALARM:
                return True
            if zone.state == UnifiedZoneState.STANDBY:
                return False
        return None

    @property
    def extra_state_attributes(self) -> dict[str, int | str | None]:
        # zone_id: the number to write as `id` in the panel's webhook entries.
        # stato: shown by the generated dashboard instead of on/off, which
        # Home Assistant words "Acceso/Spento" without a device class.
        zone = self.coordinator.gateway.get_zone(self.zone_id)
        state = zone.state if zone else None
        attrs = {"zone_id": self.zone_id, "stato": _ZONE_STATE_LABELS.get(state)}
        gateway = self.coordinator.gateway
        if gateway.terminal_ids_are_physical and (pos := zone_positions(
                (z.zone_id, z.terminal_id) for z in gateway.zones.values()).get(self.zone_id)):
            attrs["posizione"] = pos.label
        if self._changes is not None:
            # the last open/close, kept across restarts (None: not known yet)
            saved = self._changes.get(self.zone_id)
            attrs["ultimo_cambio"] = saved[0] if saved else None
        return attrs


class ZoneStateSensor(
    CoordinatorEntity[InimPrimeZonesUpdateCoordinator],
    SensorEntity,
):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [state.name.lower() for state in UnifiedZoneState]
    # The values stay as they are (automations rely on them); the translation
    # only changes how they are shown.
    _attr_translation_key = "zone_state"
    _attr_icon = "mdi:magnify"
    # Diagnostic so it groups with Alarm memory under the device's "Diagnostica"
    # section, leaving the operational entities (open/closed + Esclusione) on top.
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
            self,
            coordinator: InimPrimeZonesUpdateCoordinator,
            zone: UnifiedZone,
    ):
        super().__init__(coordinator)

        self.zone_id = zone.zone_id
        self._attr_name = f"{zone.label} Stato"
        self._attr_unique_id = f"{self.coordinator.serial_number}_zone_{self.zone_id}_stato"

        self._attr_device_info = create_zone_device_info(
            serial_number = self.coordinator.serial_number,
        )


    @property
    def native_value(self) -> str | None:
        zone = self.coordinator.gateway.get_zone(self.zone_id)
        if zone and zone.state is not None:
            return zone.state.name.lower()
        return None


class ZoneAlarmMemoryBinarySensor(
    CoordinatorEntity[InimPrimeZonesUpdateCoordinator],
    BinarySensorEntity,
):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:alarm-light"

    def __init__(
            self,
            coordinator: InimPrimeZonesUpdateCoordinator,
            zone: UnifiedZone,
    ):
        super().__init__(coordinator)

        self.zone_id = zone.zone_id
        self._attr_name = f"{zone.label} Memorie allarme"
        self._attr_unique_id = f"{self.coordinator.serial_number}_zone_{self.zone_id}_alarm_memory"

        self._attr_device_info = create_zone_device_info(
            serial_number = self.coordinator.serial_number,
        )


    @property
    def is_on(self) -> bool | None:
        zone = self.coordinator.gateway.get_zone(self.zone_id)
        if zone:
            return zone.alarm_memory
        return None


class ZoneBypassSwitch(
    CoordinatorEntity[InimPrimeZonesUpdateCoordinator],
    SwitchEntity,
):
    _attr_icon = "mdi:cancel"
    _attr_device_class = SwitchDeviceClass.SWITCH

    def __init__(
            self,
            coordinator: InimPrimeZonesUpdateCoordinator,
            zone: UnifiedZone,
    ):
        super().__init__(coordinator)

        self.zone_id = zone.zone_id
        self._attr_name = f"{zone.label} Esclusione"
        self._attr_unique_id = f"{self.coordinator.serial_number}_zone_{self.zone_id}_esclusione"

        self._attr_device_info = create_zone_device_info(
            serial_number = self.coordinator.serial_number,
        )


    @property
    def is_on(self) -> bool | None:
        """Return True if zone is bypass (switch ON = bypass)."""
        zone = self.coordinator.gateway.get_zone(self.zone_id)
        if zone:
            return zone.bypass
        return None

    async def async_turn_on(self, **kwargs):
        """Set zone as bypassed."""
        await self.coordinator.gateway.set_zone_bypass(
            zone_id = self.zone_id,
            bypass = True,
        )
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs):
        """Set zone as not bypassed."""
        await self.coordinator.gateway.set_zone_bypass(
            zone_id = self.zone_id,
            bypass = False,
        )
        await self.coordinator.async_request_refresh()
