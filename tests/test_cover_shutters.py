"""Shutter discovery, fw 5.00 magic / type-0x02 tolerance, pulse control."""
import asyncio
from types import SimpleNamespace

import pytest

from custom_components.inim_prime import cover as cover_module
from custom_components.inim_prime.cover import discover_shutters, InimPrimeShutterCover


@pytest.fixture(autouse=True)
def _instant_travel(monkeypatch):
    monkeypatch.setattr(cover_module, "SHUTTER_OPEN_S", 0)
    monkeypatch.setattr(cover_module, "SHUTTER_CLOSE_S", 0)


def _out(label, state=False):
    return SimpleNamespace(label=label, state=state)


def test_discover_shutters_pairs_default_named_modules():
    outputs = {
        587: _out("Mod.dom 01 T03"), 588: _out("Mod.dom 01 T04"),
        591: _out("Mod.dom 02 T03"), 592: _out("Mod.dom 02 T04"),
        599: _out("Mod.dom 04 T03"), 600: _out("ModDomot 04 T04"),
        # light module: T03/T04 renamed -> excluded
        603: _out("Luce palla"), 604: _out("Luce sala"),
        # only one default terminal -> excluded
        615: _out("Luce garage"), 616: _out("ModDomot 08 T04"),
    }
    shutters = discover_shutters(outputs)
    assert set(shutters) == {1, 2, 4}
    assert shutters[1] == {3: 587, 4: 588}
    assert shutters[4] == {3: 599, 4: 600}


def test_inner_magic_accepts_firmware_5_variant():
    from inim.prime.native.wire.header import InnerHeader
    assert InnerHeader(magic=b"\x50\x50").is_magic_valid      # 4.x
    assert InnerHeader(magic=b"\x50\x54").is_magic_valid      # 5.00
    assert not InnerHeader(magic=b"\x50\x53").is_magic_valid  # outer magic


def test_virtual_type_02_decoded_as_output():
    from inim.prime.native.models.terminals import TerminalStatus, TerminalType
    assert TerminalStatus.decode_type(bytes([0x02, 0, 8, 0, 1])) == TerminalType.OUTPUT
    assert TerminalStatus.decode_type(bytes([0x01, 0, 0, 0, 0])) == TerminalType.OUTPUT
    assert TerminalStatus.decode_type(bytes([0x00, 0, 8, 0, 1])) == TerminalType.SINGLE_ZONE
    assert TerminalStatus.decode_type(bytes([0x03, 0, 8, 0, 1])) == TerminalType.DOUBLE_ZONE


class _FakeGateway:
    def __init__(self, fail_direct=False):
        self.calls = []
        self.positions = []
        self.fail_direct = fail_direct

    async def set_output(self, output_id, state, level=None):
        self.calls.append((output_id, state))

    async def set_shutter_position(self, module, position):
        if self.fail_direct:
            raise ConnectionError("no")
        self.positions.append((module, position))


def _task(coro):
    # the simulated travel runs at once (travel times set to 0 below)
    return asyncio.ensure_future(coro)


def _make_cover(open_cmd, close_cmd, presets=None, direct=False, fail_direct=False):
    gateway = _FakeGateway(fail_direct)
    coordinator = SimpleNamespace(gateway=gateway, serial_number="SER", last_update_success=True)
    cover = InimPrimeShutterCover(coordinator, 1, open_cmd=open_cmd, close_cmd=close_cmd,
                                  presets=presets, direct=direct)
    cover._pulse = 0  # no real delay in tests
    cover.async_write_ha_state = lambda: None
    cover.hass = SimpleNamespace(async_create_task=_task)
    return cover, gateway


async def _settle():
    await asyncio.sleep(0.01)


async def test_direct_position_command():
    from homeassistant.components.cover import CoverEntityFeature
    cover, gateway = _make_cover(open_cmd=None, close_cmd=None, direct=True)
    assert cover.supported_features & CoverEntityFeature.SET_POSITION
    await cover.async_set_cover_position(position=30)
    await cover.async_open_cover()
    await cover.async_close_cover()
    assert gateway.positions == [(1, 25), (1, 100), (1, 0)]
    assert gateway.calls == []
    assert cover.extra_state_attributes == {"positions": [0, 25, 50, 75, 100]}


async def test_direct_falls_back_to_mapped_output():
    cover, gateway = _make_cover(open_cmd=998, close_cmd=997, direct=True, fail_direct=True)
    await cover.async_open_cover()
    assert gateway.calls == [(998, True), (998, False)]


async def test_open_close_pulse_mapped_commands():
    cover, gateway = _make_cover(open_cmd=998, close_cmd=997)
    await cover.async_open_cover()
    assert gateway.calls == [(998, True), (998, False)]   # pulse on the open command
    await _settle()
    assert cover.is_closed is False                       # last command was open (100%)
    gateway.calls.clear()
    await cover.async_close_cover()
    assert gateway.calls == [(997, True), (997, False)]   # pulse on the close command
    await _settle()
    assert cover.is_closed is True                        # last command was close (0%)


def test_no_stop_feature():
    # These Smart modules have no stop command, so the cover never offers STOP.
    from homeassistant.components.cover import CoverEntityFeature
    assert not (_make_cover(open_cmd=998, close_cmd=997)[0].supported_features & CoverEntityFeature.STOP)
    assert not (_make_cover(open_cmd=998, close_cmd=997,
                            presets={25: 575})[0].supported_features & CoverEntityFeature.STOP)


def test_cover_unavailable_without_full_mapping():
    cover, _ = _make_cover(open_cmd=998, close_cmd=None)
    assert cover.available is False
    cover2, _ = _make_cover(open_cmd=998, close_cmd=997)
    assert cover2.available is True


async def test_set_position_snaps_to_nearest_preset():
    from homeassistant.components.cover import CoverEntityFeature
    cover, gateway = _make_cover(open_cmd=998, close_cmd=997,
                                 presets={25: 575, 50: 576, 75: 999})
    assert cover.supported_features & CoverEntityFeature.SET_POSITION
    await cover.async_set_cover_position(position=60)   # nearest is 50 -> cmd 576
    assert gateway.calls == [(576, True), (576, False)]
    await _settle()
    assert cover.current_cover_position == 50
    gateway.calls.clear()
    await cover.async_set_cover_position(position=90)   # nearest is 100 (open) -> 998
    assert gateway.calls == [(998, True), (998, False)]
    await _settle()
    assert cover.current_cover_position == 100


def test_no_set_position_without_presets():
    from homeassistant.components.cover import CoverEntityFeature
    cover, _ = _make_cover(open_cmd=998, close_cmd=997)
    assert not (cover.supported_features & CoverEntityFeature.SET_POSITION)
