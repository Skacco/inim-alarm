"""SmartLiving timer programs, codes and keys, zone line values (adapter)."""
import asyncio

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
        return {3: 42.5}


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
    assert asyncio.run(adapter.update_zone_values()) == {3: 42.5}
