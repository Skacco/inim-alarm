"""Every entity and action on simulated SmartLivings of several models and firmware."""
import asyncio
import logging
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from inim.smartliving import InvalidPinError, SmartLivingCommandError, SmartLivingConnectionError
from inim.smartliving.protocol import Protocol
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.inim_alarm.adapters.smartliving_adapter import PROGRAMMING_RETRY
from custom_components.inim_alarm.const import DOMAIN
from custom_components.inim_alarm.panel_export import build_panel_txt, read_programming

from .smartliving_memory import SERIAL, MemoryPanel

PANELS = [
    ("SmartLiving 1050", "6.09", "6.0", True), ("SmartLiving 1050", "6.08", "6.0", False),
    ("SmartLiving 10100", "6.07", "6.0", True), ("SmartLiving 1050", "5.11", "5.1", True),
    ("SmartLiving 515", "6.07", "6.0", True), ("SmartLiving 505", "5.10", "5.1", True),
    ("SmartLiving 10100", "5.02", "5.0", True), ("SmartLiving 1050", "3.05", "3.0", True),
    ("SmartLiving 515", "2.10", "2.1", True), ("SmartLiving 1050", "1.02", "1.0", True),
]


def patched(panel):
    async def _exchange(self, request, answer_length):
        return await panel.exchange(self, request, answer_length)
    return patch.object(Protocol, "_exchange", _exchange)


async def setup(hass, panel, smartlan_g=True):
    conf = {"port": 5004, "password": "secret" if smartlan_g else "", "pin": "123456"}
    if smartlan_g:
        conf |= {"username": "admin", "encrypted": True}
    entry = MockConfigEntry(
        domain=DOMAIN, version=2, minor_version=0, unique_id=SERIAL,
        data={"serial_number": SERIAL, "host": "192.0.2.20", "smartliving": conf},
        options={"scan_intervals": {"zones": 60000, "partitions": 60000, "line_resistances": 60000}, "alarm_panel": {"arm_away": 0, "arm_night": 1}},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.mark.parametrize(("model", "firmware", "family", "g"), PANELS)
async def test_everything(hass: HomeAssistant, hass_ws_client, caplog, model, firmware, family, g):
    caplog.set_level(logging.WARNING)
    panel = MemoryPanel(model, firmware, family, g)
    real_sleep = asyncio.sleep

    async def no_wait(_seconds):
        await real_sleep(0)
    assert await async_setup_component(hass, "websocket_api", {})
    with patched(panel), patch("asyncio.sleep", no_wait):
        entry = await setup(hass, panel, g)
        registry = er.async_get(hass)
        entities = er.async_entries_for_config_entry(registry, entry.entry_id)
        count = {}
        for e in entities:
            count[e.domain] = count.get(e.domain, 0) + 1
        live = [e for e in entities if e.disabled_by is None and hass.states.get(e.entity_id) is not None]
        assert [e.entity_id for e in live if hass.states.get(e.entity_id).state == "unavailable"] == []
        assert count["event"] == 1 and count["alarm_control_panel"] == 1
        writable = {k: any(e.domain == "switch" and k in e.unique_id for e in live) for k in ("code_", "key_", "timer")}
        assert writable == dict.fromkeys(writable, True)
        assert count.get("climate", 0) == (1 if family >= "3.0" else 0)
        errors = []

        async def call(domain, service, data):
            try:
                await hass.services.async_call(domain, service, data, blocking=True)
            except Exception as err:  # noqa: BLE001
                errors.append((domain, service, data, f"{type(err).__name__}: {err}"))
        for e in entities:
            if e.disabled_by is not None or hass.states.get(e.entity_id) is None or "suspend" in e.unique_id or "link" in e.unique_id:
                continue
            t = {"entity_id": e.entity_id}
            if e.domain in ("switch", "light"):
                for s in ("turn_on", "turn_off", "turn_on"):
                    await call(e.domain, s, t)
                    want = "on" if s == "turn_on" else "off"
                    if ("code_" in e.unique_id or "key_" in e.unique_id or "timer" in e.unique_id) and hass.states.get(e.entity_id).state != want:
                        errors.append((e.entity_id, s, hass.states.get(e.entity_id).state))
            elif e.domain == "button":
                await call("button", "press", t)
            elif e.domain == "climate":
                for s, d in (("set_temperature", {"temperature": 22.5}), ("set_hvac_mode", {"hvac_mode": "cool"}),
                             ("set_hvac_mode", {"hvac_mode": "off"}), ("turn_on", {}), ("set_preset_mode", {"preset_mode": "weekly"})):
                    await call("climate", s, t | d)
                await call(DOMAIN, "set_thermostat_program", t | {"program": "sunday", "temperature": 19})
                await call(DOMAIN, "set_thermostat_program", t | {"program": "daily", "hours": {"7": 21}})
                await call(DOMAIN, "set_thermostat_settings", t | {"season": "winter", "manual_temperature": 20})
                a = hass.states.get(e.entity_id).attributes
                if a["weekly_program"]["sunday"][0] != 19 or a["daily_program"][7] != 21 or a["manual_temperature"] != 20:
                    errors.append(("climate attributes", dict(a)))
            elif e.domain == "alarm_control_panel":
                for s in ("alarm_arm_away", "alarm_arm_night", "alarm_disarm"):
                    await call(e.domain, s, t)
            elif e.domain == "select":
                await call("select", "select_option", t | {"option": hass.states.get(e.entity_id).attributes["options"][0]})
        schedule = (
            {"timer": 1, "days": ["lun", "dom"], "slots": ["06:00-07:00"], "exceptions": ["24/12-06/01"]},
            {"timer": 1, "days": ["mar"], "slots": ["-06:00"]})
        for data in schedule:
            await call(DOMAIN, "set_timer_schedule", data)
        await hass.async_block_till_done()
        timer = next(s.attributes for s in hass.states.async_all() if "schedule" in s.attributes)
        assert timer["schedule"][0] == [["06:00", "07:00"]]
        assert timer["exceptions"][0]["from"] == "24/12"
        assert errors == []
        # every configuration read is one of SmartLeague's tables (0x3000F.. bank 0 low: live data)
        assert [x for x in panel.unknown if x.startswith("00:ff") or x.startswith("00:01")] in ([], ["00:012000+7"] * panel.unknown.count("00:012000+7"))
        logs = [r.getMessage() for r in caplog.records
                if r.levelno >= logging.WARNING and r.name.startswith(("custom_components", "inim"))
                and "has not been tested" not in r.getMessage()]
        assert logs == []
        # every page of the sidebar panel
        client = await hass_ws_client(hass)
        for n, kind in enumerate(("dashboard_entities", "peripherals", "programming", "refresh_status", "icons", "last_user"), 1):
            message = {"id": n, "type": f"{DOMAIN}/{kind}"} | ({} if kind == "dashboard_entities" else {"entry_id": entry.entry_id})
            await client.send_json(message)
            answer = await client.receive_json()
            assert answer.get("success"), (kind, answer.get("error"))
        programming = await read_programming(entry)
        assert programming["scenarios"] and all(x["modes"] for x in programming["scenarios"].values())
        area = programming["areas"][1]
        assert (area["exit"], area["entry"], area["warning"], area["patrol"], area["autoreset"]) == ("30 s", "40 s", 3, 5, True)
        assert (area["entry2"] is None) == (family < "3.0")
        assert set(programming["zones"]) >= {1, 2, 3} and set(programming["outputs"]) >= {4, 5}
        # terminal 3 is double: its second zone is terminal + the panel's terminals
        assert 3 + {"505": 10, "515": 20, "1050": 50, "10100": 100}[model.split()[-1]] in programming["zones"]
        assert programming["keypads"][1] == [1, 2, 3] and programming["keypad_details"][1]["keys"]
        assert programming["readers"][0]["areas"] == [1, 2]
        assert [x["number"] for x in programming["phonebook"] if x["number"]] == ["0410000000"]
        assert programming["output_events"][4] == [{"event": "Allarme zona (Porta)", "when": "attivazione"}]
        assert programming["phone_events"] == {1: ["Allarme zona: Porta", "Al ripristino - Allarme zona: Porta"]}
        assert [x["formula"] for x in programming.get("prog_events", [])] == (["NOT [Allarme zona (Porta)]"] if family >= "4.0" else [])
        assert [c["name"] for c in programming["codes"]] == ["MARIO", "ANNA"] and "PIN" not in str(programming)
        assert (programming["zones"][1]["balance"], programming["zones"][1]["thresholds"][4]) == ("Normalmente chiuso", 18.0)
        if family >= "4.0":
            assert [(x["name"], x["events"]["LED verde"]) for x in programming["sirens"]] == [("Sir uno", ["Allarme zona (Porta)"])]
        line = next(s for s in hass.states.async_all() if s.attributes.get("terminale") == "Centrale T01" and "stato" in s.attributes)
        assert (line.state, line.attributes["stato"], line.attributes["unit_of_measurement"]) == ("4.25", "riposo", "kΩ")
        double = next(s for s in hass.states.async_all() if s.attributes.get("stato_zona_2"))
        assert (double.attributes["stato"], double.attributes["stato_zona_2"]) == ("allarme", "riposo")
        text = await build_panel_txt(hass, entry)
        for want in ("30 s", "0410000000", "Allarme zona: Porta", "MARIO", "TASTIERE", "Modello", "eccezione 24/12-06/01"):
            assert want in text, want
        assert "123456" not in text and "secret" not in text
        assert [x for x in panel.unknown if x.startswith("00:ff") or x.startswith("00:01")] in ([], ["00:012000+7"] * panel.unknown.count("00:012000+7"))
        await hass.config_entries.async_unload(entry.entry_id)


def code_switches(hass, entry):
    return sorted(e.unique_id for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
                  if e.domain == "switch" and ("code_" in e.unique_id or "key_" in e.unique_id))


async def test_a_failed_read_keeps_the_codes(hass: HomeAssistant):
    """Codes not read at a restart: the entities stay, and come back by themselves."""
    panel = MemoryPanel("SmartLiving 1050", "6.09", "6.0", True)
    with patched(panel):
        entry = await setup(hass, panel)
        before = code_switches(hass, entry)
        assert len(before) >= 4
        with patch("inim.smartliving.Client.read_codes", side_effect=SmartLivingConnectionError("down")):
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done()
            assert code_switches(hass, entry) == before
        timers = entry.runtime_data.coordinators.timers
        adapter = timers.gateway.smartliving_adapter if hasattr(timers.gateway, "smartliving_adapter") else timers.gateway._smartliving
        assert not adapter.codes_read
        adapter._programming_at -= PROGRAMMING_RETRY + 1
        await timers.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get("switch.codici_mario").state == "on"
        await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("error", [
    SmartLivingConnectionError("down"), SmartLivingCommandError("refused"), InvalidPinError("PIN refused"),
])
async def test_a_failed_command_says_why(hass: HomeAssistant, error):
    """No raw library error: Home Assistant shows a HomeAssistantError."""
    panel = MemoryPanel("SmartLiving 1050", "6.09", "6.0", True)
    names = ("set_timer_enabled", "set_zone_excluded", "set_output",
             "activate_scenario", "set_areas", "reset_alarm_memory")
    with patched(panel):
        entry = await setup(hass, panel)
        patches = [patch(f"inim.smartliving.Client.{n}", side_effect=error) for n in names]
        for x in patches:
            x.start()
        wrong = []
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
            state = hass.states.get(e.entity_id)
            if state is None or "link" in e.unique_id or e.domain not in ("switch", "button", "select", "alarm_control_panel"):
                continue
            service, data = {"switch": ("turn_on", {}), "button": ("press", {}), "alarm_control_panel": ("alarm_arm_away", {}),
                             "select": ("select_option", {"option": (state.attributes.get("options") or [""])[-1]})}[e.domain]
            try:
                await hass.services.async_call(e.domain, service, {"entity_id": e.entity_id} | data, blocking=True)
            except HomeAssistantError:
                pass
            except Exception as err:  # noqa: BLE001
                wrong.append((e.entity_id, repr(err)))
        for x in patches:
            x.stop()
        assert wrong == []
        await hass.config_entries.async_unload(entry.entry_id)
