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


def _partition_labels(entry) -> dict[int, str]:
    gw = _gw(entry)
    parts = getattr(gw, "partitions", None) or {}
    out = {}
    for pid, p in parts.items():
        out[pid] = getattr(p, "label", None) or f"Area {pid}"
    return out


async def build_panel_txt(hass: HomeAssistant, entry) -> str:
    gw = _gw(entry)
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
        lines = (getattr(lr, "data", None) or {}) if lr else {}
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
    out.append(_line("SCENARI"))
    try:
        scenarios = getattr(gw, "scenarios", None) or {}
        table = await _read_fw4(entry, _SCENARIO_ADDRESS, _SCENARIO_SIZE * 50) if scenarios else None
        area_ids = sorted(parts)
        if scenarios and table is not None and area_ids:
            out.append("  Modo per area: T totale, P parziale, I istantaneo, D disinserito, - invariata")
            for pid in area_ids:
                out.append(f"       A{pid + 1:<3} {parts[pid]}")
            out.append(("  N.   Nome                 " + " ".join(f"A{pid + 1:<3}" for pid in area_ids)).rstrip())
        if scenarios:
            for sid in sorted(scenarios):
                s = scenarios[sid]
                lbl = getattr(s, "label", None) or str(sid)
                modes = ""
                if table is not None and area_ids and 0 <= sid < 50:
                    rec = table[sid * _SCENARIO_SIZE:(sid + 1) * _SCENARIO_SIZE]
                    nib = [n for b in rec[:15] for n in (b & 0x0F, b >> 4)]
                    modes = " ".join(f"{_SCENARIO_MODE.get(nib[pid], '?'):<4}" for pid in area_ids if 0 <= pid < len(nib))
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
    out.append("Sezioni ancora da completare: altre opzioni di zone e uscite. (in arrivo)")
    out.append("=" * 66)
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
    return result
