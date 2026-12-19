"""Low-level read-only services, for troubleshooting.

They expose the raw terminal status table and raw memory reads of the native
protocol (the memory reads also on SmartLiving panels), and the PrimeLAN output list, so a panel the library does not read
correctly can be studied from Home Assistant without extra tools. They only
read: nothing here writes to the panel or sends it commands. They are admin
only. Every call goes through the integration's own native connection and its
lock, so it never races the coordinators.
"""
from __future__ import annotations

import asyncio
import time

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service

from inim.prime.native.operations.terminals.get_terminal_statuses import get_terminal_statuses
from inim.prime.native.operations.zones.const import get_zone_ids_interval
from inim.prime.native.operations.zones.get_zone_labels import get_zone_labels
from inim.prime.native.utils import Interval

from .const import DOMAIN

SERVICE_READ_TERMINALS = "debug_read_terminals"
SERVICE_WATCH_TERMINALS = "debug_watch_terminals"
SERVICE_READ_MEMORY = "debug_read_memory"
SERVICE_MEMORY_DIFF = "debug_memory_diff"
SERVICE_FIND_BYTES = "debug_find_bytes"
SERVICE_READ_STATUS = "debug_read_status"
SERVICE_PRIMELAN_OUTPUTS = "debug_primelan_outputs"
SERVICE_STOP = "debug_stop"
SERVICE_BUS_QUERY = "debug_bus_query"
# set by debug_stop: a running memory search ends at its next chunk
_STOP = {"requested": False}
_SNAPSHOTS: dict[tuple[int, int, int], bytes] = {}

_BANK = vol.All(vol.Coerce(int), vol.Range(min = 0, max = 4))  # SmartLiving only
_TERMINAL_RANGE = vol.All(vol.Coerce(int), vol.Range(min = 0, max = 1599))  # firmware 5: 500 more terminals

READ_TERMINALS_SCHEMA = vol.Schema({
    vol.Optional("start", default = 0): _TERMINAL_RANGE,
    vol.Optional("end", default = 1009): _TERMINAL_RANGE,
    vol.Optional("only_labelled", default = True): cv.boolean,
})

WATCH_TERMINALS_SCHEMA = vol.Schema({
    vol.Optional("start", default = 0): _TERMINAL_RANGE,
    vol.Optional("end", default = 1009): _TERMINAL_RANGE,
    vol.Optional("duration", default = 30): vol.All(vol.Coerce(float), vol.Range(min = 1, max = 120)),
    vol.Optional("interval", default = 0.5): vol.All(vol.Coerce(float), vol.Range(min = 0.2, max = 10)),
})

READ_MEMORY_SCHEMA = vol.Schema({
    vol.Required("address"): vol.Coerce(int),
    vol.Optional("bank", default = 0): _BANK,
    vol.Optional("length", default = 16): vol.All(vol.Coerce(int), vol.Range(min = 1, max = 4096)),
})

MEMORY_DIFF_SCHEMA = vol.Schema({
    vol.Required("address"): vol.Coerce(int),
    vol.Optional("bank", default = 0): _BANK,
    vol.Required("length"): vol.All(vol.Coerce(int), vol.Range(min = 1, max = 262144)),
    vol.Optional("snapshot", default = False): cv.boolean,
    vol.Optional("max_changes", default = 200): vol.All(vol.Coerce(int), vol.Range(min = 1, max = 2000)),
})

FIND_BYTES_SCHEMA = vol.Schema({
    vol.Required("address"): vol.Coerce(int),
    vol.Optional("bank", default = 0): _BANK,
    vol.Required("length"): vol.All(vol.Coerce(int), vol.Range(min = 1, max = 0x800000)),
    vol.Required("pattern"): cv.string,
    vol.Optional("max_matches", default = 20): vol.All(vol.Coerce(int), vol.Range(min = 1, max = 200)),
    vol.Optional("max_seconds", default = 300): vol.All(vol.Coerce(int), vol.Range(min = 10, max = 3600)),
})
# Read-only status requests (the same ones Prime/STUDIO polls while monitoring),
# with the length of their answer: the system status and the power supply values.
# Only these two: no other operation can be sent from here.
_STATUS_REQUESTS = {"system": (0x0D, 58), "power": (0x31, 52)}
READ_STATUS_SCHEMA = vol.Schema({
    vol.Optional("what", default = "system"): vol.In(list(_STATUS_REQUESTS)),
})
# The query Prime/STUDIO sends to the isolators (operation 0x20, a message to
# one bus device), here to any device type: only that query, with its
# command (0x0D, "status" for the isolators), to see how other devices answer.
BUS_QUERY_SCHEMA = vol.Schema({
    vol.Required("bus_type"): vol.All(vol.Coerce(int), vol.Range(min = 0, max = 0x7F)),
    vol.Required("index"): vol.All(vol.Coerce(int), vol.Range(min = 0, max = 0xFF)),
})
_FIND_CHUNK = 1024
_FIND_CONTEXT = 24


def _native_adapter(hass: HomeAssistant):
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        gateway = getattr(entry.runtime_data, "gateway", None)
        native = getattr(gateway, "_native", None) if gateway else None
        if native is not None:
            return native
    raise ServiceValidationError("No loaded Inim entry with the native protocol")


def _native_client(hass: HomeAssistant):
    return _native_adapter(hass)._client


def _memory_reader(hass: HomeAssistant, bank: int):
    """An async read(address, length) on the native protocol of a Prime, or on
    a SmartLiving panel (where `bank` selects the memory bank)."""
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        gateway = getattr(entry.runtime_data, "gateway", None)
        native = getattr(gateway, "_native", None) if gateway else None
        if native is not None:
            async def _native_read(address: int, length: int) -> bytes:
                # through the integration's own link, like every other read:
                # it waits for a connection pause to end and reconnects
                return await native._call_with_reconnect(
                    lambda: native._read_memory(address, length),
                    resend_started_answer = False, kind = "debug",
                )
            return _native_read
        smartliving = getattr(gateway, "_smartliving", None) if gateway else None
        if smartliving is not None:
            sl_client = smartliving._client

            async def _smartliving_read(address: int, length: int) -> bytes:
                return await sl_client.read_memory(bank, address, length)
            return _smartliving_read
    raise ServiceValidationError("No loaded Inim entry with the native protocol or SmartLiving")


async def _labels(client) -> dict[int, str]:
    """Terminal descriptions, read from the panel (the table also covers the
    terminals the library does not expose as zones or outputs)."""
    async with client._lock:
        labels = await get_zone_labels(client._protocol, get_zone_ids_interval(client._zone_1_id_offset))
    return {k: (v or "").replace("\x00", "").strip() for k, v in labels.items()}


async def _read_statuses(client, start: int, end: int) -> dict[int, bytes]:
    async with client._lock:
        statuses = await get_terminal_statuses(client._protocol, Interval(start, end), client._pin)
    return {t_id: s.raw for t_id, s in statuses.items()}


async def _read_terminals(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    client = _native_client(hass)
    start, end = call.data["start"], call.data["end"]
    raw = await _read_statuses(client, start, end)
    labels = await _labels(client)
    terminals = {}
    for t_id, data in raw.items():
        label = labels.get(t_id, "")
        if call.data["only_labelled"] and not label:
            continue
        terminals[str(t_id)] = {"label": label, "raw": data.hex(" ")}
    return {"terminals": terminals}


async def _watch_terminals(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    client = _native_client(hass)
    start, end = call.data["start"], call.data["end"]
    labels = await _labels(client)
    began = time.monotonic()
    previous = await _read_statuses(client, start, end)
    changes = []
    while time.monotonic() - began < call.data["duration"]:
        await asyncio.sleep(call.data["interval"])
        current = await _read_statuses(client, start, end)
        for t_id, data in current.items():
            if previous.get(t_id) != data:
                changes.append({
                    "t": round(time.monotonic() - began, 1),
                    "terminal": t_id,
                    "label": labels.get(t_id, ""),
                    "from": previous[t_id].hex(" ") if t_id in previous else None,
                    "to": data.hex(" "),
                })
        previous = current
    return {"changes": changes}


async def _read_memory(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Read 1 KiB at a time: a block the panel does not answer is shown as
    "--" and listed in "unreadable" instead of failing the whole read."""
    read = _memory_reader(hass, call.data["bank"])
    start, length = call.data["address"], call.data["length"]
    hex_parts: list[str] = []
    ascii_parts: list[str] = []
    unreadable: list[str] = []
    link_error: Exception | None = None
    for offset in range(0, length, _FIND_CHUNK):
        size = min(_FIND_CHUNK, length - offset)
        try:
            data = await read(start + offset, size)
        except Exception as err:  # noqa: BLE001 - an unreadable area is reported, not raised
            if isinstance(err, ConnectionError) and "sospes" in str(err):
                # link suspended and no connection possible (e.g. Prime/STUDIO
                # holds it): say so, don't report the area as unreadable
                link_error = err
                break
            unreadable.append(f"{hex(start + offset)}-{hex(start + offset + size - 1)}")
            hex_parts.append(" ".join(["--"] * size))
            ascii_parts.append("?" * size)
            # a SmartLiving panel hangs up on an unreadable address
            await asyncio.sleep(1)
            continue
        hex_parts.append(data.hex(" "))
        ascii_parts.append(data.decode("latin-1").replace("\x00", "."))
    if link_error is not None:
        raise HomeAssistantError(str(link_error)) from link_error
    if len(unreadable) * _FIND_CHUNK >= length:
        raise HomeAssistantError(
            translation_domain = DOMAIN, translation_key = "memory_unreadable",
            translation_placeholders = {
                "start": hex(start), "end": hex(start + length - 1), "bank": str(call.data["bank"]),
            },
        )
    result: dict = {"hex": " ".join(hex_parts), "ascii": "".join(ascii_parts)}
    if unreadable:
        result["unreadable"] = unreadable
    return result


async def _read_status(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """The raw answer of a read-only status request, to map its bytes."""
    from inim.prime.native.const import FrameOperation
    native = _native_adapter(hass)
    client = native._client
    operation, length = _STATUS_REQUESTS[call.data["what"]]

    async def _exchange() -> bytes:
        async with client._lock:
            return await client._protocol.exchange_payload(
                payload = operation.to_bytes(4, "little") + b"\x00",
                operation = FrameOperation.COMMAND,
                response_payload_length = length,
            )
    data = await native._call_with_reconnect(_exchange, resend_started_answer = False, kind = "debug")
    return {
        "hex": data.hex(" "),
        "words": [int.from_bytes(data[i:i + 2], "little") for i in range(0, len(data) - 1, 2)],
    }


async def _bus_query(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """The isolator status query, sent to one device of any bus type."""
    from inim.prime.native import peripherals as per
    from inim.prime.native.const import FrameOperation
    native = _native_adapter(hass)
    client = native._client
    query = bytearray(per.isolator_payload(0))
    query[4], query[5] = call.data["bus_type"], call.data["index"]

    async def _exchange() -> bytes:
        async with client._lock:
            return await client._protocol.exchange_payload(
                payload = bytes(query), operation = FrameOperation.COMMAND,
                response_payload_length = per.ISOLATOR_LENGTH,
            )
    data = await native._call_with_reconnect(_exchange, resend_started_answer = False, kind = "debug")
    end = len(data.rstrip(b"\x00"))
    return {"hex": data[:max(end, 24)].hex(" ")}


async def _read_block(read, address: int, length: int) -> bytes:
    data = bytearray()
    for offset in range(0, length, 1024):
        size = min(1024, length - offset)
        data += await read(address + offset, size)
    return bytes(data)


async def _memory_diff(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """First call with snapshot=true stores the block, later calls list what changed."""
    read = _memory_reader(hass, call.data["bank"])
    address, length = call.data["address"], call.data["length"]
    current = await _read_block(read, address, length)
    key = (call.data["bank"], address, length)
    if call.data["snapshot"] or key not in _SNAPSHOTS:
        _SNAPSHOTS[key] = current
        return {"snapshot": True, "bytes": length}
    previous = _SNAPSHOTS[key]
    changes = []
    i = 0
    while i < length and len(changes) < call.data["max_changes"]:
        if current[i] != previous[i]:
            j = i
            while j < length and (current[j] != previous[j] or (j + 1 < length and current[j + 1] != previous[j + 1])):
                j += 1
            changes.append({
                "address": hex(address + i),
                "offset": i,
                "from": previous[i:j].hex(" "),
                "to": current[i:j].hex(" "),
            })
            i = j
        else:
            i += 1
    _SNAPSHOTS[key] = current
    return {"changes": changes}


async def _find_bytes(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Search a memory range for a byte sequence given in hex.

    Read-only, 1 KiB at a time with the lock taken per read, so the
    coordinators keep running. Unreadable chunks are skipped and counted.
    """
    try:
        pattern = bytes.fromhex(call.data["pattern"].replace(",", " "))
    except ValueError as err:
        raise ServiceValidationError(f"pattern is not hex: {err}") from err
    if not pattern:
        raise ServiceValidationError("pattern is empty")
    read = _memory_reader(hass, call.data["bank"])
    start, length = call.data["address"], call.data["length"]
    started = time.monotonic()
    matches: list[dict] = []
    unreadable = 0
    tail = b""          # end of the previous chunk, for matches across chunks
    tail_address = start
    _STOP["requested"] = False
    stopped = None
    for offset in range(0, length, _FIND_CHUNK):
        # debug_stop or the time limit end the search, with what was found so far
        if _STOP["requested"]:
            stopped = "debug_stop"
        elif time.monotonic() - started > call.data["max_seconds"]:
            stopped = "max_seconds"
        if stopped:
            return {
                "matches": matches, "truncated": True, "stopped": stopped,
                "stopped_at": hex(start + offset), "unreadable_chunks": unreadable,
                "seconds": round(time.monotonic() - started, 1),
            }
        size = min(_FIND_CHUNK, length - offset)
        try:
            chunk = await read(start + offset, size)
        except Exception:  # noqa: BLE001 - an unreadable area is not an error here
            unreadable += 1
            # a SmartLiving panel hangs up on an unreadable address: give it
            # a moment before the next read connects again
            await asyncio.sleep(1)
            tail, tail_address = b"", start + offset + size
            continue
        data = tail + chunk
        base = tail_address
        i = data.find(pattern)
        while i != -1:
            # a match fully inside the previous tail was already reported
            if i + len(pattern) > len(tail):
                address = base + i
                matches.append({
                    "address": address,
                    "address_hex": hex(address),
                    "bytes": data[i:i + _FIND_CONTEXT].hex(" "),
                })
                if len(matches) >= call.data["max_matches"]:
                    return {
                        "matches": matches, "truncated": True, "unreadable_chunks": unreadable,
                        "seconds": round(time.monotonic() - started, 1),
                    }
            i = data.find(pattern, i + 1)
        keep = min(len(data), max(len(pattern) - 1, _FIND_CONTEXT))
        tail, tail_address = data[-keep:], base + len(data) - keep
    return {
        "matches": matches, "truncated": False, "unreadable_chunks": unreadable,
        "seconds": round(time.monotonic() - started, 1),
    }


def _primelan_client(hass: HomeAssistant):
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        gateway = getattr(entry.runtime_data, "gateway", None)
        primelan = getattr(gateway, "_primelan", None) if gateway else None
        if primelan is not None:
            return primelan._client
    raise ServiceValidationError("No loaded Inim entry with PrimeLAN")


async def _primelan_outputs(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Dump the PrimeLAN output list (what the linked user has access to), to
    compare it against the native terminals and decide which outputs to show."""
    client = _primelan_client(hass)
    statuses = await client.get_outputs_status()
    outputs = {}
    for pid, out in statuses.items():
        outputs[str(pid)] = {
            "terminal": getattr(out, "terminal", None),
            "name": (getattr(out, "name", "") or "").strip(),
            "state": getattr(out, "state", None),
            "type": getattr(getattr(out, "type", None), "name", str(getattr(out, "type", ""))),
        }
    return {"count": len(outputs), "outputs": outputs}


async def _stop(hass: HomeAssistant, call: ServiceCall) -> ServiceResponse:
    """Stop a running memory search (debug_find_bytes) at its next chunk."""
    _STOP["requested"] = True
    return {"stop_requested": True}


def async_register(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_READ_TERMINALS):
        return
    for name, handler, schema in (
        (SERVICE_READ_TERMINALS, _read_terminals, READ_TERMINALS_SCHEMA),
        (SERVICE_WATCH_TERMINALS, _watch_terminals, WATCH_TERMINALS_SCHEMA),
        (SERVICE_READ_MEMORY, _read_memory, READ_MEMORY_SCHEMA),
        (SERVICE_MEMORY_DIFF, _memory_diff, MEMORY_DIFF_SCHEMA),
        (SERVICE_FIND_BYTES, _find_bytes, FIND_BYTES_SCHEMA),
        (SERVICE_READ_STATUS, _read_status, READ_STATUS_SCHEMA),
        (SERVICE_PRIMELAN_OUTPUTS, _primelan_outputs, vol.Schema({})),
        (SERVICE_STOP, _stop, vol.Schema({})),
        (SERVICE_BUS_QUERY, _bus_query, BUS_QUERY_SCHEMA),
    ):
        async def _handler(call: ServiceCall, _h = handler) -> ServiceResponse:
            return await _h(hass, call)
        async_register_admin_service(hass, DOMAIN, name, _handler, schema = schema,
                                     supports_response = SupportsResponse.ONLY)
