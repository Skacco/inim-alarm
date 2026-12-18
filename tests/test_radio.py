"""Wireless devices: adapter reads the device table once, then field/battery."""
import asyncio
from types import SimpleNamespace

from inim.prime.native.models.radio import RADIO_DEVICES_ADDRESS_FW5

import inim.prime.native.operations.terminals.get_terminal_resistances as gtr
from custom_components.inim_alarm.adapters import native_adapter as na

RECORD_EST = bytes.fromhex(
    "f06e230c3201001e14011e40000000111e0110385b095510385b0955ffff"
    + "00" * 26 + "01" + "ff" * 7 + "00"
)


def _client():
    table = RECORD_EST + bytes.fromhex("ff" * 65) * 49
    memory = {
        RADIO_DEVICES_ADDRESS_FW5: table,
        (0x0201 << 32) | 0x40D: bytes.fromhex("2124252500"),
        (0x0201 << 32) | 0x443: bytes.fromhex("0064646400"),
    }
    reads = []

    async def read_memory(address, length):
        reads.append((address, length))
        for start, data in memory.items():
            if start <= address < start + len(data):
                return data[address - start:address - start + length]
        return bytes(length)

    client = SimpleNamespace(
        _lock = asyncio.Lock(), _protocol = SimpleNamespace(read_memory = read_memory),
        _firmware = "5.00", is_connected = True,
    )
    return client, reads


async def test_adapter_reads_radio(monkeypatch):
    async def _no_sleep(_):
        return None
    monkeypatch.setattr(gtr, "_sleep", _no_sleep)
    client, reads = _client()
    adapter = na.NativeAdapter(client)
    radio = await adapter.update_radio()
    device, status = radio[11]
    assert (device.serial, device.model) == ("F06E23", "UT100")
    assert (status.field, status.battery) == (4, 100)
    reads.clear()
    await adapter.update_radio()
    assert reads == [((0x0201 << 32) | 0x40D, 5), ((0x0201 << 32) | 0x443, 5)]
