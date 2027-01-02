"""Websocket command for the dashboard strategies (inim-alarm, inim-allarme,
inim-terminali, inim-uscite, inim-termostati, inim-radio): which entity plays which part, found by unique id, so the
generated dashboards keep working when entities are renamed."""
from __future__ import annotations

from datetime import date
import asyncio
import logging
import re

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, EVENT_CALL_SERVICE
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .models.terminal_map import double_zone_pairs, output_position, terminal_position, zone_order, zone_positions
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

_REGISTERED = f"{DOMAIN}_ws_registered"
# outputs/shutters shown on the panel's main page: {entry_id: [entity_id, ...]}
_FAVORITES = f"{DOMAIN}_favorites"
_FAVORITES_STORE = f"{DOMAIN}.favorites"
# who last armed/disarmed from HA: {entry_id: {"name", "user_id", "at"}}, kept
# across restarts (the context of a state is not)
_LAST_USER = f"{DOMAIN}_last_user"
_LAST_USER_STORE = f"{DOMAIN}.last_user"
# floor plans of the panel: {entry_id: [{"id", "name", "image" (data URL), "zones": {entity_id: [x, y]}}]}
_PLANS = f"{DOMAIN}_floorplans"
_PLANS_STORE = f"{DOMAIN}.floorplans"
_PLAN_IMAGE_MAX = 3_000_000  # characters of the data URL (the panel shrinks the picture first)
_COMMAND_DOMAINS = ("alarm_control_panel", "button", "select")
_LAST_USER_LOG = 300

# unique id suffix (after "<serial>_") -> role
_PANEL_ROLES = {
    "alarm_panel": "alarm_panel",
    "alarm_panel_native": "alarm_panel_native",
    "alarm_panel_pin": "alarm_panel_pin",
    "alarm_panel_native_pin": "alarm_panel_pin",
    "active_scenario": "active_scenario",
    "panel_supply_voltage": "supply_voltage",
    "count_bypassed_zones": "bypassed_zones",
    "count_zone_alarm_memories": "zone_alarm_memories",
    "count_partition_alarm_memories": "partition_alarm_memories",
    "tamper_memory": "tamper_memory",
    "disable_all_zone_bypasses": "reset_bypasses",
    "reset_all_partition_memories": "reset_memories",
    "panel_log_events": "log_events",
    "gsm_operator": "gsm_operator",
    "gsm_signal_strength": "gsm_signal",
    "gsm_credit": "gsm_credit",
    "link_suspend": "link_suspend",
    "link_suspend_duration": "link_suspend_duration",
}
_ZONE = re.compile(r"^zone_(\d+)_(triggered|esclusione|alarm_memory)$")
_LINE = re.compile(r"^line_(\d+)(_config)?$")
_OUTPUT = re.compile(r"^output_(\d+)$")
_SCENARIO_BUTTON = re.compile(r"^scenario_(\d+)_activate$")
_SHUTTER = re.compile(r"^shutter_(\d+)$")
_THERMOSTAT = re.compile(r"^thermostat_(\d+)$")
# the climate entity of a thermostat (mode, set points, programs)
_THERMOSTAT_CLIMATE = re.compile(r"^thermostat_(\d+)_climate$")
_RADIO = re.compile(r"^radio_(\d+)_(field|battery)$")
_TIMER = re.compile(r"^timer_(\d+)(_enabled)?$")
_PARTITION = re.compile(r"^partition_(\d+)_(stato|arming_status|alarm_memory|reset_memory)$")
_FAULT_PREFIX = "panel_system_fault_"


@callback
def async_register(hass: HomeAssistant) -> None:
    if hass.data.get(_REGISTERED):
        return
    websocket_api.async_register_command(hass, ws_dashboard_entities)
    websocket_api.async_register_command(hass, ws_set_favorites)
    websocket_api.async_register_command(hass, ws_last_user)
    websocket_api.async_register_command(hass, ws_set_cameras)
    websocket_api.async_register_command(hass, ws_set_hold)
    websocket_api.async_register_command(hass, ws_set_area_colors)
    websocket_api.async_register_command(hass, ws_set_zone_cameras)
    websocket_api.async_register_command(hass, ws_set_hidden_tabs)
    websocket_api.async_register_command(hass, ws_floorplans_get)
    websocket_api.async_register_command(hass, ws_floorplans_set)
    websocket_api.async_register_command(hass, ws_peripherals)
    websocket_api.async_register_command(hass, ws_programming)
    websocket_api.async_register_command(hass, ws_log)
    websocket_api.async_register_command(hass, ws_log_start)
    websocket_api.async_register_command(hass, ws_refresh_status)
    websocket_api.async_register_command(hass, ws_icons)
    websocket_api.async_register_command(hass, ws_set_icon)
    hass.http.register_view(InimBackupView())
    hass.http.register_view(InimRestoreView())
    hass.http.register_view(InimPanelExportView())

    @callback
    def _listener(event: Event) -> None:
        _on_call_service(hass, event)

    hass.bus.async_listen(EVENT_CALL_SERVICE, _listener)
    # push notifications chosen in the panel (Notifiche tab)
    from .alarm_notify import async_register as async_register_notify
    async_register_notify(hass)
    hass.data[_REGISTERED] = True


async def _last_users(hass: HomeAssistant) -> dict:
    last = hass.data.get(_LAST_USER)
    if last is None:
        store = Store(hass, 1, _LAST_USER_STORE)
        last = {"store": store, "data": await store.async_load() or {}}
        hass.data[_LAST_USER] = last
    return last


def _user_name(hass: HomeAssistant, user_id: str) -> str | None:
    """The person's name (as in the sidebar), else the HA user's name."""
    for state in hass.states.async_all("person"):
        if state.attributes.get("user_id") == user_id:
            return state.name
    return None


@callback
def _on_call_service(hass: HomeAssistant, event: Event) -> None:
    """Remember who pressed one of our alarm panels or scenario buttons."""
    if event.data.get("domain") not in _COMMAND_DOMAINS:
        return
    ids = (event.data.get("service_data") or {}).get(ATTR_ENTITY_ID)
    if not ids:
        return
    registry = er.async_get(hass)
    entry_ids = {
        entity.config_entry_id
        for entity_id in ([ids] if isinstance(ids, str) else ids)
        if (entity := registry.async_get(entity_id)) is not None and entity.platform == DOMAIN
    }
    if not entry_ids:
        return
    user_id = event.context.user_id
    hass.async_create_task(_save_last_user(hass, entry_ids, user_id, event.time_fired.isoformat()))


async def _save_last_user(hass: HomeAssistant, entry_ids: set, user_id: str | None, at: str) -> None:
    name = None
    if user_id:
        name = _user_name(hass, user_id)
        if name is None and (user := await hass.auth.async_get_user(user_id)) is not None:
            name = user.name
    last = await _last_users(hass)
    for entry_id in entry_ids:
        log = (last["data"].get(entry_id) or {}).get("log", [])
        # the latest commands from HA (who and when), for the panel's week view
        log = [*log, {"name": name, "at": at}][-_LAST_USER_LOG:]
        last["data"][entry_id] = {"name": name, "user_id": user_id, "at": at, "log": log}
    await last["store"].async_save(last["data"])


async def _favorites(hass: HomeAssistant) -> dict:
    fav = hass.data.get(_FAVORITES)
    if fav is None:
        store = Store(hass, 1, _FAVORITES_STORE)
        fav = {"store": store, "data": await store.async_load() or {}}
        hass.data[_FAVORITES] = fav
    return fav


def entities_for_entry(hass: HomeAssistant, entry) -> dict:
    serial = entry.data["serial_number"]
    prefix = f"{serial}_"
    registry = er.async_get(hass)
    panel: dict[str, str] = {}
    faults: list[str] = []
    zones: dict[int, dict] = {}
    lines: dict[int, dict] = {}
    outputs: dict[int, dict] = {}
    shutters: dict[int, dict] = {}
    thermostats: dict[int, dict] = {}
    radio: dict[int, dict] = {}
    timers: dict[int, dict] = {}
    partitions: dict[int, dict] = {}
    # the panel itself (native): {"flags": {flag: entity}, "values": {value: entity}}
    system: dict[str, dict] = {"flags": {}, "values": {}}
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.disabled_by is not None or not entity.unique_id.startswith(prefix):
            continue
        key = entity.unique_id[len(prefix):]
        if key in _PANEL_ROLES:
            panel[_PANEL_ROLES[key]] = entity.entity_id
        elif key.startswith(_FAULT_PREFIX):
            faults.append(entity.entity_id)
        elif match := _SCENARIO_BUTTON.match(key):
            panel.setdefault("scenario_buttons", {})[match[1]] = entity.entity_id
        elif key.startswith("panel_flag_"):
            system["flags"][key.removeprefix("panel_flag_")] = entity.entity_id
        elif key.startswith("panel_power_"):
            system["values"][key.removeprefix("panel_power_")] = entity.entity_id
        elif key in ("panel_battery_voltage", "panel_battery_temperature", "panel_battery_resistance"):
            system["values"][key.removeprefix("panel_")] = entity.entity_id
        elif match := _ZONE.match(key):
            zone = zones.setdefault(int(match[1]), {"zone_id": int(match[1])})
            zone[{"triggered": "state", "esclusione": "bypass", "alarm_memory": "alarm_memory"}[match[2]]] = entity.entity_id
        elif match := _PARTITION.match(key):
            part = partitions.setdefault(int(match[1]), {"partition_id": int(match[1])})
            role = {"stato": "state", "arming_status": "arming",
                    "alarm_memory": "alarm_memory", "reset_memory": "reset_memory"}[match[2]]
            part[role] = entity.entity_id
            if role == "state":
                # "CASA Stato" -> "CASA"
                part["name"] = (entity.name or entity.original_name or "").removesuffix(" Stato")
        elif match := _LINE.match(key):
            line = lines.setdefault(int(match[1]), {"terminal_id": int(match[1])})
            line["configuration" if match[2] else "resistance"] = entity.entity_id
        elif match := _OUTPUT.match(key):
            outputs[int(match[1])] = {
                "output_id": int(match[1]), "entity": entity.entity_id,
                "name": entity.name or entity.original_name,
            }
        elif match := _RADIO.match(key):
            device = radio.setdefault(int(match[1]), {"terminal_id": int(match[1])})
            device[match[2]] = entity.entity_id
            if match[2] == "field":
                # "POGGIOLO EST campo radio" -> "POGGIOLO EST"
                name = entity.name or entity.original_name or ""
                device["name"] = name.removesuffix(" campo radio")
        elif match := _THERMOSTAT.match(key):
            thermostats.setdefault(int(match[1]), {}).update({
                "index": int(match[1]), "entity": entity.entity_id,
                "name": entity.name or entity.original_name,
            })
        elif match := _THERMOSTAT_CLIMATE.match(key):
            thermostats.setdefault(int(match[1]), {})["climate"] = entity.entity_id
        elif match := _TIMER.match(key):
            timer = timers.setdefault(int(match[1]), {
                "timer_id": int(match[1]),
                # its number on the panel: SmartLiving ids start from 1, the native ones from 0
                "number": int(match[1]) + (0 if entry.data.get("smartliving") else 1),
            })
            if match[2]:
                timer["enabled"] = entity.entity_id
            else:
                timer["active"] = entity.entity_id
                timer["name"] = entity.name or entity.original_name
        elif match := _SHUTTER.match(key):
            shutters[int(match[1])] = {
                "module": int(match[1]), "entity": entity.entity_id,
                "name": entity.name or entity.original_name,
            }
    firmware = model = None
    try:
        gateway = entry.runtime_data.gateway
        adapter = getattr(gateway, "native_adapter", None) or getattr(gateway, "smartliving_adapter", None)
        if adapter is not None:
            firmware, model = adapter.panel_firmware_and_model
    except Exception:  # noqa: BLE001 - informative only
        pass
    gateway = getattr(getattr(entry, "runtime_data", None), "gateway", None)
    # the areas of each zone (the floor plan rings each zone with their colours). Only
    # when every one of them is an area of this panel: a zone "in" areas that do not
    # exist means its settings were not read right (firmware 5 keeps them elsewhere)
    try:
        known = set(partitions)
        for zid, zone in zones.items():
            unified = gateway.get_zone(zid) if gateway is not None else None
            if unified is not None and unified.partitions and set(unified.partitions) <= known:
                zone["areas"] = sorted(unified.partitions)
    except Exception:  # noqa: BLE001 - informative only
        pass
    # native: where each zone and output is (panel, expansion, keypad... and clamp)
    if getattr(gateway, "terminal_ids_are_physical", False):
        # zones by the terminal the panel gives each one (not by their id)
        pairs = [(z.zone_id, z.terminal_id) for z in gateway.zones.values()]
        zone_pos = zone_positions(pairs)
        for zid, item in zones.items():
            if pos := zone_pos.get(zid):
                item["pos"] = [pos.kind, pos.device, pos.terminal, pos.double]
        # double zones right after their main zone (often two leaves of one window)
        doubles = double_zone_pairs(pairs)
        for zid, main in doubles.items():
            if zid in zones:
                zones[zid]["double_of"] = main
        zone_ids = zone_order(zones, doubles)
        for items, key, where in ((outputs, "output_id", output_position), (lines, "terminal_id", terminal_position)):
            for item in items.values():
                if pos := where(item[key]):
                    item["pos"] = [pos.kind, pos.device, pos.terminal, pos.double]
        # outputs not created as entities (not on PrimeLAN, other user): greyed
        hidden = [
            {"output_id": oid, "name": name,
             "pos": [pos.kind, pos.device, pos.terminal, pos.double] if (pos := output_position(oid)) else None}
            for oid, name in sorted(gateway.hidden_outputs.items())
        ]
    else:
        hidden = []
        zone_ids = sorted(zones)
        if entry.data.get("smartliving"):      # the lines are numbered as the Prime's
            for item in lines.values():
                if pos := terminal_position(item["terminal_id"]):
                    item["pos"] = [pos.kind, pos.device, pos.terminal, pos.double]
    native_panel = panel.pop("alarm_panel_native", None)
    if "alarm_panel" not in panel and native_panel:
        panel["alarm_panel"] = native_panel
    return {
        "entry_id": entry.entry_id,
        "title": entry.title,
        "family": "smartliving" if entry.data.get("smartliving") else "prime",
        "model": model,
        "firmware": firmware,
        "panel": panel,
        "faults": sorted(faults),
        "partitions": [partitions[k] for k in sorted(partitions) if "state" in partitions[k]],
        "zones": [zones[k] for k in zone_ids if "state" in zones[k]],
        "terminals": [lines[k] for k in sorted(lines) if "resistance" in lines[k]],
        "outputs": [outputs[k] for k in sorted(outputs)],
        "hidden_outputs": hidden,
        "shutters": [shutters[k] for k in sorted(shutters)],
        "thermostats": [thermostats[k] for k in sorted(thermostats) if "entity" in thermostats[k]],
        "radio": [radio[k] for k in sorted(radio) if "field" in radio[k]],
        "timers": [timers[k] for k in sorted(timers) if "active" in timers[k]],
        "system": system,
    }


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/dashboard_entities",
    vol.Optional("entry_id"): str,
})
@websocket_api.async_response
async def ws_dashboard_entities(hass: HomeAssistant, connection, msg: dict) -> None:
    from .sidebar import is_separate  # noqa: PLC0415
    entries = [
        entry for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
        and ("entry_id" not in msg or entry.entry_id == msg["entry_id"])
    ]
    favorites = (await _favorites(hass))["data"]
    panels = []
    admin_users = [u.id for u in await hass.auth.async_get_users() if u.is_admin and not u.system_generated]
    for entry in entries:
        panel = entities_for_entry(hass, entry)
        panel["favorites"] = favorites.get(entry.entry_id, [])
        # cameras shown by the panel (None: all of them)
        panel["cameras"] = favorites.get(f"{entry.entry_id}:cameras")
        # outputs that need a long press (gates, doors: no accidental taps)
        panel["hold"] = favorites.get(f"{entry.entry_id}:hold", [])
        # camera shown on the alarm screen for a zone, chosen by hand ("" = none)
        panel["zone_cameras"] = favorites.get(f"{entry.entry_id}:zone_cameras", {})
        # panel tabs each HA user does not see: {user_id: [tab, ...]}
        panel["hidden_tabs"] = favorites.get(f"{entry.entry_id}:hidden_tabs", {})
        # the colour of each area on the floor plan, chosen by hand: {partition id: "#rrggbb"}
        panel["area_colors"] = favorites.get(f"{entry.entry_id}:area_colors", {})
        # panel for administrators only (option): the others don't see it at all
        panel["admin_only"] = bool(entry.options.get("sidebar_admin_only"))
        panel["admin_users"] = admin_users
        # it has a sidebar page of its own (option): not in the common one
        panel["separate"] = is_separate(entry)
        panels.append(panel)
    connection.send_result(msg["id"], {"panels": panels})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/peripherals",
    vol.Required("entry_id"): str,
    vol.Optional("refresh", default = False): bool,
})
@websocket_api.async_response
async def ws_peripherals(hass: HomeAssistant, connection, msg: dict) -> None:
    """Bus peripherals as Prime/STUDIO's page shows them (read only, cached a minute)."""
    from inim.prime.native.peripherals import as_dict
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "not_found", "Panel not loaded")
        return
    gateway = entry.runtime_data.gateway
    if not gateway.supports_peripherals:
        connection.send_result(msg["id"], {"supported": False, "peripherals": []})
        return
    native = getattr(gateway, "_native", None)
    cached = getattr(native, "_peripherals", None) if native is not None else None
    if cached and not msg["refresh"]:
        # answer at once with the last reading; if it is older than a minute,
        # read again in the background (the panel asks again shortly)
        import time as _time  # noqa: PLC0415
        stale = _time.monotonic() - getattr(native, "_peripherals_at", 0) >= 60
        refreshing = hass.data.setdefault(f"{DOMAIN}_per_refresh", set())
        if stale and entry.entry_id not in refreshing:
            refreshing.add(entry.entry_id)

            async def _refresh() -> None:
                try:
                    await gateway.update_peripherals()
                except Exception:  # noqa: BLE001 - the next request reports it
                    pass
                finally:
                    refreshing.discard(entry.entry_id)
            hass.async_create_task(_refresh())
        connection.send_result(msg["id"], {
            "supported": True, "peripherals": [as_dict(p) for p in cached],
            "refreshing": entry.entry_id in refreshing,
        })
        return
    try:
        items = await gateway.update_peripherals(force = msg["refresh"])
    except Exception as err:  # noqa: BLE001 - shown in the panel
        connection.send_error(msg["id"], "read_failed", str(err) or type(err).__name__)
        return
    connection.send_result(msg["id"], {"supported": True, "peripherals": [as_dict(p) for p in items]})


_PROGRAMMING_CACHE = f"{DOMAIN}_programming"
_PROGRAMMING_TASKS = f"{DOMAIN}_programming_tasks"
_PROGRAMMING_MAX_AGE = 600


async def _read_programming_now(hass: HomeAssistant, entry) -> dict:
    """Read the programming from the panel (a minute or so on a big panel) and
    keep it; one read at a time per panel, the others wait for it."""
    import time as _time  # noqa: PLC0415
    from .panel_export import read_programming  # noqa: PLC0415

    tasks = hass.data.setdefault(_PROGRAMMING_TASKS, {})
    task = tasks.get(entry.entry_id)
    if task is None or task.done():
        async def _read() -> dict:
            data = await read_programming(entry)
            # JSON keys are strings: ids as strings, as the panel looks them up
            def _keys(d):
                return {str(k): v for k, v in d.items()} if isinstance(d, dict) else d
            data = {k: _keys(v) for k, v in data.items()}
            for sc in (data.get("scenarios") or {}).values():
                sc["modes"] = _keys(sc["modes"])
            hass.data.setdefault(_PROGRAMMING_CACHE, {})[entry.entry_id] = (_time.monotonic(), data)
            return data
        task = entry.async_create_background_task(hass, _read(), f"{DOMAIN}_programming")
        tasks[entry.entry_id] = task
    return await asyncio.shield(task)


async def _refresh_quietly(hass: HomeAssistant, entry) -> None:
    try:
        await _read_programming_now(hass, entry)
    except Exception:  # noqa: BLE001 - the old copy stays
        _LOGGER.debug("Programming: refresh failed", exc_info = True)


def async_warm_programming(hass: HomeAssistant, entry) -> None:
    """Read the programming in the background a while after start-up, so the
    Centrale page has it when it is first opened."""
    async def _warm() -> None:
        await asyncio.sleep(120)
        if entry.state is ConfigEntryState.LOADED:
            await _refresh_quietly(hass, entry)
    entry.async_create_background_task(hass, _warm(), f"{DOMAIN}_programming_warm")


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/programming",
    vol.Required("entry_id"): str,
    vol.Optional("refresh", default = False): bool,
})
@websocket_api.async_response
async def ws_programming(hass: HomeAssistant, connection, msg: dict) -> None:
    """Panel programming (area times, scenario modes, output options, keypad
    areas, phone book, ...), for the Centrale page and the info popups.
    Administrators only. What was read is answered at once, also when older
    than 10 minutes (then read again in the background): reading the whole
    programming takes the panel a while."""
    import time as _time  # noqa: PLC0415
    from .panel_export import clear_read_cache  # noqa: PLC0415

    if not connection.user.is_admin:
        connection.send_error(msg["id"], "unauthorized", "Administrators only")
        return
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "not_found", "Panel not loaded")
        return
    cached = hass.data.setdefault(_PROGRAMMING_CACHE, {}).get(entry.entry_id)
    if cached and not msg["refresh"]:
        connection.send_result(msg["id"], cached[1])
        task = hass.data.get(_PROGRAMMING_TASKS, {}).get(entry.entry_id)
        if _time.monotonic() - cached[0] >= _PROGRAMMING_MAX_AGE and (task is None or task.done()):
            clear_read_cache(entry)
            entry.async_create_background_task(
                hass, _refresh_quietly(hass, entry), f"{DOMAIN}_programming_refresh")
        return
    if msg["refresh"]:
        clear_read_cache(entry)
    try:
        data = await _read_programming_now(hass, entry)
    except Exception as err:  # noqa: BLE001 - shown in the panel
        connection.send_error(msg["id"], "read_failed", str(err) or type(err).__name__)
        return
    connection.send_result(msg["id"], data)


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/log_start",
    vol.Required("entry_id"): str,
})
@websocket_api.async_response
async def ws_log_start(hass: HomeAssistant, connection, msg: dict) -> None:
    """{"day": the oldest day in the panel's event log, or None}."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "not_found", "Panel not loaded")
        return
    try:
        day = await entry.runtime_data.gateway.log_start()
    except Exception as err:  # noqa: BLE001 - only a limit for the calendar
        connection.send_error(msg["id"], "read_failed", str(err) or type(err).__name__)
        return
    connection.send_result(msg["id"], {"day": day.isoformat() if day else None})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/log",
    vol.Required("entry_id"): str,
    vol.Optional("offset", default = 0): vol.All(int, vol.Range(min = 0, max = 100000)),
    vol.Optional("count", default = 50): vol.All(int, vol.Range(min = 1, max = 100)),
    # start from this day (YYYY-MM-DD) going back, instead of from an offset
    vol.Optional("until"): vol.All(str, vol.Date()),
})
@websocket_api.async_response
async def ws_log(hass: HomeAssistant, connection, msg: dict) -> None:
    """A page of the panel's event log, newest first, read when the page is
    scrolled: {"events": [...], "next": offset of the following page or None}."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "not_found", "Panel not loaded")
        return
    try:
        gateway = entry.runtime_data.gateway
        offset = msg["offset"]
        if "until" in msg:
            offset = await gateway.find_log_offset(date.fromisoformat(msg["until"]))
        page = await gateway.get_log_page(offset, msg["count"])
    except Exception as err:  # noqa: BLE001 - shown in the panel
        connection.send_error(msg["id"], "read_failed", str(err) or type(err).__name__)
        return
    connection.send_result(msg["id"], {
        "events": [
            {"id": e.id, "timestamp": e.timestamp.isoformat(), "type": e.type,
             "location": e.location, "agent": e.agent}
            for e in page.events
        ],
        "next": page.next_offset,
    })


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/refresh_status",
    vol.Required("entry_id"): str,
})
@websocket_api.async_response
async def ws_refresh_status(hass: HomeAssistant, connection, msg: dict) -> None:
    """The Centrale page was opened: read status and power supply now."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "not_found", "Panel not loaded")
        return
    coordinator = entry.runtime_data.coordinators.system_faults
    if coordinator is not None:
        await coordinator.async_request_refresh()
    connection.send_result(msg["id"], {})


def _loaded_gateway(hass: HomeAssistant, connection, msg: dict):
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], "not_found", "Panel not loaded")
        return None
    return entry.runtime_data.gateway


_ICONS_CACHE = f"{DOMAIN}_icons"


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/icons",
    vol.Required("entry_id"): str,
    vol.Optional("refresh", default = False): bool,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_icons(hass: HomeAssistant, connection, msg: dict) -> None:
    """The panel's 80 icons, each as 16 rows of 20 characters ("#" lit, "." not)."""
    from inim.prime.native.icons import icon_to_text
    gateway = _loaded_gateway(hass, connection, msg)
    if gateway is None:
        return
    if not gateway.supports_icons:
        connection.send_result(msg["id"], {"supported": False, "icons": {}})
        return
    import time as _time  # noqa: PLC0415
    cache = hass.data.setdefault(_ICONS_CACHE, {})
    refreshing = hass.data.setdefault(f"{_ICONS_CACHE}_refresh", set())
    entry_id = msg["entry_id"]

    async def _read() -> dict:
        icons = await gateway.icons()
        try:
            # who shows each icon (scenarios, outputs on / off); without it the icons still load
            users = await gateway.icon_users()
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Icon users not read: %r", err)
            users = {}
        data = {
            "supported": True, "icons": {str(n): icon_to_text(icon) for n, icon in icons.items()},
            "users": {str(n): items for n, items in users.items()},
        }
        cache[entry_id] = (_time.monotonic(), data)
        return data

    cached = cache.get(entry_id)
    if cached and not msg["refresh"]:
        # answer at once with the last reading; older than a minute: read
        # again in the background (the panel asks again shortly)
        if _time.monotonic() - cached[0] >= 60 and entry_id not in refreshing:
            refreshing.add(entry_id)

            async def _refresh() -> None:
                try:
                    await _read()
                except Exception:  # noqa: BLE001 - the next request reports it
                    pass
                finally:
                    refreshing.discard(entry_id)
            hass.async_create_task(_refresh())
        connection.send_result(msg["id"], {**cached[1], "refreshing": entry_id in refreshing})
        return
    try:
        data = await _read()
    except Exception as err:  # noqa: BLE001 - shown in the panel
        connection.send_error(msg["id"], "read_failed", str(err) or type(err).__name__)
        return
    connection.send_result(msg["id"], data)


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/set_icon",
    vol.Required("entry_id"): str,
    vol.Required("number"): vol.All(int, vol.Range(min = 1, max = 80)),
    # 16 rows of 20 characters, "#" = lit pixel
    vol.Required("rows"): vol.All([vol.All(str, vol.Length(min = 20, max = 20))], vol.Length(min = 16, max = 16)),
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_icon(hass: HomeAssistant, connection, msg: dict) -> None:
    """Draw one icon on the panel; answers with the icon read back."""
    from inim.prime.native.icons import icon_from_text, icon_to_text
    gateway = _loaded_gateway(hass, connection, msg)
    if gateway is None:
        return
    try:
        icon = await gateway.set_icon(msg["number"], icon_from_text(msg["rows"]))
    except Exception as err:  # noqa: BLE001 - shown in the panel
        connection.send_error(msg["id"], "write_failed", str(err) or type(err).__name__)
        return
    rows = icon_to_text(icon) if icon else msg["rows"]
    # keep the cached icons in step with the panel
    cached = hass.data.get(_ICONS_CACHE, {}).get(msg["entry_id"])
    if cached:
        cached[1]["icons"][str(msg["number"])] = rows
    connection.send_result(msg["id"], {"number": msg["number"], "rows": rows})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/set_favorites",
    vol.Required("entry_id"): str,
    vol.Required("entities"): [str],
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_favorites(hass: HomeAssistant, connection, msg: dict) -> None:
    """Outputs and shutters shown on the main page of the sidebar panel (shared by all users)."""
    fav = await _favorites(hass)
    fav["data"][msg["entry_id"]] = list(dict.fromkeys(msg["entities"]))
    await fav["store"].async_save(fav["data"])
    connection.send_result(msg["id"], {"entities": fav["data"][msg["entry_id"]]})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/last_user",
    vol.Required("entry_id"): str,
})
@websocket_api.async_response
async def ws_last_user(hass: HomeAssistant, connection, msg: dict) -> None:
    """Who last armed/disarmed from HA ({name, at}; name null for automations)."""
    data = (await _last_users(hass))["data"].get(msg["entry_id"])
    connection.send_result(
        msg["id"],
        {"name": data.get("name"), "at": data.get("at"), "log": data.get("log", [])} if data else None,
    )


async def _plans(hass: HomeAssistant) -> dict:
    plans = hass.data.get(_PLANS)
    if plans is None:
        store = Store(hass, 1, _PLANS_STORE)
        plans = {"store": store, "data": await store.async_load() or {}}
        hass.data[_PLANS] = plans
    return plans


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/floorplans_get",
    vol.Required("entry_id"): str,
})
@websocket_api.async_response
async def ws_floorplans_get(hass: HomeAssistant, connection, msg: dict) -> None:
    """The floor plans of a panel, with the zones placed on them."""
    connection.send_result(msg["id"], {"plans": (await _plans(hass))["data"].get(msg["entry_id"], [])})


_PLAN_SCHEMA = vol.Schema({
    vol.Required("id"): str,
    vol.Required("name"): str,
    vol.Required("image"): vol.All(str, vol.Length(max = _PLAN_IMAGE_MAX)),
    vol.Required("zones"): {str: [vol.Coerce(float)]},
    # Casa 3D: how dark a wall is, and the walls added/removed by hand (runs "value:count,...")
    vol.Optional("walls"): vol.Schema({
        vol.Optional("sens"): vol.Coerce(int),
        vol.Optional("color"): [vol.Coerce(int)],
        vol.Optional("tol"): vol.Coerce(int),
        # an ArchiFacile project (walls, holes, rooms in mm) and where it falls on the picture
        vol.Optional("model"): dict,
        vol.Optional("fit"): {str: vol.Coerce(float)},
        # the floor cleaned by hand (rugs, furniture), runs like the edits
        vol.Optional("clean"): vol.All(str, vol.Length(max = 300_000)),
        # the zones that turn their room red when open
        vol.Optional("hot"): [str],
        # where each movement detector looks (degrees)
        vol.Optional("dirs"): {str: vol.Coerce(float)},
        # and how far it sees (metres)
        vol.Optional("ranges"): {str: vol.Coerce(float)},
        vol.Optional("kinds"): {str: vol.In(["none", "vol", "tenda", "est"])},
        vol.Optional("facade"): [vol.Coerce(int)],
        vol.Optional("colors"): {str: [vol.Coerce(int)]},
        vol.Optional("floors"): {str: vol.In(["parquet", "parquet_noce", "parquet_scuro", "piastrelle", "piastrelle_beige", "piastrelle_grigie", "piastrelle_antracite", "cemento", "piantina"])},
        vol.Optional("edits"): vol.All(str, vol.Length(max = 300_000)),
    }, extra = vol.REMOVE_EXTRA),
}, extra = vol.REMOVE_EXTRA)


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/floorplans_set",
    vol.Required("entry_id"): str,
    vol.Required("plans"): [_PLAN_SCHEMA],
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_floorplans_set(hass: HomeAssistant, connection, msg: dict) -> None:
    """Save the floor plans (admins only: they are shared by every user)."""
    plans = await _plans(hass)
    plans["data"][msg["entry_id"]] = msg["plans"]
    await plans["store"].async_save(plans["data"])
    connection.send_result(msg["id"], {"saved": len(msg["plans"])})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/set_cameras",
    vol.Required("entry_id"): str,
    vol.Required("cameras"): [str],
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_cameras(hass: HomeAssistant, connection, msg: dict) -> None:
    """Cameras the panel shows (e.g. without the HD duplicates), shared by all users (admins only)."""
    fav = await _favorites(hass)
    fav["data"][f"{msg['entry_id']}:cameras"] = list(dict.fromkeys(msg["cameras"]))
    await fav["store"].async_save(fav["data"])
    connection.send_result(msg["id"], {"cameras": fav["data"][f"{msg['entry_id']}:cameras"]})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/set_hold",
    vol.Required("entry_id"): str,
    vol.Required("entities"): [str],
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_hold(hass: HomeAssistant, connection, msg: dict) -> None:
    """Outputs that are switched with a long press, shared by all users."""
    fav = await _favorites(hass)
    fav["data"][f"{msg['entry_id']}:hold"] = list(dict.fromkeys(msg["entities"]))
    await fav["store"].async_save(fav["data"])
    connection.send_result(msg["id"], {"hold": fav["data"][f"{msg['entry_id']}:hold"]})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/set_area_colors",
    vol.Required("entry_id"): str,
    vol.Required("colors"): {str: vol.Match(r"^#[0-9a-fA-F]{6}$")},
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_area_colors(hass: HomeAssistant, connection, msg: dict) -> None:
    """The areas' colours on the floor plan, shared by all users (admins only)."""
    fav = await _favorites(hass)
    fav["data"][f"{msg['entry_id']}:area_colors"] = dict(msg["colors"])
    await fav["store"].async_save(fav["data"])
    connection.send_result(msg["id"], {"colors": fav["data"][f"{msg['entry_id']}:area_colors"]})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/set_zone_cameras",
    vol.Required("entry_id"): str,
    vol.Required("zone_cameras"): {str: str},
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_zone_cameras(hass: HomeAssistant, connection, msg: dict) -> None:
    """Camera to show when a zone goes in alarm (zones left out: the closest one on the plan)."""
    fav = await _favorites(hass)
    fav["data"][f"{msg['entry_id']}:zone_cameras"] = dict(msg["zone_cameras"])
    await fav["store"].async_save(fav["data"])
    connection.send_result(msg["id"], {"zone_cameras": fav["data"][f"{msg['entry_id']}:zone_cameras"]})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/set_hidden_tabs",
    vol.Required("entry_id"): str,
    vol.Required("user_id"): str,
    vol.Required("tabs"): [str],
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_hidden_tabs(hass: HomeAssistant, connection, msg: dict) -> None:
    """The panel tabs a user does not see (admins only)."""
    fav = await _favorites(hass)
    hidden = dict(fav["data"].get(f"{msg['entry_id']}:hidden_tabs", {}))
    tabs = [t for t in dict.fromkeys(msg["tabs"]) if t != "notifiche"]
    if tabs:
        hidden[msg["user_id"]] = tabs
    else:
        hidden.pop(msg["user_id"], None)
    fav["data"][f"{msg['entry_id']}:hidden_tabs"] = hidden
    await fav["store"].async_save(fav["data"])
    connection.send_result(msg["id"], {"hidden_tabs": hidden})


# ---------------------------------------------------------------------------
# Backup export: a ZIP of the integration's Home Assistant data (floor plans,
# favourites, colours, cameras, the sidebar dashboard and the config-entry
# options), so it can be restored after a reinstall. It never includes the
# panel password (that is in the entry data, which is left out). Served over
# HTTP (not the websocket) because floor-plan images make the file too large
# for a websocket message.
# ---------------------------------------------------------------------------
_EXPORT_PREFIXES = (f"{DOMAIN}.", f"{DOMAIN}_", f"lovelace.{DOMAIN}")
# option keys kept out of the backup (secrets): the alarm PIN. On restore the
# current entry's value for each is preserved, so a re-entered PIN is not lost.
_SENSITIVE_OPTION_KEYS = ("alarm_pin",)


def _build_backup_zip(storage: str, options: dict, info: dict) -> bytes:
    """Zip every .storage file of this integration plus its options (executor)."""
    import io  # noqa: PLC0415
    import json  # noqa: PLC0415
    import os  # noqa: PLC0415
    import zipfile  # noqa: PLC0415

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        if os.path.isdir(storage):
            for name in sorted(os.listdir(storage)):
                path = os.path.join(storage, name)
                if name.startswith(_EXPORT_PREFIXES) and os.path.isfile(path):
                    with open(path, "rb") as fh:
                        zf.writestr(f".storage/{name}", fh.read())
        safe_options = {k: v for k, v in options.items() if k not in _SENSITIVE_OPTION_KEYS}
        zf.writestr("options.json", json.dumps(safe_options, indent = 2, ensure_ascii = False))
        zf.writestr("backup.json", json.dumps(info, indent = 2, ensure_ascii = False))
    return buf.getvalue()


def _export_filename(entry, ext: str) -> str:
    """Download name: <model>-<date>.<ext> (e.g. PR120-19-12-2026.txt)."""
    import datetime  # noqa: PLC0415
    import re  # noqa: PLC0415

    model = None
    try:
        gateway = entry.runtime_data.gateway
        adapter = getattr(gateway, "native_adapter", None) or getattr(gateway, "smartliving_adapter", None)
        if adapter is not None:
            _, model = adapter.panel_firmware_and_model
    except Exception:  # noqa: BLE001 - fall back to a generic name
        model = None
    model = re.sub(r"[^A-Za-z0-9_-]", "", str(model or "")) or "inim"
    return f"{model}-{datetime.date.today().strftime('%d-%m-%Y')}.{ext}"


class InimBackupView(HomeAssistantView):
    """Download the integration's backup ZIP (administrators only)."""

    url = f"/api/{DOMAIN}/backup/{{entry_id}}"
    name = f"api:{DOMAIN}:backup"
    requires_auth = True

    async def get(self, request, entry_id: str):
        from aiohttp import web  # noqa: PLC0415

        hass = request.app["hass"]
        user = request.get("hass_user")
        if user is None or not user.is_admin:
            return web.Response(status = 403)
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            return web.Response(status = 404)
        info = {
            "domain": DOMAIN,
            "serial": entry.unique_id,
            "entry_id": entry.entry_id,
            "title": entry.title,
            "created": dt_util.utcnow().isoformat(),
        }
        try:
            data = await hass.async_add_executor_job(
                _build_backup_zip, hass.config.path(".storage"), dict(entry.options), info,
            )
        except Exception as err:  # noqa: BLE001 - reported to the caller
            _LOGGER.error("%s: backup export failed: %r", DOMAIN, err)
            return web.Response(status = 500)
        return web.Response(
            body = data,
            headers = {
                "Content-Type": "application/zip",
                "Content-Disposition": f'attachment; filename="{_export_filename(entry, "zip")}"',
            },
        )


def _restore_backup_zip(storage: str, raw: bytes, new_entry_id: str) -> dict:
    """Validate the ZIP and write our .storage files back to disk (executor).

    Returns {"restored": int, "options": dict|None}. Only files whose basename
    matches this integration's prefixes are written, so a tampered ZIP cannot
    place a file elsewhere. Stores suffixed with the old entry_id (scenario
    areas, zone changes) are renamed to the current entry_id, which changes on
    a reinstall.
    """
    import io  # noqa: PLC0415
    import json  # noqa: PLC0415
    import os  # noqa: PLC0415
    import zipfile  # noqa: PLC0415

    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        try:
            info = json.loads(zf.read("backup.json"))
        except KeyError:
            raise ValueError("not an Inim backup (backup.json missing)") from None
        if info.get("domain") != DOMAIN:
            raise ValueError(f"backup is for '{info.get('domain')}', not '{DOMAIN}'")
        old_entry_id = info.get("entry_id")
        options = None
        try:
            options = json.loads(zf.read("options.json"))
        except KeyError:
            pass
        os.makedirs(storage, exist_ok = True)
        restored = 0
        for item in zf.namelist():
            if not item.startswith(".storage/") or item.endswith("/"):
                continue
            name = os.path.basename(item)
            if not name or not name.startswith(_EXPORT_PREFIXES):
                continue
            if old_entry_id and new_entry_id and old_entry_id in name:
                name = name.replace(old_entry_id, new_entry_id)
            with open(os.path.join(storage, name), "wb") as fh:
                fh.write(zf.read(item))
            restored += 1
    return {"restored": restored, "options": options}


class InimRestoreView(HomeAssistantView):
    """Restore the integration's backup ZIP (administrators only).

    Writes the .storage files back and updates the entry options. A restart is
    required afterwards so Home Assistant reloads the floor plans, favourites
    and dashboard from disk.
    """

    url = f"/api/{DOMAIN}/restore/{{entry_id}}"
    name = f"api:{DOMAIN}:restore"
    requires_auth = True

    async def post(self, request, entry_id: str):
        from aiohttp import web  # noqa: PLC0415

        hass = request.app["hass"]
        user = request.get("hass_user")
        if user is None or not user.is_admin:
            return web.Response(status = 403)
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            return web.Response(status = 404)
        raw = await request.read()
        try:
            result = await hass.async_add_executor_job(
                _restore_backup_zip, hass.config.path(".storage"), raw, entry.entry_id,
            )
        except ValueError as err:
            return web.json_response({"error": str(err)}, status = 400)
        except Exception as err:  # noqa: BLE001 - reported to the caller
            _LOGGER.error("%s: backup restore failed: %r", DOMAIN, err)
            return web.Response(status = 500)
        # drop the cached stores so nothing stale is saved over the restored
        # files, and so a reload reads them fresh from disk
        from .alarm_notify import _NOTIFY  # noqa: PLC0415

        for key in (_FAVORITES, _PLANS, _LAST_USER, _NOTIFY):
            hass.data.pop(key, None)
        options = result.pop("options", None)
        if isinstance(options, dict):
            # keep the secrets (PIN) already set on this entry; the backup has none
            merged = {k: v for k, v in options.items() if k not in _SENSITIVE_OPTION_KEYS}
            for key in _SENSITIVE_OPTION_KEYS:
                if key in entry.options:
                    merged[key] = entry.options[key]
            hass.config_entries.async_update_entry(entry, options = merged)
        return web.json_response(result)


class InimPanelExportView(HomeAssistantView):
    """Download the panel configuration photograph (TXT, administrators only)."""

    url = f"/api/{DOMAIN}/panel-export/{{entry_id}}"
    name = f"api:{DOMAIN}:panel-export"
    requires_auth = True

    async def get(self, request, entry_id: str):
        from aiohttp import web  # noqa: PLC0415
        from .panel_export import build_panel_txt  # noqa: PLC0415

        hass = request.app["hass"]
        user = request.get("hass_user")
        if user is None or not user.is_admin:
            return web.Response(status = 403)
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            return web.Response(status = 404)
        try:
            text = await build_panel_txt(hass, entry)
        except Exception as err:  # noqa: BLE001 - reported to the caller
            _LOGGER.error("%s: panel export failed: %r", DOMAIN, err)
            return web.Response(status = 500)
        return web.Response(
            body = text.encode("utf-8"),
            headers = {
                "Content-Type": "text/plain; charset=utf-8",
                "Content-Disposition": f'attachment; filename="{_export_filename(entry, "txt")}"',
            },
        )
