"""Moving the entries of the domain before 1.7 (inim_prime) over to inim_alarm.

Fictional panel: one Native entry with its panel device, an entity, options
and a favorites store keyed by the old entry id.
"""
import json
from unittest.mock import patch

import pytest

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.inim_alarm.const import DOMAIN, OLD_DOMAIN
from custom_components.inim_alarm.migration import ISSUE_MIGRATE, async_alias_old_services, async_migrate

SERIAL = "MIGRATE01"


@pytest.fixture(autouse = True)
def _no_real_unload(monkeypatch):
    # the entry is set up by a stub here: unloading it needs no gateway either
    async def _unload(hass, entry):
        return True
    monkeypatch.setattr("custom_components.inim_alarm.async_unload_entry", _unload)


def _old_entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain = OLD_DOMAIN, title = "Casa", unique_id = SERIAL, version = 2, minor_version = 3,
        data = {"serial_number": SERIAL, "host": "192.0.2.40"},
        options = {"alarm_panel": {"arm_away": 2}, "webhook_id": "secret"},
    )
    entry.add_to_hass(hass)
    return entry


async def _setup_old_world(hass: HomeAssistant):
    old = _old_entry(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id = old.entry_id, identifiers = {(OLD_DOMAIN, SERIAL)}, name = "Centrale",
    )
    dr.async_get(hass).async_update_device(device.id, name_by_user = "Allarme casa")
    entity = er.async_get(hass).async_get_or_create(
        "binary_sensor", OLD_DOMAIN, f"{SERIAL}_zone_1", config_entry = old, device_id = device.id,
        suggested_object_id = "porta_ingresso",
    )
    storage = hass.config.path(".storage")
    import os
    os.makedirs(storage, exist_ok = True)
    for name in (f"{DOMAIN}.favorites", f"{OLD_DOMAIN}.favorites", f"lovelace.{OLD_DOMAIN}", f"lovelace.{DOMAIN}"):
        if os.path.exists(os.path.join(storage, name)):
            os.remove(os.path.join(storage, name))        # the test config folder is shared
    with open(os.path.join(storage, f"{OLD_DOMAIN}.favorites"), "w") as f:
        json.dump({"version": 1, "minor_version": 1, "key": f"{OLD_DOMAIN}.favorites",
                   "data": {old.entry_id: ["switch.x"], f"{old.entry_id}:area_colors": {"1": "#fff"}}}, f)
    with open(os.path.join(storage, f"lovelace.{OLD_DOMAIN}"), "w") as f:
        json.dump({"version": 1, "key": f"lovelace.{OLD_DOMAIN}",
                   "data": {"config": {"strategy": {"type": "custom:inim-prime"}}}}, f)
    return old, device, entity


async def test_entries_devices_entities_and_stores_move_over(hass: HomeAssistant):
    old, device, entity = await _setup_old_world(hass)
    with patch("custom_components.inim_alarm.async_setup_entry", return_value = True):
        moved = await async_migrate(hass)
        await hass.async_block_till_done()

    assert len(moved) == 1
    new = moved[0]
    assert hass.config_entries.async_get_entry(old.entry_id) is None
    assert new.domain == DOMAIN and new.title == "Casa" and new.unique_id == SERIAL
    assert dict(new.data) == dict(old.data) and dict(new.options) == dict(old.options)
    assert new.disabled_by is None and new.state is ConfigEntryState.LOADED

    moved_device = dr.async_get(hass).async_get(device.id)            # same device id
    assert moved_device.identifiers == {(DOMAIN, SERIAL)}
    assert moved_device.config_entry_id == new.entry_id
    assert moved_device.name_by_user == "Allarme casa"
    moved_entity = er.async_get(hass).async_get(entity.entity_id)     # same entity id
    assert moved_entity.platform == DOMAIN and moved_entity.config_entry_id == new.entry_id
    assert moved_entity.unique_id == entity.unique_id and moved_entity.device_id == device.id
    assert moved_entity.disabled_by is None

    storage = hass.config.path(".storage")
    with open(f"{storage}/{DOMAIN}.favorites") as f:
        favorites = json.load(f)
    assert favorites["key"] == f"{DOMAIN}.favorites"
    assert favorites["data"] == {new.entry_id: ["switch.x"], f"{new.entry_id}:area_colors": {"1": "#fff"}}
    with open(f"{storage}/lovelace.{DOMAIN}") as f:                     # the sidebar dashboard
        dashboard = json.load(f)
    assert dashboard["key"] == f"lovelace.{DOMAIN}"
    assert dashboard["data"]["config"]["strategy"]["type"] == "custom:inim-alarm"


async def test_add_integration_offers_the_move_first(hass: HomeAssistant):
    await _setup_old_world(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context = {"source": "user"})
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"][0] == "migrate"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "migrate"})
    assert result["type"] is FlowResultType.FORM and "Casa" in result["description_placeholders"]["panels"]
    with patch("custom_components.inim_alarm.async_setup_entry", return_value = True):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT and result["reason"] == "migrated"
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    assert not hass.config_entries.async_entries(OLD_DOMAIN)
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_MIGRATE) is None


async def test_old_services_call_the_new_ones(hass: HomeAssistant):
    calls = []
    hass.services.async_register(DOMAIN, "set_timer_schedule", lambda call: calls.append(dict(call.data)))
    async_alias_old_services(hass)
    await hass.services.async_call(OLD_DOMAIN, "set_timer_schedule", {"timer": 3}, blocking = True)
    assert calls == [{"timer": 3}]
