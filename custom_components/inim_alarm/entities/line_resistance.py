"""One sensor per wired zone terminal: the line resistance in kΩ.

Everything else (line state, terminal, balancing, thresholds) is in the
attributes, so the feature adds a single entity per terminal, on a device of
its own ("Terminali").
"""
from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from ..const import DOMAIN, INIM_PRIME_DEVICE_MANUFACTURER
from ..coordinators import InimPrimeLineResistancesUpdateCoordinator
from ..models.line_resistances import LineState, TerminalLine, is_double_zone, terminal_label

UNIT_KOHM = "kΩ"

_ICONS = {
    LineState.STANDBY: "mdi:check-circle-outline",
    LineState.ALARM: "mdi:alert-circle-outline",
    LineState.OPEN: "mdi:door-open",
    LineState.SHORT: "mdi:flash-alert",
    LineState.CUT: "mdi:content-cut",
    LineState.TAMPER: "mdi:shield-alert-outline",
}


def create_lines_device_info(serial_number: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers = {(DOMAIN, f"{serial_number}_terminals")},
        name = "Terminali",
        model = "Inim Terminali",
        manufacturer = INIM_PRIME_DEVICE_MANUFACTURER,
    )


class LineResistanceSensor(
    CoordinatorEntity[InimPrimeLineResistancesUpdateCoordinator],
    SensorEntity,
):
    _attr_native_unit_of_measurement = UNIT_KOHM
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2

    def __init__(
            self,
            coordinator: InimPrimeLineResistancesUpdateCoordinator,
            line: TerminalLine,
            zone_labels: list[str],
    ):
        super().__init__(coordinator)
        self.terminal_id = line.terminal_id
        self._zone_labels = zone_labels
        self._attr_name = " / ".join(zone_labels) or terminal_label(line.terminal_id)
        self._attr_unique_id = f"{coordinator.serial_number}_line_{line.terminal_id}"
        self._attr_device_info = create_lines_device_info(coordinator.serial_number)

    @property
    def _line(self) -> TerminalLine | None:
        return (self.coordinator.data or {}).get(self.terminal_id)

    @property
    def available(self) -> bool:
        line = self._line
        return super().available and line is not None and line.ohm is not None

    @property
    def native_value(self) -> float | None:
        line = self._line
        if line is None or line.ohm is None:
            return None
        return round(line.ohm / 1000, 2)

    @property
    def icon(self) -> str:
        line = self._line
        states = line.states if line else None
        if not states:
            return "mdi:omega"
        worst = next(
            (s for s in (LineState.CUT, LineState.SHORT, LineState.TAMPER, LineState.ALARM, LineState.OPEN)
             if s in states),
            LineState.STANDBY,
        )
        return _ICONS.get(worst, "mdi:omega")

    @property
    def extra_state_attributes(self) -> dict:
        line = self._line
        if line is None:
            return {}
        setting = line.setting
        states = line.states
        attributes: dict = {
            "terminale": terminal_label(line.terminal_id),
            "bilanciamento": setting.balance_label,
            "tipo_bilanciamento": setting.balance,
            "rivelatore": setting.detector_label,
            "soglie_kohm": setting.thresholds_kohm,
            "zona": self._zone_labels[0] if self._zone_labels else None,
            "stato": states[0].value if states else None,
            "aperto": line.is_open,
        }
        if is_double_zone(setting):
            attributes["zona_2"] = self._zone_labels[1] if len(self._zone_labels) > 1 else None
            attributes["stato_zona_2"] = states[1].value if states and states[1] else None
        return attributes


class LineConfigurationSensor(
    CoordinatorEntity[InimPrimeLineResistancesUpdateCoordinator],
    SensorEntity,
):
    """Diagnostic: how the terminal is programmed (balancing, terminal)."""
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:resistor"

    def __init__(
            self,
            coordinator: InimPrimeLineResistancesUpdateCoordinator,
            line: TerminalLine,
            zone_labels: list[str],
    ):
        super().__init__(coordinator)
        self.terminal_id = line.terminal_id
        self._zone_labels = zone_labels
        name = " / ".join(zone_labels) or terminal_label(line.terminal_id)
        self._attr_name = f"{name} Configurazione"
        self._attr_unique_id = f"{coordinator.serial_number}_line_{line.terminal_id}_config"
        self._attr_device_info = create_lines_device_info(coordinator.serial_number)

    @property
    def _line(self) -> TerminalLine | None:
        return (self.coordinator.data or {}).get(self.terminal_id)

    @property
    def native_value(self) -> str | None:
        line = self._line
        if line is None:
            return None
        setting = line.setting
        # "Singolo bilanciamento · Tapparella" for the pulse-counting detectors
        return f"{setting.balance_label} · {setting.detector_label}" if setting.pulse_detector else setting.balance_label

    @property
    def extra_state_attributes(self) -> dict:
        line = self._line
        if line is None:
            return {}
        return {
            "terminale": terminal_label(line.terminal_id),
            "zone": self._zone_labels,
            "zona_doppia": is_double_zone(line.setting),
            "soglie_kohm": line.setting.thresholds_kohm,
        }


class LineValueSensor(
    CoordinatorEntity[InimPrimeLineResistancesUpdateCoordinator],
    SensorEntity,
):
    """SmartLiving: the line value of a zone in % (SmartLeague's terminal
    test); same device and unique id scheme as the Prime line resistances."""
    _attr_native_unit_of_measurement = "%"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 1
    _attr_icon = "mdi:sine-wave"

    def __init__(self, coordinator: InimPrimeLineResistancesUpdateCoordinator, zone_id: int, label: str):
        super().__init__(coordinator)
        self.zone_id = zone_id
        self._attr_name = label or f"Zona {zone_id}"
        self._attr_unique_id = f"{coordinator.serial_number}_line_{zone_id}"
        self._attr_device_info = create_lines_device_info(coordinator.serial_number)

    @property
    def native_value(self) -> float | None:
        return (self.coordinator.data or {}).get(self.zone_id)

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None
