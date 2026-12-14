"""Roller shutters (tapparelle): the "Modulo tapparella Smart" home automation modules.

Native connection only. Each shutter module is one cover, moved straight to
0 / 25 / 50 / 75 / 100 % with the command the Inim app uses (the SDK's
"activate multiple outputs", see inim.prime.native.climate); the module runs
the travel itself and has no stop. The real position is read from the module:
every so often while still, about once a second while it moves.

The modules are found from their default-named motor terminals ("Mod.dom 01
T03" / "T04"), which are also kept out of the switch platform.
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
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from inim.prime.native.climate import BLIND_POSITIONS, nearest_blind_position

from .const import DOMAIN, INIM_PRIME_DEVICE_MANUFACTURER
from .coordinators import InimPrimeOutputsUpdateCoordinator
from .runtime_data import InimPrimeConfigEntry

_LOGGER = logging.getLogger(__name__)

# Real position read from the Smart module: every so often when still,
# about once a second while it moves.
_POSITION_REFRESH = timedelta(seconds = 30)
_FOLLOW_INTERVAL_S = 1.0
_FOLLOW_MAX_S = 90

# Default-named shutter-module motor terminals, e.g. "Mod.dom 01 T03" /
# "ModDomot 08 T04". Used to enumerate the shutter modules (one cover per
# module) and to hide those raw motor relays from the switch platform.
_SHUTTER_LABEL = re.compile(r"(?i)^mod\.?dom(?:ot)?\s*0*(\d+)\s*t0*([34])\b")

_CLOSE_TERMINAL = 3
_OPEN_TERMINAL = 4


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


async def async_setup_entry(hass, entry: InimPrimeConfigEntry, async_add_entities) -> None:
    coordinator = entry.runtime_data.coordinators.outputs
    if coordinator is None or not coordinator.gateway.supports_shutter_position:
        return
    # Discover from the full output set: the Mod.dom motor terminals that mark a
    # shutter module aren't among the shown outputs.
    shutters = sorted(discover_shutters(dict(coordinator.gateway.all_outputs or {})))
    if not shutters:
        return
    # Named after the panel's module table (e.g. "TENDA SALA").
    names = await coordinator.gateway.module_labels(max(shutters))
    async_add_entities(
        InimPrimeShutterCover(coordinator, module, names.get(module)) for module in shutters
    )


class InimPrimeShutterCover(
    CoordinatorEntity[InimPrimeOutputsUpdateCoordinator],
    CoverEntity,
):
    # Full name (no has_entity_name) so the grouped "Shutters" device is not
    # prepended: the friendly name stays the shutter's own name (e.g. "TENDA SALA").
    _attr_device_class = CoverDeviceClass.SHUTTER
    # No stop: the module runs the whole travel (the Inim app has none either).
    _attr_supported_features = (
        CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.SET_POSITION
    )

    def __init__(
        self,
        coordinator: InimPrimeOutputsUpdateCoordinator,
        module: int,
        name: str | None = None,
    ) -> None:
        super().__init__(coordinator)
        self._module = module
        self._position: int | None = None
        self._moving: int = 0          # +1 opening, -1 closing, 0 still
        self._follow_task: asyncio.Task | None = None
        self._unsub_refresh = None

        serial_number = coordinator.serial_number
        self._attr_name = name.strip() if name and name.strip() else f"Tapparella {module:02d}"
        self._attr_unique_id = f"{serial_number}_shutter_{module}"
        self._attr_device_info = DeviceInfo(
            identifiers = {(DOMAIN, f"{serial_number}_shutters")},
            name = "Tapparelle",
            model = "Inim Tapparelle",
            manufacturer = INIM_PRIME_DEVICE_MANUFACTURER,
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.hass.async_create_task(self._refresh())
        self._unsub_refresh = async_track_time_interval(self.hass, self._periodic, _POSITION_REFRESH)

    async def async_will_remove_from_hass(self) -> None:
        if self._unsub_refresh is not None:
            self._unsub_refresh()
        if self._follow_task is not None:
            self._follow_task.cancel()
        await super().async_will_remove_from_hass()

    # --- position, read from the module ---------------------------------

    def _apply(self, state: dict) -> None:
        self._position = state["position"]
        self._moving = (1 if state["target"] > state["position"] else -1) if state["moving"] else 0
        self.async_write_ha_state()

    async def _periodic(self, _now) -> None:
        if self._follow_task is None:
            await self._refresh()

    async def _refresh(self) -> None:
        state = await self.coordinator.gateway.shutter_state(self._module)
        if state is None:
            return
        self._apply(state)
        if state["moving"]:
            self._start_follow()

    async def _follow(self) -> None:
        """Read the module about once a second until the shutter stops."""
        began = time.monotonic()
        try:
            await asyncio.sleep(_FOLLOW_INTERVAL_S)
            while time.monotonic() - began < _FOLLOW_MAX_S:
                state = await self.coordinator.gateway.shutter_state(self._module)
                if state is not None:
                    self._apply(state)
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
    def current_cover_position(self) -> int | None:
        return self._position

    @property
    def extra_state_attributes(self) -> dict:
        # the positions it can go to (the Alarm panel shows them as buttons)
        return {"positions": list(BLIND_POSITIONS)}

    @property
    def is_opening(self) -> bool:
        return self._moving > 0

    @property
    def is_closing(self) -> bool:
        return self._moving < 0

    @property
    def is_closed(self) -> bool | None:
        if self._position is None:
            return None
        return self._position == 0

    # --- commands -------------------------------------------------------

    async def _go_to(self, position: int) -> None:
        try:
            await self.coordinator.gateway.set_shutter_position(self._module, position)
        except (ConnectionError, TimeoutError, OSError) as err:
            raise HomeAssistantError(f"{self.name}: the panel did not take the command ({err})") from err
        self._start_follow()

    async def async_open_cover(self, **kwargs: Any) -> None:
        await self._go_to(100)

    async def async_close_cover(self, **kwargs: Any) -> None:
        await self._go_to(0)

    async def async_set_cover_position(self, **kwargs: Any) -> None:
        # the module goes to 0 / 25 / 50 / 75 / 100: the nearest one
        await self._go_to(nearest_blind_position(int(kwargs[ATTR_POSITION])))
