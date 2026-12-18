"""Wireless zone devices: field (0..7, as Prime/STUDIO's "x/7") and battery.

Two diagnostic sensors per enrolled device, on a device of their own
("Radio"), named after the zone the device is assigned to.
"""
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from inim.prime.native.models.radio import RADIO_FIELD_MAX

from ..const import DOMAIN, INIM_PRIME_DEVICE_MANUFACTURER
from ..coordinators import InimPrimeRadioUpdateCoordinator


def create_radio_device_info(serial_number: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers = {(DOMAIN, f"{serial_number}_radio")},
        name = "Radio",
        model = "Inim Radio",
        manufacturer = INIM_PRIME_DEVICE_MANUFACTURER,
    )


class _RadioSensor(CoordinatorEntity[InimPrimeRadioUpdateCoordinator], SensorEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _suffix = ""

    def __init__(self, coordinator: InimPrimeRadioUpdateCoordinator, terminal_id: int, zone_label: str):
        super().__init__(coordinator)
        self.terminal_id = terminal_id
        self._attr_unique_id = f"{coordinator.serial_number}_radio_{terminal_id}_{self._suffix}"
        self._attr_device_info = create_radio_device_info(coordinator.serial_number)
        self._zone_label = zone_label

    @property
    def _entry(self):
        return (self.coordinator.data or {}).get(self.terminal_id) or (None, None)

    @property
    def extra_state_attributes(self) -> dict:
        device, _ = self._entry
        if device is None:
            return {}
        return {"seriale": device.serial, "modello": device.model, "zona": self._zone_label}


class RadioFieldSensor(_RadioSensor):
    _suffix = "field"
    _attr_icon = "mdi:signal"

    def __init__(self, coordinator, terminal_id, zone_label):
        super().__init__(coordinator, terminal_id, zone_label)
        self._attr_name = f"{zone_label} campo radio"

    @property
    def native_value(self) -> int | None:
        _, status = self._entry
        return status.field if status is not None else None

    @property
    def extra_state_attributes(self) -> dict:
        return {**super().extra_state_attributes, "massimo": RADIO_FIELD_MAX}


class RadioBatterySensor(_RadioSensor):
    _suffix = "battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, coordinator, terminal_id, zone_label):
        super().__init__(coordinator, terminal_id, zone_label)
        self._attr_name = f"{zone_label} batteria"

    @property
    def native_value(self) -> int | None:
        _, status = self._entry
        return status.battery if status is not None else None
