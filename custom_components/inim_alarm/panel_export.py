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

# zone setting: [0:4] partitions bitmask, [4] type, [5] option flags
_ZONE_TYPE = {0: "Immediata", 1: "Ritardata", 2: "Tipo 2", 3: "Percorso", 4: "24 Ore", 5: "Tecnologica"}
_ZONE_OPT_AUTOEXCLUDE = 0x02  # byte[5]


def _line(title: str) -> str:
    return "-" * 66 + f"\n{title}\n" + "-" * 66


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
        raw = await native._call_with_reconnect(  # noqa: SLF001
            lambda: native._read_memory(base + interval.start * ZONE_SETTING_SIZE, size),  # noqa: SLF001
        )
        out: dict[int, bytes] = {}
        for i in range(count):
            rec = bytes(raw[i * ZONE_SETTING_SIZE:(i + 1) * ZONE_SETTING_SIZE])
            if len(rec) == ZONE_SETTING_SIZE:
                out[interval.start + i] = rec
        return out
    except Exception:  # noqa: BLE001 - the section degrades gracefully
        return {}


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
    out.append("ATTENZIONE")
    out.append("  Fotografia di ciò che Home Assistant legge dalla centrale,")
    out.append("  da usare come promemoria per riprogrammare dopo un reset.")
    out.append("  NON è la programmazione completa e NON contiene codici né PIN.")
    out.append("")

    # --- CENTRALE ---
    out.append(_line("CENTRALE"))
    out.append(f"  Modello        : {model or 'Inim Prime'}")
    out.append(f"  Firmware       : {firmware or '—'}")
    out.append(f"  Numero di serie: {serial}")
    out.append(f"  Indirizzo IP   : {host}")
    out.append(f"  Porta Native   : {port}")
    out.append("  Nota: piantine, preferiti, colori, telecamere e la mappatura")
    out.append("  inserimenti→scenari sono nel backup ZIP separato.")
    out.append("")

    parts = _partition_labels(entry)

    # --- AREE ---
    out.append(_line("AREE"))
    try:
        if parts:
            for pid in sorted(parts):
                out.append(f"  {pid:>3}  {parts[pid]}")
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

    # --- ZONE ---
    out.append(_line("ZONE"))
    try:
        zones = getattr(gw, "zones", {}) or {}
        out.append("  N.   Nome                 Terminale      Tipo         Aree")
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
                if rec[5] & _ZONE_OPT_AUTOEXCLUDE:
                    opt = "  [autoescludibile]"
            if area_ids is not None:
                areas_txt = ", ".join(parts.get(b, str(b)) for b in area_ids)
            if zid in doubles and doubles[zid] in zones:
                opt += f"  [doppia della {doubles[zid]}]"
            out.append(f"  {zid:>3}  {label:<20.20} {term:<14.14} {tipo:<12.12} {areas_txt}{opt}")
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
        if scenarios:
            for sid in sorted(scenarios):
                s = scenarios[sid]
                lbl = getattr(s, "label", None) or str(sid)
                out.append(f"  {sid:>3}  {lbl}")
        else:
            out.append("  (nessuno scenario letto)")
    except Exception as err:  # noqa: BLE001
        out.append(f"  (non disponibile: {err})")
    out.append("")

    # --- USCITE ---
    out.append(_line("USCITE"))
    try:
        outputs = getattr(gw, "outputs", None) or {}
        if outputs:
            for oid in sorted(outputs):
                o = outputs[oid]
                lbl = getattr(o, "label", None) or f"Uscita {oid}"
                out.append(f"  {oid:>3}  {lbl}")
        else:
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
    out.append("Sezioni ancora da completare: tempi ingresso/uscita delle aree,")
    out.append("modo per-area degli scenari, tipo/tempo/attivazione delle uscite,")
    out.append("aree di tastiere e lettori, rubrica. (in arrivo)")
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
