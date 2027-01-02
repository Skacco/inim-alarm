"""Sidebar pages: one for all the panels, or one of its own for a panel that asks for it."""
import pytest
from homeassistant.components import frontend
from homeassistant.config_entries import ConfigEntryState
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.inim_alarm import sidebar, websocket
from custom_components.inim_alarm.const import DOMAIN


@pytest.fixture
def pages(hass, monkeypatch):
    hass.config.components.add("frontend")
    hass.config.language = "it"
    hass.data[sidebar._STATE] = {"pages": {}, "dashboard": False, "static": True}
    nothing = {"panel": {}, "faults": [], "terminals": []}
    monkeypatch.setattr(websocket, "entities_for_entry", lambda hass, entry: nothing)

    def read():
        return {path: (panel.sidebar_title, panel.config["entry_id"], panel.require_admin)
                for path, panel in hass.data.get(frontend.DATA_PANELS, {}).items()}
    return read


def _entry(hass, entry_id, title, **options):
    entry = MockConfigEntry(domain = DOMAIN, entry_id = entry_id, title = title, options = options)
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.LOADED)
    return entry


async def test_one_page_for_all_the_panels(hass, pages):
    _entry(hass, "01AAAAAAAAAAAA", "Casa")
    _entry(hass, "01BBBBBBBBBBBB", "Ufficio")
    await sidebar.async_update_sidebar(hass)
    assert pages() == {"inim-alarm": ("Allarme", None, False)}


async def test_a_page_of_its_own(hass, pages):
    home = _entry(hass, "01AAAAAAAAAAAA", "Casa")
    office = _entry(hass, "01BBBBBBBBBBBB", "Ufficio", sidebar_separate = True, sidebar_admin_only = True)
    await sidebar.async_update_sidebar(hass)
    assert pages() == {
        "inim-alarm": ("Allarme", None, False),
        "inim-alarm-bbbbbbbb": ("Ufficio", office.entry_id, True),
    }
    assert sidebar.panel_path(home) == "inim-alarm" and sidebar.panel_path(office) == "inim-alarm-bbbbbbbb"

    hass.config_entries.async_update_entry(office, options = {"sidebar_separate": True, "sidebar_title": "Negozio"})
    await sidebar.async_update_sidebar(hass)
    assert pages()["inim-alarm-bbbbbbbb"] == ("Negozio", office.entry_id, False)

    # back to the common page; then unloaded, its page goes with it
    hass.config_entries.async_update_entry(office, options = {"sidebar_title": "Negozio"})
    await sidebar.async_update_sidebar(hass)
    assert list(pages()) == ["inim-alarm"]
    hass.config_entries.async_update_entry(office, options = {"sidebar_separate": True})
    await sidebar.async_update_sidebar(hass)
    await sidebar.async_update_sidebar(hass, unloading = office.entry_id)
    assert list(pages()) == ["inim-alarm"]


async def test_without_a_sidebar_page(hass, pages):
    hidden = _entry(hass, "01BBBBBBBBBBBB", "Ufficio", sidebar_panel = False, sidebar_separate = True)
    await sidebar.async_update_sidebar(hass)
    assert pages() == {} and not sidebar.is_separate(hidden)
