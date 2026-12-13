"""Bus peripherals (Prime/STUDIO's "Periferiche" page): addresses and decoding.

Pure functions (no I/O), used by NativeAdapter. Everything here is read only:
memory reads, plus the isolator query Prime/STUDIO sends to each isolator.
Matched on a Prime with firmware 4.07.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

# {kind: (bus type, mask size, label table, has an info record)}
PERIPHERAL_KINDS: dict[str, tuple[int | None, int, str | None, bool]] = {
    "keypad": (0x01, 4, "keypad", True),
    "expansion": (0x02, 14, "expansion", True),
    "reader": (0x00, 8, "reader", True),
    "siren": (0x04, 2, "siren", False),
    "nexus": (0x06, 2, None, True),
    "domotic": (0x0D, 4, "domotic", True),
    "probe": (0x0B, 2, "probe", True),
}
# {firmware major: {kind: (presence mask, (status mask, status mask))}}.
# The two status masks were all zero with everything working: a set bit is
# reported as a generic fault until we know which is which (missing/tamper).
# 4.07 from Prime/STUDIO's Periferiche page; 5.00 (PR060) from a full read:
# the presence masks moved, the status masks are 0x80 further on.
PERIPHERAL_ADDRESSES: dict[str, dict[str, tuple[int, tuple[int, int]]]] = {
    "4": {
        "reader": (0x234, (0x10089DA8, 0x10089D60)),
        "expansion": (0x23C, (0x10089DB0, 0x10089D68)),
        "keypad": (0x24A, (0x10089DBE, 0x10089D76)),
        "siren": (0x24E, (0x10089DC2, 0x10089D7A)),
        "nexus": (0x250, (0x10089DC4, 0x10089D7C)),
        "domotic": (0x26D, (0x10089DE1, 0x10089D99)),
        "probe": (0x26B, (0x10089DDF, 0x10089D97)),
    },
    "5": {
        "reader": (0x0C, (0x10089E28, 0x10089DE0)),
        "expansion": (0x14, (0x10089E30, 0x10089DE8)),
        "keypad": (0x22, (0x10089E3E, 0x10089DF6)),
        "siren": (0x26, (0x10089E42, 0x10089DFA)),
        "nexus": (0x28, (0x10089E44, 0x10089DFC)),
        "domotic": (0x45, (0x10089E61, 0x10089E19)),
        # temperature probes: Prime/STUDIO's Termostati page on a 5.00
        # (mask 0x16 = probes 2, 3, 5); the 4.x addresses follow the same shift
        "probe": (0x43, (0x10089E5F, 0x10089E17)),
    },
}
# Label pointer of the home-automation modules (the shared table only covers
# the first 72 bytes): 0x1A002400 + 0x328.
DOMOTIC_LABEL_POINTER = 0x1A002728
# Temperature probe names: the 15 labels right after the 30 keypad labels.
PROBE_LABEL_OFFSET = 30 * 16
PERIPHERAL_INFO_OFFSET = 0x2000
PERIPHERAL_INFO_LENGTH = 7
NEXUS_INFO_LENGTH = 22
# Raw supply reading -> volts, per device family: matched on Prime/STUDIO's
# page (keypads and expansions with firmware 5.x: 726 = 13.13 V; home
# automation modules: 902 = 14.17 V; expansions 1.05: 855 = 13.22 V) and on
# Prime/STUDIO for the Nexus too (870 = 13.70 V).
VOLTAGE_SCALE_5X = 0.01811
# Probes (firmware 1.10): same scale as the home automation modules, matched
# on Prime/STUDIO (885 = 13.92 V, 870 = 13.69 V).
VOLTAGE_SCALES = {"domotic": 0.01573, "expansion": 0.01546, "nexus": 0.01575, "probe": 0.01573}
VOLTAGE_SCALE_DEFAULT = 0.0155

ISOLATOR_OPERATION = 0x20
ISOLATOR_COUNT = 16
ISOLATOR_LENGTH = 523
# Isolator voltage: one byte, matched on Prime/STUDIO (0x35 = 13.56 V)
ISOLATOR_VOLTAGE_SCALE = 0.256


@dataclass(frozen = True)
class Peripheral:
    kind: str
    index: int              # 1-based, as Prime/STUDIO numbers them
    name: str | None
    firmware: str | None = None
    voltage: float | None = None
    fault: bool = False
    isolated: bool | None = None   # isolators only: True = line isolated
    extra: dict | None = None


def info_address(bus_type: int, index: int) -> int:
    return (bus_type << 40) | (index << 32) | PERIPHERAL_INFO_OFFSET


def mask_indexes(mask: bytes) -> list[int]:
    """1-based indexes of the bits set in a little-endian bit mask."""
    return [
        byte_index * 8 + bit + 1
        for byte_index, byte in enumerate(mask)
        for bit in range(8)
        if byte >> bit & 1
    ]


_FIRMWARE = re.compile(r"^\d\.\d\d$")


def _firmware(raw: bytes) -> str | None:
    """"5.13" and the like; None when the bytes are not a version."""
    text = raw.decode("latin-1", "replace")
    return text if _FIRMWARE.match(text) else None


def _ascii(raw: bytes) -> str | None:
    text = raw.split(b"\x00", 1)[0].replace(b"\xff", b"").decode("latin-1").strip()
    return text or None


def parse_info(raw: bytes, kind: str = "") -> tuple[str | None, float | None]:
    """(firmware, voltage) from a peripheral's info record."""
    if len(raw) < 6:
        return None, None
    firmware = _firmware(raw[2:6])
    value = int.from_bytes(raw[0:2], "little")
    scale = (
        VOLTAGE_SCALE_5X if (firmware or "").startswith("5.")
        else VOLTAGE_SCALES.get(kind, VOLTAGE_SCALE_DEFAULT)
    )
    voltage = round(value * scale, 2) if value not in (0, 0xFFFF) else None
    return firmware, voltage


# Sirens have no info record: Prime/STUDIO reads two single bytes instead,
# the firmware as two digits (0x52 = 5.02) and the supply (0xCA = 13.14 V).
SIREN_FIRMWARE_OFFSET = 0x8081
SIREN_VOLTAGE_OFFSET = 0x0107
SIREN_VOLTAGE_SCALE = 0.065


# Siren states (Prime/STUDIO's "Allarmi", "Guasti", "Stati IN-OUT"): two
# bytes, zero at rest. With the alarm armed the siren's green LED went on and
# Prime/STUDIO lit "IN" and "LED": 08 08 -> bit 3 = IN, bit 11 = LED.
# Alarm and fault: bits 0 and 1, still to be confirmed.
SIREN_STATUS_OFFSET = 0x0111
SIREN_STATUS_BITS = {"alarm": 0, "fault": 1, "input": 3, "led": 11}


def parse_siren_status(raw: bytes) -> dict:
    value = int.from_bytes(raw[:2], "little") if len(raw) >= 2 else 0
    return {name: bool(value >> bit & 1) for name, bit in SIREN_STATUS_BITS.items()}


def siren_address(index: int, offset: int) -> int:
    return (0x04 << 40) | (index << 32) | offset


def parse_siren(firmware: int, voltage: int) -> tuple[str | None, float | None]:
    fw = f"{firmware >> 4}.{firmware & 0x0F:02d}" if firmware not in (0, 0xFF) and (firmware & 0x0F) < 10 else None
    volts = round(voltage * SIREN_VOLTAGE_SCALE, 2) if voltage not in (0, 0xFF) else None
    return fw, volts


# Nexus: the radio technology in the last byte of the record (3GPP AcT: 7 = LTE).
_ACCESS_TECH = {0: "2G", 1: "2G", 3: "2G", 2: "3G", 4: "3G", 5: "3G", 6: "3G", 7: "4G"}


def parse_nexus(raw: bytes) -> dict:
    """Operator and signal from the Nexus record (after firmware and voltage)."""
    extra: dict = {}
    if len(raw) >= 16:
        extra["operator"] = _ascii(raw[6:16])
    if len(raw) >= 18:
        # signal: CSQ (0..31) times 8, shown out of 32 like Prime/STUDIO and
        # PrimeLAN (0xC0 = 24 -> 75%, 0x88 = 17 -> 53% on a SmartLiving);
        # then the credit, 0xFF when not known
        if raw[16] not in (0, 0xFF):
            extra["signal"] = min(100, round((raw[16] >> 3) * 100 / 32))
        if raw[17] != 0xFF:
            extra["credit"] = str(raw[17])
    if len(raw) >= 22 and raw[21] in _ACCESS_TECH:
        extra["technology"] = _ACCESS_TECH[raw[21]]
    return extra


def isolator_payload(index: int) -> bytes:
    """The query Prime/STUDIO sends to isolator `index` (0-based)."""
    body = bytes([0x08, index, 0x02, 0x00, 0x01, 0x00, 0x0D, 0x00, 0x20, 0x4E, 0x00, 0x00, 0x02])
    payload = ISOLATOR_OPERATION.to_bytes(4, "little") + body
    return payload + bytes(530 - len(payload))


def isolator_current(answer: bytes) -> int | None:
    """Line current in mA (it moves a lot between readings, as in Prime/STUDIO)."""
    return int.from_bytes(answer[14:16], "little") if len(answer) >= 16 else None


def parse_isolator(answer: bytes) -> tuple[str | None, bool | None, float | None] | None:
    """(firmware, isolated, voltage), or None when no isolator answered."""
    if len(answer) < 13 or answer[4] != 0:
        return None
    firmware = _firmware(answer[6:10])
    if firmware is None:
        return None
    # 1 = line closed (green in Prime/STUDIO), 0 = isolated; other values
    # (0xFC seen between two good readings) say nothing: None
    isolated = {1: False, 0: True}.get(answer[10])
    voltage = round(answer[11] * ISOLATOR_VOLTAGE_SCALE, 2) if answer[11] else None
    return firmware, isolated, voltage


def as_dict(p: Peripheral) -> dict:
    out = {
        "kind": p.kind, "index": p.index, "name": p.name, "firmware": p.firmware,
        "voltage": p.voltage, "fault": p.fault,
    }
    if p.isolated is not None:
        out["isolated"] = p.isolated
    if p.extra:
        out.update(p.extra)
    return out
