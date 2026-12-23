"""SmartLiving timer programs, codes and keys, zone line values (adapter)."""
import asyncio
from inim.smartliving import LineSetting
from types import SimpleNamespace

from inim.smartliving import extras as sl

from custom_components.inim_alarm.adapters.smartliving_adapter import SmartLivingAdapter, _timer_program


class FakeClient:
    supports_timers = True
    supports_timer_programs = True
    supports_codes = True

    def __init__(self):
        self.calls = []
        days = {d: ((None, None), (None, None)) for d in range(7)}
        days[1] = (("07:30", "08:15"), (None, None))     # Monday
        self.program = sl.TimerProgram(1, days, (sl.TimerException((12, 24), (1, 6), "09:00", None),), None)

    async def read_timers(self):
        return {1: sl.Timer(1, "LUCI", False, True)}

    async def read_timer_programs(self):
        return {1: self.program}

    async def read_codes(self):
        return {1: sl.Code(1, "MARIO", True, frozenset({1}), None)}

    async def read_keys(self):
        return {1: sl.Key(1, "ROSSA", False, True, frozenset({2}), 3)}

    async def set_timer_day(self, timer, weekday, slots):
        self.calls.append(("day", timer, weekday, slots))

    async def read_zone_values(self):
        return {3: 4.25, 11: 100.0, 12: 0.5}

    line_settings = {
        3: LineSetting((1.6, 5.6, 9.1, 12.5, 18.0), 4, 0, ("panel", 0, 3)),
        11: LineSetting((1.6, 5.6, 9.1, 12.5, 18.0), 1, 0x40, ("expansion", 1, 1)),
        12: LineSetting((1.6, 5.6, 9.1, 12.5, 18.0), 6, 0, ("keypad", 2, 1)),
    }
    configuration = SimpleNamespace(zones={
        3: SimpleNamespace(zone_id=3, double_of=None), 53: SimpleNamespace(zone_id=53, double_of=3)})


def test_timer_program_monday_first_and_exceptions():
    fields = _timer_program(FakeClient().program)
    assert fields["days"][0] == (("07:30", "08:15"),)
    assert fields["days"][6] == ()
    assert fields["exceptions"] == (("24/12", "06/01", "09:00", ""),)


def test_adapter_reads_and_writes():
    client = FakeClient()
    adapter = SmartLivingAdapter(client, None)
    timers = asyncio.run(adapter.update_timers())
    assert timers[1].days[0] == (("07:30", "08:15"),)
    assert adapter.codes[1].name == "MARIO" and adapter.keys[1].timer == 3
    asyncio.run(adapter.set_timer_day(1, 6, [("10:00", "11:00")]))    # Sunday
    assert client.calls == [("day", 1, 0, [("10:00", "11:00")])]
    lines = asyncio.run(adapter.update_lines())
    assert set(lines) == {2, 10, 512}                 # numbered as the Prime's terminals
    double = lines[2]
    assert double.ohm == 4250 and double.zone_ids == (3, 53) and double.setting.thresholds_kohm[0] == 1.6
    assert [x.value for x in double.states] == ["allarme", "riposo"]
    assert lines[10].is_open and lines[10].states[0].value == "riposo"     # inertial: pulses, no band
    assert lines[512].setting.balance_label == "Personalizzato" and lines[512].states[0].value == "sconosciuto"


def test_slot_with_only_the_off_time():
    """Timer 1 of a real 1050 5.11: only off, at 06:00."""
    program = sl.parse_timer_program(1, (bytes.fromhex("ffff06ffffff00ff") * 7).ljust(176, b"\xff"), 10)
    assert _timer_program(program)["days"][0] == (("", "06:00"),)
    client = FakeClient()
    adapter = SmartLivingAdapter(client, None)
    asyncio.run(adapter.set_timer_day(1, 0, [("", "06:00")]))
    assert client.calls == [("day", 1, 1, [(None, "06:00")])]


def test_slot_formats_of_the_action():
    import pytest
    import voluptuous as vol
    from custom_components.inim_alarm.timer_services import SET_TIMER_SCHEDULE_SCHEMA as schema
    schema({"timer": 1, "days": ["lun"], "slots": ["07:00-08:00", "-06:00"]})
    schema({"timer": 1, "slots": ["07:00-"], "exceptions": ["24/12-06/01", "24/12-06/01 -06:00"]})
    for bad in ("-", "07:00", ""):
        with pytest.raises(vol.Invalid):
            schema({"timer": 1, "slots": [bad]})
