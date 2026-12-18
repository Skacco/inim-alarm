"""Shutter discovery, fw 5.00 magic / type-0x02 tolerance, direct position command."""
import asyncio
from types import SimpleNamespace

from custom_components.inim_alarm.cover import discover_shutters, InimPrimeShutterCover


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
    supports_shutter_position = True

    def __init__(self):
        self.positions = []

    async def set_shutter_position(self, module, position):
        self.positions.append((module, position))

    async def shutter_state(self, module):
        return None


def _make_cover():
    gateway = _FakeGateway()
    coordinator = SimpleNamespace(gateway=gateway, serial_number="SER", last_update_success=True)
    cover = InimPrimeShutterCover(coordinator, 1, "TENDA SALA")
    cover.async_write_ha_state = lambda: None
    cover.hass = SimpleNamespace(async_create_task=lambda coro: coro.close())
    return cover, gateway


async def test_direct_position_command():
    from homeassistant.components.cover import CoverEntityFeature
    cover, gateway = _make_cover()
    assert cover.supported_features & CoverEntityFeature.SET_POSITION
    assert not cover.supported_features & CoverEntityFeature.STOP   # the module has no stop
    await cover.async_set_cover_position(position=30)
    await cover.async_set_cover_position(position=12.5)
    await cover.async_open_cover()
    await cover.async_close_cover()
    assert gateway.positions == [(1, 25), (1, 0), (1, 100), (1, 0)]
    assert cover.extra_state_attributes == {"positions": [0, 25, 50, 75, 100]}
    assert cover.name == "TENDA SALA"
