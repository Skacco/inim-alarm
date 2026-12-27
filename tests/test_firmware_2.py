"""A Prime with firmware 2.x: masks, labels and timers at that firmware's own
addresses (Prime/STUDIO's Centrale5.dll), keypad temperature from the keypads."""
import asyncio
from types import SimpleNamespace

import pytest

from inim.prime.native import extras
from inim.prime.native import peripherals as per
from inim.prime.native.models.thermostats import keypad_temperature_address
from custom_components.inim_alarm.adapters import native_adapter as na
from custom_components.inim_alarm.gateway import InimPrimeGateway


def _label(text):
    return text.encode().ljust(16, b" ")


class Panel:
    """Sparse memory: anything never written reads as erased (0xFF)."""
    def __init__(self):
        self.memory, self.reads, self.commands = {}, [], []

    def put(self, address, data):
        self.memory.update({address + i: b for i, b in enumerate(data)})

    async def exchange_payload(self, payload, operation, response_payload_length):
        self.commands.append(payload)
        answer = bytearray(b"\xff" * response_payload_length)
        answer[26:28] = (198).to_bytes(2, "little")   # thermostat 1: 19.8
        return bytes(answer)

    async def read_memory(self, address, length):
        self.reads.append(address)
        return bytes(self.memory.get(address + i, 0xFF) for i in range(length))


def _gateway(panel, firmware):
    client = SimpleNamespace(
        _lock = asyncio.Lock(), panel_info = ("1", firmware, "Prime 60"),
        _protocol = SimpleNamespace(read_memory = panel.read_memory, exchange_payload = panel.exchange_payload),
    )
    gateway = InimPrimeGateway(native = na.NativeAdapter(client))
    gateway.panel = panel
    return gateway


@pytest.fixture
def gateway(monkeypatch):
    async def no_sleep(_):
        return None
    monkeypatch.setattr(na, "_sleep", no_sleep)
    panel = Panel()
    panel.put(0x1820, bytes([1, 0, 0, 0,  0, 0, 0, 0, 0, 0,  3, 0,  0, 0,  1, 0]))   # presence masks
    panel.put(0x10089FA4, bytes([0] * 10 + [2, 0] + [0] * 4))                         # keypad 2 missing
    panel.put(0x10089F90, bytes(16))
    panel.put(extras.LABEL_ADDRESSES_2["keypad"], _label("Ingresso") + _label("Garage"))
    panel.put(extras.LABEL_ADDRESSES_2["reader"], _label("Cancello"))
    panel.put(per.info_address(1, 1), b"\x00\x00" + b"2.00")
    panel.put(keypad_temperature_address(1), (215).to_bytes(2, "little"))
    panel.put(extras.LABEL_ADDRESSES_2["timer"], _label("Luci") + b"".join(_label(f"TIMER      {i:03d}") for i in range(2, 21)))
    panel.put(0x10089F34, bytes([1, 0, 0, 0, 0, 0]))
    panel.put(0x5AD4, bytes([1, 0, 0, 0, 0, 0]))
    panel.put(0x1406C650 + 8, bytes([8, 255, 20, 255, 30, 255, 0, 255]))              # Monday 8:30-20:00
    return _gateway(panel, "2.01")


async def test_peripherals(gateway):
    found = {(p.kind, p.index): p for p in await gateway.update_peripherals()}
    assert set(found) == {("reader", 1), ("keypad", 1), ("keypad", 2), ("nexus", 1)}
    assert found["keypad", 1].name == "Ingresso" and found["keypad", 1].firmware == "2.00"
    assert found["keypad", 2].fault and not found["keypad", 1].fault
    assert found["reader", 1].name == "Cancello"


async def test_keypad_temperature(gateway):
    thermostats = await gateway._native.update_thermostats()
    assert {i: (t.name, t.temperature) for i, t in thermostats.items()} == {1: ("Ingresso", 21.5)}
    assert not gateway.panel.commands   # 2.x has no thermostat status command


async def test_timers_are_read_and_never_written(gateway):
    timers = await gateway.update_timers()
    assert [t.label for t in timers.values()] == ["Luci"]
    assert timers[0].active and timers[0].enabled
    assert ("08:30", "20:00") in [tuple(s) for day in timers[0].days for s in day]
    assert not gateway.supports_timer_control
    with pytest.raises(Exception):
        await gateway._native.set_timer_enabled(0, False)


async def test_firmware_3_as_4_with_its_own_names():
    panel = Panel()
    panel.put(extras.LABEL_POINTERS_ADDRESS + extras.LABEL_POINTERS["keypad"], (0x1403AFA0).to_bytes(4, "little"))
    panel.put(0x1403AFA0, _label("Atrio"))
    for kind, (mask_at, statuses) in per.PERIPHERAL_ADDRESSES["4"].items():
        for address in (mask_at, *statuses):
            panel.put(address, bytes(per.mask_size("3", kind)))
    panel.put(per.PERIPHERAL_ADDRESSES["4"]["keypad"][0], bytes([1]))
    gateway = _gateway(panel, "3.01")
    assert [(p.kind, p.name) for p in await gateway.update_peripherals() if p.kind == "keypad"] == [("keypad", "Atrio")]
    thermostats = await gateway._native.update_thermostats()
    assert {i: (t.name, t.temperature) for i, t in thermostats.items()} == {1: ("Atrio", 19.8)}
    assert not gateway._native.thermostat_programs and not gateway.supports_timer_control
