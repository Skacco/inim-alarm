"""Thermostats as climate entities (native connection).

Each panel thermostat (keypad or probe) gets a climate entity next to its
temperature sensor: the panel's own regulation, as set at the keypads.

    HVAC mode       off -> the thermostat's mode "off"; heat / cool -> the
                    season (winter / summer), and a thermostat that was off
                    goes to manual
    preset          the panel mode: manual, daily, weekly, antifreeze
    target          the set point in force (manual one, or the program's for
                    the current hour); setting it writes the manual set point
                    and, from daily / weekly, switches to manual

The daily and weekly programs are attributes and are changed with the
`inim_prime.set_thermostat_program` action; `inim_prime.set_thermostat_settings`
changes the season or the manual set point without touching the mode.
"""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util
from inim.prime.native import climate as inim_climate

from .const import DOMAIN, INIM_PRIME_DEVICE_MANUFACTURER
from .runtime_data import InimPrimeConfigEntry

_LOGGER = logging.getLogger(__name__)

# Home Assistant 2026.11 renamed the temperatures of climate entities with a
# native_ prefix (the old names log a warning and go in 2027.11): the entity
# implements the new names and, on an older Home Assistant, the old ones too.
_NATIVE = hasattr(ClimateEntity, "native_target_temperature")

PRESETS = ["manual", "daily", "weekly", "antifreeze"]
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

SERVICE_SET_PROGRAM = "set_thermostat_program"
SERVICE_SET_SETTINGS = "set_thermostat_settings"
_SET_POINT = vol.All(
    vol.Coerce(float),
    vol.Range(min = inim_climate.MIN_TEMPERATURE, max = inim_climate.MAX_TEMPERATURE),
)
SET_PROGRAM_SCHEMA = {
    # "daily", or a day of the weekly program
    vol.Required("program"): vol.In(["daily", *DAYS]),
    # 24 set points, one per hour from 00:00; or one for every hour
    vol.Exclusive("temperatures", "points"): vol.All(cv.ensure_list, [_SET_POINT], vol.Length(min = 24, max = 24)),
    vol.Exclusive("temperature", "points"): _SET_POINT,
    # or only some hours: {"7": 21, "8": 21.5} / {7: 21}
    vol.Exclusive("hours", "points"): {vol.All(vol.Coerce(int), vol.Range(min = 0, max = 23)): _SET_POINT},
}

# season and manual set point without touching the mode (set_hvac_mode and
# set_temperature also switch the thermostat on / to manual)
SET_SETTINGS_SCHEMA = {
    vol.Optional("season"): vol.In(["winter", "summer"]),
    vol.Optional("manual_temperature"): _SET_POINT,
}


async def async_setup_entry(hass, entry: InimPrimeConfigEntry, async_add_entities) -> None:
    coordinator = entry.runtime_data.coordinators.thermostats
    if coordinator is None:
        return
    gateway = coordinator.gateway
    if not gateway.thermostat_programs:
        # no programming records read (SmartLiving, PrimeLAN only, or a
        # firmware whose table isn't known): temperatures only
        return
    async_add_entities(
        InimPrimeThermostat(coordinator, index, thermostat.name)
        for index, thermostat in sorted(gateway.thermostats.items())
        if index in gateway.thermostat_programs
    )
    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(SERVICE_SET_PROGRAM, SET_PROGRAM_SCHEMA, "async_set_program")
    platform.async_register_entity_service(SERVICE_SET_SETTINGS, SET_SETTINGS_SCHEMA, "async_set_settings")


class InimPrimeThermostat(CoordinatorEntity, ClimateEntity):
    """One panel thermostat: mode, season and set points."""

    _attr_has_entity_name = True
    _attr_min_temp = inim_climate.MIN_TEMPERATURE
    _attr_max_temp = inim_climate.MAX_TEMPERATURE
    _attr_target_temperature_step = 0.5
    _attr_precision = 0.1
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT, HVACMode.COOL]
    _attr_preset_modes = PRESETS
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.PRESET_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )
    _attr_translation_key = "thermostat"
    _enable_turn_on_off_backwards_compatibility = False

    def __init__(self, coordinator, index: int, name: str) -> None:
        super().__init__(coordinator)
        if _NATIVE:
            self._attr_native_temperature_unit = UnitOfTemperature.CELSIUS
        else:
            self._attr_temperature_unit = UnitOfTemperature.CELSIUS
        self._index = index
        serial_number = coordinator.serial_number
        self._attr_name = name or f"Termostato {index}"
        self._attr_unique_id = f"{serial_number}_thermostat_{index}_climate"
        self._attr_device_info = DeviceInfo(
            identifiers = {(DOMAIN, f"{serial_number}_thermostats")},
            name = "Termostati",
            model = "Inim Termostati",
            manufacturer = INIM_PRIME_DEVICE_MANUFACTURER,
        )

    # --- state ---------------------------------------------------------

    @property
    def _program(self) -> inim_climate.ThermostatProgram | None:
        return self.coordinator.gateway.thermostat_programs.get(self._index)

    @property
    def available(self) -> bool:
        return super().available and self._program is not None

    @property
    def native_current_temperature(self) -> float | None:
        thermostat = self.coordinator.gateway.thermostats.get(self._index)
        return thermostat.temperature if thermostat is not None else None

    @property
    def hvac_mode(self) -> HVACMode | None:
        program = self._program
        if program is None:
            return None
        if program.mode == "off":
            return HVACMode.OFF
        return HVACMode.COOL if program.season == "summer" else HVACMode.HEAT

    @property
    def preset_mode(self) -> str | None:
        program = self._program
        if program is None or program.mode not in PRESETS:
            return None
        return program.mode

    @property
    def native_target_temperature(self) -> float | None:
        program = self._program
        if program is None or program.mode == "off":
            return None
        now = dt_util.now()
        return program.set_point(now.weekday(), now.hour)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        program = self._program
        if program is None:
            return {}
        return {
            "index": self._index,
            "panel_mode": program.mode,
            "season": program.season,
            "manual_temperature": program.manual,
            "daily_program": list(program.daily),
            "weekly_program": {day: list(program.weekly[n]) for n, day in enumerate(DAYS)},
        }

    # --- commands ------------------------------------------------------

    async def _set(self, what: str, value, day: int | None = None) -> None:
        try:
            await self.coordinator.gateway.set_thermostat(self._index, what, value, day)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        except (ConnectionError, TimeoutError, OSError) as err:
            raise HomeAssistantError(f"{self.name}: the panel did not take the change ({err})") from err
        self.async_write_ha_state()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        program = self._program
        if program is None:
            return
        if hvac_mode == HVACMode.OFF:
            if program.mode != "off":
                await self._set("mode", "off")
            return
        season = "summer" if hvac_mode == HVACMode.COOL else "winter"
        if program.season != season:
            await self._set("season", season)
        if program.mode == "off":
            await self._set("mode", "manual")

    async def async_turn_on(self) -> None:
        program = self._program
        if program is not None and program.mode == "off":
            await self._set("mode", "manual")

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if preset_mode not in PRESETS:
            raise ServiceValidationError(f"Unknown preset {preset_mode}")
        await self._set("mode", preset_mode)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            return
        await self._set("manual", float(temperature))
        program = self._program
        if program is not None and program.mode != "manual":
            # a set point given by hand takes over from the program
            await self._set("mode", "manual")

    async def async_set_settings(self, season: str | None = None, manual_temperature: float | None = None) -> None:
        program = self._program
        if program is None:
            raise HomeAssistantError(f"{self.name}: program not read yet")
        if season is not None and season != program.season:
            await self._set("season", season)
        if manual_temperature is not None and float(manual_temperature) != program.manual:
            await self._set("manual", float(manual_temperature))

    async def async_set_program(self, program: str, **points) -> None:
        current = self._program
        if current is None:
            raise HomeAssistantError(f"{self.name}: program not read yet")
        if program == "daily":
            day, base = None, list(current.daily)
        else:
            day = DAYS.index(program)
            base = list(current.weekly[day])
        if points.get("temperatures") is not None:
            values = [float(t) for t in points["temperatures"]]
        elif points.get("temperature") is not None:
            values = [float(points["temperature"])] * 24
        elif points.get("hours"):
            values = base
            for hour, value in points["hours"].items():
                values[int(hour)] = float(value)
        else:
            raise ServiceValidationError("Give temperatures (24), temperature, or hours")
        if program == "daily":
            await self._set("daily", values)
        else:
            await self._set("weekly", values, day)


if not _NATIVE:
    # an older Home Assistant reads the temperatures by their old names
    InimPrimeThermostat.current_temperature = InimPrimeThermostat.native_current_temperature
    InimPrimeThermostat.target_temperature = InimPrimeThermostat.native_target_temperature
