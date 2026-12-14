"""Thermostats as climate entities: modes, season, set points, programs."""
from types import SimpleNamespace

import pytest
from homeassistant.components.climate import HVACMode
from homeassistant.exceptions import ServiceValidationError
from inim.prime.native import climate as inim_climate

from custom_components.inim_prime.climate import InimPrimeThermostat


def _program(mode = "manual", season = "winter", manual = 15.0):
    return inim_climate.ThermostatProgram(
        index = 2, mode = mode, season = season, manual = manual,
        daily = tuple([18.0] * 24), weekly = tuple(tuple([16.0] * 24) for _ in range(7)),
    )


class _Gateway:
    def __init__(self, program):
        self.thermostats = {2: SimpleNamespace(temperature = 17.4, name = "CAMERA")}
        self.thermostat_programs = {2: program}
        self.writes = []

    async def set_thermostat(self, index, what, value, day = None):
        self.writes.append((what, value, day))
        p = self.thermostat_programs[index]
        if what == "mode":
            p = inim_climate.ThermostatProgram(index, value, p.season, p.manual, p.daily, p.weekly)
        elif what == "season":
            p = inim_climate.ThermostatProgram(index, p.mode, value, p.manual, p.daily, p.weekly)
        elif what == "manual":
            p = inim_climate.ThermostatProgram(index, p.mode, p.season, value, p.daily, p.weekly)
        self.thermostat_programs = {index: p}
        return p


def _entity(program):
    gateway = _Gateway(program)
    coordinator = SimpleNamespace(gateway = gateway, serial_number = "SER", last_update_success = True)
    entity = InimPrimeThermostat(coordinator, 2, "CAMERA")
    entity.async_write_ha_state = lambda: None
    return entity, gateway


def test_state():
    entity, _ = _entity(_program())
    assert entity.hvac_mode == HVACMode.HEAT and entity.preset_mode == "manual"
    assert entity.native_target_temperature == 15.0 and entity.native_current_temperature == 17.4
    off, _ = _entity(_program(mode = "off", season = "summer"))
    assert off.hvac_mode == HVACMode.OFF and off.native_target_temperature is None
    cool, _ = _entity(_program(mode = "daily", season = "summer"))
    assert cool.hvac_mode == HVACMode.COOL and cool.native_target_temperature == 18.0
    assert cool.extra_state_attributes["weekly_program"]["sunday"][0] == 16.0


async def test_commands():
    entity, gateway = _entity(_program(mode = "off"))
    await entity.async_set_hvac_mode(HVACMode.COOL)
    assert gateway.writes == [("season", "summer", None), ("mode", "manual", None)]
    gateway.writes.clear()
    await entity.async_set_preset_mode("weekly")
    await entity.async_set_temperature(temperature = 21.5)
    # a set point by hand takes over from the program
    assert gateway.writes == [("mode", "weekly", None), ("manual", 21.5, None), ("mode", "manual", None)]
    gateway.writes.clear()
    await entity.async_set_hvac_mode(HVACMode.OFF)
    assert gateway.writes == [("mode", "off", None)]


async def test_program_service():
    entity, gateway = _entity(_program())
    await entity.async_set_program("daily", hours = {7: 21.0, 8: 21.5})
    what, values, day = gateway.writes[-1]
    assert what == "daily" and day is None and values[7] == 21.0 and values[8] == 21.5 and values[0] == 18.0
    await entity.async_set_program("tuesday", temperature = 19.0)
    assert gateway.writes[-1] == ("weekly", [19.0] * 24, 1)
    with pytest.raises(ServiceValidationError):
        await entity.async_set_program("monday")


async def test_settings_service_keeps_the_mode():
    entity, gateway = _entity(_program(mode = "off"))
    await entity.async_set_settings(season = "summer", manual_temperature = 19.5)
    assert gateway.writes == [("season", "summer", None), ("manual", 19.5, None)]
    assert entity.hvac_mode == HVACMode.OFF
