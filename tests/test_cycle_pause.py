"""Experimental pause of the Native connection across the panel's cycle."""
import asyncio

import pytest

from custom_components.inim_alarm import cycle_pause as cp
from custom_components.inim_alarm.adapters import native_adapter as na
from custom_components.inim_alarm.const import PERIODIC_DROP_PERIOD, PERIODIC_DROP_PHASE


class _Client:
    def __init__(self):
        self.is_connected = True
        self.connects = 0
        self.disconnects = 0
        self.reconnects = 0

    async def connect(self):
        self.connects += 1
        self.is_connected = True

    def disconnect(self):
        self.disconnects += 1
        self.is_connected = False

    async def reconnect(self):
        self.reconnects += 1
        self.is_connected = True


def _adapter():
    client = _Client()
    return na.NativeAdapter(client, connected = True), client


def test_next_cycle_instant_is_on_the_cadence():
    now = 1_794_000_000.0
    instant = cp.next_cycle_instant(now)
    assert now < instant <= now + PERIODIC_DROP_PERIOD
    cycles = (instant - PERIODIC_DROP_PHASE) / PERIODIC_DROP_PERIOD
    assert cycles == pytest.approx(round(cycles), abs = 1e-6)
    assert na.matches_periodic_drop_cadence(instant)
    assert cp.next_cycle_instant(instant) == pytest.approx(instant + PERIODIC_DROP_PERIOD)


async def test_requests_wait_for_the_pause_and_no_drop_is_recorded():
    adapter, client = _adapter()
    assert await adapter.pause(close_at = 0, idle_timeout = 1)
    assert client.disconnects == 1 and adapter.paused

    calls = []

    async def _read():
        assert client.is_connected, "no request may reach a closed connection"
        calls.append("read")
        return "data"

    request = asyncio.create_task(adapter._call_with_reconnect(_read))
    await asyncio.sleep(0.05)
    assert not request.done() and not calls, "the request waits, it does not reconnect"
    assert client.reconnects == 0

    await adapter.resume()
    assert await request == "data"
    assert client.connects == 1 and client.reconnects == 0
    assert adapter._outage_started is None, "a pause is not a drop"
    assert not adapter._fresh_connection, "a failure after the pause is not a refused password"


async def test_command_issued_during_the_pause_is_sent_once_after_it():
    adapter, client = _adapter()
    await adapter.pause(close_at = 0, idle_timeout = 1)
    sent = []

    async def _command():
        sent.append(client.is_connected)

    command = asyncio.create_task(adapter._call_command(_command, ("output", 1, True)))
    await asyncio.sleep(0.05)
    assert not sent
    await adapter.resume()
    await command
    assert sent == [True]


async def test_pause_waits_for_the_request_in_progress():
    adapter, client = _adapter()
    release = asyncio.Event()

    async def _slow_read():
        await release.wait()
        assert client.is_connected, "the connection was closed under a request"
        return "data"

    request = asyncio.create_task(adapter._call_with_reconnect(_slow_read))
    await asyncio.sleep(0)
    pause = asyncio.create_task(adapter.pause(close_at = 0, idle_timeout = 1))
    await asyncio.sleep(0.05)
    assert client.disconnects == 0
    release.set()
    assert await request == "data"
    assert await pause is not None and client.disconnects == 1
    await adapter.resume()


async def test_pause_is_skipped_when_a_request_does_not_end_in_time():
    adapter, client = _adapter()
    release = asyncio.Event()

    async def _stuck_read():
        await release.wait()

    request = asyncio.create_task(adapter._call_with_reconnect(_stuck_read))
    await asyncio.sleep(0)
    assert await adapter.pause(close_at = 0, idle_timeout = 0.05) is None
    assert client.disconnects == 0 and not adapter.paused
    release.set()
    await request


async def test_no_pause_during_an_outage_or_when_not_connected():
    adapter, client = _adapter()
    client.is_connected = False
    assert await adapter.pause(close_at = 0, idle_timeout = 0.05) is None
    client.is_connected = True
    adapter._outage_started = 1.0
    assert await adapter.pause(close_at = 0, idle_timeout = 0.05) is None
    assert client.disconnects == 0


async def test_failed_reopen_falls_back_to_the_usual_reconnection():
    adapter, client = _adapter()
    await adapter.pause(close_at = 0, idle_timeout = 1)

    async def _refused():
        raise ConnectionRefusedError("panel restarting")

    client.connect = _refused
    await adapter.resume()
    assert not adapter.paused, "requests must not stay blocked"

    async def _read():
        if not client.is_connected:
            raise ConnectionError("not connected")
        return "data"

    assert await adapter._call_with_reconnect(_read) == "data"
    assert client.reconnects == 1


async def test_close_during_the_pause_does_not_reopen():
    adapter, client = _adapter()
    await adapter.pause(close_at = 0, idle_timeout = 1)
    await adapter.close()
    assert not adapter.paused
    await adapter.resume()
    assert client.connects == 0


async def test_cycle_task_closes_before_and_reopens_after(monkeypatch):
    adapter, client = _adapter()
    clock = {"now": cp.next_cycle_instant(1_794_000_000.0) - 100.0}
    instant = cp.next_cycle_instant(clock["now"])
    events = []

    real_sleep = asyncio.sleep

    async def _sleep(seconds):
        clock["now"] += seconds
        await real_sleep(0)

    monkeypatch.setattr(cp.time, "time", lambda: clock["now"])
    monkeypatch.setattr(cp.asyncio, "sleep", _sleep)
    disconnect, connect = client.disconnect, client.connect

    def _disconnect():
        events.append(("closed", round(clock["now"] - instant, 1)))
        disconnect()

    async def _connect():
        events.append(("opened", round(clock["now"] - instant, 1)))
        await connect()
        raise asyncio.CancelledError   # one cycle is enough

    client.disconnect, client.connect = _disconnect, _connect
    with pytest.raises(asyncio.CancelledError):
        await cp.run_cycle_pause(adapter, before = 2.0, after = 3.0)
    # closed exactly `before` ahead and reopened exactly `after` past it
    assert events == [("closed", -2.0), ("opened", 3.0)]


async def test_pause_waits_only_for_the_request_in_flight_not_for_the_queue():
    """The requests queued behind the one in flight are not sent: the
    connection closes as soon as that one ends, and they go after the pause."""
    adapter, client = _adapter()
    release = asyncio.Event()
    sent = []

    def _read(name, wait = False):
        async def _do():
            assert client.is_connected, f"{name} reached a closed connection"
            sent.append(name)
            if wait:
                await release.wait()
            return name
        return _do

    in_flight = asyncio.create_task(adapter._call_with_reconnect(_read("zones", wait = True)))
    await asyncio.sleep(0)
    queued = [
        asyncio.create_task(adapter._call_with_reconnect(_read(name)))
        for name in ("partitions", "outputs", "timers")
    ]
    await asyncio.sleep(0)
    assert sent == ["zones"]

    pause = asyncio.create_task(adapter.pause(close_at = 0, idle_timeout = 1))
    await asyncio.sleep(0.02)
    assert client.disconnects == 0, "never in the middle of a request"
    release.set()
    assert await in_flight == "zones"
    assert await pause is not None
    assert client.disconnects == 1
    assert sent == ["zones"], "the queued requests were not sent before closing"
    assert not any(task.done() for task in queued)

    assert await adapter.resume() is True
    assert await asyncio.gather(*queued) == ["partitions", "outputs", "timers"]
    assert sent == ["zones", "partitions", "outputs", "timers"]
    assert client.reconnects == 0 and adapter._outage_started is None


async def test_resume_reports_a_refused_reopening():
    adapter, client = _adapter()
    await adapter.pause(close_at = 0, idle_timeout = 1)

    async def _refused():
        raise ConnectionRefusedError("panel restarting")

    client.connect = _refused
    assert await adapter.resume() is False


async def test_raw_memory_read_waits_for_the_pause():
    adapter, client = _adapter()
    reads = []

    class _Protocol:
        async def read_memory(self, address, length):
            assert client.is_connected
            reads.append(address)
            return bytes(length)

    client._lock = asyncio.Lock()
    client._protocol = _Protocol()
    await adapter.pause(close_at = 0, idle_timeout = 1)
    read = asyncio.create_task(adapter.read_memory(0x10, 4))
    await asyncio.sleep(0.02)
    assert not reads
    await adapter.resume()
    assert await read == bytes(4) and reads == [0x10]


def test_request_lead_follows_the_longest_measured_request():
    adapter, _ = _adapter()
    assert adapter.longest_request is None
    assert adapter.request_lead == na.NATIVE_CYCLE_PAUSE_LEAD_DEFAULT
    adapter._request_durations.extend([("partitions", 0.03), ("zones", 0.42), ("zones", 0.20)])
    assert adapter.longest_request == 0.42
    # 3 measures: the 98% mark is the longest
    assert adapter.request_lead == pytest.approx(0.42 * 1.2 + 0.1)
    assert adapter.longest_request_by_kind == {"zones": 0.42, "partitions": 0.03}
    adapter._request_durations.extend([("zones", 0.01)] * na.NATIVE_REQUEST_DURATIONS_KEPT)
    assert adapter.request_lead == na.NATIVE_CYCLE_PAUSE_LEAD_MIN, "old measures are forgotten"
    adapter._request_durations.append(("thermostats", 60.0))
    assert adapter.request_lead == na.NATIVE_CYCLE_PAUSE_LEAD_MIN, "a single outlier is left out"
    adapter._request_durations.extend([("thermostats", 60.0)] * 100)
    assert adapter.request_lead == na.NATIVE_CYCLE_PAUSE_LEAD_MAX


async def test_requests_are_measured_but_not_the_ones_through_a_reconnection():
    adapter, client = _adapter()

    async def _read():
        await asyncio.sleep(0.03)
        return "data"

    assert await adapter._call_with_reconnect(_read) == "data"
    assert len(adapter._request_durations) == 1
    assert 0.02 < adapter.longest_request < 0.5

    failed = []

    async def _flaky():
        if not failed:
            failed.append(1)
            raise ConnectionError("dropped")
        return "data"

    assert await adapter._call_with_reconnect(_flaky) == "data"
    assert len(adapter._request_durations) == 1, "a request that needed a reconnection is not a measure"


async def test_connection_stays_idle_and_closes_at_the_planned_time():
    """The request in flight ends, nothing else is sent, and the connection
    is closed at close_at: not as soon as it is free."""
    import time
    adapter, client = _adapter()
    sent = []

    async def _read():
        sent.append(client.is_connected)
        await asyncio.sleep(0.03)

    in_flight = asyncio.create_task(adapter._call_with_reconnect(_read))
    await asyncio.sleep(0)
    close_at = time.time() + 0.15
    pause = asyncio.create_task(adapter.pause(close_at = close_at, idle_timeout = 1))
    late = asyncio.create_task(adapter._call_with_reconnect(_read))
    await in_flight
    await asyncio.sleep(0.05)
    assert client.disconnects == 0, "free, but not yet the planned time"
    assert sent == [True], "nothing is sent while waiting for the planned time"
    closed_at = await pause
    assert client.disconnects == 1
    assert 0 <= closed_at - close_at < 0.05
    await adapter.resume()
    await late
    assert sent == [True, True]


async def test_slow_request_closes_late_and_is_reported(monkeypatch, caplog):
    import logging
    adapter, client = _adapter()
    clock = {"now": cp.next_cycle_instant(1_794_000_000.0) - 100.0}
    instant = cp.next_cycle_instant(clock["now"])
    real_sleep = asyncio.sleep

    async def _sleep(seconds):
        clock["now"] += seconds
        await real_sleep(0)

    monkeypatch.setattr(cp.time, "time", lambda: clock["now"])
    monkeypatch.setattr(cp.asyncio, "sleep", _sleep)

    async def _pause(close_at, idle_timeout):
        clock["now"] = close_at + 0.4          # a request ran over
        adapter._resumed.clear()
        client.disconnect()
        return clock["now"]

    async def _resume():
        adapter._resumed.set()
        raise asyncio.CancelledError            # one cycle is enough

    adapter_cls = type(adapter)
    monkeypatch.setattr(adapter_cls, "pause", lambda self, close_at, idle_timeout, **_: _pause(close_at, idle_timeout))
    monkeypatch.setattr(adapter_cls, "resume", lambda self: _resume())
    with caplog.at_level(logging.WARNING, logger = cp.__name__), pytest.raises(asyncio.CancelledError):
        await cp.run_cycle_pause(adapter, before = 1.0, after = 1.0)
    assert any("0.40s later than planned" in record.message for record in caplog.records)


async def test_close_when_free_closes_as_soon_as_the_request_in_flight_ends():
    import time
    adapter, client = _adapter()
    release = asyncio.Event()

    async def _read():
        await release.wait()

    in_flight = asyncio.create_task(adapter._call_with_reconnect(_read))
    await asyncio.sleep(0)
    close_at = time.time() + 5
    pause = asyncio.create_task(adapter.pause(close_at = close_at, idle_timeout = 1, close_when_free = True))
    await asyncio.sleep(0.02)
    assert client.disconnects == 0, "never in the middle of a request"
    release.set()
    await in_flight
    closed_at = await pause
    assert client.disconnects == 1
    assert closed_at < close_at - 4, "not kept open until the latest time"
    await adapter.resume()


def test_a_rare_slow_request_does_not_set_the_lead():
    adapter, _ = _adapter()
    adapter._request_durations.extend([("zones", 0.30)] * 99 + [("zones", 2.01)])
    assert adapter.longest_request == 2.01
    assert adapter.typical_longest_request == 0.30
    assert adapter.request_lead == pytest.approx(0.30 * 1.2 + 0.1)
    adapter._request_durations.extend([("zones", 2.01)] * 3)
    assert adapter.typical_longest_request == 2.01, "no longer rare: it counts"


async def test_lead_is_worked_out_just_before_the_pause(monkeypatch):
    """Measures taken between two cycles are the ones that count."""
    adapter, client = _adapter()
    clock = {"now": cp.next_cycle_instant(1_794_000_000.0) - 600.0}
    instant = cp.next_cycle_instant(clock["now"] + 10)
    real_sleep = asyncio.sleep
    events = []

    async def _sleep(seconds):
        clock["now"] += seconds
        if instant - clock["now"] < 100 and not adapter._request_durations:
            adapter._request_durations.extend([("zones", 1.0)] * 10)   # slower now
        await real_sleep(0)

    monkeypatch.setattr(cp.time, "time", lambda: clock["now"])
    monkeypatch.setattr(cp.asyncio, "sleep", _sleep)
    disconnect = client.disconnect

    def _disconnect():
        events.append(round(instant - clock["now"], 1))
        disconnect()

    async def _connect():
        raise asyncio.CancelledError

    client.disconnect, client.connect = _disconnect, _connect
    with pytest.raises(asyncio.CancelledError):
        await cp.run_cycle_pause(adapter, before = 0.5, after = 1.0)
    # requests stopped 0.5 + 1.0 * 1.2 + 0.1 = 1.8 s ahead (the slower
    # measure), then the connection is closed exactly 0.5 s ahead
    assert events == [0.5]


class _PrimelanClient:
    """Fake PrimeLAN client: requests go through _request, like the real one."""

    def __init__(self):
        self.session = True
        self.connects = 0
        self.closes = 0
        self.requests = []
        self.release = asyncio.Event()
        self.release.set()

    async def _request(self, cmd, **params):
        assert self.session, f"{cmd} sent with the connections closed"
        self.requests.append(cmd)
        await self.release.wait()
        return {}

    async def connect(self):
        self.connects += 1
        self.session = True
        await self._request("ping")

    async def close(self):
        self.closes += 1
        self.session = False


async def test_primelan_pause_holds_requests_and_closes_after_the_one_in_flight():
    from custom_components.inim_alarm.adapters import primelan_adapter as pa
    import time

    client = _PrimelanClient()
    adapter = pa.PrimelanAdapter(client)
    client.release.clear()
    in_flight = asyncio.create_task(client._request("get_scenarios_status"))
    await asyncio.sleep(0)

    pause = asyncio.create_task(adapter.pause(close_at = time.time(), latest = time.time() + 5))
    await asyncio.sleep(0)
    held = asyncio.create_task(client._request("get_gsm_status"))
    await asyncio.sleep(0.05)
    assert client.requests == ["get_scenarios_status"] and client.closes == 0

    client.release.set()          # the one in flight ends: then the connections close
    closed_at, still_running = await pause
    await in_flight
    assert client.closes == 1 and still_running == 1
    assert not held.done(), "a new request must wait for the pause to end"

    assert await adapter.resume()
    await held
    # reopened with its own check request first, then the held one
    assert client.requests == ["get_scenarios_status", "ping", "get_gsm_status"]
    assert not adapter.paused


async def test_cycle_task_pauses_primelan_with_native(monkeypatch):
    from custom_components.inim_alarm.adapters import primelan_adapter as pa

    adapter, client = _adapter()
    primelan_client = _PrimelanClient()
    primelan = pa.PrimelanAdapter(primelan_client)
    clock = {"now": cp.next_cycle_instant(1_794_000_000.0) - 100.0}
    instant = cp.next_cycle_instant(clock["now"])
    events = []
    real_sleep = asyncio.sleep

    async def _sleep(seconds):
        clock["now"] += seconds
        await real_sleep(0)

    monkeypatch.setattr(cp.time, "time", lambda: clock["now"])
    monkeypatch.setattr(cp.asyncio, "sleep", _sleep)
    close, connect = primelan_client.close, primelan_client.connect

    async def _close():
        events.append(("primelan closed", round(clock["now"] - instant, 1)))
        await close()

    async def _connect():
        events.append(("primelan opened", round(clock["now"] - instant, 1)))
        await connect()
        raise asyncio.CancelledError   # one cycle is enough

    primelan_client.close, primelan_client.connect = _close, _connect
    with pytest.raises(asyncio.CancelledError):
        await cp.run_cycle_pause(adapter, before = 0.7, after = 0.5, primelan = primelan)
    assert events == [("primelan closed", -0.7), ("primelan opened", 0.5)]


async def test_primelan_expected_duration_is_measured_per_command():
    from custom_components.inim_alarm.adapters import primelan_adapter as pa
    from custom_components.inim_alarm.const import PRIMELAN_EXPECTED_MAX

    adapter = pa.PrimelanAdapter(_PrimelanClient())
    # nothing measured yet: the upper bound
    assert adapter.expected_duration("get_gsm_status") == PRIMELAN_EXPECTED_MAX
    adapter._request_durations.extend(
        [("get_scenarios_status", 2.0)] * 50 + [("get_gsm_status", 5.0)] * 10
    )
    assert adapter.expected_duration("get_scenarios_status") == pytest.approx(2.5)
    assert adapter.expected_duration("get_gsm_status") == pytest.approx(6.1)
    # the checks start by the slowest command
    assert adapter.request_lead == pytest.approx(6.1)


async def test_before_the_close_only_requests_that_fit_start_the_others_wait():
    from custom_components.inim_alarm.adapters import primelan_adapter as pa
    import time

    client = _PrimelanClient()
    adapter = pa.PrimelanAdapter(client)
    adapter._request_durations.extend(
        [("get_scenarios_status", 0.01)] * 20 + [("get_gsm_status", 5.0)] * 20
    )
    adapter.prepare(close_at = time.time() + 1.0)

    short = await client._request("get_scenarios_status")      # fits: runs
    assert short == {} and client.requests == ["get_scenarios_status"]
    long = asyncio.create_task(client._request("get_gsm_status"))  # does not fit
    await asyncio.sleep(0.05)
    assert not long.done() and adapter.postponed == ["get_gsm_status"]

    assert await adapter.resume()
    await long
    assert client.requests == ["get_scenarios_status", "ping", "get_gsm_status"]
