"""debug_find_bytes: finds a pattern, also across 1 KiB reads, read-only."""
import asyncio
from types import SimpleNamespace

from custom_components.inim_alarm import debug_services as ds


def _client(memory: bytes, base: int, broken: set[int] = frozenset()):
    reads = []

    async def read_memory(address, length):
        reads.append((address, length))
        if address in broken:
            raise TimeoutError
        o = address - base
        return memory[o:o + length]
    return SimpleNamespace(_lock = asyncio.Lock(), _protocol = SimpleNamespace(read_memory = read_memory)), reads


async def test_find_bytes(hass, monkeypatch):
    base = 0x14000000
    memory = bytearray(b"\xff" * 4096)
    memory[100:105] = bytes.fromhex("10385b7db4")
    memory[1022:1027] = bytes.fromhex("10385b7db4")      # across the first two reads
    client, reads = _client(bytes(memory), base, broken = {base + 3072})
    monkeypatch.setattr(ds, "_memory_reader", lambda _hass, _bank: client._protocol.read_memory)
    call = SimpleNamespace(data = ds.FIND_BYTES_SCHEMA({"address": base, "length": 4096, "pattern": "10 38 5b 7d b4"}))
    result = await ds._find_bytes(hass, call)
    assert [m["address"] for m in result["matches"]] == [base + 100, base + 1022]
    assert result["matches"][0]["bytes"].startswith("10 38 5b 7d b4")
    assert result["unreadable_chunks"] == 1 and result["truncated"] is False
    assert all(length == 1024 for _, length in reads)
