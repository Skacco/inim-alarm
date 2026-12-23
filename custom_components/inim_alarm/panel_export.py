"""Panel configuration "photograph" (TXT).

A human-readable snapshot of what Home Assistant can read from the panel,
meant as a reminder for re-programming after a reset. It is NOT the full
programming and contains no codes or PINs.

Everything is read from the already-fetched coordinator/gateway data; only the
zone types are decoded from a small live read of the zone-settings table. Every
section is defensive: if a piece of data is missing, that section says so
instead of breaking the whole file.
"""
from __future__ import annotations

import re

import datetime
from typing import Any

from homeassistant.core import HomeAssistant

# zone setting: [0:4] partitions bitmask, [4] type, [5] option flags,
# [7] alarm cycles, [8] duration/sensitivity (units of 15 ms), [9] time (s), [10] pulses
_ZONE_TYPE = {0: "Immediata", 1: "Ritardata", 2: "Tipo 2", 3: "Percorso", 4: "24 Ore", 5: "Tecnologica"}
_ZONE_OPT_AUTOEXCLUDE = 0x02  # byte[5]
# zone option bits, as STUDIO's zone summary lists them (Centrale6.dll):
# byte[5] "opzioni", byte[6] "opzioni1"
_ZONE_OPTIONS_5 = {0x01: "Interna", 0x02: "Autoescludibile", 0x04: "Non escludibile",
                   0x08: "Campanello", 0x10: "Test"}
_ZONE_OPTIONS_6 = {0x01: "Autoesclusione senza reinclusione", 0x02: "Blocca inserimento se aperta",
                   0x04: "Tempo ingresso 2", 0x08: "Ultima uscita", 0x10: "Reinclusione al disinserimento",
                   0x20: "Rapina", 0x40: "Guasto"}
# one more option byte per zone in its own table ("exf_opt_zone_1"): bit 2 = Incendio
_ZONE_OPT1_ADDRESS = {"4": 0x1406F8A0, "5": 0x14086060}


def _zone_options(rec: bytes, extra: int | None) -> list[str]:
    opts = [n for b, n in _ZONE_OPTIONS_5.items() if rec[5] & b]
    opts += [n for b, n in _ZONE_OPTIONS_6.items() if rec[6] & b]
    if extra is not None and extra & 0x04:
        opts.append("Incendio")
    return opts


async def _zone_extra_options(entry, zone_ids) -> dict[int, int]:
    """{zone id: "exf_opt_zone_1" byte} (one byte per zone, same index as the settings)."""
    ids = [z for z in zone_ids if isinstance(z, int) and z >= 0]
    if not ids:
        return {}
    raw = await _read_fw4(entry, _ZONE_OPT1_ADDRESS, max(ids) + 1)
    if raw is None:
        return {}
    return {z: raw[z] for z in ids if z < len(raw)}


def _line(title: str) -> str:
    return "-" * 66 + f"\n{title}\n" + "-" * 66


# live reads of programming tables, kept 10 minutes per panel so the TXT and
# the panel's info popups don't read the same tables again
_READ_CACHE: dict[str, dict] = {}
_READ_MAX_AGE = 600


def clear_read_cache(entry) -> None:
    _READ_CACHE.pop(entry.entry_id, None)


async def _mem(entry, native, address: int, size: int) -> bytes:
    import time  # noqa: PLC0415
    cache = _READ_CACHE.setdefault(entry.entry_id, {})
    hit = cache.get((address, size))
    if hit and time.monotonic() - hit[0] < _READ_MAX_AGE:
        return hit[1]
    raw = bytes(await native._call_with_reconnect(  # noqa: SLF001
        lambda: native._read_memory(address, size),  # noqa: SLF001
    ))
    cache[(address, size)] = (time.monotonic(), raw)
    return raw

def _gw(entry):
    return getattr(entry.runtime_data, "gateway", None)


def _coord(entry, name):
    coords = getattr(entry.runtime_data, "coordinators", None)
    return getattr(coords, name, None) if coords else None


async def _zone_settings(entry) -> dict[int, bytes]:
    """{zone_id: 11-byte record} read live from the panel (best effort)."""
    gw = _gw(entry)
    native = getattr(gw, "_native", None) if gw else None
    client = getattr(native, "_client", None) if native else None
    if client is None:
        return {}
    try:
        from inim.prime.native.operations.zones.get_zone_settings import (  # noqa: PLC0415
            ZONE_SETTING_SIZE, zone_settings_base,
        )
        from inim.prime.native.operations.zones.const import get_zone_ids_interval  # noqa: PLC0415
        firmware = getattr(client, "_firmware", None) or getattr(client, "firmware", None) or ""
        base = zone_settings_base(firmware)
        offset = getattr(client, "_zone_1_id_offset", 1005)
        interval = get_zone_ids_interval(offset)
        # read only up to the highest zone id we actually have labels for
        zones = getattr(gw, "zones", {}) or {}
        max_id = max(zones, default = interval.start)
        count = max_id - interval.start + 1
        size = count * ZONE_SETTING_SIZE
        raw = await _mem(entry, native, base + interval.start * ZONE_SETTING_SIZE, size)
        out: dict[int, bytes] = {}
        for i in range(count):
            rec = bytes(raw[i * ZONE_SETTING_SIZE:(i + 1) * ZONE_SETTING_SIZE])
            if len(rec) == ZONE_SETTING_SIZE:
                out[interval.start + i] = rec
        return out
    except Exception:  # noqa: BLE001 - the section degrades gracefully
        return {}


# area times table (fw 4.x / 5.x): 10 bytes per area, areas 1..N in order.
# [0] exit, [1] entry, [2] entry time 2 (low 7 bits; bit 7 = minutes instead of seconds),
# [3] pre-arm warning min, [5] patrol min, [6] timer,
# [9] flags: 0x20 autoreset, 0x40 partial auto-arm, 0x80 phone reset (cancel queue) on disarm.
_AREA_TIMES_ADDRESS = {"4": 0x1407B1F4, "5": 0x140969B0}
_AREA_TIMES_SIZE = 10


async def _area_times(entry, count: int) -> dict[int, bytes]:
    """{area_id: 10-byte record} read live from the panel (best effort, fw 4.x only)."""
    gw = _gw(entry)
    native = getattr(gw, "_native", None) if gw else None
    client = getattr(native, "_client", None) if native else None
    if client is None or count <= 0:
        return {}
    try:
        firmware = str(getattr(client, "_firmware", None) or getattr(client, "firmware", None) or "")
        base = _AREA_TIMES_ADDRESS.get(firmware.split(".")[0])
        if base is None:
            return {}
        raw = await _mem(entry, native, base, count * _AREA_TIMES_SIZE)
        out: dict[int, bytes] = {}
        for i in range(count):
            rec = bytes(raw[i * _AREA_TIMES_SIZE:(i + 1) * _AREA_TIMES_SIZE])
            # sanity: undecoded bytes are zero on a valid table
            if len(rec) != _AREA_TIMES_SIZE or rec[4] or rec[7] or rec[8]:
                return {}
            out[i] = rec
        return out
    except Exception:  # noqa: BLE001 - the section degrades gracefully
        return {}


def _area_time(v: int) -> str:
    """Area exit/entry time byte: low 7 bits, bit 7 set = minutes."""
    return f"{v & 0x7F} min" if v & 0x80 else f"{v & 0x7F}s"


async def _read_fw4(entry, base_by_major: dict[str, int], size: int) -> bytes | None:
    """Live read of a programming table whose address is known per firmware major."""
    gw = _gw(entry)
    native = getattr(gw, "_native", None) if gw else None
    client = getattr(native, "_client", None) if native else None
    if client is None:
        return None
    try:
        firmware = str(getattr(client, "_firmware", None) or getattr(client, "firmware", None) or "")
        base = base_by_major.get(firmware.split(".")[0])
        if base is None:
            return None
        raw = await _mem(entry, native, base, size)
        return raw if len(raw) >= size else None
    except Exception:  # noqa: BLE001 - the section degrades gracefully
        return None


# ---------------------------------------------------------------------------
# Tables decoded from Prime/STUDIO itself (Centrale6.dll and its Italian text
# file), not checked on a panel that uses them: readers, sirens, user codes.
# Addresses from STUDIO's own memory map ("exf_prg_proxi", "exf_prg_sirena",
# "exf_prg_codici").

# label tables: a 4-byte pointer per kind at 0x1A002400 + offset (as STUDIO)
_LABEL_POINTERS = 0x1A002400
_LABEL_OFFSET = {"user": 28, "reader": 32, "keypad": 36, "key": 44, "phone": 48, "timer": 56, "siren": 68,
                 "prog": 88, "term": 24}   # programmable events: "Apertura porta", ... ("Ev. Prog. 008" by default)

# STUDIO's keypad/reader functions ("macro"), 1-based in the records, in the
# panel's order (libdriver's keypad strings: ... "MenuAbilitazioni",
# "MenuStatoCecGsm1", "Menu Stato Q-GSM", "Menu stato Nexus", ...): 35 =
# "Visualizzazione stato zone", 38 = "Visualizzazione guasti" (Andrea's keypads)
_MACROS = [
    "Esegui inserimenti", "Ferma allarmi", "Cancella telefonate", "Cancella memoria",
    "Attivazione uscita", "Disattivazione uscita", "Straordinario", "Vai a menu impostazioni",
    "Informazioni vocali", "Ascolto ambiente", "Chiamata citofono", "Menu inserimenti",
    "Menu gestione allarmi", "Menu funzioni vocali", "Menu attivazioni", "Menu stato GSM",
    "Menu stato Q-GSM", "Menu stato Nexus",
    "Stato aree", "Menu imposta tastiera", "Menu attivazione zone", "Casella vocale",
    "Menu gestione uscite", "Abilitazione risponditore", "Attiva scenario uscite",
    "Abilitazione codici", "Abilitazione chiavi", "Abilitazione timer", "Attivazione auto-inserimenti",
    "Visualizzazione registro eventi", "Visualizzazione registro allarmi",
    "Visualizzazione registro guasti", "Visualizzazione registro inserimenti",
    "Visualizzazione stato impianto", "Visualizzazione stato zone", "Cambio codice PIN",
    "Ora/data", "Visualizzazione guasti", "Menu termostato", "Panico",
]

# codes and keys number their functions without the two GSM menus of the
# keypads (a remote's "Panico" is 38 here, as before the keypads' fix)
_MACROS_CODES = [m for m in _MACROS if m not in ("Menu stato GSM", "Menu stato Q-GSM")]

# readers: 20 bytes each: [0:4] areas, then four functions (red, yellow, green,
# blue LED), each type u16 (macro, 1-based) + parameter u16
_READER_ADDRESS = {"4": 0x1407BFF8, "5": 0x140977B4}
_READER_SIZE = 20
_READER_LEDS = ("Rosso", "Giallo", "Verde", "Blu")

# sirens: 40 bytes each: 5 events for the green LED, 5 for the red LED and
# 5 that switch the siren off (u16: event number, bit 15 = inverted, 0x7FFF = none)
_SIREN_ADDRESS = {"4": 0x1407C4A8, "5": 0x14097C64}
_SIREN_SIZE = 40

# user codes (no PIN in this table): [0:4] areas, [4:6] enabled menus,
# [6:54] 12 function keys and [54:94] 10 keys (type, 0, parameter u16),
# [94] options, [95] timer, [96:96+mask] outputs the code may control (bit =
# output id), then the code type
_CODE_LAYOUT = {"4": (0x14088164, 224, 127), "5": (0x140A2190, 288, 189)}
_CODE_COUNT = 50
_CODE_ENABLED = {"4": 0x57E4, "5": 0x63B4}  # one bit per code
_CODE_OPTIONS = {0x01: "Filtro su aree", 0x08: "Aiuto vocale", 0x10: "Accesso remoto",
                 0x20: "Ronda", 0x40: "Codice fisso", 0x80: "Utente primario"}
_CODE_MENUS = ["Gestione allarmi", "Inserimenti", "Funzioni vocali", "Attivazioni", "Visualizzazione",
               "Controllo uscite", "Data/ora", "Imposta tastiera", "Cambio PIN", "Numeri telefono",
               "Richiesta teleassistenza", "Richiesta straordinario", "Termostato",
               "Teleassistenza Nexus", "Codici", "Timer"]

# event numbers (STUDIO's programmable-event list): ranges of objects, in
# this order, then single events. Object counts per firmware: zones, terminals.
_EVENT_RANGES = [
    ("Allarme zona", "zone2"), ("Sabotaggio terminale", "zone"), ("Allarme area", "area"),
    ("Allarme area perimetrale", "area"), ("Sabotaggio area", "area"), ("Esclusione zona", "zone2"),
    ("Tempo reale zona", "zone2"), ("Area non pronta all'inserimento", "area"),
    ("Richiesta inserimento area", "area"), ("Richiesta inserimento parziale area", "area"),
    ("Inserimento effettivo area", "area"), ("Inserimento effettivo parziale area", "area"),
    ("Reset memorie area", "area"), ("Tempo di uscita area", "area"), ("Tempo di ingresso area", "area"),
    ("Tempo di preavviso area", "area"), ("Richiesta straordinario area", "area"),
    ("Campanello area", "area"), ("Forzatura inserimento area", "area"), ("Mancato inserimento area", "area"),
    ("Codice utente valido", "user"), ("Chiave valida", "key"), ("Codice su tastiera", "keypad"),
    ("Chiave su lettore", "reader"), ("Codice su area", "area"), ("Chiave su area", "area"),
    ("Telefonata fallita", "phone"), ("Timer", "timer"), ("Termostato su tastiera", "keypad"),
    ("Applicazione scenario", "scenario"), ("Evento programmabile", "prog"), ("Tasto di emergenza", "super"),
]
_EVENT_SINGLE = [
    "Sabotaggio centrale (antiapertura)", "Sabotaggio centrale (antistrappo)", "Guasto fusibile zone",
    "Guasto fusibile I-BUS", "Batteria inefficiente", "Mancanza rete", "Sabotaggio espansione",
    "Sabotaggio tastiera", "Sabotaggio lettore", "Sabotaggio sirena", "Sabotaggio Nexus",
    "Sabotaggio videomonitor", "Sabotaggio video", "Scomparsa espansione", "Scomparsa tastiera",
    "Scomparsa lettore", "Scomparsa sirena", "Scomparsa Nexus", "Scomparsa videomonitor",
    "Scomparsa video", "Oscuramento radio", "Batteria bassa zona radio", "Scomparsa zona radio",
    "Codice installatore", "Codice falso", "Chiave falsa", "Guasto GSM", "Guasto linea telefonica",
    "Test periodico", "Perdita data/ora", "Coda telefonica piena", "Telefonata OK",
    "Ingresso in programmazione", "Telefonata in corso", "Invio SMS fallito", "Malfunzionamento uscita",
]
_EVENT_SUPER = ["Emergenza incendio", "Emergenza sanitaria", "Emergenza pubblica sicurezza"]
# the event programming table ("exf_eventi") numbers events in its own order
# (STUDIO's DeterminaLUBound1): as above plus area disarming, panic and
# periodic tests, then the single events
_EVENT_TABLE_RANGES = (
    _EVENT_RANGES[:12] + [("Disinserimento area", "area")] + _EVENT_RANGES[12:]
    + [("Panico", "panic"), ("Test periodico", "test")]
)
_FIRST_PANEL_OUTPUT = {"4": 1005, "5": 1505}


def _major(entry) -> str:
    gw = _gw(entry)
    native = getattr(gw, "_native", None) if gw else None
    client = getattr(native, "_client", None) if native else None
    fw = str(getattr(client, "_firmware", None) or getattr(client, "firmware", None) or "") if client else ""
    return fw.split(".")[0]


async def _labels(entry, kind: str, count: int) -> dict[int, str]:
    """{0-based index: label} from the panel's label pointer table."""
    gw = _gw(entry)
    native = getattr(gw, "_native", None) if gw else None
    if native is None:
        return {}
    try:
        ptr = await _mem(entry, native, _LABEL_POINTERS + _LABEL_OFFSET[kind], 4)
        address = int.from_bytes(ptr[:4], "little")
        if not 0x14000000 <= address < 0x14200000:
            return {}
        raw = b""
        for first in range(0, 16 * count, 4096):   # the panel answers up to 4 KB a read
            raw += await _mem(entry, native, address + first, min(4096, 16 * count - first))
    except Exception:  # noqa: BLE001
        return {}
    return {
        i: raw[i * 16:(i + 1) * 16].split(b"\0")[0].decode("latin-1").strip()
        for i in range(min(count, len(raw) // 16))
    }


class _Names:
    """Object names for functions and events (zones, areas, scenarios, outputs, ...)."""

    def __init__(self, entry, parts: dict[int, str]):
        self.entry = entry
        self.gw = _gw(entry)
        self.parts = parts
        self.major = _major(entry)
        self.cache: dict[str, dict[int, str]] = {}

    async def load(self, *kinds: str) -> None:
        counts = {"user": _CODE_COUNT, "key": 50, "keypad": 30, "reader": 60, "phone": 15, "timer": 40, "siren": 10,
                  "prog": 60, "term": 1005}
        for kind in kinds:
            if kind not in self.cache:
                self.cache[kind] = await _labels(self.entry, kind, counts[kind])

    def _label(self, mapping, key, default: str) -> str:
        obj = mapping.get(key) if mapping else None
        name = getattr(obj, "label", None) or (obj if isinstance(obj, str) else None)
        return (name or default).strip()

    def zone(self, i: int) -> str:
        return self._label(getattr(self.gw, "zones", None) or {}, i, f"Zona {i}")

    def prog(self, i: int) -> str:
        """A programmable event: its name, unless it is the default one."""
        name = (self.cache.get("prog") or {}).get(i, "")
        return name if name and not re.fullmatch(r"EV\.?\s*PROG\.?\s*\d+", name, re.IGNORECASE) else f"{i + 1}"

    def area(self, i: int) -> str:
        return self.parts.get(i, f"Area {i + 1}")

    def scenario(self, i: int) -> str:
        return self._label(getattr(self.gw, "scenarios", None) or {}, i, f"Scenario {i + 1}")

    def output(self, i: int) -> str:
        # an output the integration does not show (e.g. an expansion terminal
        # the panel does not report as output): the terminal label table
        default = (self.cache.get("term") or {}).get(i) or f"Uscita {i}"
        return self._label(getattr(self.gw, "outputs", None) or {}, i, default)

    def other(self, kind: str, i: int, default: str) -> str:
        return (self.cache.get(kind) or {}).get(i) or default

    def macro(self, kind: int, param: int, table: list[str] = _MACROS) -> str:
        if kind in (0, 0xFF, 0xFFFF) or kind > len(table):
            return "—"
        text = table[kind - 1]
        if kind == 1:
            text += f": {self.scenario(param)}"
        elif kind in (5, 6):
            text += f": {self.output(param)}"
        return text

    def event(self, value: int, table: bool = False, equation: bool = False) -> str:
        """Event text. table=True: numbering of the event programming table;
        equation=True: numbering of the programmable-event formulas (as the
        table, with 30 numbers per area range)."""
        if value in (0x7FFF, 0xFFFF):
            return ""
        inverted, ev = bool(value & 0x8000), value & 0x7FFF
        zones = 1505 if self.major == "5" else 1005
        counts = {"zone2": 2 * zones, "zone": zones, "area": 30 if equation else 10, "user": 50, "key": 50, "keypad": 30,
                  "reader": 60, "phone": 15, "timer": 40, "scenario": 50, "prog": 60, "super": 3,
                  "panic": 15, "test": 4}
        if equation:  # STUDIO's DeterminaLUBound for formulas: 500 codes and keys, 45 thermostats
            counts.update(user=500, key=500)
        base = 0
        text = None
        for title, kind in (_EVENT_TABLE_RANGES if table or equation else _EVENT_RANGES):
            n = 45 if equation and title == "Termostato su tastiera" else counts[kind]
            if ev < base + n:
                i = ev - base
                obj = {
                    "zone2": lambda: self.zone(i), "zone": lambda: self.zone(i), "area": lambda: self.area(i),
                    "user": lambda: self.other("user", i, f"Codice {i + 1}"),
                    "key": lambda: self.other("key", i, f"Chiave {i + 1}"),
                    "keypad": lambda: self.other("keypad", i, f"Tastiera {i + 1}"),
                    "reader": lambda: self.other("reader", i, f"Lettore {i + 1}"),
                    "phone": lambda: self.other("phone", i, f"Telefono {i + 1}"),
                    "timer": lambda: self.other("timer", i, f"Timer {i + 1}"),
                    "scenario": lambda: self.scenario(i), "prog": lambda: self.prog(i),
                    "super": lambda: _EVENT_SUPER[i],
                    "panic": lambda: f"{i + 1}", "test": lambda: f"{i + 1}",
                }[kind]()
                text = f"{title} ({obj})"
                break
            base += n
        else:
            k = ev - base
            text = _EVENT_SINGLE[k] if 0 <= k < len(_EVENT_SINGLE) else f"Evento {ev}"
        return text + (" [invertito]" if inverted else "")


async def _peripheral_indexes(entry, kind: str) -> list[int]:
    per = _coord(entry, "peripherals")
    pdata = (getattr(per, "data", None) or {}) if per else {}
    return sorted(
        int(getattr(p, "index", 0) or 0) for p in pdata.values()
        if getattr(p, "kind", "") == kind and getattr(p, "index", None)
    )


async def _readers(entry, names: "_Names") -> list[dict]:
    idxs = await _peripheral_indexes(entry, "reader")
    if not idxs:
        return []
    raw = await _read_fw4(entry, _READER_ADDRESS, _READER_SIZE * max(idxs))
    if raw is None:
        return []
    await names.load("reader")
    out = []
    for idx in idxs:
        rec = raw[(idx - 1) * _READER_SIZE:idx * _READER_SIZE]
        mask = int.from_bytes(rec[0:4], "little")
        funcs = {}
        for k, led in enumerate(_READER_LEDS):
            kind = int.from_bytes(rec[4 + 4 * k:6 + 4 * k], "little")
            param = int.from_bytes(rec[6 + 4 * k:8 + 4 * k], "little")
            funcs[led] = names.macro(kind, param)
        out.append({
            "index": idx, "name": names.other("reader", idx - 1, f"Lettore {idx}"),
            "areas": [b for b in range(32) if mask & (1 << b)], "functions": funcs,
        })
    return out


async def _sirens(entry, names: "_Names") -> list[dict]:
    idxs = await _peripheral_indexes(entry, "siren")
    if not idxs:
        return []
    raw = await _read_fw4(entry, _SIREN_ADDRESS, _SIREN_SIZE * max(idxs))
    if raw is None:
        return []
    await names.load("siren", "user", "key", "keypad", "reader", "phone", "timer")
    out = []
    for idx in idxs:
        rec = raw[(idx - 1) * _SIREN_SIZE:idx * _SIREN_SIZE]
        ev = [int.from_bytes(rec[2 * k:2 * k + 2], "little") for k in range(15)]
        groups = {}
        for title, part in (("LED verde", ev[0:5]), ("LED rosso", ev[5:10]), ("Spegnimento", ev[10:15])):
            groups[title] = [t for t in (names.event(v) for v in part) if t]
        out.append({"index": idx, "name": names.other("siren", idx - 1, f"Sirena {idx}"), "events": groups})
    return out


async def _codes(entry, names: "_Names") -> list[dict]:
    layout = _CODE_LAYOUT.get(names.major)
    if layout is None:
        return []
    base, size, mask_size = layout
    raw = await _read_fw4(entry, {names.major: base}, size * _CODE_COUNT)
    if raw is None:
        return []
    await names.load("user")
    enabled = None
    gw = _gw(entry)
    native = getattr(gw, "_native", None) if gw else None
    try:
        en_at = _CODE_ENABLED.get(names.major)
        if en_at is not None and native is not None:
            enabled = await _mem(entry, native, en_at, (_CODE_COUNT + 7) // 8)
    except Exception:  # noqa: BLE001
        enabled = None
    outputs = getattr(gw, "outputs", None) or {}
    out = []
    for i in range(_CODE_COUNT):
        label = (names.cache.get("user") or {}).get(i, "")
        if not label or re.fullmatch(r"CODICE\s+\d+", label, re.IGNORECASE):
            continue
        rec = raw[i * size:(i + 1) * size]
        mask = int.from_bytes(rec[0:4], "little")
        menus = int.from_bytes(rec[4:6], "little")
        opts = rec[94]
        keys = []
        for k in range(12):
            kind, param = rec[6 + 4 * k], int.from_bytes(rec[8 + 4 * k:10 + 4 * k], "little")
            if kind not in (0, 0xFF):
                keys.append(f"F{k + 1}: {names.macro(kind, param, _MACROS_CODES)}")
        outmask = rec[96:96 + mask_size]
        outs = [names.output(o) for o in sorted(outputs) if 0 <= o < 8 * len(outmask) and outmask[o // 8] & (1 << (o % 8))]
        out.append({
            "index": i + 1, "name": label,
            "enabled": None if enabled is None else bool(enabled[i // 8] & (1 << (i % 8))),
            "areas": [b for b in range(32) if mask & (1 << b)],
            "options": [n for b, n in _CODE_OPTIONS.items() if opts & b],
            "menus": [n for b, n in enumerate(_CODE_MENUS) if menus & (1 << b)],
            "timer": rec[95], "keys": keys, "outputs": outs,
        })
    return out


# event programming ("exf_eventi"): 36 bytes per event number (table order,
# _EVENT_TABLE_RANGES), at base + 36 * event
# (as libdriver's get_events_fm_term_50x lays it out). [10:12] output switched
# on when the event starts, [12:14] output switched on when it ends (output id,
# 0 = none), [16] extra output when it starts and [18] when it ends (1-based
# index into the panel's 16 + 8 extra outputs, "eep_out_add").
_EVENT_ADDRESS = {"4": 0x140A38A4, "5": 0x140C5650}
_EVENT_SIZE = 36
_EVENT_OUT_ADD = {"4": 0x188, "5": 0x1CC}


async def _event_outputs(entry, names: "_Names", calls: dict | None = None) -> dict[int, list[tuple[str, str]]]:
    """{output id: [(event text, "attivazione" | "ripristino"), ...]} for the events
    of the objects this panel has (zones, areas, codes, ...). With calls, also
    {phone number 1-15: [(event text, when), ...]}: the numbers each event calls
    (bits 0-14 of numtel_on / numtel_off; bit 15 is a flag of its own)."""
    base = _EVENT_ADDRESS.get(names.major)
    gw = _gw(entry)
    native = getattr(gw, "_native", None) if gw else None
    if base is None or native is None:
        return {}
    await names.load("user", "key", "keypad", "reader", "phone", "timer", "prog", "term")
    zones_n = 1505 if names.major == "5" else 1005
    # the table is numbered as STUDIO's formulas and event titles ("8846 -
    # Evento programmabile - Apertura porta" = record 8845): 30 numbers per
    # area range, 500 codes, 500 keys, 45 thermostats
    counts = {"zone2": 2 * zones_n, "zone": zones_n, "area": 30, "user": 500, "key": 500, "keypad": 30,
              "reader": 60, "phone": 15, "timer": 40, "scenario": 50, "prog": 60, "super": 3,
              "panic": 15, "test": 4}
    used_n = {"user": _CODE_COUNT, "key": 50}   # records worth reading in those ranges
    zone_ids = [z for z in (getattr(gw, "zones", None) or {}) if isinstance(z, int) and z >= 0]
    # event number ranges worth reading
    ranges = []
    start = 0
    for title, kind in _EVENT_TABLE_RANGES:
        n = 45 if title == "Termostato su tastiera" else counts[kind]
        if kind in ("zone", "zone2"):
            used = [z for z in zone_ids if z < n]
            if used:
                ranges.append((start, max(used) + 1, True, kind))
        elif kind == "area":
            if names.parts:
                ranges.append((start, min(n, max(names.parts) + 1), False, kind))
        else:
            ranges.append((start, min(n, used_n.get(kind, n)), False, kind))
        start += n
    ranges.append((start, len(_EVENT_SINGLE), False, "single"))
    zone_set = set(zone_ids)
    try:
        extra = await _mem(entry, native, _EVENT_OUT_ADD[names.major], 48)
    except Exception:  # noqa: BLE001
        extra = b""
    extra_on = [int.from_bytes(extra[2 * k:2 * k + 2], "little") for k in range(16)] if len(extra) >= 48 else []
    extra_off = [int.from_bytes(extra[32 + 2 * k:34 + 2 * k], "little") for k in range(8)] if len(extra) >= 48 else []
    result: dict[int, list[tuple[str, str]]] = {}

    def add(value, ev, when):
        # the output: terminal number + 1 (31 = terminal 30 "APERTURA NIOZEN",
        # 9 = "USCITA PEDONALE", 1008 = the panel's 3rd own output, terminal 1007)
        out_id = value - 1 if 0 < value < 0xFFFF else None
        if out_id is not None:
            text = names.event(ev, equation=True)
            if text and (text, when) not in result.setdefault(out_id, []):
                result[out_id].append((text, when))

    for first, count, zones_only, kind in ranges:
        if count <= 0:
            continue
        try:
            raw = b""
            size = count * _EVENT_SIZE
            for off in range(0, size, 4032):   # 112 records a read
                raw += await _mem(entry, native, base + first * _EVENT_SIZE + off, min(4032, size - off))
        except Exception:  # noqa: BLE001
            continue
        for k in range(count):
            rec = raw[k * _EVENT_SIZE:(k + 1) * _EVENT_SIZE]
            if len(rec) < 19 or rec[:4] == b"\xff\xff\xff\xff" and rec[10:14] == b"\xff\xff\xff\xff":
                continue
            ev = first + k
            # only the zones the panel has
            if zones_only and k not in zone_set:
                continue
            on = int.from_bytes(rec[10:12], "little")
            off = int.from_bytes(rec[12:14], "little")
            if on not in (0, 0xFFFF):
                add(on, ev, "attivazione")
            if off not in (0, 0xFFFF):
                add(off, ev, "ripristino")
            if 1 <= rec[16] <= len(extra_on):
                add(extra_on[rec[16] - 1], ev, "attivazione")
            if 1 <= rec[18] <= len(extra_off):
                add(extra_off[rec[18] - 1], ev, "ripristino")
            # numbers called: only for the zones the panel has (the table has
            # a record, often a default one, for every terminal)
            if calls is not None and (not zones_only or k in zone_set):
                for field, when in ((rec[0:2], "attivazione"), (rec[2:4], "ripristino")):
                    mask = int.from_bytes(field, "little")
                    if mask == 0xFFFF:
                        continue
                    text = None
                    for bit in range(15):
                        if mask >> bit & 1:
                            text = text or names.event(ev, equation=True)
                            if text and (text, when) not in calls.setdefault(bit + 1, []):
                                calls[bit + 1].append((text, when))
    return result


def _group_events(events: list[tuple[str, str]]) -> list[str]:
    """[(text, when)] -> lines grouped by kind: "Allarme zona: A, B", with
    "Al ripristino - ..." for the restore ones."""
    groups: dict[tuple[str, str], list[str]] = {}
    for text, when in events:
        title, _, obj = text.partition(" (")
        groups.setdefault((when, title), []).append(obj[:-1] if obj.endswith(")") else "")
    lines = []
    for (when, title), objs in groups.items():
        objs = [o for o in objs if o]
        line = f"{title}: {', '.join(objs)}" if objs else title
        lines.append(line if when == "attivazione" else f"Al ripristino - {line}")
    return lines


# programmable events ("exf_equation_prg"): 60 equations of 128 bytes, tokens of
# 4 bytes in postfix order (as libdriver's to_infix reads them): value u16,
# type (0 operator, 1 counter "C", 2 event "E", 3 timer "T", 4 "V", 7 end),
# operator index (byte 3)
_EQUATION_ADDRESS = {"4": 0x1407FD0C, "5": 0x14099D38}
_EQUATION_SIZE = 128
_EQUATION_COUNT = 60
_EQUATION_OPS = [")", "(", "XOR", "+", ">", "<", ">=", "<=", "!=", "==", "AND", "OR", "NOT"]


def _equation_text(rec: bytes, names: "_Names") -> str:
    stack: list[str] = []
    for k in range(0, len(rec) - 3, 4):
        value = int.from_bytes(rec[k:k + 2], "little")
        kind, extra = rec[k + 2], rec[k + 3]
        if kind == 7:
            break
        if kind == 0:
            op = _EQUATION_OPS[extra] if extra < len(_EQUATION_OPS) else f"op{extra}"
            if op == "NOT" and stack:
                stack.append(f"NOT {stack.pop()}")
            elif len(stack) >= 2:
                b, a = stack.pop(), stack.pop()
                stack.append(f"({a} {op} {b})")
            else:
                return ""
        elif kind == 2:
            name = names.event(value, equation=True)
            stack.append(f"[{name}]" if name and not name.startswith("Evento ") else f"E{value:04d}")
        elif kind == 1:
            stack.append(f"[Contatore {value + 1}]")
        elif kind == 3:
            stack.append(f"[Temporizzatore {value + 1}]")
        elif kind == 4:
            stack.append(f"{extra}")
        else:
            return ""
    if len(stack) != 1:
        return ""
    text = stack[0]
    return text[1:-1] if text.startswith("(") and text.endswith(")") else text


async def _prog_events(entry, names: "_Names") -> list[dict]:
    raw = await _read_fw4(entry, _EQUATION_ADDRESS, _EQUATION_SIZE * _EQUATION_COUNT)
    if raw is None:
        return []
    await names.load("user", "key", "keypad", "reader", "phone", "timer", "prog")
    out = []
    for i in range(_EQUATION_COUNT):
        rec = raw[i * _EQUATION_SIZE:(i + 1) * _EQUATION_SIZE]
        if not any(rec[:8]):
            continue
        text = _equation_text(rec, names)
        if text:
            name = names.prog(i)
            out.append({"index": i + 1, "formula": text, **({"name": name} if name != f"{i + 1}" else {})})
    return out


def _prog_effects(progs: list[dict], evout: dict, calls: dict, names: "_Names") -> None:
    """What each programmable event does, from the event table: the outputs it
    switches on when it becomes true ("on") and when it ends ("off"), and the
    phone book numbers it calls."""
    for pe in progs:
        ev = f"Evento programmabile ({names.prog(pe['index'] - 1)})"
        for key, when in (("on", "attivazione"), ("off", "ripristino")):
            outs = [names.output(oid) for oid, evs in sorted(evout.items()) if (ev, when) in evs]
            if outs:
                pe[key] = outs
        phones = [names.other("phone", ph - 1, f"Numero {ph}") for ph, evs in sorted(calls.items())
                  if (ev, "attivazione") in evs or (ev, "ripristino") in evs]
        if phones:
            pe["calls"] = phones


# keypads: [0:4] areas, 12 function keys of 5 bytes (type, 0, parameter u16,
# options), [64] flags, [65:73] temperature probes
_KEYPAD_FLAGS = {0x01: "Senza temperatura", 0x02: "Muta tempo di uscita", 0x04: "Muta tempo di ingresso",
                 0x08: "Suono uscite", 0x10: "Senza campanello", 0x20: "LED spenti a riposo",
                 0x40: "Senza supervisione", 0x80: "Senza sabotaggio"}

# keys ("exf_prg_chiavi"): 38 bytes: [0:4] areas, 8 functions (type, 0,
# parameter u16), [36] options, [37] timer
_KEY_ADDRESS = {"4": 0x14081B0C, "5": 0x1409BB38}
_KEY_SIZE = 38
_KEY_COUNT = 50
_KEY_OPTIONS = {0x01: "Ronda", 0x02: "Servizio", 0x04: "Usa funzioni", 0x08: "Non disinserisce", 0x80: "Via radio"}


async def _keys(entry, names: "_Names") -> list[dict]:
    raw = await _read_fw4(entry, _KEY_ADDRESS, _KEY_SIZE * _KEY_COUNT)
    if raw is None:
        return []
    await names.load("key")
    out = []
    for i in range(_KEY_COUNT):
        label = (names.cache.get("key") or {}).get(i, "")
        if not label or re.fullmatch(r"CHIAVE\s+\d+", label, re.IGNORECASE):
            continue
        rec = raw[i * _KEY_SIZE:(i + 1) * _KEY_SIZE]
        mask = int.from_bytes(rec[0:4], "little")
        funcs = []
        for k in range(8):
            kind, param = rec[4 + 4 * k], int.from_bytes(rec[6 + 4 * k:8 + 4 * k], "little")
            if kind not in (0, 0xFF):
                funcs.append(names.macro(kind, param, _MACROS_CODES))
        out.append({
            "index": i + 1, "name": label, "areas": [b for b in range(32) if mask & (1 << b)],
            "options": [n for b, n in _KEY_OPTIONS.items() if rec[36] & b], "timer": rec[37],
            "functions": funcs,
        })
    return out


# keypads (fw 4.x / 5.x): 73 bytes each, [0:4] areas bitmask. Rest not decoded.
_KEYPAD_ADDRESS = {"4": 0x1407B320, "5": 0x14096ADC}
_KEYPAD_SIZE = 73
_KEYPAD_MAX = 16

# phone book (fw 4.x / 5.x): 15 entries. Labels 16 chars; records 34 bytes:
# [0:20] number (ASCII, 0xFF padded), [20] type, [22:26] customer code digits,
# [28] flags (0x01 receive SMS), [30:34] areas bitmask.
_PHONE_LABEL_ADDRESS = {"4": 0x1403D7F0, "5": 0x14041670}
_PHONE_ADDRESS = {"4": 0x1407C638, "5": 0x14097DF4}
_PHONE_COUNT = 15
_PHONE_SIZE = 34
_PHONE_TYPE = {0: "Nullo", 1: "Vocale", 7: "Contact ID"}

# outputs (fw 4.x): output id = terminal id. Monostable time in tenths of a
# second, 4 bytes per terminal id (terminal outputs 0..1004 and the panel's own
# outputs 1005..1009). Options byte: 0x01 normally closed, 0x02 monostable;
# for terminal outputs byte 10 of a 12-byte record per terminal, for the
# panel's outputs byte 1 of a 2-byte record.
# per firmware major: (time table, terminal outputs + panel outputs count,
# terminal options table, panel output options, first panel output id)
_OUTPUT_LAYOUT = {
    "4": (0x140F56E4, 1010, 0x140704F8, 0x140704EC, 1005),
    "5": (0x14138930, 1510, 0x14087294, 0x14087288, 1505),
}
_TERMINAL_OPTIONS_SIZE = 12


def _output_layout(entry):
    gw = _gw(entry)
    native = getattr(gw, "_native", None) if gw else None
    client = getattr(native, "_client", None) if native else None
    firmware = str(getattr(client, "_firmware", None) or getattr(client, "firmware", None) or "")
    return _OUTPUT_LAYOUT.get(firmware.split(".")[0])


_OUTPUT_OTHER_OPTIONS = {0x04: "Buzzer", 0x10: "Non disattivare", 0x40: "Dimmer", 0x80: "Uso relè"}


async def _read_outputs(entry, output_ids) -> dict | None:
    """{output id: (time s, monostable, normally closed, flashing, other options)}, as STUDIO
    shows them. Options byte (STUDIO's output summary): 0x01 normally closed, 0x02 monostable,
    0x04 buzzer, 0x08 flashing, 0x10 do not deactivate, 0x20 future use, 0x40 dimmer, 0x80 relay use."""
    layout = _output_layout(entry)
    if layout is None:
        return None
    time_at, count, term_at, panel_at, first = layout
    gw = _gw(entry)
    native = getattr(gw, "_native", None) if gw else None
    if native is None:
        return None

    try:
        times = await _mem(entry, native, time_at, count * 4)
        panel_opts = await _mem(entry, native, panel_at, 10)
    except Exception:  # noqa: BLE001 - the section degrades gracefully
        return None
    # the terminal outputs' option records in one block (first..last output)
    term_ids = [oid for oid in output_ids if 0 <= oid < first]
    term_opts = None
    if term_ids:
        lo, hi = min(term_ids), max(term_ids)
        try:
            term_opts = await _mem(
                entry, native, term_at + lo * _TERMINAL_OPTIONS_SIZE, (hi - lo + 1) * _TERMINAL_OPTIONS_SIZE,
            )
        except Exception:  # noqa: BLE001
            term_opts = None
    out = {}
    for oid in output_ids:
        if first <= oid < count:
            opts = panel_opts[(oid - first) * 2 + 1]
        elif 0 <= oid < first:
            opts = term_opts[(oid - lo) * _TERMINAL_OPTIONS_SIZE + 10] if term_opts is not None else None
        else:
            continue
        mono = None if opts is None else bool(opts & 0x02)
        tenths = int.from_bytes(times[oid * 4:oid * 4 + 4], "little")
        out[oid] = (
            tenths / 10, mono,
            None if opts is None else bool(opts & 0x01),
            None if opts is None else bool(opts & 0x08),
            None if opts is None else [n for b, n in _OUTPUT_OTHER_OPTIONS.items() if opts & b],
        )
    return out

async def _zone_detectors(entry, zones) -> dict:
    """{zone id: "Tapparella" | "Inerziale"} for zones whose detector is not
    generic. Terminal options byte 6: bit 7 = Tapparella, bit 6 = Inerziale
    (as STUDIO's TapparellaInerziale() reads it)."""
    layout = _output_layout(entry)
    gw = _gw(entry)
    native = getattr(gw, "_native", None) if gw else None
    if layout is None or native is None:
        return {}
    term_at, first = layout[2], layout[4]
    tids = {zid: getattr(z, "terminal_id", None) for zid, z in zones.items()}
    used = [t for t in tids.values() if isinstance(t, int) and 0 <= t < first]
    if not used:
        return {}
    lo, hi = min(used), max(used)
    try:
        raw = await _mem(entry, native, term_at + lo * _TERMINAL_OPTIONS_SIZE, (hi - lo + 1) * _TERMINAL_OPTIONS_SIZE)
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    for zid, tid in tids.items():
        if isinstance(tid, int) and lo <= tid <= hi:
            b = raw[(tid - lo) * _TERMINAL_OPTIONS_SIZE + 6]
            if b & 0x80:
                out[zid] = "Tapparella"
            elif b & 0x40:
                out[zid] = "Inerziale"
    return out


# scenario settings: 19 bytes each, one nibble per area (low nibble first)
_SCENARIO_ADDRESS = {"4": 0x1407DFA8, "5": 0x14099368}
_SCENARIO_SIZE = 19
_SCENARIO_MODE = {0: "-", 1: "T", 2: "P", 3: "I", 4: "D"}
# [16] icon (0 = "Icona 1"), [17:19] the output STUDIO's "Uscita" switches on:
# terminal number + 1 (0 = none; e.g. 32 = terminal 31 "*CHIUSURA CASA*")


def _scenario_output(rec: bytes, names: "_Names") -> str | None:
    value = int.from_bytes(rec[17:19], "little") if len(rec) >= 19 else 0
    return names.output(value - 1) if 0 < value < 0xFFFF else None


def _partition_labels(entry) -> dict[int, str]:
    gw = _gw(entry)
    parts = getattr(gw, "partitions", None) or {}
    out = {}
    for pid, p in parts.items():
        out[pid] = getattr(p, "label", None) or f"Area {pid}"
    return out


async def build_panel_txt(hass: HomeAssistant, entry) -> str:
    gw = _gw(entry)
    if _smartliving(gw) is not None:
        return await _smartliving_txt(entry, gw)
    data = entry.data or {}
    serial = data.get("serial_number", "?")
    host = data.get("host", "?")
    native_cfg = data.get("native") or {}
    port = native_cfg.get("port", "?")

    # panel info (firmware/model), best effort
    firmware = model = None
    try:
        adapter = getattr(gw, "native_adapter", None) or getattr(gw, "smartliving_adapter", None)
        if adapter is not None:
            firmware, model = adapter.panel_firmware_and_model
    except Exception:  # noqa: BLE001
        pass

    out: list[str] = []
    out.append("=" * 66)
    out.append(" INIM — Export configurazione (fotografia)")
    out.append("=" * 66)
    out.append(f"Generato il: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}")
    out.append("")

    # --- CENTRALE ---
    out.append(_line("CENTRALE"))
    out.append(f"  Modello        : {model or 'Inim Prime'}")
    out.append(f"  Firmware       : {firmware or '—'}")
    out.append(f"  Numero di serie: {serial}")
    out.append(f"  Indirizzo IP   : {host}")
    out.append(f"  Porta Native   : {port}")
    out.append("")

    parts = _partition_labels(entry)

    # --- AREE ---
    out.append(_line("AREE"))
    try:
        if parts:
            times = await _area_times(entry, max(parts) + 1)
            if times:
                out.append("  N.   Nome                 Uscita  Ingresso  Ingr.2  Preavviso  Ronda  Autoreset  Canc.coda  Autoins.parz.")
            for pid in sorted(parts):
                rec = times.get(pid)
                if rec:
                    out.append(
                        f"  {pid + 1:>3}  {parts[pid]:<20.20} {_area_time(rec[0]):>6}  {_area_time(rec[1]):>8}  "
                        f"{_area_time(rec[2]):>6}  "
                        f"{str(rec[3]) + ' min':>9}  {str(rec[5]) + ' min':>5}  "
                        f"{'sì' if rec[9] & 0x20 else 'no':>9}  {'sì' if rec[9] & 0x80 else 'no':>9}  "
                        f"{'sì' if rec[9] & 0x40 else 'no':>13}"
                    )
                else:
                    out.append(f"  {pid + 1:>3}  {parts[pid]}")
        else:
            out.append("  (nessuna area letta)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # line settings per terminal (balancing + thresholds), for ZONE + TERMINALI
    lines = {}
    lr = _coord(entry, "line_resistances")
    try:
        # SmartLiving: percentages, not terminal lines
        lines = (getattr(lr, "data", None) or {}) if lr and getattr(gw, "native_adapter", None) is not None else {}
    except Exception:  # noqa: BLE001
        lines = {}

    settings = await _zone_settings(entry)
    detectors = await _zone_detectors(entry, getattr(gw, "zones", {}) or {})
    extra_opts = await _zone_extra_options(entry, list(settings))

    # --- ZONE ---
    out.append(_line("ZONE"))
    try:
        zones = getattr(gw, "zones", {}) or {}
        out.append("  N.   Nome                 Terminale      Tipo         Cicli Sens.   Tempo Imp. Aree")
        order = sorted(zones)
        doubles: dict = {}
        if getattr(gw, "terminal_ids_are_physical", False):
            from .models.terminal_map import double_zone_pairs, zone_order  # noqa: PLC0415
            doubles = double_zone_pairs(
                (getattr(z, "zone_id", k), getattr(z, "terminal_id", None)) for k, z in zones.items()
            )
            order = zone_order(zones, doubles)
        for zid in order:
            z = zones[zid]
            label = getattr(z, "label", "") or ""
            tid = getattr(z, "terminal_id", None)
            term = _terminal_label(lines, tid)
            rec = settings.get(zid)
            tipo = "—"
            areas_txt = ""
            opt = ""
            # areas: prefer the integration's own computation (fw-correct); fall back to the mask
            area_ids = None
            try:
                unified = gw.get_zone(zid) if gw else None
                if unified is not None and getattr(unified, "partitions", None):
                    area_ids = sorted(unified.partitions)
            except Exception:  # noqa: BLE001
                area_ids = None
            if rec:
                tipo = _ZONE_TYPE.get(rec[4], f"Tipo {rec[4]}")
                if area_ids is None:
                    mask = int.from_bytes(rec[0:4], "little")
                    area_ids = [b for b in range(32) if mask & (1 << b)]
                for name in _zone_options(rec, extra_opts.get(zid)):
                    opt += f"  [{name.lower()}]"
            if detectors.get(zid) and zid not in doubles:
                opt += f"  [{detectors[zid].lower()}]"
            if area_ids is not None:
                areas_txt = ", ".join(parts.get(b, str(b)) for b in area_ids)
            if zid in doubles and doubles[zid] in zones:
                opt += f"  [doppia della {doubles[zid]}]"
            if rec and zid in doubles:
                # a double zone has no detector parameters of its own (STUDIO shows "-")
                det = f"{rec[7]:>5} {'—':<7} {'—':>5} {'—':>4}"
            elif rec and detectors.get(zid) == "Inerziale":
                # inertial detector: sensitivity in units, not 15 ms steps
                det = f"{rec[7]:>5} {str(rec[8]) + ' u':<7} {str(rec[9]) + 's':>5} {rec[10]:>4}"
            elif rec:
                det = f"{rec[7]:>5} {str(rec[8] * 15) + 'ms':<7} {str(rec[9]) + 's':>5} {rec[10]:>4}"
            else:
                det = f"{'':>5} {'':<7} {'':>5} {'':>4}"
            out.append(f"  {zid:>3}  {label:<20.20} {term:<14.14} {tipo:<12.12} {det} {areas_txt}{opt}")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- TERMINALI (bilanciamento + resistenze) ---
    out.append(_line("TERMINALI (bilanciamento e soglie)"))
    try:
        if lines:
            out.append("  Terminale      Zona                 Bilanciamento        Soglie kΩ")
            for tid in sorted(lines):
                line = lines[tid]
                setting = getattr(line, "setting", None)
                term = _terminal_label(lines, tid)
                bal = getattr(setting, "balance_label", "—") if setting else "—"
                thr = getattr(setting, "thresholds_kohm", None) if setting else None
                thr_txt = " / ".join(str(x) for x in thr) if thr else "—"
                zlabels = getattr(line, "zone_labels", None) or []
                zl = zlabels[0] if zlabels else ""
                out.append(f"  {term:<14.14} {zl:<20.20} {bal:<20.20} {thr_txt}")
        else:
            out.append("  (nessun terminale letto)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- SCENARI ---
    # the event programming table, read once for the scenarios, the
    # programmable events and the outputs below
    ev_shared: dict = {}

    async def evout_once():
        if "evout" not in ev_shared:
            ev_calls: dict = {}
            ev_shared["evout"] = {}
            ev_shared["calls"] = ev_calls
            ev_shared["evout"] = await _event_outputs(entry, _Names(entry, parts), ev_calls)
        return ev_shared["evout"], ev_shared["calls"]

    out.append(_line("SCENARI"))
    try:
        scenarios = getattr(gw, "scenarios", None) or {}
        table = await _read_fw4(entry, _SCENARIO_ADDRESS, _SCENARIO_SIZE * 50) if scenarios else None
        area_ids = sorted(parts)
        if scenarios and table is not None and area_ids:
            out.append("  Modo per area: T totale, P parziale, I istantaneo, D disinserito, - invariata;")
            out.append("  -> uscite attivate dallo scenario (la sua uscita e quelle del suo evento)")
            for pid in area_ids:
                out.append(f"       A{pid + 1:<3} {parts[pid]}")
            out.append(("  N.   Nome                 " + " ".join(f"A{pid + 1:<3}" for pid in area_ids)).rstrip())
        if scenarios:
            snames = None
            for sid in sorted(scenarios):
                s = scenarios[sid]
                lbl = getattr(s, "label", None) or str(sid)
                modes = ""
                if table is not None and area_ids and 0 <= sid < 50:
                    rec = table[sid * _SCENARIO_SIZE:(sid + 1) * _SCENARIO_SIZE]
                    nib = [n for b in rec[:15] for n in (b & 0x0F, b >> 4)]
                    modes = " ".join(f"{_SCENARIO_MODE.get(nib[pid], '?'):<4}" for pid in area_ids if 0 <= pid < len(nib))
                    if snames is None:
                        snames = _Names(entry, parts)
                        await snames.load("term")
                        try:
                            sc_evout = (await evout_once())[0]
                        except Exception:  # noqa: BLE001 - the scenario's own output alone
                            sc_evout = {}
                    on = [o for o in [_scenario_output(rec, snames)] if o]
                    ev = f"Applicazione scenario ({snames.scenario(sid)})"
                    off = []
                    for oid, evs in sorted(sc_evout.items()):
                        if (ev, "attivazione") in evs and snames.output(oid) not in on:
                            on.append(snames.output(oid))
                        if (ev, "ripristino") in evs:
                            off.append(snames.output(oid))
                    if on:
                        modes += f"  -> {', '.join(on)}"
                    if off:
                        modes += f"  (al ripristino: {', '.join(off)})"
                out.append(f"  {sid + 1:>3}  {lbl:<20.20} {modes}".rstrip())
        else:
            out.append("  (nessuno scenario letto)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- USCITE ---
    out.append(_line("USCITE"))
    try:
        outputs = getattr(gw, "outputs", None) or {}
        info = await _read_outputs(entry, sorted(outputs)) if outputs else None
        layout = _output_layout(entry)
        if outputs and info is not None:
            out.append("  Nome                 Terminale      Tempo     Monostabile  Norm.chiusa  Lampeggiante  Altre opzioni")
        for oid in sorted(outputs):
            o = outputs[oid]
            lbl = getattr(o, "label", None) or f"Uscita {oid}"
            x = info.get(oid) if info is not None else None
            if x is None:
                out.append(f"  {lbl}")
                continue
            first = layout[4]
            term = ("Relè", "Uscita1", "Uscita2", "+Aux1", "+Aux2")[oid - first] if oid >= first else _terminal_label(lines, oid)
            t_txt = f"{x[0]:g} s" if x[0] is not None else "—"
            mono = "—" if x[1] is None else ("sì" if x[1] else "no")
            nc = "—" if x[2] is None else ("sì" if x[2] else "no")
            fl = "—" if x[3] is None else ("sì" if x[3] else "no")
            other = "—" if x[4] is None else (", ".join(x[4]) or "")
            out.append(f"  {lbl:<20.20} {term:<14.14} {t_txt:<9} {mono:<12} {nc:<12} {fl:<13} {other}".rstrip())
        if not outputs:
            out.append("  (nessuna uscita letta)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- TIMER ---
    out.append(_line("TIMER"))
    try:
        timers = getattr(gw, "timers", None) or {}
        if timers:
            for tid in sorted(timers):
                t = timers[tid]
                lbl = getattr(t, "label", None) or f"Timer {tid}"
                out.append(f"  {tid:>3}  {lbl}")
        else:
            out.append("  (nessun timer letto)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- TERMOSTATI ---
    out.append(_line("TERMOSTATI"))
    try:
        thermostats = getattr(gw, "thermostats", None) or {}
        if thermostats:
            for idx in sorted(thermostats):
                th = thermostats[idx]
                name = getattr(th, "name", None) or getattr(th, "label", None) or f"Termostato {idx}"
                out.append(f"  {name}")
        else:
            out.append("  (nessun termostato)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- TASTIERE ---
    out.append(_line("TASTIERE"))
    try:
        per = _coord(entry, "peripherals")
        pdata = (getattr(per, "data", None) or {}) if per else {}
        keypads = sorted(
            (p for p in pdata.values() if getattr(p, "kind", "") == "keypad"),
            key = lambda x: getattr(x, "index", 0),
        )
        raw = await _read_fw4(entry, _KEYPAD_ADDRESS, _KEYPAD_SIZE * _KEYPAD_MAX) if keypads else None
        if keypads:
            out.append("  N.   Nome                 Aree")
            for kp in keypads:
                idx = int(getattr(kp, "index", 0) or 0)
                name = getattr(kp, "name", None) or f"Tastiera {idx}"
                areas_txt = "—"
                if raw is not None and 1 <= idx <= _KEYPAD_MAX:
                    rec = raw[(idx - 1) * _KEYPAD_SIZE:idx * _KEYPAD_SIZE]
                    mask = int.from_bytes(rec[0:4], "little")
                    ids = [b for b in range(32) if mask & (1 << b)]
                    missing = [pid for pid in sorted(parts) if pid not in ids]
                    if ids and not missing:
                        areas_txt = "tutte"
                    elif ids and set(ids) <= set(parts) and len(missing) <= 3:
                        areas_txt = "tutte tranne " + ", ".join(parts[m] for m in missing)
                    else:
                        areas_txt = ", ".join(parts.get(i, str(i + 1)) for i in ids) or "nessuna"
                out.append(f"  {idx:>3}  {name:<20.20} {areas_txt}")
                if raw is not None and 1 <= idx <= _KEYPAD_MAX:
                    rec = raw[(idx - 1) * _KEYPAD_SIZE:idx * _KEYPAD_SIZE]
                    flags = [n for bit, n in _KEYPAD_FLAGS.items() if rec[64] & bit]
                    if flags:
                        out.append(f"        Opzioni: {', '.join(flags)}")
                    kn = _Names(entry, parts)
                    for k in range(12):
                        kind, param = rec[4 + 5 * k], int.from_bytes(rec[6 + 5 * k:8 + 5 * k], "little")
                        if kind not in (0, 0xFF):
                            out.append(f"        F{k + 1}: {kn.macro(kind, param)}")
        else:
            out.append("  (nessuna tastiera letta)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- RUBRICA ---
    out.append(_line("RUBRICA TELEFONICA"))
    try:
        labels = await _read_fw4(entry, _PHONE_LABEL_ADDRESS, 16 * _PHONE_COUNT)
        recs = await _read_fw4(entry, _PHONE_ADDRESS, _PHONE_SIZE * _PHONE_COUNT)
        if labels is not None and recs is not None:
            out.append("  N.   Nome             Numero               Tipo         SMS  Cod.cliente")
            for i in range(_PHONE_COUNT):
                name = labels[i * 16:(i + 1) * 16].split(b"\0")[0].decode("latin-1").strip()
                rec = recs[i * _PHONE_SIZE:(i + 1) * _PHONE_SIZE]
                number = rec[0:20].split(b"\xff")[0].split(b"\0")[0].decode("latin-1").strip()
                tipo = _PHONE_TYPE.get(rec[20], f"Tipo {rec[20]}")
                code = "".join(str(d) if d < 10 else "?" for d in rec[22:26])
                sms = "sì" if rec[28] & 0x01 else "no"
                if not number:
                    continue
                out.append(f"  {i + 1:>3}  {name:<16.16} {number or '—':<20.20} {tipo:<12.12} {sms:<4} {code}")
        else:
            out.append("  (non disponibile per questo firmware)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    names = _Names(entry, parts)

    def _areas_txt(ids) -> str:
        missing = [pid for pid in sorted(parts) if pid not in ids]
        if ids and not missing:
            return "tutte"
        return ", ".join(parts.get(i, str(i + 1)) for i in ids) or "nessuna"

    # --- LETTORI ---
    out.append(_line("LETTORI"))
    try:
        readers = await _readers(entry, names)
        for r in readers:
            out.append(f"  {r['index']:>3}  {r['name']:<20.20} Aree: {_areas_txt(r['areas'])}")
            for led, text in r["functions"].items():
                if text != "—":
                    out.append(f"        Tasto {led.lower():<7} {text}")
        if not readers:
            out.append("  (nessun lettore letto)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- SIRENE ---
    out.append(_line("SIRENE"))
    try:
        sirens = await _sirens(entry, names)
        for sv in sirens:
            out.append(f"  {sv['index']:>3}  {sv['name']}")
            for title, evs in sv["events"].items():
                out.append(f"        {title + ':':<13} {', '.join(evs) if evs else 'nessun evento'}")
        if not sirens:
            out.append("  (nessuna sirena letta)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- CODICI UTENTE ---
    out.append(_line("CODICI UTENTE (senza PIN)"))
    try:
        codes = await _codes(entry, names)
        for c in codes:
            state = "" if c["enabled"] is None else ("" if c["enabled"] else "  [disabilitato]")
            out.append(f"  {c['index']:>3}  {c['name']:<20.20} Aree: {_areas_txt(c['areas'])}{state}")
            if c["options"]:
                out.append(f"        Opzioni: {', '.join(c['options'])}")
            if c["menus"]:
                out.append(f"        Menu: {', '.join(c['menus'])}")
            if c["timer"]:
                out.append(f"        Timer: {names.other('timer', c['timer'] - 1, str(c['timer']))}")
            if c["outputs"]:
                out.append(f"        Uscite: {', '.join(c['outputs'])}")
            if c["keys"]:
                out.append("        Tasti F dopo il PIN:")
            for k in c["keys"]:
                out.append(f"          {k}")
        if not codes:
            out.append("  (nessun codice con nome)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- CHIAVI ---
    out.append(_line("CHIAVI"))
    try:
        keys = await _keys(entry, names)
        for kk in keys:
            out.append(f"  {kk['index']:>3}  {kk['name']:<20.20} Aree: {_areas_txt(kk['areas'])}")
            if kk["options"]:
                out.append(f"        Opzioni: {', '.join(kk['options'])}")
            for f in kk["functions"]:
                out.append(f"        {f}")
        if not keys:
            out.append("  (nessuna chiave con nome)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- EVENTI PROGRAMMABILI ---
    out.append(_line("EVENTI PROGRAMMABILI"))
    try:
        progs = await _prog_events(entry, names)
        if progs:
            try:
                pevout, pcalls = await evout_once()
                await names.load("term")
                _prog_effects(progs, pevout, pcalls, names)
            except Exception:  # noqa: BLE001 - the formulas alone
                pass
        for pe in progs:
            out.append(f"  {pe['index']:>3}  {pe.get('name', '')}{': ' if pe.get('name') else ''}{pe['formula']}")
            for key, label in (("on", "Attiva"), ("off", "Al ripristino attiva"), ("calls", "Chiama")):
                if pe.get(key):
                    out.append(f"        {label}: {', '.join(pe[key])}")
        if not progs:
            out.append("  (nessun evento programmabile)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- EVENTI CHE ATTIVANO LE USCITE ---
    out.append(_line("EVENTI CHE ATTIVANO LE USCITE"))
    calls: dict[int, list[tuple[str, str]]] = {}
    try:
        evout, calls = await evout_once()
        await names.load("term")
        outputs_all = getattr(gw, "outputs", None) or {}
        for oid in sorted(evout):
            out.append(f"  {names.output(oid)}")
            for text, when in evout[oid]:
                out.append(f"        {text}" + ("" if when == "attivazione" else "  (al ripristino)"))
        if not evout:
            out.append("  (nessun evento attiva un'uscita)" if outputs_all else "  (nessuna uscita)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- EVENTI CHE CHIAMANO I NUMERI ---
    out.append(_line("EVENTI CHE CHIAMANO I NUMERI DELLA RUBRICA"))
    if calls:
        for phone in sorted(calls):
            out.append(f"  {phone:>2}  {names.other('phone', phone - 1, f'Numero {phone}')}")
            for line in _group_events(calls[phone]):
                out.append(f"        {line}")
    else:
        out.append("  (nessun evento chiama un numero)")
    out.append("")

    # --- PERIFERICHE ---
    out.append(_line("PERIFERICHE"))
    try:
        per = _coord(entry, "peripherals")
        pdata = (getattr(per, "data", None) or {}) if per else {}
        if pdata:
            out.append("  Tipo         Indir.  Nome                 Firmware")
            for p in sorted(pdata.values(), key = lambda x: (getattr(x, "kind", ""), getattr(x, "index", 0))):
                kind = getattr(p, "kind", "")
                idx = getattr(p, "index", "")
                name = getattr(p, "name", None) or ""
                fw = getattr(p, "firmware", None) or "—"
                out.append(f"  {kind:<12.12} {str(idx):<6} {name:<20.20} {fw}")
        else:
            out.append("  (nessuna periferica letta)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- DISPOSITIVI RADIO ---
    out.append(_line("DISPOSITIVI RADIO"))
    try:
        rc = _coord(entry, "radio")
        rdata = (getattr(rc, "data", None) or {}) if rc else {}
        if rdata:
            out.append("  Terminale      Campo   Batteria")
            for tid in sorted(rdata):
                entry_tuple = rdata[tid]
                status = entry_tuple[1] if isinstance(entry_tuple, (tuple, list)) and len(entry_tuple) > 1 else None
                field = getattr(status, "field", None) if status else None
                battery = getattr(status, "battery_low", None) if status else None
                term = _terminal_label(lines, tid)
                bat_txt = "scarica" if battery else ("ok" if battery is not None else "—")
                out.append(f"  {term:<14.14} {str(field) if field is not None else '—':<7} {bat_txt}")
        else:
            out.append("  (nessun dispositivo radio)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    out.append("=" * 66)
    out.append("Lettori, sirene, codici, chiavi ed eventi: letti come li legge Prime/STUDIO, non ancora verificati su una centrale.")
    out.append("=" * 66)
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# SmartLiving: the library reads and decodes everything (numbers from 1, as on
# the keypad); here only the panel's shape and the TXT.

_SMARTLIVING_MODES = {1: "total", 2: "partial", 3: "instant", 4: "disarmed"}


def _smartliving(gw):
    """The SmartLiving adapter when its programming can be read, else None."""
    adapter = getattr(gw, "smartliving_adapter", None) if gw else None
    return adapter if adapter is not None and getattr(adapter, "supports_programming", False) is True else None


def _smartliving_programming(data: dict) -> dict:
    result: dict = {k: data[k] for k in ("areas", "zones", "outputs", "readers", "sirens", "phonebook", "codes", "keys",
                                         "output_events", "phone_events") if data.get(k)}
    if data.get("scenarios"):
        # scenario ids from 0, as everywhere in the integration
        result["scenarios"] = {
            sid - 1: {
                "name": sc["name"] or str(sid),
                "modes": {area: _SMARTLIVING_MODES.get(int(m), "?") for area, m in sc["modes"].items()},
                **{k: sc[k] for k in ("on", "off") if sc.get(k)},
            } for sid, sc in data["scenarios"].items()
        }
    if data.get("keypads"):
        result["keypads"] = {n: k["areas"] for n, k in data["keypads"].items()}
        result["keypad_details"] = {n: {"keys": k["keys"], "options": k["options"]} for n, k in data["keypads"].items()}
    if data.get("programs"):
        result["prog_events"] = data["programs"]
    return result


async def _smartliving_txt(entry, gw) -> str:
    adapter = _smartliving(gw)
    data = await adapter.read_programming()
    parts = _partition_labels(entry)
    firmware, model = adapter.panel_firmware_and_model
    cfg = entry.data or {}
    out = ["=" * 66, " INIM — Export configurazione (fotografia)", "=" * 66,
           f"Generato il: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}", ""]

    def section(title: str, rows: list[str], empty: str) -> None:
        out.extend([_line(title), *(rows or [f"  ({empty})"]), ""])

    def yes(value) -> str:
        return "sì" if value else "no"

    def areas_txt(ids) -> str:
        if ids and all(pid in ids for pid in parts):
            return "tutte"
        return ", ".join(parts.get(i, f"Area {i}") for i in ids) or "nessuna"

    section("CENTRALE", [
        f"  Modello        : {model or 'Inim SmartLiving'}", f"  Firmware       : {firmware or '—'}",
        f"  Numero di serie: {cfg.get('serial_number', '?')}", f"  Indirizzo IP   : {cfg.get('host', '?')}",
        f"  Porta SmartLAN : {(cfg.get('smartliving') or {}).get('port', '?')}",
    ], "")

    rows = []
    for pid in sorted(parts):
        x = (data.get("areas") or {}).get(pid)
        if not rows and x:
            rows.append("  N.   Nome                 Uscita   Ingresso  Ingr.2   Preavviso  Ronda   Autoreset  Canc.coda  Autoins.parz.")
        rows.append(f"  {pid:>3}  {parts[pid]:<20.20}" + (
            f" {x['exit']:<8} {x['entry']:<9} {x['entry2'] or '—':<8} {str(x['warning']) + ' min':<10} "
            f"{str(x['patrol']) + ' min':<7} {yes(x['autoreset']):<10} {yes(x['cancel_queue']):<10} {yes(x['partial_autoarm'])}"
            if x else ""))
    section("AREE", rows, "nessuna area letta")

    rows = []
    zones = getattr(gw, "zones", None) or {}
    for zid in sorted(zones):
        z, x = zones[zid], (data.get("zones") or {}).get(zid)
        label = getattr(z, "label", None) or f"Zona {zid}"
        if x is None:
            rows.append(f"  {zid:>3}  {label}")
            continue
        extra = "".join(f"  [{o.lower()}]" for o in x["options"])
        if x["detector"] != "Generica":
            extra += f"  [{x['detector'].lower()}]"
        rows.append(
            f"  {zid:>3}  {label:<20.20} {x['type']:<24.24} {x['cycles']:>5} {str(x['sensitivity_ms']) + ' ms':>9} "
            f"{str(x['time']) + ' s':>6} {x['pulses']:>4}  {areas_txt(sorted(getattr(z, 'partitions', None) or ()))}{extra}")
    if rows:
        rows.insert(0, "  N.   Nome                 Tipo                     Cicli     Sens.  Tempo Imp.  Aree e opzioni")
    section("ZONE", rows, "nessuna zona letta")

    rows = []
    for zid, x in sorted((data.get("zones") or {}).items()):
        if x.get("thresholds"):
            label = getattr(zones.get(zid), "label", None) or f"Zona {zid}"
            rows.append(f"  {zid:>3}  {label:<20.20} {x['balance']:<22.22} {' / '.join(str(v) for v in x['thresholds'])}")
    if rows:
        rows.insert(0, "  N.   Nome                 Bilanciamento          Soglie kΩ")
    section("TERMINALI (bilanciamento e soglie)", rows, "nessun terminale letto")

    rows = []
    for sid, sc in sorted((data.get("scenarios") or {}).items()):
        letters = {1: "T", 2: "P", 3: "I", 4: "D"}
        modes = " ".join(f"{letters.get(int(sc['modes'].get(pid, 0)), '-'):<4}" for pid in sorted(parts))
        rows.append(f"  {sid:>3}  {sc['name'] or f'Scenario {sid}':<20.20} {modes}"
                    + (f"  -> {', '.join(sc['on'])}" if sc.get("on") else "")
                    + (f"  (al ripristino: {', '.join(sc['off'])})" if sc.get("off") else ""))
    if rows:
        rows[:0] = ["  Modo per area: T totale, P parziale, I istantaneo, D disinserito, - invariata",
                    *(f"       A{pid:<3} {parts[pid]}" for pid in sorted(parts)),
                    "  N.   Nome                 " + " ".join(f"A{pid:<3}" for pid in sorted(parts))]
    section("SCENARI", [r.rstrip() for r in rows], "nessuno scenario letto")

    rows = []
    outputs = getattr(gw, "outputs", None) or {}

    def output_name(oid) -> str:
        return getattr(outputs.get(oid), "label", None) or f"Uscita {oid}"

    for oid, x in sorted((data.get("outputs") or {}).items()):
        rows.append(f"  {output_name(oid):<20.20} {str(x['time']) + ' s':<8} {yes(x['monostable']):<12} "
                    f"{yes(x['normally_closed']):<12} {yes(x['flashing']):<13} {', '.join(x['options'])}".rstrip())
    if rows:
        rows.insert(0, "  Nome                 Tempo    Monostabile  Norm.chiusa  Lampeggiante  Altre opzioni")
    section("USCITE", rows, "nessuna uscita letta")

    rows = []
    days = ("lun", "mar", "mer", "gio", "ven", "sab", "dom")
    for tid, timer in sorted((getattr(gw, "timers", None) or {}).items()):
        rows.append(f"  {tid:>3}  {getattr(timer, 'label', None) or f'Timer {tid}'}{'' if timer.enabled else '  [disabilitato]'}")
        for day, slots in zip(days, timer.days or ()):
            text = ", ".join(f"{on or '—'}-{off or '—'}" for on, off in slots)
            if text:
                rows.append(f"        {day}: {text}")
        for start, end, on, off in timer.exceptions or ():
            rows.append(f"        eccezione {start}-{end}: {f'{on or chr(8212)}-{off or chr(8212)}' if on or off else 'spento'}")
    section("TIMER", rows, "nessun timer letto")

    rows = []
    for n, k in sorted((data.get("keypads") or {}).items()):
        rows.append(f"  {n:>3}  {k['name']:<20.20} Aree: {areas_txt(k['areas'])}")
        if k["options"]:
            rows.append(f"        Opzioni: {', '.join(k['options'])}")
        rows += [f"        {key}" for key in k["keys"]]
    section("TASTIERE", rows, "nessuna tastiera letta")

    rows = []
    for r in data.get("readers") or []:
        rows.append(f"  {r['index']:>3}  {r['name']:<20.20} Aree: {areas_txt(r['areas'])}")
        rows += [f"        Tasto {led.lower():<7} {text}" for led, text in r["functions"].items() if text != "—"]
    section("LETTORI", rows, "nessun lettore letto")

    rows = []
    for siren in data.get("sirens") or []:
        rows.append(f"  {siren['index']:>3}  {siren['name']}")
        rows += [f"        {title}: {', '.join(evs) or 'nessun evento'}" for title, evs in siren["events"].items()]
    section("SIRENE", rows, "nessuna sirena letta")

    book = {p["index"]: p for p in data.get("phonebook") or [] if p["number"]}
    rows = [f"  {n:>3}  {p['name']:<16.16} {p['number']:<24.24} {p['type']:<16.16} {p['code']}" for n, p in book.items()]
    if rows:
        rows.insert(0, "  N.   Nome             Numero                   Tipo             Cod.cliente")
    section("RUBRICA TELEFONICA", rows, "nessun numero")

    rows = []
    for c in data.get("codes") or []:
        rows.append(f"  {c['index']:>3}  {c['name']:<20.20} Aree: {areas_txt(c['areas'])}{'' if c['enabled'] else '  [disabilitato]'}")
        for title, key in (("Opzioni", "options"), ("Menu", "menus"), ("Uscite", "outputs")):
            if c[key]:
                rows.append(f"        {title}: {', '.join(c[key])}")
        if c["keys"]:
            rows += ["        Tasti F dopo il PIN:", *(f"          {k}" for k in c["keys"])]
    section("CODICI UTENTE (senza PIN)", rows, "nessun codice con nome")

    rows = []
    for k in data.get("keys") or []:
        rows.append(f"  {k['index']:>3}  {k['name']:<20.20} Aree: {areas_txt(k['areas'])}{'' if k['enabled'] else '  [disabilitata]'}")
        if k["options"]:
            rows.append(f"        Opzioni: {', '.join(k['options'])}")
        rows += [f"        {f}" for f in k["functions"]]
    section("CHIAVI", rows, "nessuna chiave con nome")

    rows = []
    for e in data.get("programs") or []:
        rows.append(f"  {e['index']:>3}  {e['name'] + ': ' if e.get('name') else ''}{e['formula']}")
        for key, title in (("on", "Attiva"), ("off", "Al ripristino attiva"), ("calls", "Chiama")):
            if e.get(key):
                rows.append(f"        {title}: {', '.join(e[key])}")
    section("EVENTI PROGRAMMABILI", rows, "nessun evento programmabile")

    rows = []
    for oid, events in (data.get("output_events") or {}).items():
        rows.append(f"  {output_name(oid)}")
        rows += [f"        {e['event']}{'' if e['when'] == 'attivazione' else '  (al ripristino)'}" for e in events]
    section("EVENTI CHE ATTIVANO LE USCITE", rows, "nessun evento attiva un'uscita")

    rows = []
    for n, lines in (data.get("phone_events") or {}).items():
        rows.append(f"  {n:>2}  {book[n]['name'] if n in book else f'Numero {n}'}")
        rows += [f"        {text}" for text in lines]
    section("EVENTI CHE CHIAMANO I NUMERI DELLA RUBRICA", rows, "nessun evento chiama un numero")

    coordinator = _coord(entry, "peripherals")
    rows = [
        f"  {p.kind:<12.12} {p.index:<6} {p.name or '':<20.20} {p.firmware or '—'}"
        for p in sorted(((coordinator.data or {}) if coordinator else {}).values(), key = lambda p: (p.kind, p.index))
    ]
    if rows:
        rows.insert(0, "  Tipo         Indir.  Nome                 Firmware")
    section("PERIFERICHE", rows, "nessuna periferica letta")
    return "\n".join(out) + "\n"


def _terminal_label(lines: dict, terminal_id: Any) -> str:
    if terminal_id is None:
        return "—"
    try:
        from inim.prime.native.models.line_resistances import terminal_label  # noqa: PLC0415
        return terminal_label(terminal_id)
    except Exception:  # noqa: BLE001
        return f"T{terminal_id}"


async def read_programming(entry) -> dict:
    """The programming data decoded so far, for the panel's info popups.

    Keys present only when read: "areas" {area: times/options}, "scenarios"
    {scenario: {area: mode}}, "outputs" {output: time/options}, "keypads"
    {keypad: [areas]}, "phonebook" [entries]. Read live, best effort.
    """
    gw = _gw(entry)
    adapter = _smartliving(gw)
    if adapter is not None:
        return _smartliving_programming(await adapter.read_programming())
    result: dict = {}
    parts = _partition_labels(entry)
    if parts:
        times = await _area_times(entry, max(parts) + 1)
        if times:
            result["areas"] = {
                pid: {
                    "exit": _area_time(rec[0]), "entry": _area_time(rec[1]), "entry2": _area_time(rec[2]),
                    "warning": rec[3], "patrol": rec[5],
                    "autoreset": bool(rec[9] & 0x20), "cancel_queue": bool(rec[9] & 0x80),
                    "partial_autoarm": bool(rec[9] & 0x40),
                }
                for pid, rec in times.items() if pid in parts
            }
    settings = await _zone_settings(entry)
    if settings:
        detectors = await _zone_detectors(entry, getattr(gw, "zones", None) or {})
        extra_opts = await _zone_extra_options(entry, list(settings))
        result["zones"] = {
            zid: {
                "type": _ZONE_TYPE.get(rec[4], f"Tipo {rec[4]}"),
                "detector": detectors.get(zid) or "Generica",
                "inertial": detectors.get(zid) == "Inerziale",
                "autoexclude": bool(rec[5] & _ZONE_OPT_AUTOEXCLUDE),
                "options": _zone_options(rec, extra_opts.get(zid)),
                "cycles": rec[7], "sensitivity_ms": rec[8] * 15, "time": rec[9], "pulses": rec[10],
            }
            for zid, rec in settings.items() if zid in (getattr(gw, "zones", None) or {})
        }
    scenarios = getattr(gw, "scenarios", None) or {}
    if scenarios and parts:
        table = await _read_fw4(entry, _SCENARIO_ADDRESS, _SCENARIO_SIZE * 50)
        if table is not None:
            modes = {0: "unchanged", 1: "total", 2: "partial", 3: "instant", 4: "disarmed"}
            out = {}
            for sid in scenarios:
                if not 0 <= sid < 50:
                    continue
                rec = table[sid * _SCENARIO_SIZE:(sid + 1) * _SCENARIO_SIZE]
                nib = [n for b in rec[:15] for n in (b & 0x0F, b >> 4)]
                out[sid] = {
                    "rec": rec.hex(),
                    "name": getattr(scenarios[sid], "label", None) or str(sid + 1),
                    "modes": {pid: modes.get(nib[pid], "?") for pid in parts if 0 <= pid < len(nib)},
                }
            result["scenarios"] = out
    outputs = getattr(gw, "outputs", None) or {}
    if outputs:
        info = await _read_outputs(entry, sorted(outputs))
        if info is not None:
            result["outputs"] = {
                oid: {"time": x[0], "monostable": x[1], "normally_closed": x[2], "flashing": x[3],
                      "options": x[4]}
                for oid, x in info.items()
            }
    raw = await _read_fw4(entry, _KEYPAD_ADDRESS, _KEYPAD_SIZE * _KEYPAD_MAX)
    if raw is not None:
        keypads = {}
        for idx in range(1, _KEYPAD_MAX + 1):
            rec = raw[(idx - 1) * _KEYPAD_SIZE:idx * _KEYPAD_SIZE]
            mask = int.from_bytes(rec[0:4], "little")
            keypads[idx] = [b for b in range(32) if mask & (1 << b)]
        result["keypads"] = keypads
        kn = _Names(entry, parts or {})
        details = {}
        for idx in range(1, _KEYPAD_MAX + 1):
            rec = raw[(idx - 1) * _KEYPAD_SIZE:idx * _KEYPAD_SIZE]
            keys = [
                f"F{k + 1}: {kn.macro(rec[4 + 5 * k], int.from_bytes(rec[6 + 5 * k:8 + 5 * k], 'little'))}"
                for k in range(12) if rec[4 + 5 * k] not in (0, 0xFF)
            ]
            details[idx] = {"keys": keys, "options": [n for bit, n in _KEYPAD_FLAGS.items() if rec[64] & bit]}
        result["keypad_details"] = details
    labels = await _read_fw4(entry, _PHONE_LABEL_ADDRESS, 16 * _PHONE_COUNT)
    recs = await _read_fw4(entry, _PHONE_ADDRESS, _PHONE_SIZE * _PHONE_COUNT)
    if labels is not None and recs is not None:
        book = []
        for i in range(_PHONE_COUNT):
            rec = recs[i * _PHONE_SIZE:(i + 1) * _PHONE_SIZE]
            book.append({
                "index": i + 1,
                "name": labels[i * 16:(i + 1) * 16].split(b"\0")[0].decode("latin-1").strip(),
                "number": rec[0:20].split(b"\xff")[0].split(b"\0")[0].decode("latin-1").strip(),
                "type": _PHONE_TYPE.get(rec[20], f"Tipo {rec[20]}"),
                "sms": bool(rec[28] & 0x01),
                "code": "".join(str(d) if d < 10 else "?" for d in rec[22:26]),
            })
        result["phonebook"] = book
    # readers, sirens and user codes (no PIN), from Prime/STUDIO's own tables
    names = _Names(entry, parts or {})
    calls: dict[int, list[tuple[str, str]]] = {}
    try:
        evout = await _event_outputs(entry, names, calls)
    except Exception:  # noqa: BLE001 - optional section
        evout = {}
    if evout:
        result["output_events"] = {oid: [{"event": t, "when": w} for t, w in evs] for oid, evs in evout.items()}
    if calls:
        result["phone_events"] = {phone: _group_events(evs) for phone, evs in calls.items()}
    for key, reader in (("readers", _readers), ("sirens", _sirens), ("codes", _codes),
                        ("keys", _keys), ("prog_events", _prog_events)):
        try:
            rows = await reader(entry, names)
        except Exception:  # noqa: BLE001 - optional section
            rows = []
        if rows:
            result[key] = rows
    if result.get("prog_events"):
        _prog_effects(result["prog_events"], evout or {}, calls, names)
    # outputs each scenario switches on when applied (its "Applicazione scenario" event)
    await names.load("term")
    for sid, sc in (result.get("scenarios") or {}).items():
        sout = _scenario_output(bytes.fromhex(sc.pop("rec", "")), names)
        if sout:
            sc["on"] = [sout]
        ev = f"Applicazione scenario ({names.scenario(sid)})"
        for key, when in (("on", "attivazione"), ("off", "ripristino")):
            outs = [names.output(oid) for oid, evs in sorted((evout or {}).items()) if (ev, when) in evs]
            if outs:
                sc[key] = sc.get(key, []) + [o for o in outs if o not in sc.get(key, [])]
    return result
