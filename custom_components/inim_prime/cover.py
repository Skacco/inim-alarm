"""Roller shutters (tapparelle) driven through the panel's command outputs.

The shutter modules are "Modulo tapparella Smart": they hold their own
up/down travel times and run a full open/close from a single trigger. So HA
does not time the motor relays itself (that never worked for the down
direction -- the module reclaims the relay). Instead each shutter is mapped,
in the integration options, to the panel's own command outputs: one "open"
and one "close" virtual output (e.g. "Apri tenda sala" / "Chiudi ... sala").

Opening/closing sends a short pulse to that command output; the module does
the rest. There is no stop command. With the native connection the real
position is read from the module (it moves during the travel); otherwise the
movement is simulated (SHUTTER_OPEN_S/CLOSE_S) so HA shows the shutter
opening/closing instead of jumping.

With the native connection no command outputs are needed: every shutter
module is moved straight to 0/25/50/75/100 % with the command the Inim app
uses (the SDK's "activate multiple outputs"), and the mapped outputs, if
any, are only a fallback.
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
from datetime import timedelta
from typing import Any

from homeassistant.components.cover import (
    ATTR_POSITION,
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.helpers.entity import DeviceInfo
from inim.prime.native.climate import BLIND_POSITIONS, nearest_blind_position
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    DOMAIN,
    INIM_PRIME_DEVICE_MANUFACTURER,
    SHUTTER_PULSE_MS,
    SHUTTER_OPEN_S,
    SHUTTER_CLOSE_S,
    SHUTTER_FIELD_OPEN,
    SHUTTER_FIELD_CLOSE,
    SHUTTER_PRESET_FIELDS,
    SHUTTER_COMMAND_FIELDS,
)
from .coordinators import InimPrimeOutputsUpdateCoordinator
from .runtime_data import InimPrimeConfigEntry

_LOGGER = logging.getLogger(__name__)

# Real position read from the Smart module (native): every so often when still,
# about once a second while it moves.
_POSITION_REFRESH = timedelta(seconds = 30)
_FOLLOW_INTERVAL_S = 1.0
_FOLLOW_MAX_S = 90

# Default-named shutter-module motor terminals, e.g. "Mod.dom 01 T03" /
# "ModDomot 08 T04". Used only to enumerate the shutter modules (one cover per
# module) and to hide those raw motor relays from the switch platform.
_SHUTTER_LABEL = re.compile(r"(?i)^mod\.?dom(?:ot)?\s*0*(\d+)\s*t0*([34])\b")

_CLOSE_TERMINAL = 3
_OPEN_TERMINAL = 4

# Options key holding the per-shutter command mapping:
#   {"1": {"open": <output_id>, "close": <output_id>}, ...}
OPT_SHUTTER_COMMANDS = "shutter_commands"


def discover_shutters(outputs: dict) -> dict[int, dict[int, int]]:
    """Map shutter module number -> {3: close_relay_id, 4: open_relay_id}.

    A module counts as a shutter only when BOTH its T03 and T04 motor terminals
    are still default-named (on light modules they are renamed).
    """
    modules: dict[int, dict[int, int]] = {}
    for output_id, output in outputs.items():
        label = (output.label or "").replace("\x00", "").strip()
        match = _SHUTTER_LABEL.match(label)
        if not match:
            continue
        module = int(match.group(1))
        terminal = int(match.group(2))
        modules.setdefault(module, {})[terminal] = output_id
    return {
        module: terminals
        for module, terminals in modules.items()
        if _CLOSE_TERMINAL in terminals and _OPEN_TERMINAL in terminals
    }


def _shutter_commands(entry: InimPrimeConfigEntry) -> dict[int, dict[str, int]]:
    """Read the per-shutter open/close command mapping from the options."""
    raw = entry.options.get(OPT_SHUTTER_COMMANDS) or {}
    mapping: dict[int, dict] = {}
    for module, cmds in raw.items():
        try:
            m = int(module)
        except (TypeError, ValueError):
            continue
        entry_map: dict = {}
        for kind in SHUTTER_COMMAND_FIELDS:
            value = (cmds or {}).get(kind)
            if value not in (None, ""):
                try:
                    entry_map[kind] = int(value)
                except (TypeError, ValueError):
                    pass
        name = (cmds or {}).get("name")
        if name:
            entry_map["name"] = str(name).strip()
        if entry_map:
            mapping[m] = entry_map
    return mapping


async def async_setup_entry(hass, entry: InimPrimeConfigEntry, async_add_entities) -> None:
    coordinator = entry.runtime_data.coordinators.outputs
    if coordinator is None:
        return
    # Discover from the full output set: the Mod.dom motor terminals that mark a
    # shutter module aren't on PrimeLAN, so `outputs` (filtered) would hide them.
    shutters = discover_shutters(dict(coordinator.gateway.all_outputs or {}))
    mapping = _shutter_commands(entry)
    # Auto-name from the panel's module table (e.g. "TENDA SALA"); the manual
    # name in the options, if set, wins.
    # Only expose shutters that are actually mapped (open + close commands set in
    # the options). An unmapped shutter can't be driven, so showing it as an
    # unavailable cover is just noise -- it stays out until it's configured.
    direct = coordinator.gateway.supports_shutter_position
    mapped = [
        module for module in sorted(shutters)
        if direct or (
            mapping.get(module, {}).get(SHUTTER_FIELD_OPEN) is not None
            and mapping.get(module, {}).get(SHUTTER_FIELD_CLOSE) is not None
        )
    ]
    module_names: dict[int, str] = {}
    if mapped:
        module_names = await coordinator.gateway.module_labels(max(mapped))
    entities = [
        InimPrimeShutterCover(
            coordinator,
            module,
            open_cmd = mapping.get(module, {}).get(SHUTTER_FIELD_OPEN),
            close_cmd = mapping.get(module, {}).get(SHUTTER_FIELD_CLOSE),
            presets = {
                percent: mapping.get(module, {}).get(field)
                for field, percent in SHUTTER_PRESET_FIELDS.items()
            },
            name = mapping.get(module, {}).get("name") or module_names.get(module),
            direct = direct,
        )
        for module in mapped
    ]
    async_add_entities(entities)


class InimPrimeShutterCover(
    CoordinatorEntity[InimPrimeOutputsUpdateCoordinator],
    CoverEntity,
):
    # Full name (no has_entity_name) so the grouped "Shutters" device is not
    # prepended: the friendly name stays the shutter's own name (e.g. "TENDA SALA").
    _attr_device_class = CoverDeviceClass.SHUTTER

    def __init__(
        self,
        coordinator: InimPrimeOutputsUpdateCoordinator,
        module: int,
        *,
        open_cmd: int | None,
        close_cmd: int | None,
        presets: dict[int, int | None] | None = None,
        name: str | None = None,
        direct: bool = False,
    ) -> None:
        super().__init__(coordinator)
        self._module = module
        # native: the module goes straight to 0/25/50/75/100 (no outputs needed)
        self._direct = direct
        self._open_cmd = open_cmd
        self._close_cmd = close_cmd
        self._pulse = SHUTTER_PULSE_MS / 1000
        # Map target position (%) -> command output. 0 = close, 100 = open,
        # plus any configured partial-open presets (e.g. 25/50/75 %).
        self._positions: dict[int, int] = {}
        if close_cmd is not None:
            self._positions[0] = close_cmd
        if open_cmd is not None:
            self._positions[100] = open_cmd
        for percent, cmd in (presets or {}).items():
            if cmd is not None:
                self._positions[percent] = cmd
        # Optimistic position (no feedback from the Smart module).
        self._position: int | None = None
        # Simulated travel, so the UI shows the shutter moving (estimated time).
        self._moving: int = 0          # +1 opening, -1 closing, 0 still
        self._travel_task: asyncio.Task | None = None

        # These Smart modules have no stop (INIM Home has none either): a
        # command runs the full travel and can't be interrupted. So only
        # open/close, plus the position slider when partial presets exist.
        # Position read from the module (native, Smart modules): None until a
        # read worked; then the cover shows the real position and movement.
        self._real: bool = False
        self._follow_task: asyncio.Task | None = None
        self._unsub_refresh = None

        serial_number = coordinator.serial_number
        # Each shutter is one cover entity named after the shutter, all grouped
        # under a single "Shutters" device (like Zones / Partitions / Timers).
        self._attr_name = name.strip() if name and name.strip() else f"Tapparella {module:02d}"
        # entity_id derives from the shutter name (e.g. cover.tenda_sala), not
        # from the module number.
        self._attr_unique_id = f"{serial_number}_shutter_{module}"
        self._attr_device_info = DeviceInfo(
            identifiers = {(DOMAIN, f"{serial_number}_shutters")},
            name = "Tapparelle",
            model = "Inim Tapparelle",
            manufacturer = INIM_PRIME_DEVICE_MANUFACTURER,
        )


    @property
    def supported_features(self) -> CoverEntityFeature:
        features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE
        # the position slider: always with the direct command, else when
        # partial presets exist
        if self._direct or any(p not in (0, 100) for p in self._positions):
            features |= CoverEntityFeature.SET_POSITION
        return features

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.hass.async_create_task(self._refresh())
        self._unsub_refresh = async_track_time_interval(self.hass, self._periodic, _POSITION_REFRESH)

    async def _periodic(self, _now) -> None:
        if self._follow_task is None and self._travel_task is None:
            await self._refresh()

    async def _refresh(self) -> dict | None:
        """Read the module; True position and movement when it answers."""
        state = await self.coordinator.gateway.shutter_state(self._module)
        if state is None:
            return None
        self._real = True
        self._position = state["position"]
        if state["moving"]:
            self._moving = 1 if state["target"] > state["position"] else -1
        else:
            self._moving = 0
        self.async_write_ha_state()
        if state["moving"] and self._follow_task is None:
            self._follow_task = self.hass.async_create_task(self._follow())
        return state

    async def _follow(self) -> None:
        """Read the module about once a second until the shutter stops."""
        began = time.monotonic()
        try:
            await asyncio.sleep(_FOLLOW_INTERVAL_S)
            while time.monotonic() - began < _FOLLOW_MAX_S:
                state = await self.coordinator.gateway.shutter_state(self._module)
                if state is not None:
                    self._position = state["position"]
                    self._moving = (1 if state["target"] > state["position"] else -1) if state["moving"] else 0
                    self.async_write_ha_state()
                    # a command takes a moment to start the motor
                    if not state["moving"] and time.monotonic() - began > 4:
                        return
                await asyncio.sleep(_FOLLOW_INTERVAL_S)
        finally:
            if self._follow_task is asyncio.current_task():
                self._follow_task = None

    def _start_follow(self) -> None:
        if self._follow_task is None:
            self._follow_task = self.hass.async_create_task(self._follow())

    @property
    def available(self) -> bool:
        # Unmapped shutters can't be driven; show them as unavailable so it's
        # clear they still need an open/close command set in the options.
        return super().available and (
            self._direct or (self._open_cmd is not None and self._close_cmd is not None)
        )

    @property
    def current_cover_position(self) -> int | None:
        # Optimistic: the last commanded position (no feedback from the module).
        return self._position

    @property
    def extra_state_attributes(self) -> dict:
        # the positions the panel has outputs for (the Alarm panel shows them as buttons)
        if self._direct:
            return {"positions": list(BLIND_POSITIONS)}
        return {"positions": sorted(p for p, out in self._positions.items() if out)}

    @property
    def is_opening(self) -> bool:
        return self._moving > 0

    @property
    def is_closing(self) -> bool:
        return self._moving < 0

    @property
    def is_closed(self) -> bool | None:
        # Known only after a command set it; the module gives no feedback.
        if self._position is None:
            return None
        return self._position == 0

    async def _trigger(self, output_id: int | None) -> None:
        if output_id is None:
            return
        await self.coordinator.gateway.set_output(output_id, True)
        await asyncio.sleep(self._pulse)
        await self.coordinator.gateway.set_output(output_id, False)

    async def _send(self, position: int) -> None:
        """Move the shutter: the direct command, else (or if it fails and
        outputs are mapped) the command output for that position."""
        if self._direct:
            try:
                await self.coordinator.gateway.set_shutter_position(self._module, position)
                return
            except Exception as err:  # noqa: BLE001
                if self._positions.get(position) is None:
                    raise
                _LOGGER.warning(
                    "Shutter %d: direct command failed (%r), using the command output", self._module, err,
                )
        await self._trigger(self._positions.get(position))

    async def _go_to(self, position: int) -> None:
        if self._travel_task is not None:
            self._travel_task.cancel()
            self._travel_task = None
        if self._real:
            # the module tells where it is: follow it instead of estimating
            await self._send(position)
            self._start_follow()
            return
        start = self._position
        if start is None:
            # unknown: assume it starts from the other end
            start = 100 if position < 50 else 0
        await self._send(position)
        if start == position:
            self._position, self._moving = position, 0
            self.async_write_ha_state()
            return
        self._position = start
        self._moving = 1 if position > start else -1
        self.async_write_ha_state()
        self._travel_task = self.hass.async_create_task(self._travel(start, position))

    async def _travel(self, start: int, target: int) -> None:
        """Step the optimistic position towards the target over the estimated travel time."""
        # also partial moves (25/50/75 %): time in proportion to the distance
        full = SHUTTER_OPEN_S if target > start else SHUTTER_CLOSE_S
        seconds = full * abs(target - start) / 100
        steps = max(1, round(seconds * 2))  # about two updates a second
        try:
            for i in range(1, steps + 1):
                await asyncio.sleep(seconds / steps)
                self._position = round(start + (target - start) * i / steps)
                if i == steps:
                    self._moving = 0
                self.async_write_ha_state()
        finally:
            if self._travel_task is asyncio.current_task():
                self._travel_task = None

    async def async_will_remove_from_hass(self) -> None:
        if self._unsub_refresh is not None:
            self._unsub_refresh()
        if self._follow_task is not None:
            self._follow_task.cancel()
        if self._travel_task is not None:
            self._travel_task.cancel()
        await super().async_will_remove_from_hass()

    async def async_open_cover(self, **kwargs: Any) -> None:
        await self._go_to(100)

    async def async_close_cover(self, **kwargs: Any) -> None:
        await self._go_to(0)

    async def async_set_cover_position(self, **kwargs: Any) -> None:
        # Snap the requested position to the nearest configured command.
        target = int(kwargs[ATTR_POSITION])
        if self._direct:
            await self._go_to(nearest_blind_position(target))
            return
        nearest = min(self._positions, key = lambda p: abs(p - target))
        await self._go_to(nearest)
