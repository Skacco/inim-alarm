"""Memoria sabotaggio: which areas and zones, until the memories are cleared."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.inim_alarm import alarm_notify
from custom_components.inim_alarm.const import DOMAIN
from custom_components.inim_alarm.entities.panel import TamperMemoryBinarySensor
from custom_components.inim_alarm.entities.partition import PartitionTamperMemoryBinarySensor
from custom_components.inim_alarm.models.partitions import UnifiedPartitionState
from custom_components.inim_alarm.models.zones import UnifiedZoneState


def _sensor(areas, zones):
    gateway = SimpleNamespace(all_partitions=areas, zones=zones)
    return TamperMemoryBinarySensor(SimpleNamespace(serial_number="1", gateway=gateway), None)


def _item(label, tampered, **state):
    return SimpleNamespace(label=label, tamper_memory=tampered, **state)


def test_state_and_names():
    sensor = _sensor(
        {0: _item("CASA  \x00", False, partition_state=UnifiedPartitionState.OK),
         3: _item("PERIMETRO \x00", True, partition_state=UnifiedPartitionState.TAMPER)},
        {7: _item("PORTA", True, state=UnifiedZoneState.STANDBY), 8: _item("SALA", None, state=UnifiedZoneState.ALARM),
         9: _item("SIRENA", True, state=UnifiedZoneState.SHORT_CIRCUIT)})
    assert sensor.is_on
    assert sensor.extra_state_attributes == {
        "aree": ["PERIMETRO"], "zone": ["PORTA", "SIRENA"], "aree_in_corso": ["PERIMETRO"], "zone_in_corso": ["SIRENA"],
        "partition_ids": [3], "zone_ids": [7, 9]}
    quiet = _sensor({0: _item("CASA", False)}, {7: _item("PORTA", None)})
    assert not quiet.is_on and quiet.extra_state_attributes["zone_in_corso"] == []


def test_each_area():
    areas = {3: _item("PERIMETRO", True)}
    coordinator = SimpleNamespace(serial_number="1", gateway=SimpleNamespace(get_partition=areas.get))
    sensor = PartitionTamperMemoryBinarySensor(coordinator, SimpleNamespace(partition_id=3, label="PERIMETRO"))
    assert sensor.is_on and sensor.unique_id == "1_partition_3_tamper_memory" and sensor.name == "PERIMETRO Memoria sabotaggio"


@pytest.mark.parametrize("muted", [None, "2027-01-02"])
async def test_notified(hass, muted):
    entry = MockConfigEntry(domain=DOMAIN, data={"serial_number": "1"})
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    memory, general = (registry.async_get_or_create("binary_sensor", DOMAIN, f"1_{key}", config_entry=entry).entity_id
                       for key in ("tamper_memory", "panel_system_fault_sabotage_fault"))
    hass.http = SimpleNamespace(register_view=lambda *_: None)
    settings = {"sent": {}}
    with patch.object(alarm_notify, "_send", AsyncMock()) as send, \
         patch.object(alarm_notify, "_settings", AsyncMock(return_value=settings)), \
         patch.object(alarm_notify, "_muted_until", lambda *_: muted), \
         patch.object(alarm_notify.websocket_api, "async_register_command"), \
         patch.object(alarm_notify, "_move_old_shots", lambda *_: None):
        alarm_notify.async_register(hass)
        for state in ("unavailable", "on", "off", "on", "on"):   # only off -> on is news
            hass.states.async_set(memory, state, {"zone": ["PORTA"], "aree": ["CASA"]})
        await hass.async_block_till_done()
        for state in ("off", "on"):   # the same tampering, from the panel's general state
            hass.states.async_set(general, state)
        await hass.async_block_till_done()
        settings["sent"].clear()      # later, a device of its own
        for state in ("off", "on"):
            hass.states.async_set(general, state)
        await hass.async_block_till_done()
    assert [c.args[2:] for c in send.call_args_list] == ([] if muted else [
        ("tamper", "🚨 SABOTAGGIO!", "Zona: PORTA"), ("tamper", "🚨 SABOTAGGIO!", "Centrale o periferica")])
    assert all(c.kwargs["critical"] for c in send.call_args_list)


def test_on_once_where_it_was_before():
    data = {"e": {"phones": {"a": ["triggered"], "b": ["armed"], "c": ["faults", "armed"]}}, "e:mute_until": "x"}
    phones = alarm_notify._with_tamper(data)["e"]["phones"]
    assert phones == {"a": ["triggered", "tamper"], "b": ["armed"], "c": ["faults", "armed", "tamper"]}
    phones["a"].remove("tamper")   # turned off by hand: it stays off
    assert alarm_notify._with_tamper(data)["e"]["phones"]["a"] == ["triggered"]
    assert alarm_notify._with_tamper({"e": {"targets": ["a"], "events": ["triggered"]}})["e"]["events"] == ["triggered", "tamper"]
