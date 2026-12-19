"""Bus peripherals (keypads, expansions, readers, sirens, Nexus, home
automation modules, probes, isolators).

Everything lives in one "Periferiche" device, like the zones in the panel:
- the summary, enabled: tampered, missing, lowest voltage and the list;
- per peripheral ("Tastiera 2 Ingresso Tensione", "... Tamper",
  "... Scomparsa"), disabled by default: each user enables the ones they
  want to follow. Kind, index and firmware are attributes of the voltage.

Earlier builds made one device per peripheral: setup moves their entities
here (keeping what the user enabled) and removes those devices.

A peripheral the panel no longer lists makes its entities unavailable.
"""
from __future__ import annotations

import asyncio

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfElectricPotential
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ..const import (
    DOMAIN,
    INIM_PRIME_DEVICE_MANUFACTURER,
    PERIPHERAL_MISSING_STATUS,
    PERIPHERAL_TAMPER_STATUS,
)

KIND_NAMES = {
    "keypad": "Tastiera", "expansion": "Espansione", "reader": "Lettore", "siren": "Sirena",
    "nexus": "Nexus", "domotic": "Modulo domotico", "probe": "Sonda", "isolator": "Isolatore",
}


def peripheral_label(kind: str, index: int, name: str | None) -> str:
    base = f"{KIND_NAMES.get(kind, kind.capitalize())} {index}"
    name = (name or "").strip()
    return f"{base} {name}" if name and name.lower() != base.lower() else base


def _via_panel(coordinator) -> dict:
    """The panel device as parent (its registry id, set by setup_peripheral_entities)."""
    device_id = getattr(coordinator, "panel_device_id", None)
    return {"via_device_id": device_id} if device_id else {}


def status_bit(peripheral, which: int | None) -> bool | None:
    """One of the two status bits (see PERIPHERAL_TAMPER_STATUS), None when
    not known for this peripheral."""
    status = (peripheral.extra or {}).get("status") if peripheral is not None else None
    if which is None or not status or which >= len(status):
        return None
    return bool(status[which])


# ----------------------------------------------------------------------
# Per peripheral, inside the "Periferiche" device
# ----------------------------------------------------------------------
class _PeripheralEntity(CoordinatorEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _suffix = ""
    _label = ""

    def __init__(self, coordinator, peripheral) -> None:
        super().__init__(coordinator)
        serial = coordinator.serial_number
        self._key = (peripheral.kind, peripheral.index)
        self._attr_unique_id = f"{serial}_peripheral_{peripheral.kind}_{peripheral.index}_{self._suffix}"
        self._attr_name = f"{peripheral_label(peripheral.kind, peripheral.index, peripheral.name)} {self._label}"
        self._attr_device_info = create_peripherals_device_info(coordinator)

    @property
    def _peripheral(self):
        return (self.coordinator.data or {}).get(self._key)

    @property
    def available(self) -> bool:
        return super().available and self._peripheral is not None


class PeripheralVoltageSensor(_PeripheralEntity, SensorEntity):
    _suffix = "voltage"
    _label = "Tensione"
    _attr_device_class = SensorDeviceClass.VOLTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfElectricPotential.VOLT
    _attr_suggested_display_precision = 2

    @property
    def native_value(self) -> float | None:
        p = self._peripheral
        return p.voltage if p is not None else None

    @property
    def extra_state_attributes(self) -> dict:
        p = self._peripheral
        if p is None:
            return {}
        attrs = {"tipo": KIND_NAMES.get(p.kind, p.kind), "indirizzo": p.index, "firmware": p.firmware}
        if (p.extra or {}).get("model"):
            attrs["modello"] = p.extra["model"]
        return attrs


class PeripheralTamperBinarySensor(_PeripheralEntity, BinarySensorEntity):
    _suffix = "tamper"
    _label = "Tamper"
    _attr_device_class = BinarySensorDeviceClass.TAMPER

    @property
    def is_on(self) -> bool | None:
        return status_bit(self._peripheral, PERIPHERAL_TAMPER_STATUS)


class PeripheralMissingBinarySensor(_PeripheralEntity, BinarySensorEntity):
    _suffix = "missing"
    _label = "Scomparsa"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self) -> bool | None:
        return status_bit(self._peripheral, PERIPHERAL_MISSING_STATUS)


def peripheral_entities(coordinator, platform: str) -> list:
    """The per-peripheral entities of one platform ("sensor" or "binary_sensor")."""
    entities = []
    for p in (coordinator.data or {}).values():
        if platform == "sensor" and p.voltage is not None:
            entities.append(PeripheralVoltageSensor(coordinator, p))
        if platform == "binary_sensor" and p.kind != "isolator":
            if PERIPHERAL_TAMPER_STATUS is not None:
                entities.append(PeripheralTamperBinarySensor(coordinator, p))
            if PERIPHERAL_MISSING_STATUS is not None:
                entities.append(PeripheralMissingBinarySensor(coordinator, p))
    return entities


# ----------------------------------------------------------------------
# The summary device "Periferiche"
# ----------------------------------------------------------------------
def create_peripherals_device_info(coordinator) -> DeviceInfo:
    return DeviceInfo(
        identifiers = {(DOMAIN, f"{coordinator.serial_number}_peripherals")},
        name = "Periferiche",
        model = "Inim Periferiche",
        manufacturer = INIM_PRIME_DEVICE_MANUFACTURER,
        **_via_panel(coordinator),
    )


class _SummaryEntity(CoordinatorEntity):
    _attr_has_entity_name = True
    _suffix = ""

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.serial_number}_peripherals_{self._suffix}"
        self._attr_device_info = create_peripherals_device_info(coordinator)

    @property
    def _all(self) -> list:
        return sorted((self.coordinator.data or {}).values(), key = lambda p: (p.kind, p.index))


class PeripheralsTamperedBinarySensor(_SummaryEntity, BinarySensorEntity):
    _suffix = "tampered"
    _attr_name = "Periferica manomessa"
    _attr_device_class = BinarySensorDeviceClass.TAMPER

    @property
    def _which(self) -> list[str]:
        return [peripheral_label(p.kind, p.index, p.name) for p in self._all
                if status_bit(p, PERIPHERAL_TAMPER_STATUS)]

    @property
    def is_on(self) -> bool:
        return bool(self._which)

    @property
    def extra_state_attributes(self) -> dict:
        return {"periferiche": self._which}


class PeripheralsMissingBinarySensor(_SummaryEntity, BinarySensorEntity):
    _suffix = "missing"
    _attr_name = "Periferica scollegata"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    @property
    def _which(self) -> list[str]:
        return [peripheral_label(p.kind, p.index, p.name) for p in self._all
                if status_bit(p, PERIPHERAL_MISSING_STATUS)]

    @property
    def is_on(self) -> bool:
        return bool(self._which)

    @property
    def extra_state_attributes(self) -> dict:
        return {"periferiche": self._which}


class PeripheralsMinVoltageSensor(_SummaryEntity, SensorEntity):
    _suffix = "min_voltage"
    _attr_name = "Tensione minima periferiche"
    _attr_device_class = SensorDeviceClass.VOLTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfElectricPotential.VOLT
    _attr_suggested_display_precision = 2

    @property
    def _with_voltage(self) -> list:
        return [p for p in self._all if p.voltage is not None]

    @property
    def native_value(self) -> float | None:
        values = self._with_voltage
        return min(p.voltage for p in values) if values else None

    @property
    def extra_state_attributes(self) -> dict:
        values = self._with_voltage
        if not values:
            return {}
        lowest = min(values, key = lambda p: p.voltage)
        return {
            "periferica": peripheral_label(lowest.kind, lowest.index, lowest.name),
            "tensioni": {peripheral_label(p.kind, p.index, p.name): round(p.voltage, 2) for p in values},
        }


class PeripheralsCountSensor(_SummaryEntity, SensorEntity):
    _suffix = "count"
    _attr_name = "Periferiche"
    _attr_icon = "mdi:devices"
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int:
        return len(self._all)

    @property
    def extra_state_attributes(self) -> dict:
        return {"elenco": [
            {
                "nome": peripheral_label(p.kind, p.index, p.name),
                "tipo": KIND_NAMES.get(p.kind, p.kind),
                "firmware": p.firmware,
                "tensione": round(p.voltage, 2) if p.voltage is not None else None,
            }
            for p in self._all
        ]}


def summary_entities(coordinator, platform: str) -> list:
    if platform == "sensor":
        return [PeripheralsMinVoltageSensor(coordinator), PeripheralsCountSensor(coordinator)]
    entities = []
    if PERIPHERAL_TAMPER_STATUS is not None:
        entities.append(PeripheralsTamperedBinarySensor(coordinator))
    if PERIPHERAL_MISSING_STATUS is not None:
        entities.append(PeripheralsMissingBinarySensor(coordinator))
    return entities


def _move_old_peripheral_devices(hass, entry, coordinator) -> None:
    """Earlier builds: one device per peripheral. Move their entities to
    "Periferiche" (the registry keeps enabled/disabled and names) and remove
    those devices."""
    prefix = f"{coordinator.serial_number}_peripheral_"
    devices = dr.async_get(hass)
    old = [d for d in dr.async_entries_for_config_entry(devices, entry.entry_id)
           if any(dom == DOMAIN and ident.startswith(prefix) for dom, ident in d.identifiers)]
    if not old:
        return
    info = create_peripherals_device_info(coordinator)
    target = devices.async_get_or_create(
        config_entry_id = entry.entry_id,
        identifiers = info["identifiers"], name = info["name"], model = info["model"],
        manufacturer = info["manufacturer"],
    )
    entities = er.async_get(hass)
    for device in old:
        for entity in er.async_entries_for_device(entities, device.id, include_disabled_entities = True):
            entities.async_update_entity(entity.entity_id, device_id = target.id)
        devices.async_remove_device(device.id)


def setup_peripheral_entities(hass, entry, async_add_entities, platform: str) -> None:
    """Add the peripheral entities once the panel's list is read, in the
    background (it takes a few seconds and is not needed to start)."""
    coordinator = getattr(entry.runtime_data.coordinators, "peripherals", None)
    if coordinator is None:
        return

    async def _add() -> None:
        lock = hass.data.setdefault(f"{DOMAIN}_peripherals_lock_{entry.entry_id}", asyncio.Lock())
        async with lock:   # sensor and binary_sensor: one read for both
            if coordinator.data is None:
                await coordinator.async_refresh()
            if not coordinator.data:
                return
            registry = dr.async_get(hass)
            identifier = (DOMAIN, coordinator.serial_number)
            try:   # async_get_device(identifiers=...) is deprecated, gone in HA 2027.8
                panel = registry.async_get_device_by_identifier(identifier, config_entry_id = entry.entry_id)
            except (AttributeError, TypeError):   # older cores
                panel = registry.async_get_device(identifiers = {identifier})
            coordinator.panel_device_id = panel.id if panel else None
            _move_old_peripheral_devices(hass, entry, coordinator)
        entities = summary_entities(coordinator, platform) + peripheral_entities(coordinator, platform)
        if entities:
            async_add_entities(entities)

    entry.async_create_background_task(hass, _add(), f"inim_alarm peripheral {platform}")
