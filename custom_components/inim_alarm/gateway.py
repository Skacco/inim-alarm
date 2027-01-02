"""Gateway that unifies the native and PrimeLAN backends behind a single API.

Coordinators and entities talk only to this gateway; they never import from
inim.prime.native or inim.prime.primelan directly. When both backends are
configured, native is preferred for everything it supports; PrimeLAN remains
the only source for GSM, system faults, log events, and output dimming until
native grows those features. Outputs come from native when it is configured
(faster), otherwise from PrimeLAN (which also reports dimming levels).
"""
from __future__ import annotations

from datetime import date, datetime, time as time_of_day
import asyncio
import re
import time
from dataclasses import replace
from types import MappingProxyType

from .adapters.native_adapter import NativeAdapter
from .adapters.smartliving_adapter import SmartLivingAdapter
from .models.timers import UnifiedTimer
from .adapters.primelan_adapter import PrimelanAdapter

from .models.gsm import UnifiedGSM
from .models.log_events import LogPage, UnifiedLogEvent
from .models.outputs import UnifiedOutput
from .models.scenarios import UnifiedScenario
from .models.partitions import UnifiedPartition, UnifiedArmingStatus, UnifiedPartitionState
from .models.system_faults import UnifiedSystemFaults, SMARTLIVING_SYSTEM_FAULTS, SMARTLIVING_PANEL_FLAGS
from .models.zones import UnifiedZoneState, UnifiedZone

from .const import LINK_SUSPEND_DEFAULT_MINUTES
from .exceptions import InimPrimeFeatureNotSupportedError

# "Mod.dom 01 T01", "ModDomot 09 T02", ... -- a domotic module's internal
# terminals, reported as zones by the panel but not real alarm zones.
_MODULE_ZONE_LABEL = re.compile(r"(?i)^mod\.?dom(?:ot)?\s*\d+\s*t\d")


_DEFAULT_PARTITION_LABEL = re.compile(r"^AREA\s*\d+$", re.IGNORECASE)


_DEFAULT_TIMER_LABEL = re.compile(r"(?i)^TIMER\s*\d+$")


def _is_default_timer_label(label: str | None) -> bool:
    cleaned = (label or "").replace("\x00", "").strip()
    return not cleaned or bool(_DEFAULT_TIMER_LABEL.match(cleaned))


def _is_default_partition_label(label: str | None) -> bool:
    # The panel pads names with spaces and NUL bytes ("AREA       013 \x00").
    cleaned = (label or "").replace("\x00", "").strip()
    return bool(cleaned) and bool(_DEFAULT_PARTITION_LABEL.match(cleaned))


# Terminal names the panel gives by default (board, then number, then terminal)
_DEFAULT_TERMINAL_NAME = re.compile(
    r"(?i)^\s*(centrale|espans\.?|expander|tastiera|mod\.?\s*dom\.?|moddomot|lettore|sens\.\s*bus|stazalim|nebbiog\.?)"
    r"\s*\d*\s+T\d{2}D?\s*$"
)


async def _search_log(read_times, target: datetime, start: datetime, length: int, width: int) -> int:
    """Where the newest event not after `target` is (see find_log_offset), in a
    log of `length` events that begins at `start`, reading `width` at a time."""
    low, low_time = -1, None
    high, high_time = length, start
    offset, tries = 0, 0
    while True:
        times = await read_times(offset, width)
        if not times:
            high = offset
        elif times[0] <= target:
            high, high_time = offset, times[0]
        elif times[-1] > target:
            low, low_time = offset + len(times) - 1, times[-1]
        else:   # the day starts within these
            return offset + next(i for i, when in enumerate(times) if when <= target)
        if high - low <= 20 or low_time is None:
            return max(low, 0)
        tries += 1
        span = (low_time - high_time).total_seconds()
        share = (low_time - target).total_seconds() / span if span > 0 else 0.5
        # events are not evenly spread: after two guesses just halve
        if tries > 2 or not 0 <= share <= 1:
            share = 0.5
        guess = low + int((high - low) * share) - width // 2
        offset = min(max(guess, low + 1), high - 1)


class InimPrimeGateway:

    def __init__(
            self,
            native: NativeAdapter | None = None,
            primelan: PrimelanAdapter | None = None,
            smartliving: SmartLivingAdapter | None = None,
    ) -> None:
        if native is None and primelan is None and smartliving is None:
            raise ValueError("InimPrimeGateway requires at least one backend")

        self._native = native
        self._primelan = primelan
        # SmartLiving panels: a backend of its own, never combined with the
        # Prime ones. It serves zones, areas and their commands.
        self._log_start: tuple[date, date | None, int] | None = None   # (day read, oldest event, length)
        self._smartliving = smartliving
        # Output labels from PrimeLAN, used to name native outputs whose
        # label the native protocol does not carry.
        self._primelan_output_labels: dict[int, str] | None = None
        # During setup the labels are loaded by load_primelan_output_labels()
        # at a chosen moment; update_outputs() must not fetch them meanwhile.
        self.defer_output_labels: bool = False
        # While an alarm command waits for its confirmation, routine polls
        # (zones, outputs, timers, thermostats) answer from their cache: the
        # native link serves one request at a time and would make it queue.
        self._poll_released = asyncio.Event()
        self._poll_released.set()
        self._poll_hold_timer: asyncio.TimerHandle | None = None
        # False (default) = show only the outputs PrimeLAN publishes to the
        # linked user (matched on terminal id), like the panel apps. True = also
        # show the panel's internal/mainboard outputs that aren't on PrimeLAN.
        self.show_hidden_outputs: bool = False
        # Native: show only the outputs this panel user may command (0 = all),
        # read from the panel's user table (see load_output_user)
        self.output_user: int = 0
        self._user_outputs: frozenset[int] | None = None
        # Hide areas still named like the panel default ("AREA 013").
        self.hide_unused_partitions: bool = False
        # Connection suspended by the user (see suspend_link): until when
        # (Unix time), and who to tell when it changes.
        self._suspended_until: float | None = None
        self._suspend_timer: asyncio.TimerHandle | None = None
        self._suspend_listeners: list = []
        # how long a suspension lasts before it ends by itself (minutes)
        self.link_suspend_minutes: float = LINK_SUSPEND_DEFAULT_MINUTES

        # Preferred backend for anything both sides support equally.

        self._preferred: NativeAdapter | PrimelanAdapter | SmartLivingAdapter = (
            native or primelan or smartliving
        )

    # ------------------------------------------------------------------
    # Suspension of the connection on the user's request (e.g. while
    # Prime/STUDIO or SmartLeague programs or updates the panel): Native,
    # PrimeLAN or SmartLiving are closed, the entities keep their last
    # values, commands are refused. It
    # ends by itself after the time given.
    # ------------------------------------------------------------------
    @property
    def supports_link_suspend(self) -> bool:
        return self._native is not None or self._primelan is not None or self._smartliving is not None

    @property
    def link_suspended(self) -> bool:
        return self._suspended_until is not None

    @property
    def link_suspended_until(self) -> float | None:
        return self._suspended_until

    def add_suspend_listener(self, callback) -> "callable":
        self._suspend_listeners.append(callback)
        return lambda: self._suspend_listeners.remove(callback) if callback in self._suspend_listeners else None

    def _notify_suspend(self) -> None:
        for callback in list(self._suspend_listeners):
            callback()

    async def suspend_link(self, seconds: float) -> None:
        if not self.supports_link_suspend:
            raise InimPrimeFeatureNotSupportedError("No connection to suspend")
        self._suspended_until = time.time() + seconds
        if self._suspend_timer is not None:
            self._suspend_timer.cancel()
        loop = asyncio.get_running_loop()
        self._suspend_timer = loop.call_later(seconds, lambda: loop.create_task(self.resume_link()))
        self._notify_suspend()
        for adapter in (self._native, self._primelan, self._smartliving):
            if adapter is not None:
                await adapter.suspend()

    async def resume_link(self) -> None:
        if self._suspend_timer is not None:
            self._suspend_timer.cancel()
            self._suspend_timer = None
        if self._suspended_until is None:
            return
        self._suspended_until = None
        for adapter in (self._native, self._primelan, self._smartliving):
            if adapter is not None:
                await adapter.unsuspend()
        self._notify_suspend()

    # ------------------------------------------------------------------
    # Capabilities -- used by __init__.py / platform files to decide which
    # coordinators & entities to set up at all.
    # ------------------------------------------------------------------
    @property
    def supports_zones(self) -> bool:
        return self._native is not None or self._primelan is not None or self._smartliving is not None

    @property
    def supports_partitions(self) -> bool:
        return self._native is not None or self._primelan is not None or self._smartliving is not None

    @property
    def supports_gsm(self) -> bool:
        # native: from the Nexus record, when the panel has one
        return self._primelan is not None or self._native is not None or self._smartliving_extras

    @property
    def supports_system_faults(self) -> bool:
        return self._native is not None or self._primelan is not None or self._smartliving_extras

    @property
    def supports_log_events(self) -> bool:
        return self._native is not None or self._primelan is not None or (
            self._smartliving is not None and self._smartliving.has_event_log
        )

    @property
    def supports_outputs(self) -> bool:
        return self._native is not None or self._primelan is not None or self._smartliving is not None

    @property
    def supports_scenarios(self) -> bool:
        return self._native is not None or self._primelan is not None or self._smartliving is not None

    @property
    def supports_timers(self) -> bool:
        return self._native is not None or self._smartliving_timers

    @property
    def supports_timer_control(self) -> bool:
        """Enable/disable and times: Prime (native, firmware 4 and later) and SmartLiving."""
        if self._native is not None:
            return self._native.timers_writable
        return self._smartliving_timers

    @property
    def _smartliving_extras(self) -> bool:
        return self._smartliving is not None and self._smartliving.supports_extras

    def _smartliving_has(self, feature: str) -> bool:
        return self._smartliving is not None and bool(getattr(self._smartliving, f"supports_{feature}", False))

    @property
    def _smartliving_timers(self) -> bool:
        """SmartLiving timers (10100 6.x, 1050 5.x): read only."""
        return self._smartliving is not None and self._smartliving.supports_timers

    @property
    def supports_radio(self) -> bool:
        return self._native is not None or self._smartliving_has("radio")

    @property
    def native_adapter(self) -> NativeAdapter | None:
        return self._native

    @property
    def primelan_adapter(self) -> PrimelanAdapter | None:
        return self._primelan

    @property
    def smartliving_adapter(self) -> SmartLivingAdapter | None:
        return self._smartliving

    @property
    def timers(self) -> MappingProxyType[int, UnifiedTimer] | None:
        """Timers with a custom name (the default "TIMER 0xx" ones are unused)."""
        source = self._native or (self._smartliving if self._smartliving_timers else None)
        if source is None:
            return None
        return MappingProxyType({
            tid: t for tid, t in source.timers.items() if not _is_default_timer_label(t.label)
        })

    def hold_polling(self, seconds: float) -> None:
        """Pause routine polls until release_polling(), at most `seconds`."""
        if self._poll_hold_timer is not None:
            self._poll_hold_timer.cancel()
        self._poll_released.clear()
        self._poll_hold_timer = asyncio.get_running_loop().call_later(
            seconds, self.release_polling
        )

    def release_polling(self) -> None:
        if self._poll_hold_timer is not None:
            self._poll_hold_timer.cancel()
            self._poll_hold_timer = None
        self._poll_released.set()

    def _polling_held(self) -> bool:
        return not self._poll_released.is_set()

    async def _wait_polling_released(self) -> None:
        """Routine PrimeLAN polls wait here while a command is in progress.

        The panel answers PrimeLAN requests slowly when several run at once
        (measured: a command takes ~1s alone, 4-6s next to other requests).
        """
        await self._poll_released.wait()

    async def update_timers(self) -> MappingProxyType[int, UnifiedTimer]:
        if self._native is None and self._smartliving_timers:
            await self._smartliving.update_timers()
            return self.timers
        if self._native is None:
            raise InimPrimeFeatureNotSupportedError("Timers require the native protocol")
        if self._polling_held() and self.timers:
            return self.timers
        await self._native.update_timers()
        return self.timers

    async def set_timer_enabled(self, timer_id: int, enabled: bool) -> None:
        if self._native is None and self._smartliving_timers:
            await self._smartliving.set_timer_enabled(timer_id, enabled)
            return
        if self._native is None:
            raise InimPrimeFeatureNotSupportedError("Timers require the native protocol")
        await self._native.set_timer_enabled(timer_id, enabled)

    @property
    def timer_ids_from_one(self) -> bool:
        """SmartLiving timer ids are 1-based (the native ones 0-based)."""
        return self._native is None and self._smartliving_timers

    async def set_timer_day(self, timer_id: int, day: int, slots: list[tuple[str, str]]) -> tuple:
        if self._native is None and self._smartliving_has("timer_programs"):
            return await self._smartliving.set_timer_day(timer_id, day, slots)
        if self._native is None:
            raise InimPrimeFeatureNotSupportedError("Timers require the native protocol")
        return await self._native.set_timer_day(timer_id, day, slots)

    async def set_timer_astro(self, timer_id: int, offsets: tuple[int, int] | None) -> None:
        if self.timer_ids_from_one:
            # SmartLiving timers are always ordinary
            if offsets is None:
                return
            raise ValueError("SmartLiving: no astronomical timers")
        if self._native is None:
            raise InimPrimeFeatureNotSupportedError("Timers require the native protocol")
        await self._native.set_timer_astro(timer_id, offsets)

    async def set_timer_exceptions(self, timer_id: int, items: list) -> None:
        if self._native is None and self._smartliving_has("timer_programs"):
            await self._smartliving.set_timer_exceptions(timer_id, items)
            return
        if self._native is None:
            raise InimPrimeFeatureNotSupportedError("Timers require the native protocol")
        await self._native.set_timer_exceptions(timer_id, items)

    @property
    def backends_active(self) -> list[str]:
        active = []
        if self._native is not None:
            active.append("native")
        if self._primelan is not None:
            active.append("primelan")
        if self._smartliving is not None:
            active.append("smartliving")
        return active

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def connect(self) -> None:
        # The Native TCP link and the PrimeLAN HTTPS session are independent, so
        # open them concurrently -- the slow PrimeLAN TLS handshake no longer
        # waits for (or adds to) the Native connect.
        tasks = []
        if self._native is not None:
            tasks.append(self._native.connect())
        if self._primelan is not None:
            tasks.append(self._primelan.connect())
        if self._smartliving is not None:
            tasks.append(self._smartliving.connect())
        if tasks:
            await asyncio.gather(*tasks)

    async def close(self) -> None:
        if self._native is not None:
            await self._native.close()
        if self._primelan is not None:
            await self._primelan.close()
        if self._smartliving is not None:
            await self._smartliving.close()

    # ------------------------------------------------------------------
    # Cached reads -- no I/O. Safe to call from anywhere, anytime.
    # ------------------------------------------------------------------
    @property
    def zones(self) -> MappingProxyType[int, UnifiedZone]:
        zones = self._preferred.zones
        # The domotic modules' internal T01/T02 terminals show up as "zones"
        # (e.g. "Mod.dom 01 T01") but aren't real alarm zones -- hide them.
        filtered = {
            zid: z for zid, z in zones.items()
            if not _MODULE_ZONE_LABEL.match((z.label or "").replace("\x00", "").strip())
        }
        if len(filtered) == len(zones):
            return zones
        return MappingProxyType(filtered)

    @property
    def partitions(self) -> MappingProxyType[int, UnifiedPartition]:
        partitions = self._preferred.partitions
        if not self.hide_unused_partitions:
            return partitions
        return MappingProxyType({
            pid: p for pid, p in partitions.items() if not _is_default_partition_label(p.label)
        })

    @property
    def all_partitions(self) -> MappingProxyType[int, UnifiedPartition]:
        """Every partition, including the hidden unused ones."""
        return self._preferred.partitions

    @property
    def supports_thermostats(self) -> bool:
        return self._native is not None or self._smartliving_has("thermostats")

    @property
    def thermostats(self) -> dict:
        if self._native is None and self._smartliving_has("thermostats"):
            return self._smartliving.thermostats
        return self._native.thermostats if self._native is not None else {}

    async def update_thermostats(self) -> dict:
        if self._native is None and self._smartliving_has("thermostats"):
            return await self._smartliving.update_thermostats()
        if self._native is None:
            return {}
        if self._polling_held() and self.thermostats:
            return self.thermostats
        return await self._native.update_thermostats()

    @property
    def terminal_ids_are_physical(self) -> bool:
        """Native: zone and output ids are terminal ids (see models.terminal_map)."""
        return self._native is not None

    @property
    def system_faults_known(self) -> frozenset | None:
        """The faults this panel reports (None: all); SmartLiving reports fewer."""
        if self._native is None and self._primelan is None and self._smartliving_extras:
            return SMARTLIVING_SYSTEM_FAULTS
        return None

    @property
    def smartliving_panel_flags(self) -> tuple:
        """The panel flags a SmartLiving 6.x reports (the Prime's come with
        supports_line_resistances)."""
        if self._native is None and self._primelan is None and self._smartliving_extras:
            return SMARTLIVING_PANEL_FLAGS
        return ()

    @property
    def supports_line_resistances(self) -> bool:
        """Native and SmartLiving: resistance, balancing and state of each line."""
        return self._native is not None or self._smartliving_has("lines")

    @property
    def line_resistances(self) -> dict:
        if self._native is None and self._smartliving_has("lines"):
            return self._smartliving.lines
        return self._native.lines if self._native is not None else {}

    async def update_line_resistances(self) -> dict:
        if self._native is None and self._smartliving_has("lines"):
            return await self._smartliving.update_lines()
        if self._native is None:
            return {}
        if self._polling_held() and self.line_resistances:
            return self.line_resistances
        return await self._native.update_line_resistances()

    @property
    def radio(self) -> dict:
        if self._native is None and self._smartliving_has("radio"):
            return self._smartliving.radio
        return self._native.radio if self._native is not None else {}

    @property
    def supports_peripherals(self) -> bool:
        return self._native is not None or self._smartliving_has("peripherals")

    async def update_peripherals(self, force: bool = False) -> list:
        """Bus peripherals (native, SmartLiving 6.x); read on demand, cached a minute."""
        if self._native is None and self._smartliving_has("peripherals"):
            return await self._smartliving.update_peripherals()
        if self._native is None:
            return []
        if self._polling_held() and self._native.peripherals is not None:
            return self._native.peripherals
        if force:
            return await self._native.update_peripherals(max_age = 5)
        return await self._native.update_peripherals()

    async def update_radio(self) -> dict:
        if self._native is None and self._smartliving_has("radio"):
            return await self._smartliving.update_radio()
        if self._native is None:
            return {}
        if self._polling_held() and self.radio:
            return self.radio
        return await self._native.update_radio()

    async def shutter_state(self, module: int) -> dict | None:
        """Position read from a shutter module (native only), or None."""
        if self._native is None:
            return None
        return await self._native.shutter_state(module)

    @property
    def supports_shutter_position(self) -> bool:
        """Shutter modules go straight to 0/25/50/75/100 (native only)."""
        return self._native is not None

    async def set_shutter_position(self, module: int, position: int) -> None:
        if self._native is None:
            raise InimPrimeFeatureNotSupportedError("Shutter positions require Native")
        await self._native.set_shutter_position(module, position)

    @property
    def supports_icons(self) -> bool:
        """The panel's icon table (native only)."""
        return self._native is not None

    async def icons(self) -> dict:
        if self._native is None:
            raise InimPrimeFeatureNotSupportedError("Icons require Native")
        return await self._native.icons()

    async def icon_users(self) -> dict[int, list[dict]]:
        """{icon number: [{"kind": "scenario" | "output_on" | "output_off" | "shortcut", "name": ...}]}:
        the scenarios, shown outputs and keypad shortcuts that use each icon."""
        if self._native is None:
            return {}
        scenarios = dict(self.scenarios or {})
        outputs = dict(self.outputs or {})
        users = await self._native.icon_users(sorted(scenarios), sorted(outputs))
        names = {
            "scenario": {sid: s.label or f"Scenario {sid + 1}" for sid, s in scenarios.items()},
            "output": {oid: o.label or f"Uscita {oid}" for oid, o in outputs.items()},
        }
        def name(kind: str, i: int) -> str:
            if kind == "shortcut":
                return str(i)   # the keypad shortcut's number (1..38)
            return names["scenario" if kind == "scenario" else "output"].get(i, str(i))
        # scenarios first, then outputs, the keypad shortcuts last: the
        # panel shows the first one on the tile ("Totale +1")
        rank = {"scenario": 0, "output_on": 1, "output_off": 1, "shortcut": 2}
        return {
            n: [{"kind": kind, "name": name(kind, i)}
                for kind, i in sorted(items, key = lambda item: rank.get(item[0], 3))]
            for n, items in users.items()
        }

    async def set_icon(self, number: int, pixels):
        if self._native is None:
            raise InimPrimeFeatureNotSupportedError("Icons require Native")
        return await self._native.set_icon(number, pixels)

    @property
    def thermostat_programs(self) -> dict:
        """{index: ThermostatProgram}: mode, season, set points (Native, or
        SmartLiving keypad thermostats)."""
        if self._native is None and self._smartliving_has("thermostats"):
            return self._smartliving.thermostat_programs
        return self._native.thermostat_programs if self._native is not None else {}

    async def set_thermostat(self, index: int, what: str, value, day: int | None = None):
        if self._native is None and self._smartliving_has("thermostats"):
            return await self._smartliving.set_thermostat(index, what, value, day)
        if self._native is None:
            raise InimPrimeFeatureNotSupportedError("Thermostat control requires Native")
        return await self._native.set_thermostat(index, what, value, day)

    async def module_labels(self, count: int) -> dict[int, str]:
        """Domotic-module names from native memory ({module_number: name}).

        Used to auto-name shutters (module 1 -> 'TENDA SALA', ...). Returns {}
        when native isn't configured or the read fails (names are cosmetic).
        """
        if self._native is None:
            return {}
        # Names are cached after the first successful read: the read goes
        # through the single Native connection and would otherwise queue behind
        # the polling (slow options screen). A rename on the panel shows up
        # after the integration is reloaded.
        cached = getattr(self, "_module_labels_cache", None)
        if cached is not None and cached[0] >= count:
            return {k: v for k, v in cached[1].items() if k <= count}
        from .const import MODULE_LABELS_ADDRESS, MODULE_LABEL_SIZE
        try:
            data = await self._native.read_memory(
                MODULE_LABELS_ADDRESS, count * MODULE_LABEL_SIZE
            )
        except Exception:  # noqa: BLE001 - cosmetic; fall back to default names
            return {}
        labels: dict[int, str] = {}
        for index in range(count):
            raw = data[index * MODULE_LABEL_SIZE:(index + 1) * MODULE_LABEL_SIZE]
            name = raw.split(b"\x00", 1)[0].decode("latin-1").strip()
            if name:
                labels[index + 1] = name
        self._module_labels_cache = (count, labels)
        return labels

    @property
    def all_outputs(self) -> MappingProxyType[int, UnifiedOutput] | None:
        """Every output the backend exposes, named but NOT filtered by PrimeLAN
        membership. Shutter discovery needs this: the Mod.dom motor terminals
        (T03/T04) that identify a shutter module aren't published on PrimeLAN,
        so they'd be missing from `outputs` and no shutter would be found."""
        if self._native is not None:
            outputs = dict(self._native.outputs)
            labels = self._primelan_output_labels or {}
            # Name native outputs from PrimeLAN where the native label is empty
            # (matched on terminal id).
            if labels:
                outputs = {
                    oid: (replace(o, label = labels[oid]) if (not o.label and oid in labels) else o)
                    for oid, o in outputs.items()
                }
            return MappingProxyType(outputs)
        if self._smartliving is not None:
            return self._smartliving.outputs
        return self._primelan.outputs if self._primelan is not None else None

    @property
    def outputs(self) -> MappingProxyType[int, UnifiedOutput] | None:
        # Native is preferred for outputs (much faster polling); PrimeLAN is
        # used only when native isn't configured. Native has no dimming, so
        # dimmers are on/off when native is active.
        outputs = self.all_outputs
        if outputs is None:
            return None
        labels = self._primelan_output_labels or {}
        # Show only the outputs PrimeLAN publishes to the linked user (matched on
        # terminal id, which the two backends share). This drops the panel's
        # internal/mainboard outputs (SIRENA, STATO IMPIANTO, mainboard
        # garage/aux, ...) that aren't on PrimeLAN.
        if self._native is not None and self._user_outputs is not None:
            # the chosen user's outputs (the same list PrimeLAN would give)
            outputs = MappingProxyType({oid: o for oid, o in outputs.items() if oid in self._user_outputs})
        elif self._native is not None and labels and not self.show_hidden_outputs:
            outputs = MappingProxyType({oid: o for oid, o in outputs.items() if oid in labels})
        elif self._native is not None and not labels:
            # every output (no user, no PrimeLAN): the terminals still named as
            # the panel names them ("Centrale    T01D", "Espans. 02 T05D") are
            # left out, like PrimeLAN leaves them out
            outputs = MappingProxyType({
                oid: o for oid, o in outputs.items() if not _DEFAULT_TERMINAL_NAME.match(o.label or "")
            })
        return outputs

    @property
    def hidden_outputs(self) -> dict[int, str]:
        """Native outputs that are programmed but not shown as entities (not on
        PrimeLAN, or not the chosen user's): {output id: name}, for the
        Morsettiera to show them greyed. Unused terminals (default names) are left out."""
        if self._native is None:
            return {}
        shown = self.outputs or {}
        return {
            oid: o.label for oid, o in (self.all_outputs or {}).items()
            if oid not in shown and o.label and not _DEFAULT_TERMINAL_NAME.match(o.label)
        }

    @property
    def supports_output_user(self) -> bool:
        return self._native is not None and self._native.supports_output_user

    async def load_output_user(self) -> None:
        """Read the chosen user's outputs once (setup)."""
        if not self.output_user or not self.supports_output_user:
            return
        try:
            self._user_outputs = await self._native.user_output_terminals(self.output_user)
        except Exception:  # noqa: BLE001 - without it every output is shown
            self._user_outputs = None

    async def output_user_choices(self) -> dict[int, str]:
        """{user number: name}, for the options form."""
        if not self.supports_output_user:
            return {}
        names = await self._native.user_names()
        # users never named keep the panel's default ("CODICE 007"): left out,
        # except the one already chosen
        return {
            n: name for n, name in names.items()
            if n == self.output_user or not re.fullmatch(r"(?i)codice\s+\d+", name.strip())
        }

    @property
    def scenarios(self) -> MappingProxyType[int, UnifiedScenario] | None:
        if self._smartliving is not None:
            return self._smartliving.scenarios
        if self._native is not None:
            return self._native.scenarios
        return self._primelan.scenarios if self._primelan is not None else None

    @property
    def scenario_areas(self) -> dict[int, frozenset[int]]:
        """Areas each scenario arms, when the panel tells (native, SmartLiving)."""
        if self._native is not None:
            return self._native.scenario_areas
        return {
            sid: frozenset(area for area, mode in modes.items() if mode in ("total", "partial", "instant"))
            for sid, modes in self.scenario_modes.items()
        }

    @property
    def scenario_modes(self) -> dict[int, dict[int, str]]:
        """SmartLiving: {scenario: {area: mode}}, as programmed."""
        return self._smartliving.scenario_modes if self._smartliving is not None else {}

    @property
    def gsm(self) -> UnifiedGSM | None:
        if self._native is None and self._smartliving_extras:
            return self._smartliving.gsm
        if self._native is not None and self._native.has_nexus is not False:
            if self._native.gsm is not None or self._primelan is None:
                return self._native.gsm
        return self._primelan.gsm if self._primelan is not None else None

    @property
    def system_faults(self) -> UnifiedSystemFaults | None:
        if self._native is not None:
            return self._native.system_faults
        if self._primelan is None and self._smartliving_extras:
            return self._smartliving.system_faults
        return self._primelan.system_faults if self._primelan is not None else None

    def partition_state(self, partition_id: int) -> UnifiedPartitionState | None:
        """The area's state now. On the Prime native link an area stays "tamper"
        until its memories are cleared, while its zones go back at once (seen on a
        real panel): it is going on only while one of them is tampered with."""
        partition = self.get_partition(partition_id)
        state = partition.partition_state if partition else None
        if state is UnifiedPartitionState.TAMPER and self._native is not None and not any(
                partition_id in (zone.partitions or ()) and zone.tampered for zone in self._native.zones.values()):
            return UnifiedPartitionState.OK
        return state

    @property
    def count_bypassed_zones(self) -> int:
        return self._preferred.count_bypassed_zones

    @property
    def count_zone_alarm_memories(self) -> int:
        return self._preferred.count_zone_alarm_memories

    @property
    def count_partition_alarm_memories(self) -> int:
        return self._preferred.count_partition_alarm_memories

    def get_zone(self, zone_id: int) -> UnifiedZone | None:
        return self._preferred.get_zone(zone_id)

    def get_partition(self, partition_id: int) -> UnifiedPartition | None:
            return self._preferred.get_partition(partition_id)

    # State reported by a panel event (webhook): applied to the cache the
    # entities read, until the next poll replaces it.
    def apply_zone_state(self, zone_id: int, state: UnifiedZoneState) -> bool:
        return self._preferred.apply_zone_state(zone_id, state)

    def apply_partition_changes(self, partition_id: int, **changes) -> bool:
        return self._preferred.apply_partition_changes(partition_id, **changes)

    def apply_output_state(self, output_id: int, state: bool) -> bool:
        backend = self._native or self._smartliving or self._primelan
        return backend is not None and backend.apply_output_state(output_id, state)

    # ------------------------------------------------------------------
    # Refreshes -- do I/O, overwrite the cache, return it. Coordinators call
    # these on their own poll schedule via _async_update_data().
    # ------------------------------------------------------------------
    async def update_zones(self) -> MappingProxyType[int, UnifiedZone]:
        if self._polling_held() and self.zones:
            return self.zones
        return await self._preferred.update_zones()

    async def update_partitions(self) -> MappingProxyType[int, UnifiedPartition]:
        return await self._preferred.update_partitions()

    @property
    def uses_primelan_output_labels(self) -> bool:
        """Native outputs filtered/named from PrimeLAN (both backends)."""
        return self._native is not None and self._primelan is not None

    @property
    def primelan_output_labels(self) -> dict[int, str] | None:
        return self._primelan_output_labels

    def set_primelan_output_labels(self, labels: dict[int, str]) -> None:
        """Use labels read earlier (see the cache in async_setup_entry)."""
        self._primelan_output_labels = dict(labels)

    async def fetch_primelan_output_labels(self) -> dict[int, str]:
        """Read from PrimeLAN the outputs it publishes ({terminal id: name}).

        This single request takes several seconds on a real panel.
        """
        await self._primelan.update_outputs()
        # Keyed by terminal id (same key native uses), so the two backends
        # line up: PrimeLAN numbers outputs by its own id, native by terminal
        # id, and only the terminal matches.
        return dict(self._primelan.output_terminal_labels)

    async def load_primelan_output_labels(self) -> None:
        """Read once from PrimeLAN the outputs it publishes (filter + names)."""
        if not self.uses_primelan_output_labels or self._primelan_output_labels is not None:
            return
        try:
            self._primelan_output_labels = await self.fetch_primelan_output_labels()
        except Exception:  # noqa: BLE001 - labels are cosmetic, retry next time
            pass

    async def update_outputs(self) -> MappingProxyType[int, UnifiedOutput]:
        # Paused during an alarm command like the other routine reads. Reading
        # the outputs meanwhile was tried: it made the commands slower and still
        # missed the short pulses a scenario gives an output, because the panel
        # does not answer while it runs the scenario.
        if self._polling_held() and self.outputs:
            return self.outputs
        if self._native is not None:
            await self._native.update_outputs()
            # PrimeLAN is read once: for the list of outputs enabled for its
            # user (filter) and as a fallback for names.
            if not self.defer_output_labels:
                await self.load_primelan_output_labels()
            return self.outputs
        if self._smartliving is not None:
            return await self._smartliving.update_outputs()
        if self._primelan is not None:
            return await self._primelan.update_outputs()
        raise InimPrimeFeatureNotSupportedError("Outputs require Native or PrimeLAN")

    async def update_scenarios(self, force: bool = False) -> MappingProxyType[int, UnifiedScenario]:
        """`force` is for the command in progress itself (it must not wait)."""
        if self._smartliving is not None:
            if not force:
                await self._wait_polling_released()
            return await self._smartliving.update_scenarios()
        if self._native is not None:
            if not force:
                await self._wait_polling_released()
            return await self._native.update_scenarios()
        if self._primelan is None:
            raise InimPrimeFeatureNotSupportedError("Scenarios require Native or PrimeLAN")
        if not force:
            await self._wait_polling_released()
        return await self._primelan.update_scenarios()

    async def update_gsm(self) -> UnifiedGSM | None:
        if self._native is None and self._smartliving_extras:
            return await self._smartliving.update_gsm()
        if self._native is not None:
            if not (self._polling_held() and self._native.gsm is not None):
                await self._wait_polling_released()
                await self._native.update_gsm()
            if self._native.has_nexus or self._primelan is None:
                return self._native.gsm
        if self._primelan is None:
            raise InimPrimeFeatureNotSupportedError("GSM status requires PrimeLAN")
        await self._wait_polling_released()
        return await self._primelan.update_gsm()

    async def update_system_faults(self) -> UnifiedSystemFaults:
        if self._native is not None:
            await self._wait_polling_released()
            return await self._native.update_system_faults()
        if self._primelan is None and self._smartliving_extras:
            await self._wait_polling_released()
            return await self._smartliving.update_system_faults()
        if self._primelan is None:
            raise InimPrimeFeatureNotSupportedError("System faults require Native or PrimeLAN")
        await self._wait_polling_released()
        return await self._primelan.update_system_faults()


    async def get_log_events(self, limit: int) -> list[UnifiedLogEvent]:
        if self._smartliving is not None:
            await self._wait_polling_released()
            return await self._smartliving.get_log_events(limit)
        if self._native is not None:
            await self._wait_polling_released()
            return await self._native.get_log_events(limit)
        if self._primelan is None:
            raise InimPrimeFeatureNotSupportedError("Log events require Native or PrimeLAN")
        await self._wait_polling_released()
        return await self._primelan.get_log_events(limit)

    async def get_log_page(self, offset: int, count: int) -> LogPage:
        """`count` events older than the `offset` newest ones, newest first."""
        source = self._smartliving or self._native or self._primelan
        if source is None or not self.supports_log_events:
            raise InimPrimeFeatureNotSupportedError("This panel has no event log")
        await self._wait_polling_released()
        return await source.get_log_page(offset, count)

    async def log_start(self) -> date | None:
        """The day of the oldest event the panel still keeps; None when it would
        take reading the whole log (PrimeLAN alone)."""
        if not (self._smartliving or self._native):
            return None
        return (await self._log_extent())[0]

    async def _log_extent(self) -> tuple[date | None, int]:
        """(day of the oldest event, how many there are), read once a day."""
        today = date.today()
        if self._log_start is not None and self._log_start[0] == today:
            return self._log_start[1:]
        page = await self.get_log_page(0, 1)
        oldest, length = [], 0
        if page.capacity:   # a full log: its last records
            oldest = (await self.get_log_page(max(0, page.capacity - 10), 10)).events
            length = page.capacity
        if not oldest:      # not full (or its size not known): where it ends
            async def _inside(offset: int) -> bool:
                found = await self.get_log_page(offset, 1)
                return bool(found.events) or found.next_offset is not None

            low, high = 0, 200
            while await _inside(high):
                low, high = high, high * 2
            while high - low > 20:
                middle = (low + high) // 2
                if await _inside(middle):
                    low = middle
                else:
                    high = middle
            oldest = (await self.get_log_page(low, 25)).events
            length = high
        day = oldest[-1].timestamp.date() if oldest else None
        self._log_start = (today, day, length)
        return day, length

    async def find_log_offset(self, day: date) -> int:
        """An offset for get_log_page at, or at most 20 events before, the
        newest event of `day` or earlier. The log is in time order: the place is
        guessed from the dates at the two ends, closer at each read."""
        source = self._smartliving or self._native or self._primelan
        if hasattr(source, "find_log_offset"):
            await self._wait_polling_released()
            return await source.find_log_offset(day)

        first_day, length = await self._log_extent()
        if first_day is None:
            return 0
        start = datetime.combine(first_day, time_of_day.min)
        target = datetime.combine(day, time_of_day.max)
        if self._smartliving is not None:
            async def read_times(offset: int, count: int) -> list[datetime]:
                return [e.timestamp.replace(tzinfo = None) for e in (await self.get_log_page(offset, count)).events]
            return await _search_log(read_times, target, start, length, 3)   # each event is a request
        await self._wait_polling_released()
        # 50 events are as quick as a few
        return await self._native.search_log(lambda read: _search_log(read, target, start, length, 50))

    # ------------------------------------------------------------------
    # Commands
    # ------------------------------------------------------------------
    async def set_zone_bypass(
            self,
            zone_id: int,
            bypass: bool
    ) -> None:
        await self._preferred.set_zone_bypass(zone_id, bypass)

    async def set_all_zone_bypasses(
            self,
            bypass: bool,
    ) -> None:
        await self._preferred.set_all_zone_bypasses(bypass)



    async def set_partition_arming_statuses(
            self,
            arming_statuses: dict[int, UnifiedArmingStatus],
    ) -> None:
        await self._preferred.set_partition_arming_statuses(arming_statuses)

    async def set_partition_arming_status(
            self,
            partition_id: int,
            arming_status: UnifiedArmingStatus
    ) -> None:
        await self._preferred.set_partition_arming_status(partition_id, arming_status)

    async def set_all_partitions_arming_status(
            self,
            arming_status: UnifiedArmingStatus,
    ) -> None:
        await self._preferred.set_all_partitions_arming_status(arming_status)



    async def reset_partition_memories(
            self,
            partition_ids: set[int],
    ) -> None:
        await self._preferred.reset_partition_memories(partition_ids)

    async def reset_partition_memory(
            self,
            partition_id: int,
    ) -> None:
        await self._preferred.reset_partition_memory(partition_id)

    async def reset_all_partition_memories(self) -> None:
        await self._preferred.reset_all_partition_memories()



    async def set_output(
            self,
            output_id: int,
            state: bool,
            level: int | None = None,
    ) -> None:
        # Output ids come from whichever backend reports them (see `outputs`),
        # so commands must go to that same backend.
        if self._native is not None:
            await self._native.set_output(output_id, state)
            return
        if self._smartliving is not None:
            await self._smartliving.set_output(output_id, state)
            return
        if self._primelan is not None:
            await self._primelan.set_output(output_id, state, level)
            return
        raise InimPrimeFeatureNotSupportedError("Output set requires Native or PrimeLAN")

    async def activate_scenario(self, scenario_id: int) -> None:
        if self._smartliving is not None:
            await self._smartliving.activate_scenario(scenario_id)
            return
        if self._native is not None:
            await self._native.activate_scenario(scenario_id)
            return
        if self._primelan is None:
            raise InimPrimeFeatureNotSupportedError("Scenarios require Native or PrimeLAN")
        await self._primelan.activate_scenario(scenario_id)
