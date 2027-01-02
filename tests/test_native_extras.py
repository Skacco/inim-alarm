"""Native scenarios, system faults and event log, on answers of a real Prime."""
import asyncio
from types import SimpleNamespace

from custom_components.inim_alarm.adapters import native_adapter as na
from inim.prime.native import extras
from custom_components.inim_alarm.gateway import InimPrimeGateway
from custom_components.inim_alarm.models.system_faults import UnifiedSystemFault

from . import native_prime_data as d

LOG_ADDRESS = 0xA1D0
NEXT_INDEX = 0x0A2F


def _fake_client(active=d.SCENARIOS_ACTIVE_SPENTO, status=d.SYSTEM_STATUS_OK):
    records_start = LOG_ADDRESS + (NEXT_INDEX - len(d.RECORDS) // 14) * 14
    memory = {
        0x1A002400: d.LABEL_POINTERS,
        0x14030D20: d.AREA_LABELS,
        0x1403AFA0: d.KEYPAD_LABELS,
        0x1403D8E0: d.SCENARIO_LABELS,
        0x14038CA0: d.USER_LABELS,
        0x1A03786C: d.EVENT_TYPES,
        0x14595644: d.EVENT_TEXTS,
        records_start: d.RECORDS,
    }
    commands = []

    async def read_memory(address, length):
        for start, data in memory.items():
            if start <= address < start + len(data):
                chunk = data[address - start:address - start + length]
                return chunk + bytes(length - len(chunk))
            if address < start < address + length:   # a read ending inside a table
                chunk = data[:address + length - start]
                return bytes(start - address) + chunk + bytes(length - (start - address) - len(chunk))
        return bytes(length)

    async def exchange_payload(payload, operation, response_payload_length):
        op = int.from_bytes(payload[:4], "little")
        commands.append(payload)
        if op == 5:
            return d.SCENARIOS_PROGRAMMED if payload[-1] == 1 else active
        return {13: status, 18: d.LOG_INFO, 31: d.LOG_TABLES}.get(op, bytes(response_payload_length))

    client = SimpleNamespace(
        _lock = asyncio.Lock(),
        _protocol = SimpleNamespace(read_memory = read_memory, exchange_payload = exchange_payload),
        is_connected = True, panel_info = None,
    )
    return client, commands


def test_scenario_masks():
    assert extras.parse_scenario_mask(d.SCENARIOS_PROGRAMMED) == frozenset(range(12))
    assert extras.parse_scenario_mask(d.SCENARIOS_ACTIVE_SPENTO) == {0}
    assert extras.parse_scenario_mask(d.SCENARIOS_ACTIVE_ACCESO_GIORNO) == {2}


def test_system_status():
    assert extras.parse_system_status(d.SYSTEM_STATUS_OK) == (0, 13.6)
    assert extras.parse_system_status(d.SYSTEM_STATUS_NO_PHONE_LINE)[0] == 0x10


def test_activation_payloads_match_the_app():
    # as captured, with the master PIN in place of the user code
    assert extras.scenario_prepare_payload(2) == bytes.fromhex("3c000000") + bytes(16) + b"\x02\x01" + b"\x74" + bytes(5)
    assert extras.scenario_activate_payload(2) == bytes.fromhex("3b0000000200") + b"\x74" + bytes(5)


async def test_scenarios_names_and_active():
    client, _ = _fake_client(active = d.SCENARIOS_ACTIVE_ACCESO_GIORNO)
    gateway = InimPrimeGateway(native = na.NativeAdapter(client))

    scenarios = await gateway.update_scenarios()

    assert len(scenarios) == 12
    assert scenarios[0].label == "Spento" and scenarios[2].label == "Acceso giorno"
    assert [s.scenario_id for s in scenarios.values() if s.active] == [2]


async def test_activate_scenario_sends_both_commands():
    client, commands = _fake_client()
    gateway = InimPrimeGateway(native = na.NativeAdapter(client))

    await gateway.activate_scenario(2)

    assert [int.from_bytes(c[:4], "little") for c in commands] == [60, 59]


async def test_system_faults():
    client, _ = _fake_client(status = d.SYSTEM_STATUS_NO_PHONE_LINE)
    gateway = InimPrimeGateway(native = na.NativeAdapter(client))

    faults = await gateway.update_system_faults()

    assert faults.faults == {UnifiedSystemFault.NO_TELEPHONE_LINE}
    assert faults.supply_voltage == 13.6


async def test_log_events_read_like_primelan():
    client, _ = _fake_client()
    gateway = InimPrimeGateway(native = na.NativeAdapter(client))

    events = await gateway.get_log_events(6)

    assert [(e.type, e.agent, e.location) for e in events] == [
        ("Disins. area     - Vol. Interrato", "Da remoto", "Home Assistant"),
        ("ScenarioAttivato", None, "Spento"),
        ("Fine Disins. area     - Vol. Interrato", "Da remoto", "Mario"),
        ("MancanzaLineaTel", None, None),
        ("Fine MancanzaLineaTel", None, None),
        ("Codice valido", "TAST. GARAGE", "Mario"),
    ]
    assert events[0].timestamp.isoformat() == "2026-11-26T13:07:23"
    assert events[-1].id == NEXT_INDEX - 1


async def test_log_pages_go_back_in_time():
    client, _ = _fake_client()
    gateway = InimPrimeGateway(native = na.NativeAdapter(client))
    newest = (await gateway.get_log_events(6))[::-1]

    first = await gateway.get_log_page(0, 4)
    second = await gateway.get_log_page(first.next_offset, 2)
    beyond = await gateway.get_log_page(100_000, 50)

    assert first.events == newest[:4] and first.next_offset == 4
    assert second.events == newest[4:] and second.next_offset == 6
    assert beyond.events == [] and beyond.next_offset is None


async def test_log_pages_from_primelan():
    from custom_components.inim_alarm.adapters.primelan_adapter import PrimelanAdapter
    log = [SimpleNamespace(id = i, timestamp = i, type = str(i), agent = None, location = None, value = None) for i in range(7)]

    async def get_log_events(limit):
        return log[-limit:]
    adapter = PrimelanAdapter.__new__(PrimelanAdapter)
    adapter._client = SimpleNamespace(get_log_events = get_log_events)
    pages = [await adapter.get_log_page(offset, 3) for offset in (0, 3, 6)]
    assert [[e.id for e in page.events] for page in pages] == [[6, 5, 4], [3, 2, 1], [0]]
    assert [page.next_offset for page in pages] == [3, 6, None]


def test_quick_arming_at_a_keypad_has_no_user():
    from types import SimpleNamespace as NS
    types = extras.parse_event_types(d.EVENT_TYPES, d.EVENT_TEXTS)
    event_type, _ = extras.find_event_type(types, 0x1C50)       # Area ins. parz.
    record = extras.parse_record(0, bytes.fromhex("cddd6a32080000c0501cff870200"))
    assert extras.record_user(event_type, record) == extras.NO_USER
    assert extras.record_source(event_type, record) == 2         # TAST. NOTTE, not remote


def test_a_log_read_in_another_form_does_not_replay_old_events():
    from datetime import datetime
    from custom_components.inim_alarm.helpers.panel_log_events import filter_new_log_events
    from custom_components.inim_alarm.models.log_events import UnifiedLogEvent as E

    def ev(minute, location):
        return E(1, datetime(2026, 11, 26, 15, minute), "t", None, location, None)

    last = [ev(0, None), ev(7, None)]                  # as PrimeLAN wrote them
    current = [ev(0, "Home Assistant"), ev(7, "Home Assistant"), ev(9, "Home Assistant")]
    assert [e.timestamp.minute for e in filter_new_log_events(last, current)] == [9]


async def test_old_primelan_defaults_move_to_the_native_ones(hass):
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    from custom_components.inim_alarm import async_migrate_entry

    entry = MockConfigEntry(
        domain = "inim_alarm", version = 2, minor_version = 0,
        data = {"serial_number": "1", "host": "h", "native": {"port": 6004}, "primelan": {"api_key": "k"}},
        options = {"scan_intervals": {
            "gsm": 60000.0, "system_faults": 60000.0, "panel_log_events": 30000.0, "scenarios": 10000.0,
        }},
    )
    entry.add_to_hass(hass)

    assert await async_migrate_entry(hass, entry)

    assert entry.minor_version == 3
    assert "primelan" not in entry.data            # 2.3: Native only
    assert entry.data["primelan_unused"] == {"api_key": "k"}
    assert entry.options["scan_intervals"] == {
        "gsm": 60000.0,                 # still PrimeLAN
        "system_faults": 10000,         # old default -> Native default
        "panel_log_events": 30000.0,    # chosen by the user: kept
        "scenarios": 2000,
    }


def test_scan_form_minimum_and_typos_in_seconds():
    from custom_components.inim_alarm.flow.models import ConfigOptions
    from custom_components.inim_alarm.flow.schemas import build_scan_intervals_schema

    options = ConfigOptions()
    options.system_faults_scan_interval = 60       # seconds typed as ms
    options.panel_log_events_scan_interval = 10000
    fields = build_scan_intervals_schema(
        has_native = True, has_primelan = True, current_options = options, as_section = False,
    )
    by_name = {str(k): (k.default(), v.config["min"]) for k, v in fields.items()}
    assert by_name["system_faults"] == (10000, 1000)
    assert by_name["panel_log_events"] == (10000, 1000)
    assert by_name["zones"][1] == 1



def _mask(*ids):
    raw = bytearray(d.SCENARIOS_ACTIVE_SPENTO)
    raw[20:27] = sum(1 << i for i in ids).to_bytes(7, "little")
    return bytes(raw)


def _gateway(mask):
    client, _ = _fake_client(active = mask)
    return client, InimPrimeGateway(native = na.NativeAdapter(client))


async def test_a_scenario_activated_here_stays_the_current_one():
    # The panel marks every scenario whose areas match: INS.TOTALE (1) leaves
    # INS.SENZA TAPP (8) and the smaller ones active too, and logs them all.
    from custom_components.inim_alarm.models.scenarios import current_scenario
    _, gateway = _gateway(_mask(1, 2, 3, 4, 5, 6, 7, 8))
    await gateway.activate_scenario(1)
    scenarios = await gateway.update_scenarios()
    assert current_scenario(scenarios, [8]).scenario_id == 1


async def test_another_activation_drops_the_one_from_here():
    from custom_components.inim_alarm.models.scenarios import current_scenario
    client, gateway = _gateway(_mask(2, 3, 8))
    await gateway.activate_scenario(8)
    await gateway.update_scenarios()
    # from the keypad: INS.TOTALE turns active as well
    async def exchange(payload, operation, response_payload_length):
        if int.from_bytes(payload[:4], "little") == 5:
            return d.SCENARIOS_PROGRAMMED if payload[-1] == 1 else _mask(1, 2, 3, 8)
        return bytes(response_payload_length)
    client._protocol.exchange_payload = exchange
    scenarios = await gateway.update_scenarios()
    assert current_scenario(scenarios, [1, 8]).scenario_id == 1


async def test_without_a_command_the_strongest_mode_wins():
    from custom_components.inim_alarm.models.scenarios import current_scenario, scenario_preference
    preference = scenario_preference({"disarm": 0, "arm_home": 8, "arm_away": 1})
    assert preference == [1, 8]
    _, gateway = _gateway(_mask(1, 2, 3, 8))
    assert current_scenario(await gateway.update_scenarios(), preference).scenario_id == 1
    _, gateway = _gateway(_mask(2, 3, 8))
    assert current_scenario(await gateway.update_scenarios(), preference).scenario_id == 8
    _, gateway = _gateway(_mask(2, 3))
    assert current_scenario(await gateway.update_scenarios(), preference).scenario_id == 2


async def test_native_and_primelan_become_native_only(hass):
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    from homeassistant.helpers import issue_registry as ir
    from custom_components.inim_alarm import async_migrate_entry

    both = MockConfigEntry(
        domain = "inim_alarm", version = 2, minor_version = 2, title = "Casa",
        data = {"serial_number": "1", "host": "h", "native": {"port": 6004}, "primelan": {"api_key": "k"}},
        options = {"show_hidden_outputs": False, "output_user": 0},
    )
    only = MockConfigEntry(
        domain = "inim_alarm", version = 2, minor_version = 2,
        data = {"serial_number": "2", "host": "h", "primelan": {"api_key": "k"}}, options = {},
    )
    for entry in (both, only):
        entry.add_to_hass(hass)
        assert await async_migrate_entry(hass, entry)
        assert entry.minor_version == 3

    assert "primelan" not in both.data and both.data["native"] == {"port": 6004}
    assert both.data["primelan_unused"] == {"api_key": "k"}      # kept aside
    assert both.options == {"output_user": 0}
    assert ir.async_get(hass).async_get_issue("inim_alarm", f"primelan_dropped_{both.entry_id}")
    assert only.data["primelan"] == {"api_key": "k"}        # PrimeLAN only: untouched
    assert ir.async_get(hass).async_get_issue("inim_alarm", f"primelan_dropped_{only.entry_id}") is None


async def _search(search, page):
    async def read(offset, count):
        return [e.timestamp for e in (await page(offset, count)).events]
    return await search(read)


async def test_log_times_match_the_events():
    client, _ = _fake_client()
    adapter = na.NativeAdapter(client)
    events = (await adapter.get_log_page(0, 6)).events

    async def search(read):
        assert await read(0, 6) == [e.timestamp for e in events]
        assert await read(2, 3) == [e.timestamp for e in events[2:5]]
        assert await read(100_000, 50) == []
        return 7
    assert await adapter.search_log(search) == 7


async def test_log_from_a_day_back(monkeypatch):
    from datetime import date, datetime, timedelta
    from custom_components.inim_alarm.adapters.primelan_adapter import PrimelanAdapter
    from custom_components.inim_alarm.models.log_events import LogPage
    # 3000 events, one every 3 hours, the newest first
    newest = datetime(2026, 12, 31, 23)
    log = [SimpleNamespace(id = i, timestamp = newest - timedelta(hours = 3 * i), type = "", agent = None, location = None, value = None)
           for i in range(3000)]
    reads = []

    async def page(offset, count):
        reads.append(count)
        return LogPage(log[offset:offset + count], offset + count if offset + count < len(log) else None)
    client, _ = _fake_client()
    gateway = InimPrimeGateway(native = na.NativeAdapter(client))
    monkeypatch.setattr(na.NativeAdapter, "get_log_page", lambda self, offset, count: page(offset, count))
    monkeypatch.setattr(na.NativeAdapter, "search_log", lambda self, search: _search(search, page))
    primelan = PrimelanAdapter.__new__(PrimelanAdapter)

    async def get_log_events(limit):
        return log[:limit][::-1]
    primelan._client = SimpleNamespace(get_log_events = get_log_events)

    await gateway.log_start()
    for day in (date(2027, 1, 1), date(2026, 12, 31), date(2026, 12, 30), date(2026, 11, 2), date(2026, 1, 10), date(2020, 1, 1)):
        exact = sum(e.timestamp.date() > day for e in log)
        reads.clear()
        assert 0 <= exact - await gateway.find_log_offset(day) <= 20
        assert len(reads) < 8
        assert await primelan.find_log_offset(day) == exact
    # the oldest day: with the log's size known (full, then not full yet) or not
    first = log[-1].timestamp.date()
    for capacity in (3000, 4000, None):
        async def sized(offset, count, capacity = capacity):
            found = await page(offset, count)
            return LogPage(found.events, found.next_offset, capacity)
        monkeypatch.setattr(na.NativeAdapter, "get_log_page", lambda self, offset, count, sized = sized: sized(offset, count))
        gateway = InimPrimeGateway(native = na.NativeAdapter(client))
        reads.clear()
        assert await gateway.log_start() == first
        assert len(reads) <= (2 if capacity == 3000 else 20)
        reads.clear()
        assert await gateway.log_start() == first and not reads   # once a day


async def test_log_from_a_day_back_with_uneven_events(monkeypatch):
    """Quiet weeks and days with hundreds of events: still a few reads."""
    import random
    from datetime import datetime, timedelta
    from custom_components.inim_alarm.models.log_events import LogPage
    rng, when, log = random.Random(1), datetime(2027, 1, 2, 12), []
    while len(log) < 4000:
        when -= timedelta(days = rng.choice((0, 0, 1, 6)))
        for _ in range(rng.choice((2, 10, 40, 400))):
            when -= timedelta(seconds = rng.randint(0, 200))
            log.append(SimpleNamespace(id = len(log), timestamp = when))
    log = log[:4000]
    reads = []

    async def page(self, offset, count):
        reads.append(offset)
        return LogPage(log[offset:offset + count], offset + count if offset + count < 4000 else None, 4000)
    client, _ = _fake_client()
    monkeypatch.setattr(na.NativeAdapter, "get_log_page", page)
    monkeypatch.setattr(na.NativeAdapter, "search_log", lambda self, search: _search(search, lambda o, c: page(None, o, c)))
    gateway = InimPrimeGateway(native = na.NativeAdapter(client))
    await gateway.log_start()
    counts = []
    day = log[0].timestamp.date() + timedelta(days = 1)
    while day >= log[-1].timestamp.date() - timedelta(days = 1):
        reads.clear()
        exact = sum(e.timestamp.date() > day for e in log)
        assert 0 <= exact - await gateway.find_log_offset(day) <= 20
        counts.append(len(reads))
        day -= timedelta(days = 1)
    print("reads", max(counts), sum(counts) / len(counts))
    assert max(counts) <= 10 and sum(counts) / len(counts) < 5
