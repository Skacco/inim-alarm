"""Memoria sabotaggio: which areas and zones, until the memories are cleared."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.inim_alarm import alarm_notify
from custom_components.inim_alarm.const import DOMAIN
from custom_components.inim_alarm.gateway import InimPrimeGateway
from custom_components.inim_alarm.entities.panel import TamperMemoryBinarySensor
from custom_components.inim_alarm.entities.partition import PartitionTamperMemoryBinarySensor
from custom_components.inim_alarm.models.partitions import UnifiedPartition, UnifiedPartitionState
from custom_components.inim_alarm.models.zones import UnifiedZone, UnifiedZoneState


def _area(i, label, state, memory):
    return UnifiedPartition(i, label, None, None, state, False, memory)


def _zone(i, label, areas, state, memory):
    return UnifiedZone(i, i, label, frozenset(areas), state, False, False, tamper_memory=memory)


def test_state_and_names():
    native = SimpleNamespace(
        partitions={0: _area(0, "CASA  \x00", UnifiedPartitionState.OK, False),
                    2: _area(2, "SECONDO PIANO", UnifiedPartitionState.TAMPER, True),
                    3: _area(3, "PERIMETRO \x00", UnifiedPartitionState.TAMPER, True)},
        # the lines of the second floor are back to normal, the siren's is still shorted
        zones={7: _zone(7, "VELUX", [2], UnifiedZoneState.STANDBY, True), 8: _zone(8, "SALA", [0], UnifiedZoneState.ALARM, None),
               9: _zone(9, "SIRENA", [3], UnifiedZoneState.SHORT_CIRCUIT, True)})
    native.get_partition = native.partitions.get
    gateway = InimPrimeGateway(native=native)
    sensor = TamperMemoryBinarySensor(SimpleNamespace(serial_number="1", gateway=gateway), None)
    assert sensor.is_on
    assert sensor.extra_state_attributes == {
        "aree": ["SECONDO PIANO", "PERIMETRO"], "zone": ["VELUX", "SIRENA"],
        "aree_in_corso": ["PERIMETRO"], "zone_in_corso": ["SIRENA"], "partition_ids": [2, 3], "zone_ids": [7, 9]}
    assert [gateway.partition_state(i) for i in (0, 2, 3)] == [
        UnifiedPartitionState.OK, UnifiedPartitionState.OK, UnifiedPartitionState.TAMPER]
    native.partitions = {0: _area(0, "CASA", UnifiedPartitionState.OK, False)}
    native.zones = {}
    assert not sensor.is_on


def _item(label, tampered):
    return SimpleNamespace(label=label, tamper_memory=tampered)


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
