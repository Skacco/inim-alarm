"""Push notifications for the alarm, chosen in the panel (Notifiche tab): which phones, which events."""
from __future__ import annotations

import asyncio
import logging
import os
import re
import time
from datetime import datetime, timedelta

import voluptuous as vol
from aiohttp import web
from homeassistant.components import websocket_api
from homeassistant.components.http import HomeAssistantView
from homeassistant.const import EVENT_STATE_CHANGED, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

_NOTIFY = f"{DOMAIN}_notify"
_NOTIFY_STORE = f"{DOMAIN}.notify"
# triggered: the alarm goes off (critical: it rings even with the phone on silent)
EVENTS = ("triggered", "tamper", "armed", "disarmed", "faults")
_ALARM_KEYS = ("alarm_panel", "alarm_panel_native")
_FAULT_PREFIX = "panel_system_fault_"
_TAMPER_FAULT = "panel_system_fault_sabotage_fault"
_MODES = {
    "armed_away": "Fuori casa", "armed_home": "In casa", "armed_night": "Notte",
    "armed_vacation": "Vacanza", "armed_custom_bypass": "Personalizzato",
}
_BAD = (None, STATE_UNAVAILABLE, STATE_UNKNOWN)
# the last alarm of each panel (zones, camera, picture taken when it went off), for the alarm screen
_LAST_ALARM = f"{DOMAIN}_last_alarm"
# the pictures stay out of www/ (anyone can download what is there): they are
# served by ShotView, to logged-in users, and the panel gets a signed link
_SHOTS_DIR = "inim_alarm_shots"   # under the config folder
_OLD_SHOTS_DIRS = ("inim_alarm", "inim_prime_alarm")   # under www/, before 2.0
_SHOTS_URL = f"/api/{DOMAIN}/shot"
_SHOT_NAME = re.compile(r"^[0-9a-f]{8}_\d{8}_\d{6}\.jpg$")
_SHOTS_KEEP = 40
_SHOT_LINK = timedelta(hours=1)


class ShotView(HomeAssistantView):
    """An alarm picture, for logged-in users (or a signed link)."""

    url = _SHOTS_URL + "/{name}"
    name = f"api:{DOMAIN}:shot"
    requires_auth = True

    async def get(self, request: web.Request, name: str) -> web.StreamResponse:
        if not _SHOT_NAME.match(name):
            return web.Response(status=404)
        path = os.path.join(request.app["hass"].config.path(_SHOTS_DIR), name)
        if not await request.app["hass"].async_add_executor_job(os.path.isfile, path):
            return web.Response(status=404)
        return web.FileResponse(path, headers={"Cache-Control": "private, max-age=3600"})


def _move_old_shots(hass: HomeAssistant) -> None:
    """The pictures saved under www/ by earlier versions, into the protected folder (executor)."""
    folder = hass.config.path(_SHOTS_DIR)
    for old in _OLD_SHOTS_DIRS:
        www = hass.config.path("www", old)
        if not os.path.isdir(www):
            continue
        os.makedirs(folder, exist_ok=True)
        for f in os.listdir(www):
            if f.endswith(".jpg") and not os.path.exists(os.path.join(folder, f)):
                os.replace(os.path.join(www, f), os.path.join(folder, f))
        try:
            os.rmdir(www)   # only if nothing else is left there
        except OSError:
            pass


def _with_tamper(data: dict) -> dict:
    """Once, when tampering became a choice of its own (2.1): on for the phones
    that got the alarm going off or the faults, where it was before."""
    if not data.get("tamper_choice"):
        data["tamper_choice"] = True
        for conf in [c for c in data.values() if isinstance(c, dict)]:
            lists = list(conf["phones"].values()) if isinstance(conf.get("phones"), dict) else [conf.get("events")]
            for events in lists:
                if isinstance(events, list) and {"triggered", "faults"} & set(events) and "tamper" not in events:
                    events.append("tamper")
    return data


async def _settings(hass: HomeAssistant) -> dict:
    data = hass.data.get(_NOTIFY)
    if data is None:
        store = Store(hass, 1, _NOTIFY_STORE)
        data = {"store": store, "data": _with_tamper(await store.async_load() or {}), "sent": {}}
        hass.data[_NOTIFY] = data
    return data


@callback
def async_register(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_notify_get)
    websocket_api.async_register_command(hass, ws_notify_set)
    websocket_api.async_register_command(hass, ws_notify_test)
    websocket_api.async_register_command(hass, ws_notify_mute)
    websocket_api.async_register_command(hass, ws_last_alarm)
    if not hass.data.get(f"{DOMAIN}_shot_view"):
        hass.data[f"{DOMAIN}_shot_view"] = True
        hass.http.register_view(ShotView())
        hass.async_add_executor_job(_move_old_shots, hass)

    @callback
    def _listener(event: Event) -> None:
        entity_id = event.data.get("entity_id", "")
        if not entity_id.startswith(("alarm_control_panel.", "binary_sensor.")):
            return
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if old is None or new is None or old.state == new.state:
            return
        entity = er.async_get(hass).async_get(entity_id)
        if entity is None or entity.platform != DOMAIN or not entity.config_entry_id:
            return
        config_entry = hass.config_entries.async_get_entry(entity.config_entry_id)
        if config_entry is None:
            return
        prefix = f"{config_entry.data.get('serial_number')}_"
        key = entity.unique_id[len(prefix):] if entity.unique_id.startswith(prefix) else ""
        if key in _ALARM_KEYS:
            hass.async_create_task(_on_alarm(hass, config_entry, old.state, new.state))
        elif key == _TAMPER_FAULT and old.state == "off" and new.state == "on":
            # of the panel or of a device (keypad, siren...): it does not say which
            hass.async_create_task(_on_tamper(hass, config_entry, {}))
        elif key.startswith(_FAULT_PREFIX) and old.state == "off" and new.state == "on":
            hass.async_create_task(_on_fault(hass, config_entry, new.name))
        elif key == "tamper_memory" and old.state == "off" and new.state == "on":
            hass.async_create_task(_on_tamper(hass, config_entry, new.attributes))

    hass.bus.async_listen(EVENT_STATE_CHANGED, _listener)


def _zone_name(name: str) -> str:
    return name[5:] if name.lower().startswith(("zone ", "zona ")) else name


async def _who(hass: HomeAssistant, entry_id: str) -> str | None:
    """Who armed/disarmed it from HA in the last 2 minutes (keypad, key or app: None)."""
    from .websocket import _last_users
    last = (await _last_users(hass))["data"].get(entry_id) or {}
    at = dt_util.parse_datetime(last.get("at") or "")
    if last.get("name") and at and (dt_util.utcnow() - at).total_seconds() < 120:
        return last["name"]
    return None


async def _camera(hass: HomeAssistant, entry_id: str, zone_ids: list[str]) -> str | None:
    """The camera for the zones in alarm: chosen by hand, else the closest on the floor plan, else the first starred."""
    from .websocket import _favorites, _plans
    fav = (await _favorites(hass))["data"]
    enabled = fav.get(f"{entry_id}:cameras")
    ok = lambda c: hass.states.get(c) is not None and (enabled is None or c in enabled)  # noqa: E731
    manual = fav.get(f"{entry_id}:zone_cameras", {})
    for zone in zone_ids:
        cam = manual.get(zone)
        if cam == "":
            return None
        if cam and ok(cam):
            return cam
    plans = (await _plans(hass))["data"].get(entry_id, [])
    for zone in zone_ids:
        for plan in plans:
            pos = plan.get("zones", {}).get(zone)
            if not pos:
                continue
            cams = [(c, p) for c, p in plan["zones"].items() if c.startswith("camera.") and ok(c)]
            if cams:
                return min(cams, key=lambda cp: (cp[1][0] - pos[0]) ** 2 + (cp[1][1] - pos[1]) ** 2)[0]
    return next((c for c in fav.get(entry_id, []) if c.startswith("camera.") and ok(c)), None)


async def _on_alarm(hass: HomeAssistant, entry, old: str, new: str) -> None:
    if old in _BAD or new in _BAD:
        return
    settings = await _settings(hass)
    # the panel with and without PIN change together: one notification
    last = settings["sent"].get(entry.entry_id)
    if last and last[0] == new and time.monotonic() - last[1] < 15:
        return
    settings["sent"][entry.entry_id] = (new, time.monotonic())
    if new == "triggered":
        from .websocket import entities_for_entry
        roles = entities_for_entry(hass, entry)
        def on(entity_id: str | None) -> bool:
            state = hass.states.get(entity_id or "")
            return state is not None and state.state == "on"
        zones = [z for z in roles["zones"] if on(z.get("alarm_memory")) or on(z.get("state"))]
        # the memories first: they are the zones that set it off
        zones.sort(key=lambda z: not on(z.get("alarm_memory")))
        names = [_zone_name(hass.states.get(z["state"]).name) for z in zones[:4]]
        cam = await _camera(hass, entry.entry_id, [z["state"] for z in zones])
        last = hass.data.setdefault(_LAST_ALARM, {})[entry.entry_id] = {
            "at": dt_util.utcnow().isoformat(), "zones": names,
            "zone_ids": [z["state"] for z in zones], "camera": cam, "image": None,
        }

        async def shot() -> None:
            # the picture of the moment, for the alarm screen (the notification does not wait for it)
            if cam:
                last["image"] = await _snapshot(hass, entry.entry_id, cam)

        await asyncio.gather(shot(), _send(hass, entry.entry_id, "triggered", "🚨 ALLARME!",
                             f"Zona: {', '.join(names)}" if names else "Allarme in corso", critical=True, camera=cam))
    elif new in _MODES and not old.startswith("armed_"):
        who = await _who(hass, entry.entry_id)
        await _send(hass, entry.entry_id, "armed", "Allarme inserito",
                    f"{_MODES[new]}{f' · da {who}' if who else ''}")
    # the panel goes through "disarming" (command sent) before "disarmed"
    elif new == "disarmed" and (old.startswith("armed_") or old in ("triggered", "pending", "disarming")):
        who = await _who(hass, entry.entry_id)
        await _send(hass, entry.entry_id, "disarmed", "Allarme disinserito", f"da {who}" if who else "")


async def _on_tamper(hass: HomeAssistant, entry, attributes) -> None:
    """Critical like the alarm (the siren sounds), but silenced during maintenance,
    when devices are opened on purpose."""
    settings = await _settings(hass)
    if _muted_until(settings, entry.entry_id):
        return
    zone_names, area_names = attributes.get("zone") or [], attributes.get("aree") or []
    # a tampered line also sets the panel's general tamper: that one, which does
    # not say where, is left out right after one that does
    key = f"{entry.entry_id}:tamper"
    if zone_names or area_names:
        settings["sent"][key] = time.monotonic()
    elif time.monotonic() - settings["sent"].get(key, float("-inf")) < 120:
        return
    from .websocket import entities_for_entry
    numbers = set(attributes.get("zone_ids") or [])
    zones = [z["state"] for z in entities_for_entry(hass, entry)["zones"]
             if z.get("zone_id") in numbers and z.get("state")] if numbers else []
    # the zones say more than the areas they are in
    message = (f"Zona: {', '.join(zone_names[:4])}" if zone_names
               else f"Area: {', '.join(area_names[:4])}" if area_names else "Centrale o periferica")
    camera = await _camera(hass, entry.entry_id, zones) if zones else None
    await _send(hass, entry.entry_id, "tamper", "🚨 SABOTAGGIO!", message, critical=True, camera=camera)


async def _snapshot(hass: HomeAssistant, entry_id: str, camera: str) -> str | None:
    """Save a picture of the camera now; its URL (None if the camera did not answer)."""
    from homeassistant.components.camera import async_get_image

    folder = hass.config.path(_SHOTS_DIR)
    name = f"{entry_id[:8]}_{dt_util.now().strftime('%Y%m%d_%H%M%S')}.jpg"

    def save(content: bytes) -> None:
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, name), "wb") as f:
            f.write(content)
        old = sorted(f for f in os.listdir(folder) if f.endswith(".jpg"))
        for f in old[:-_SHOTS_KEEP]:
            os.remove(os.path.join(folder, f))

    try:
        image = await async_get_image(hass, camera)
        await hass.async_add_executor_job(save, image.content)
    except Exception as err:  # noqa: BLE001 - no picture is not a reason to skip the notification
        _LOGGER.warning("Foto dell'allarme da %s non riuscita: %s", camera, err)
        return None
    return f"{_SHOTS_URL}/{name}"


async def _on_fault(hass: HomeAssistant, entry, name: str) -> None:
    # "Centrale Inim Guasto rete" -> "Guasto rete"
    title = (name or "").replace(entry.title or "", "").strip()
    title = title[len("Centrale Inim "):] if title.lower().startswith("centrale inim ") else title or name
    await _send(hass, entry.entry_id, "faults", "⚠️ Guasto centrale", title)


def _phones(conf: dict) -> dict[str, list[str]]:
    """{notify service: [events]} (each phone chooses its own events)."""
    if isinstance(conf.get("phones"), dict):
        return conf["phones"]
    # first format: the same events for every phone
    return {t: list(conf.get("events", [])) for t in conf.get("targets", [])}


def _muted_until(settings: dict, entry_id: str) -> datetime | None:
    """Notifications silenced (maintenance) until this time, if it is still to come."""
    until = dt_util.parse_datetime(settings["data"].get(f"{entry_id}:mute_until") or "")
    return until if until and until > dt_util.utcnow() else None


async def _send(hass: HomeAssistant, entry_id: str, event: str, title: str, message: str,
                critical: bool = False, camera: str | None = None, force: bool = False,
                target: str | None = None, test: bool = False) -> int:
    settings = await _settings(hass)
    # maintenance: everything is silenced except the alarm going off (and the tests)
    if not critical and not test and _muted_until(settings, entry_id):
        return 0
    conf = settings["data"].get(entry_id) or {}
    if target:
        targets = [target]   # a test to one phone: even if that notification is off for it
    else:
        targets = [t for t, events in _phones(conf).items() if events and (force or event in events)]
    if test:
        title = f"🧪 PROVA · {title}"
    # when it happened: the phone may get it late
    at = dt_util.now().strftime("%H:%M")
    message = f"{at} · {message}" if message else at
    if not targets:
        return 0
    # a tap on the notification opens the Dashboard tab of this panel's page
    from .sidebar import PANEL_URL_PATH, panel_path  # noqa: PLC0415
    entry = hass.config_entries.async_get_entry(entry_id)
    url = f"/{panel_path(entry) if entry else PANEL_URL_PATH}?tab=allarme&entry={entry_id}"
    data: dict = {"url": url, "clickAction": url, "tag": f"inim_{event}_{entry_id[-8:]}", "group": "inim_alarm"}
    if camera:
        data["image"] = f"/api/camera_proxy/{camera}"
        data["entity_id"] = camera
    if critical:
        # Android: alarm channel (sound and full screen even in do-not-disturb); iOS: critical alert
        data.update({"ttl": 0, "priority": "high", "channel": "alarm_stream",
                     "push": {"sound": {"name": "default", "critical": 1, "volume": 1.0}, "interruption-level": "critical"}})
    sent = 0
    for target in targets:
        service = target.removeprefix("notify.")
        if not hass.services.has_service("notify", service):
            continue
        try:
            await hass.services.async_call("notify", service, {"title": title, "message": message, "data": data}, blocking=True)
            sent += 1
        except Exception as err:  # noqa: BLE001 - one phone failing must not stop the others
            _LOGGER.warning("Notifica a %s non inviata: %s", service, err)
    return sent


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/notify_get",
    vol.Required("entry_id"): str,
})
@websocket_api.async_response
async def ws_notify_get(hass: HomeAssistant, connection, msg: dict) -> None:
    settings = await _settings(hass)
    conf = settings["data"].get(msg["entry_id"]) or {}
    until = _muted_until(settings, msg["entry_id"])
    connection.send_result(msg["id"], {"phones": _phones(conf), "mute_until": until.isoformat() if until else None})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/notify_set",
    vol.Required("entry_id"): str,
    vol.Required("phones"): {str: [vol.In(EVENTS)]},
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_notify_set(hass: HomeAssistant, connection, msg: dict) -> None:
    settings = await _settings(hass)
    settings["data"][msg["entry_id"]] = {"phones": {t: list(dict.fromkeys(ev)) for t, ev in msg["phones"].items() if ev}}
    await settings["store"].async_save(settings["data"])
    connection.send_result(msg["id"], settings["data"][msg["entry_id"]])


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/notify_test",
    vol.Required("entry_id"): str,
    # which notification, as the real one (without: a plain message to every phone with any)
    vol.Optional("event"): vol.In(EVENTS),
    # one phone (also if that notification is off for it); without: those that have it on
    vol.Optional("target"): str,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_notify_test(hass: HomeAssistant, connection, msg: dict) -> None:
    entry_id, event, target = msg["entry_id"], msg.get("event"), msg.get("target")
    if event == "triggered":
        cam = await _camera(hass, entry_id, [])
        sent = await _send(hass, entry_id, "triggered", "🚨 ALLARME!", "Zona: prova",
                           critical=True, camera=cam, target=target, test=True)
    elif event == "tamper":
        sent = await _send(hass, entry_id, "tamper", "🚨 SABOTAGGIO!", "Zona: prova", critical=True, target=target, test=True)
    elif event == "armed":
        sent = await _send(hass, entry_id, "armed", "Allarme inserito", "Fuori casa", target=target, test=True)
    elif event == "disarmed":
        sent = await _send(hass, entry_id, "disarmed", "Allarme disinserito", "", target=target, test=True)
    elif event == "faults":
        sent = await _send(hass, entry_id, "faults", "⚠️ Guasto centrale", "Guasto di prova", target=target, test=True)
    else:
        sent = await _send(hass, entry_id, "test", "Prova notifica allarme",
                           "Le notifiche dell'allarme arrivano su questo telefono.", force=True, target=target, test=True)
    connection.send_result(msg["id"], {"sent": sent})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/notify_mute",
    vol.Required("entry_id"): str,
    # 0 = notifications back on
    vol.Required("minutes"): vol.All(int, vol.Range(min=0, max=24 * 60)),
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_notify_mute(hass: HomeAssistant, connection, msg: dict) -> None:
    """Maintenance: silence the notifications for a while (not the alarm going off)."""
    settings = await _settings(hass)
    key = f"{msg['entry_id']}:mute_until"
    if msg["minutes"]:
        settings["data"][key] = (dt_util.utcnow() + timedelta(minutes=msg["minutes"])).isoformat()
    else:
        settings["data"].pop(key, None)
    await settings["store"].async_save(settings["data"])
    until = _muted_until(settings, msg["entry_id"])
    connection.send_result(msg["id"], {"mute_until": until.isoformat() if until else None})


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/last_alarm",
    vol.Required("entry_id"): str,
})
@callback
def ws_last_alarm(hass: HomeAssistant, connection, msg: dict) -> None:
    """The last alarm since Home Assistant started: zones, camera and the picture of the moment
    (a link signed for this user, valid for an hour)."""
    last = hass.data.get(_LAST_ALARM, {}).get(msg["entry_id"])
    if last and (last.get("image") or "").startswith(_SHOTS_URL + "/"):
        from homeassistant.components.http.auth import async_sign_path

        last = {**last, "image": async_sign_path(
            hass, last["image"], _SHOT_LINK, refresh_token_id=connection.refresh_token_id)}
    connection.send_result(msg["id"], last)
