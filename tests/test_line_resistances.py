"""Zone line resistances: memory layout, parsing and line state.

Values from a Prime120 4.07 (Prime/STUDIO "Tempo reale" captures and reads):
Vol.garage on Centrale T01 read 3.54 kΩ, Fin.bagno PT on Espans. 06 T04 0.00 kΩ.
"""
from custom_components.inim_alarm.models.line_resistances import (
    BalanceType,
    LINE_SETTINGS_ADDRESS,
    LineSetting,
    LineState,
    expansion_resistances_address,
    line_settings_address,
    line_states,
    parse_line_setting,
    parse_resistances,
    resistance_reads,
    terminal_label,
    terminal_location,
)

THRESHOLDS = bytes([0x10, 0x38, 0x5B, 0x7D, 0xB4])   # 1.6 5.6 9.1 12.5 18.0 kΩ


def _setting(balance: int) -> LineSetting:
    return LineSetting(0, (1600, 5600, 9100, 12500, 18000), balance)


def test_addresses_match_the_capture():
    # thresholds of zone 0 read at 0x140704F8, right before the zone settings
    assert LINE_SETTINGS_ADDRESS == 0x140704F8
    assert line_settings_address(1) == 0x14070504
    # Fin.bagno PT, Espans. 06 T04: Prime/STUDIO read 0x0206_0000041C
    assert expansion_resistances_address(6) + 3 * 2 == 0x0206_0000041C


def test_terminal_locations_from_zone_ids():
    assert terminal_location(0) == (0, 1)
    assert terminal_label(0) == "Centrale T01"
    assert terminal_label(9) == "Centrale T10"
    assert terminal_label(10) == "Espans. 01 T01"
    assert terminal_label(38) == "Espans. 06 T04"      # Fin.bagno PT
    assert terminal_label(41) == "Espans. 07 T02"      # Fin.magazz.lavan
    assert terminal_location(510) is None              # radio zone


def test_one_read_per_device():
    reads = resistance_reads([0, 3, 15, 38, 39, 510])
    assert reads == {
        0: (0x10089E44, 8),                           # T01..T04
        2: (expansion_resistances_address(2), 10),
        6: (expansion_resistances_address(6), 10),
        -1: (0x0101_000004C4, 4),                     # 510: Tastiera 01 T01
    }


def test_parse_resistances():
    panel = bytes.fromhex("6201600100000000")      # 3.54 kΩ, 3.52 kΩ, 0, 0
    assert parse_resistances(0, panel) == {0: 3540, 1: 3520, 2: 0, 3: 0}
    exp6 = bytes.fromhex("0000941100000000" + "9411")   # T02 and T05 at 45.00
    assert parse_resistances(6, exp6) == {35: 0, 36: 45000, 37: 0, 38: 0, 39: 45000}


def test_parse_line_setting():
    setting = parse_line_setting(0, THRESHOLDS + bytes([3, 0x12, 0x12, 0x12, 0, 0, 0]))
    assert setting.thresholds_ohm == (1600, 5600, 9100, 12500, 18000)
    assert setting.balance == BalanceType.DOUBLE
    assert setting.balance_label == "Doppio bilanciamento"
    assert setting.thresholds_kohm == [1.6, 5.6, 9.1, 12.5, 18.0]


def test_unrecognised_record_is_refused():
    assert parse_line_setting(0, bytes(12)) is None                          # all zeros
    assert parse_line_setting(0, bytes([0xB4, 0x7D, 0x5B, 0x38, 0x10, 1]) + bytes(6)) is None
    assert parse_line_setting(0, THRESHOLDS + bytes([9]) + bytes(6)) is None  # unknown type
    assert parse_line_setting(0, THRESHOLDS) is None                         # short


def test_normally_closed():
    nc = _setting(BalanceType.NORMALLY_CLOSED)
    assert line_states(nc, 0) == (LineState.STANDBY, None)
    assert line_states(nc, 120) == (LineState.STANDBY, None)
    assert line_states(nc, 45000) == (LineState.OPEN, None)


def test_double_balancing():
    double = _setting(BalanceType.DOUBLE)
    assert line_states(double, 0) == (LineState.SHORT, None)
    assert line_states(double, 3540) == (LineState.STANDBY, None)    # Vol.garage at rest
    assert line_states(double, 6750) == (LineState.ALARM, None)      # Vol.soggiorno, someone walking
    assert line_states(double, 450000) == (LineState.CUT, None)


def test_double_zone():
    dz = _setting(BalanceType.DOUBLE_ZONE)
    assert line_states(dz, 10) == (LineState.STANDBY, LineState.STANDBY)   # Porta casetta
    assert line_states(dz, 3900) == (LineState.ALARM, LineState.STANDBY)
    assert line_states(dz, 6800) == (LineState.STANDBY, LineState.ALARM)
    assert line_states(dz, 10700) == (LineState.ALARM, LineState.ALARM)
    assert line_states(dz, 45000) == (LineState.TAMPER, LineState.TAMPER)


def test_double_zone_eol():
    eol = _setting(BalanceType.DOUBLE_ZONE_EOL)
    assert line_states(eol, 0) == (LineState.SHORT, LineState.SHORT)
    assert line_states(eol, 3840) == (LineState.STANDBY, LineState.STANDBY)   # Est.bici
    assert line_states(eol, 7800) == (LineState.ALARM, LineState.STANDBY)
    assert line_states(eol, 10700) == (LineState.STANDBY, LineState.ALARM)
    assert line_states(eol, 14600) == (LineState.ALARM, LineState.ALARM)
    assert line_states(eol, 45000) == (LineState.CUT, LineState.CUT)


def test_normally_open():
    no = _setting(BalanceType.NORMALLY_OPEN)
    assert line_states(no, 0) == (LineState.ALARM, None)
    assert line_states(no, 450000) == (LineState.STANDBY, None)


# ── Adapter: one config read, then one resistance read per device ──────────
import asyncio
from types import SimpleNamespace

from homeassistant.config_entries import ConfigEntryState

from custom_components.inim_alarm.adapters import native_adapter as na
from custom_components.inim_alarm.models.zones import UnifiedZone

import inim.prime.native.operations.terminals.get_terminal_resistances as gtr
from .test_first_setup import HOST, SERIAL, _FakeNativeClient


def _record(balance: int) -> bytes:
    return THRESHOLDS + bytes([balance, 0x12, 0x12, 0x12, 0, 0, 0])


def _panel_client():
    # zones 0 (Vol.garage, double), 15 + 1020 (Porta casetta / Cancello campo),
    # 38 (Fin.bagno PT, NC); terminals 1..37 programmed as NC
    records = bytearray()
    for terminal_id in range(0, 39):
        balance = {0: 3, 15: 4}.get(terminal_id, 1)
        records += _record(balance)
    exp2 = bytes.fromhex("0100" "0000" "9411" "0000" "9411")     # Porta casetta 0.01
    exp6 = bytes.fromhex("0000" "9411" "0000" "0000" "9411")     # Fin.bagno PT 0.00
    memory = {
        LINE_SETTINGS_ADDRESS: bytes(records),
        0x10089E44: bytes.fromhex("6201"),
        expansion_resistances_address(2): exp2,
        expansion_resistances_address(6): exp6,
    }
    reads = []

    async def read_memory(address, length):
        reads.append((address, length))
        for start, data in memory.items():
            if start <= address < start + len(data):
                chunk = data[address - start:address - start + length]
                return chunk + bytes(length - len(chunk))
        return bytes(length)

    client = SimpleNamespace(
        _lock = asyncio.Lock(),
        _protocol = SimpleNamespace(read_memory = read_memory),
        is_connected = True,
    )
    return client, reads


async def _settle(hass):
    """The first reads after setup run in the background (the polling never ends: no waiting for all)."""
    for _ in range(40):
        await asyncio.sleep(0.02)
        await hass.async_block_till_done()


def _zone(zone_id, terminal_id, label):
    return UnifiedZone(zone_id, terminal_id, label, None, None, None, None)


async def test_adapter_reads_lines(monkeypatch):
    async def _no_sleep(_):
        return None
    monkeypatch.setattr(na, "_sleep", _no_sleep)
    monkeypatch.setattr(gtr, "_sleep", _no_sleep)
    client, reads = _panel_client()
    adapter = na.NativeAdapter(client)
    adapter._zones = {
        0: _zone(0, 0, "Vol.garage"),
        15: _zone(15, 15, "Porta casetta"),
        1020: _zone(1020, 15, "Cancello campo"),
        38: _zone(38, 38, "Fin.bagno PT"),
        510: _zone(510, 510, "Basculante"),          # radio: no line
    }
    lines = await adapter.update_line_resistances()

    assert set(lines) == {0, 15, 38}
    assert lines[0].ohm == 3540
    assert lines[0].states == (LineState.STANDBY, None)
    assert lines[15].zone_ids == (15, 1020)
    assert lines[15].states == (LineState.STANDBY, LineState.STANDBY)
    assert lines[38].ohm == 0 and lines[38].states == (LineState.STANDBY, None)

    # second poll: the settings are not read again, one read per device
    reads.clear()
    await adapter.update_line_resistances()
    assert reads == [
        (0x10089E44, 2),
        (expansion_resistances_address(2), 10),
        (expansion_resistances_address(6), 10),
    ]


async def test_unknown_layout_creates_nothing(hass):
    """Enabled on a panel whose memory has no recognisable records: the entry
    loads, no Terminali sensor is created."""
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    from homeassistant.helpers import entity_registry as er
    from custom_components.inim_alarm import native_handoff
    from custom_components.inim_alarm.const import DOMAIN

    client = _FakeNativeClient()
    native_handoff.keep(HOST, 6004, client)
    entry = MockConfigEntry(
        domain = DOMAIN, version = 2, minor_version = 0, unique_id = SERIAL,
        data = {
            "serial_number": SERIAL, "host": HOST,
            "native": {"port": 6004, "password": "x", "use_outer_frame": False, "pin": None},
        },
        options = {"scan_intervals": {"zones": 500, "partitions": 500, "line_resistances": 500}},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await _settle(hass)

    assert entry.state is ConfigEntryState.LOADED
    assert not entry.runtime_data.gateway.line_resistances
    assert not [e for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id) if "_line_" in e.unique_id]
    await hass.config_entries.async_unload(entry.entry_id)
    await _settle(hass)


async def test_sensors_created_on_terminali(hass):
    """Enabled on a recognised panel: one kΩ sensor and one diagnostic
    configuration sensor per wired terminal, on the Terminali device; turned
    off again, they are removed with the device."""
    from homeassistant.helpers import device_registry as dr, entity_registry as er
    from inim.prime.native.models.terminals import TerminalStatus, TerminalType
    from inim.prime.native.models.zones import DoubleZone, SingleZone, ZoneSetting
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    from custom_components.inim_alarm import native_handoff
    from custom_components.inim_alarm.const import DOMAIN

    fake, _ = _panel_client()
    setting = ZoneSetting(bytes(11), frozenset({0}))

    class _Client(_FakeNativeClient):
        def __init__(self):
            super().__init__()
            self._protocol.read_memory = fake._protocol.read_memory

        async def update_zone_terminals(self):
            single = TerminalStatus(bytes([0, 1]) + bytes(14), TerminalType.SINGLE_ZONE)
            double = TerminalStatus(bytes([3, 1, 0, 1]) + bytes(12), TerminalType.DOUBLE_ZONE)
            return {
                0: SingleZone.decode(0, single, 0, "Vol.garage", setting),
                15: DoubleZone.decode(15, double, 15, "Porta casetta", setting, 1020, "Cancello campo", setting),
                38: SingleZone.decode(38, single, 38, "Fin.bagno PT", setting),
            }

    async def _setup(interval):
        native_handoff.keep(HOST, 6004, _Client())
        entry = MockConfigEntry(
            domain = DOMAIN, version = 2, minor_version = 0, unique_id = SERIAL,
            entry_id = "lines",
            data = {
                "serial_number": SERIAL, "host": HOST,
                "native": {"port": 6004, "password": "x", "use_outer_frame": False, "pin": None},
            },
            options = {"scan_intervals": {"zones": 500, "partitions": 500, "line_resistances": interval}},
        )
        entry.add_to_hass(hass)
        await hass.config_entries.async_setup(entry.entry_id)
        await _settle(hass)
        return entry

    entry = await _setup(5000)
    assert entry.state is ConfigEntryState.LOADED
    ent = er.async_get(hass)
    garage = ent.async_get_entity_id("sensor", DOMAIN, f"{SERIAL}_line_0")
    casetta = ent.async_get_entity_id("sensor", DOMAIN, f"{SERIAL}_line_15")
    config = ent.async_get_entity_id("sensor", DOMAIN, f"{SERIAL}_line_15_config")
    assert garage and casetta and config

    state = hass.states.get(garage)
    assert float(state.state) == 3.54
    assert state.attributes["unit_of_measurement"] == "kΩ"
    assert state.attributes["stato"] == "riposo"
    assert state.attributes["terminale"] == "Centrale T01"
    assert state.attributes["soglie_kohm"] == [1.6, 5.6, 9.1, 12.5, 18.0]

    state = hass.states.get(casetta)
    assert state.name.endswith("Porta casetta / Cancello campo")
    assert state.attributes["zona_2"] == "Cancello campo"
    assert state.attributes["stato_zona_2"] == "riposo"

    state = hass.states.get(config)
    assert state.state == "Zona doppia"
    assert state.attributes["terminale"] == "Espans. 02 T01"
    assert ent.async_get(config).entity_category == "diagnostic"

    # the dashboard strategies find every part by unique id
    from custom_components.inim_alarm.websocket import entities_for_entry
    found = entities_for_entry(hass, entry)
    assert [z["zone_id"] for z in found["zones"]] == [] or found["zones"][0]["state"].startswith("binary_sensor.")
    assert found["terminals"] == [
        {"terminal_id": 0, "resistance": garage, "configuration": ent.async_get_entity_id("sensor", DOMAIN, f"{SERIAL}_line_0_config"),
         "pos": ["centrale", 1, 1, False]},
        {"terminal_id": 15, "resistance": casetta, "configuration": config, "pos": ["espansione", 2, 1, False]},
        {"terminal_id": 38, "resistance": ent.async_get_entity_id("sensor", DOMAIN, f"{SERIAL}_line_38"),
         "configuration": ent.async_get_entity_id("sensor", DOMAIN, f"{SERIAL}_line_38_config"), "pos": ["espansione", 6, 4, False]},
    ]
    assert hass.states.get(garage).attributes["aperto"] is False

    device = dr.async_get(hass).async_get_device_by_identifier((DOMAIN, f"{SERIAL}_terminals"), config_entry_id = entry.entry_id)
    assert device is not None and device.name == "Terminali"

    # turned off: sensors and device go away
    await hass.config_entries.async_unload(entry.entry_id)
    await _settle(hass)
    hass.config_entries.async_update_entry(
        entry, options = {"scan_intervals": {"zones": 500, "partitions": 500, "line_resistances": 0}},
    )
    native_handoff.keep(HOST, 6004, _Client())
    await hass.config_entries.async_setup(entry.entry_id)
    await _settle(hass)
    assert ent.async_get_entity_id("sensor", DOMAIN, f"{SERIAL}_line_0") is None
    assert dr.async_get(hass).async_get_device_by_identifier((DOMAIN, f"{SERIAL}_terminals"), config_entry_id = entry.entry_id) is None
    await hass.config_entries.async_unload(entry.entry_id)
    await _settle(hass)


async def test_options_form_refuses_a_too_short_interval(hass):
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    from custom_components.inim_alarm.const import DOMAIN

    entry = MockConfigEntry(
        domain = DOMAIN, version = 2, minor_version = 2, unique_id = SERIAL,
        data = {
            "serial_number": SERIAL, "host": HOST,
            "native": {"port": 6004, "password": "x", "use_outer_frame": False, "pin": None},
        },
        options = {"scan_intervals": {"zones": 500, "partitions": 500}},
    )
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "scan"})
    assert result["step_id"] == "scan"
    fields = {str(k): k.default() for k in result["data_schema"].schema}
    assert fields["line_resistances"] == 0                  # off by default

    base = {"zones": 500, "partitions": 500, "outputs": 500,
            "scenarios": 2000, "system_faults": 10000, "panel_log_events": 10000}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**base, "line_resistances": 2000},
    )
    assert result["errors"] == {"line_resistances": "line_resistances_too_low"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**base, "line_resistances": 30000},
    )
    assert result["type"] == "menu"          # accepted, back to the menu
    hass.config_entries.options.async_abort(result["flow_id"])


def test_open_line_at_full_scale():
    from custom_components.inim_alarm.models.line_resistances import TerminalLine
    nc = _setting(BalanceType.NORMALLY_CLOSED)
    assert TerminalLine(6, nc, (6,), 450000).is_open        # panel full scale
    assert TerminalLine(39, nc, (39,), 45000).is_open       # expansion full scale
    assert TerminalLine(29, nc, (29,), 40380).is_open       # Esp.05 / 07 full scale
    assert not TerminalLine(0, nc, (0,), 18000).is_open
    assert not TerminalLine(0, nc, (0,), None).is_open


def test_normally_closed_pulse_detectors_are_always_at_rest():
    """Prime/STUDIO (ModificaColorazioneFasceSoglie): every band green."""
    from dataclasses import replace
    from custom_components.inim_alarm.adapters import native_adapter
    from custom_components.inim_alarm.models.line_resistances import TerminalLine

    assert native_adapter.TerminalLine is TerminalLine
    thresholds = (1600, 5600, 9100, 12500, 18000)
    for detector, state in ((0x40, LineState.STANDBY), (0x80, LineState.STANDBY), (0, LineState.OPEN)):
        line = replace(TerminalLine(0, LineSetting(0, thresholds, 1, detector), (0,)), ohm = 450000)
        assert line.states == (state, None) and line.is_open
