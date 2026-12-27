from dataclasses import dataclass
from enum import Enum, auto
from typing import FrozenSet

class UnifiedSystemFault(Enum):
    RESERVED_0 = auto()
    RESERVED_1 = auto()
    LOW_BATTERY = auto()
    NETWORK_FAULT = auto()
    NO_TELEPHONE_LINE = auto()
    RADIO_JAMMING = auto()
    LOW_BATTERY_WIRELESS = auto()
    WIRELESS_DEVICE_DISAPPEARANCE = auto()
    GSM_FAULT = auto()
    SENSOR_DIRTY = auto()
    ZONE_FAULT = auto()
    SIRENS_FAULT = auto()
    POWER_SUPPLY_FAULT = auto()
    RADIO_KEYBOARDS_FAULT = auto()
    SABOTAGE_FAULT = auto()
    INTERNET_FAULT = auto()

UNIFIED_EXPOSED_SYSTEM_FAULTS: FrozenSet[UnifiedSystemFault] = frozenset({
    UnifiedSystemFault.LOW_BATTERY,
    UnifiedSystemFault.NETWORK_FAULT,
    UnifiedSystemFault.NO_TELEPHONE_LINE,
    UnifiedSystemFault.RADIO_JAMMING,
    UnifiedSystemFault.LOW_BATTERY_WIRELESS,
    UnifiedSystemFault.WIRELESS_DEVICE_DISAPPEARANCE,
    UnifiedSystemFault.GSM_FAULT,
    UnifiedSystemFault.SENSOR_DIRTY,
    UnifiedSystemFault.ZONE_FAULT,
    UnifiedSystemFault.SIRENS_FAULT,
    UnifiedSystemFault.POWER_SUPPLY_FAULT,
    UnifiedSystemFault.RADIO_KEYBOARDS_FAULT,
    UnifiedSystemFault.SABOTAGE_FAULT,
    UnifiedSystemFault.INTERNET_FAULT,
})

# what a SmartLiving 6.x reports (inim.smartliving extras.STATUS_BITS)
SMARTLIVING_SYSTEM_FAULTS: FrozenSet[UnifiedSystemFault] = frozenset({
    UnifiedSystemFault.LOW_BATTERY,
    UnifiedSystemFault.NETWORK_FAULT,
    UnifiedSystemFault.NO_TELEPHONE_LINE,
    UnifiedSystemFault.RADIO_JAMMING,
    UnifiedSystemFault.LOW_BATTERY_WIRELESS,
    UnifiedSystemFault.WIRELESS_DEVICE_DISAPPEARANCE,
    # no INTERNET_FAULT: "internet connection active" is a state of the panel, off
    # on panels with no fault at all
    UnifiedSystemFault.POWER_SUPPLY_FAULT,
})
SMARTLIVING_PANEL_FLAGS: tuple[str, ...] = (
    "panel_dislodged", "panel_open", "tamper_readers", "tamper_keypads",
    "tamper_expansions", "service_jumper", "programming", "zone_fuse", "ibus_fuse",
)

# Panel flags read on the native link only (keys of UnifiedSystemFaults.flags)
PANEL_FLAGS: tuple[str, ...] = (
    "panel_dislodged", "panel_open", "tamper_readers", "tamper_keypads",
    "tamper_expansions", "tamper_nexus", "service_jumper", "programming",
)


@dataclass(frozen = True)
class UnifiedSystemFaults:
    supply_voltage: float | None

    faults: FrozenSet[UnifiedSystemFault]

    # native only (None elsewhere): battery voltage, the panel flags above and,
    # when the panel reports them, the battery temperature and internal resistance
    battery_voltage: float | None = None
    flags: dict | None = None
    battery_temperature: int | None = None     # °C
    battery_resistance: int | None = None      # mΩ
    # all the power supply values (see inim.prime.native.extras.POWER_VALUES), when reported
    power: dict | None = None

    def has_fault(self, fault) -> bool:
        return fault in self.faults

    @property
    def has_any_fault(self) -> bool:
        return bool(self.faults)

    @property
    def fault_count(self) -> int:
        return len(self.faults)

# The panel's own log texts for the start of a fault; its end is the same text
# after "Fine ". Only faults with one clear event are listed: the others (zone,
# sirens, power supply, tamper...) come from several events.
FAULT_EVENT_TEXTS: dict[UnifiedSystemFault, str] = {
    UnifiedSystemFault.NO_TELEPHONE_LINE: "MancanzaLineaTel",
    UnifiedSystemFault.LOW_BATTERY: "Batteria scarica",
    UnifiedSystemFault.NETWORK_FAULT: "Mancanza rete AC",
    UnifiedSystemFault.RADIO_JAMMING: "OscuramentoRadio",
    UnifiedSystemFault.LOW_BATTERY_WIRELESS: "Batt. bassa WLS",
    UnifiedSystemFault.WIRELESS_DEVICE_DISAPPEARANCE: "ScomparsaZonaWLS",
    UnifiedSystemFault.SENSOR_DIRTY: "Sens.fumo sporco",
    UnifiedSystemFault.INTERNET_FAULT: "Con.Ip LAN persa",
}
_EVENT_FAULTS = {text.strip().lower(): fault for fault, text in FAULT_EVENT_TEXTS.items()}


def fold_fault_events(active: dict[str, bool], event_types: list[str]) -> dict[str, bool]:
    """Faults in progress after these log events (oldest first): on at the
    start event, off at its "Fine" one; faults without events keep their value."""
    active = dict(active)
    for text in event_types:
        text = " ".join((text or "").split()).lower()
        end = text.startswith("fine ")
        fault = _EVENT_FAULTS.get(text[5:] if end else text)
        if fault is not None:
            active[fault.name] = not end
    return active
