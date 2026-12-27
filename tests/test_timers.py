"""Timers are read from panel memory like Prime/STUDIO's monitoring page."""
import asyncio
from types import SimpleNamespace

from custom_components.inim_alarm.adapters import native_adapter as na
from custom_components.inim_alarm.gateway import InimPrimeGateway


def _label(text: str) -> bytes:
    return text.encode().ljust(15, b" ") + b"\x00"


def _fake_client():
    labels = b"".join(
        _label(n) for n in ["CARRAIO", "Chiusura zip", "Astro per fari"] + [f"TIMER      {i:03d}" for i in range(4, 41)]
    )
    memory = {
        na.TIMER_LABELS_ADDRESS: labels,
        na.TIMERS_ACTIVE_ADDRESS: bytes([0b001, 0, 0, 0, 0, 0]),
        na.TIMERS_ENABLED_ADDRESS: bytes([0b101, 0, 0, 0, 0, 0]),
    }
    reads = []

    async def read_memory(address, length):
        reads.append(address)
        return memory[address][:length]

    client = SimpleNamespace(_lock = asyncio.Lock(), _protocol = SimpleNamespace(read_memory = read_memory), panel_info = ("1", "4.07", "Prime 120"))
    return client, reads


async def _no_sleep(_):
    return None


async def test_timers_read_and_filtered(monkeypatch):
    monkeypatch.setattr(na, "_sleep", _no_sleep)
    client, reads = _fake_client()
    adapter = na.NativeAdapter(client)
    gateway = InimPrimeGateway(native = adapter)

    timers = await gateway.update_timers()

    assert {t.label for t in timers.values()} == {"CARRAIO", "Chiusura zip", "Astro per fari"}
    assert timers[0].active and timers[0].enabled
    assert not timers[1].active and not timers[1].enabled
    assert not timers[2].active and timers[2].enabled
    assert len(adapter.timers) == 40

    # Labels are read once, the two masks every update.
    await gateway.update_timers()
    assert reads.count(na.TIMER_LABELS_ADDRESS) == 2  # read twice, until stable
    assert reads.count(na.TIMERS_ACTIVE_ADDRESS) == 2


async def test_prime060_has_20_timers(monkeypatch):
    """Issue #8: the names after the 20th are erased memory, not timers."""
    monkeypatch.setattr(na, "_sleep", _no_sleep)
    client, _ = _fake_client()
    good = client._protocol.read_memory
    labels = b"".join(_label(f"TIMER      {i:03d}") for i in range(1, 21)) + b"\xff" * (20 * 16)

    async def read_memory(address, length):
        return labels if address == na.TIMER_LABELS_ADDRESS else await good(address, length)

    client._protocol.read_memory = read_memory
    gateway = InimPrimeGateway(native = na.NativeAdapter(client))
    assert not await gateway.update_timers()


async def test_timer_labels_reread_until_stable(monkeypatch):
    monkeypatch.setattr(na, "_sleep", _no_sleep)
    client, reads = _fake_client()
    good = client._protocol.read_memory
    stale = [b"".join(_label(f"SCENARIO   {i:03d}") for i in range(19, 59))]

    async def read_memory(address, length):
        if address == na.TIMER_LABELS_ADDRESS and stale:
            reads.append(address)
            return stale.pop()
        return await good(address, length)

    client._protocol.read_memory = read_memory
    gateway = InimPrimeGateway(native = na.NativeAdapter(client))
    timers = await gateway.update_timers()
    assert {t.label for t in timers.values()} == {"CARRAIO", "Chiusura zip", "Astro per fari"}


async def test_set_timer_enabled_writes_one_bit(monkeypatch):
    monkeypatch.setattr(na, "_sleep", _no_sleep)
    client, _ = _fake_client()
    mask = bytearray([0xFF, 0xFF, 0, 0, 0, 0])
    writes = []

    async def read_memory(address, length):
        offset = address - na.TIMERS_ENABLED_ADDRESS
        return bytes(mask[offset:offset + length])

    async def exchange_payload(payload, operation, length):
        address = int.from_bytes(payload[:8], "little")
        data = payload[20:]
        assert payload[16:19] == b"\x01\x00\x11" and payload[19] == sum(payload[:19]) & 0xFF
        writes.append((address, data))
        mask[address - na.TIMERS_ENABLED_ADDRESS] = data[0]
        return bytes([sum(data) & 0xFF])

    client._protocol.read_memory = read_memory
    client._protocol.exchange_payload = exchange_payload
    gateway = InimPrimeGateway(native = na.NativeAdapter(client))

    await gateway.set_timer_enabled(3, False)
    assert writes == [(na.TIMERS_ENABLED_ADDRESS, b"\xf7")]
    await gateway.set_timer_enabled(3, False)  # already off: no write
    assert len(writes) == 1
    await gateway.set_timer_enabled(9, False)
    assert writes[-1] == (na.TIMERS_ENABLED_ADDRESS + 1, b"\xfd")
    await gateway.set_timer_enabled(3, True)
    assert writes[-1] == (na.TIMERS_ENABLED_ADDRESS, b"\xff")


async def test_wrong_label_table_yields_no_timers(monkeypatch):
    """On an unknown firmware layout the read hits the codes/scenario table."""
    monkeypatch.setattr(na, "_sleep", _no_sleep)
    labels = b"".join(_label(f"CODICE     {i:03d}") for i in range(239, 279))
    memory = {
        na.TIMER_LABELS_ADDRESS: labels,
        na.TIMERS_ACTIVE_ADDRESS: bytes(6),
        na.TIMERS_ENABLED_ADDRESS: bytes([0xFF] * 6),
    }

    async def read_memory(address, length):
        return memory[address][:length]

    client = SimpleNamespace(_lock=asyncio.Lock(), _protocol=SimpleNamespace(read_memory=read_memory))
    gateway = InimPrimeGateway(native=na.NativeAdapter(client))
    timers = await gateway.update_timers()
    assert dict(timers) == {}
