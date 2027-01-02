"""Memoria sabotaggio: which areas and zones, until the memories are cleared."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.inim_alarm import alarm_notify
from custom_components.inim_alarm.const import DOMAIN
from custom_components.inim_alarm.entities.panel import TamperMemoryBinarySensor


def _sensor(areas, zones):
    gateway = SimpleNamespace(all_partitions=areas, zones=zones)
    return TamperMemoryBinarySensor(SimpleNamespace(serial_number="1", gateway=gateway), None)


def _item(label, tampered):
    return SimpleNamespace(label=label, tamper_memory=tampered)


def test_state_and_names():
    sensor = _sensor({0: _item("CASA  \x00", False), 3: _item("PERIMETRO \x00", True)},
                     {7: _item("PORTA", True), 8: _item("SALA", None)})
    assert sensor.is_on
    assert sensor.extra_state_attributes == {"aree": ["PERIMETRO"], "zone": ["PORTA"], "partition_ids": [3], "zone_ids": [7]}
    quiet = _sensor({0: _item("CASA", False)}, {7: _item("PORTA", None)})
    assert not quiet.is_on and quiet.extra_state_attributes["zone"] == []


@pytest.mark.parametrize("muted", [None, "2027-01-02"])
async def test_notified(hass, muted):
    entry = MockConfigEntry(domain=DOMAIN, data={"serial_number": "1"})
    entry.add_to_hass(hass)
    entity = er.async_get(hass).async_get_or_create("binary_sensor", DOMAIN, "1_tamper_memory", config_entry=entry)
    hass.http = SimpleNamespace(register_view=lambda *_: None)
    with patch.object(alarm_notify, "_send", AsyncMock()) as send, \
         patch.object(alarm_notify, "_settings", AsyncMock(return_value={})), \
         patch.object(alarm_notify, "_muted_until", lambda *_: muted), \
         patch.object(alarm_notify.websocket_api, "async_register_command"), \
         patch.object(alarm_notify, "_move_old_shots", lambda *_: None):
        alarm_notify.async_register(hass)
        for state in ("unavailable", "on", "off", "on", "on"):   # only off -> on is news
            hass.states.async_set(entity.entity_id, state, {"zone": ["PORTA"], "aree": ["CASA"]})
        await hass.async_block_till_done()
    # an alarm, critical; not during maintenance
    assert [c.args[2:] for c in send.call_args_list] == ([] if muted else [("triggered", "🚨 SABOTAGGIO!", "Zona: PORTA")])
    assert all(c.kwargs["critical"] for c in send.call_args_list)
