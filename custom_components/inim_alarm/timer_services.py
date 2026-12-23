"""Action setting the programmed times of a panel timer (Prime, native).

Only the times of one day of one timer: the values are checked, only the 8
bytes of that day are written, and they are read back. Nothing else of the
panel programming can be written from here. Admin only.
"""
from __future__ import annotations

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.service import async_register_admin_service

from .const import DOMAIN

SERVICE_SET_TIMER_SCHEDULE = "set_timer_schedule"
DAYS = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
_EXCEPTION = vol.All(str, vol.Match(r"^\s*\d{1,2}/\d{1,2}\s*-\s*\d{1,2}/\d{1,2}(\s+(\d{1,2}:\d{2}\s*-\s*(\d{1,2}:\d{2})?|-\s*\d{1,2}:\d{2}))?\s*$"))
# "HH:MM-HH:MM"; SmartLiving also "HH:MM-" (only on) and "-HH:MM" (only off)
_SLOT = vol.All(str, vol.Match(r"^\s*(\d{1,2}:\d{2}\s*-\s*(\d{1,2}:\d{2})?|-\s*\d{1,2}:\d{2})\s*$"))

SET_TIMER_SCHEDULE_SCHEMA = vol.Schema({
    vol.Required("timer"): vol.All(vol.Coerce(int), vol.Range(min = 1, max = 40)),
    vol.Optional("days", default = []): [vol.In(DAYS)],
    # up to two "HH:MM-HH:MM" slots; none clears the day
    vol.Optional("slots", default = []): vol.All([_SLOT], vol.Length(max = 2)),
    vol.Optional("enabled"): bool,
    # ordinario: day slots; astronomico: minutes after sunset / after sunrise
    # all 15 exceptions at once: "dd/mm-dd/mm HH:MM-HH:MM"; an empty list clears them
    vol.Optional("exceptions"): vol.All([_EXCEPTION], vol.Length(max = 15)),
    vol.Optional("type"): vol.In(["ordinario", "astronomico"]),
    vol.Optional("sunset_offset", default = 0): vol.All(vol.Coerce(int), vol.Range(min = -720, max = 720)),
    vol.Optional("sunrise_offset", default = 0): vol.All(vol.Coerce(int), vol.Range(min = -720, max = 720)),
})


def _gateway(hass: HomeAssistant):
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        gateway = getattr(entry.runtime_data, "gateway", None)
        if gateway is not None and (
            getattr(gateway, "_native", None) is not None or getattr(gateway, "timer_ids_from_one", False)
        ):
            return entry, gateway
    raise ServiceValidationError("No loaded Inim entry with timers that can be programmed")


async def _set_timer_schedule(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    entry, gateway = _gateway(hass)
    slots = [tuple(part.strip() for part in s.split("-")) for s in call.data["slots"]]
    # native ids are 0-based, SmartLiving ids 1-based
    timer_id = call.data["timer"] - (0 if gateway.timer_ids_from_one else 1)
    written: dict = {}
    if not gateway.timer_ids_from_one and any("" in slot for slot in slots):
        raise ServiceValidationError("Each slot needs both times (HH:MM-HH:MM)")
    kind = call.data.get("type")
    if not call.data["days"] and "enabled" not in call.data and kind is None and "exceptions" not in call.data:
        raise ServiceValidationError("Give the days, a type or enabled")
    try:
        if kind == "astronomico":
            offsets = (call.data["sunset_offset"], call.data["sunrise_offset"])
            await gateway.set_timer_astro(timer_id, offsets)
            written["astronomico"] = {"sunset_offset": offsets[0], "sunrise_offset": offsets[1]}
        elif kind == "ordinario":
            await gateway.set_timer_astro(timer_id, None)
        for day in call.data["days"] if kind != "astronomico" else []:
            result = await gateway.set_timer_day(timer_id, DAYS.index(day), slots)
            written[day] = ["-".join(slot) for slot in result]
        if "exceptions" in call.data:
            items = []
            for text in call.data["exceptions"]:
                dates, _, times = text.strip().partition(" ")
                start, end = (x.strip() for x in dates.split("-"))
                on, off = (x.strip() for x in times.split("-")) if times.strip() else ("", "")
                items.append((start, end, on, off))
            await gateway.set_timer_exceptions(timer_id, items)
            written["exceptions"] = call.data["exceptions"]
        if "enabled" in call.data:
            await gateway.set_timer_enabled(timer_id, call.data["enabled"])
    except ValueError as err:
        raise ServiceValidationError(str(err)) from err
    except Exception as err:  # noqa: BLE001 - reported to the caller
        raise HomeAssistantError(f"Timer {call.data['timer']}: {err}") from err
    timers = getattr(entry.runtime_data.coordinators, "timers", None)
    if timers is not None:
        await timers.async_request_refresh()
    return {"timer": call.data["timer"], "days": written}


def async_register(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_SET_TIMER_SCHEDULE):
        return

    async def _handler(call: ServiceCall) -> ServiceResponse:
        return await _set_timer_schedule(hass, call)
    async_register_admin_service(hass, DOMAIN, SERVICE_SET_TIMER_SCHEDULE, _handler,
                                 schema = SET_TIMER_SCHEDULE_SCHEMA,
                                 supports_response = SupportsResponse.OPTIONAL)
