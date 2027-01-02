"""Adapter that exposes inim.prime.native.Client through the unified interface.

Zones (status + bypass), partitions (status + arming + alarm-memory reset)
and outputs (on/off only, no dimming) come from the native library. Timers,
thermostats, scenarios, system faults and the event log are read here with
the panel's own commands and memory tables (see inim.prime.native.extras). GSM is
PrimeLAN only.
"""
from __future__ import annotations

from datetime import datetime
from dataclasses import replace

import asyncio
import logging
import math
import re
import time
from collections import deque
from types import MappingProxyType
from typing import Optional

from inim.prime.native.client import Client as NativeClient
from inim.prime.native.const import FrameOperation
from inim.prime.native.models.partitions import (
    ArmingStatus as NativeArmingStatus,
    Partition as NativePartition,
    PartitionState as NativePartitionState,
)
from inim.prime.native.models.outputs import (
    Output as NativeOutput,
)
from inim.prime.native.models.zones import (
    Zone as NativeZone,
    ZoneState as NativeZoneState,
)
from inim.prime.native.models.terminals import (
    Terminal as NativeTerminal,
)
from ..models.timers import UnifiedTimer
from ..models.line_resistances import TerminalLine
from inim.prime.native.models.line_resistances import (
    line_settings_base,
    panel_resistances_address,
    terminal_location,
)
try:  # keypad terminals too (inim-prime-native 0.3.5)
    from inim.prime.native.models.line_resistances import is_wired_terminal
except ImportError:  # pragma: no cover - older library: panel and expansions
    def is_wired_terminal(terminal_id: int) -> bool:
        return terminal_location(terminal_id) is not None
from inim.prime.native.models.thermostats import Thermostat as UnifiedThermostat, thermostat_name
from inim.prime.native.operations.terminals.get_terminal_resistances import (
    get_line_settings,
    get_terminal_resistances,
)
from inim.prime.native.models.radio import radio_devices_address
from inim.prime.native.operations.radio.get_radio import get_radio_devices, get_radio_status
from inim.prime.native.operations.thermostats.get_thermostats import (
    get_thermostat_labels,
    get_thermostat_temperatures,
)
from ..models.scenarios import UnifiedScenario
from ..models.system_faults import UnifiedSystemFaults
from ..models.log_events import LogPage, UnifiedLogEvent
from inim.prime.native import climate, extras
from inim.prime.native import peripherals as per
from inim.prime.native.timers import (  # noqa: F401 - re-exported for the tests
    TIMER_ASTRO_ADDRESS, TIMER_ASTRO_UNSET, TIMER_EXCEPTIONS, TIMER_EXCEPTIONS_OFFSET, TIMER_LABEL_SIZE,
    TIMER_LABELS_ADDRESS, TIMER_PROGRAM_ADDRESS, TIMER_PROGRAM_READ_ADDRESS, TIMER_PROGRAM_SIZE, TIMERS_ACTIVE_ADDRESS, TIMERS_COUNT,
    TIMERS_ACTIVE_ADDRESS_BY_MAJOR, TIMERS_ENABLED_ADDRESS, TIMERS_ENABLED_ADDRESS_BY_MAJOR, TIMERS_MASK_SIZE,
    TIMERS_READ_ONLY_MAJORS,
    build_exceptions as _build_exceptions, day_offset as _day_offset, parse_ddmm as _parse_ddmm,
    parse_exceptions as _parse_exceptions, parse_hhmm as _parse_hhmm, parse_timer_program as _parse_timer_program,
)
from inim.prime.native.users import USER_OUTPUTS_OFFSET, USER_OUTPUTS_SIZE, USER_TABLE
from ..models.gsm import UnifiedGSM
from ..models.outputs import (
    UnifiedOutput,
)
from ..models.partitions import (
    UnifiedArmingStatus,
    UnifiedPartition,
    UnifiedPartitionState,
)
from ..models.zones import (
    UnifiedZoneState,
    UnifiedZone,
)
from ..const import (
    LINK_SUSPENDED_MESSAGE,
    PERIODIC_DROP_PERIOD,
    PERIODIC_DROP_PHASE,
    PERIODIC_DROP_TOLERANCE,
    NATIVE_COMMAND_RETRY_WINDOW,
    NATIVE_RECONNECT_FAST_WINDOW,
    NATIVE_RECONNECT_MIN_INTERVAL,
    NATIVE_REFUSAL_SPACING,
    NATIVE_REFUSALS_TO_CONFIRM,
    NATIVE_RECONNECT_SLOW_INTERVAL,
    NATIVE_CYCLE_PAUSE_LEAD_DEFAULT,
    NATIVE_CYCLE_PAUSE_LEAD_FACTOR,
    NATIVE_CYCLE_PAUSE_LEAD_MARGIN,
    NATIVE_CYCLE_PAUSE_LEAD_MAX,
    NATIVE_CYCLE_PAUSE_LEAD_MIN,
    NATIVE_CYCLE_PAUSE_LEAD_PERCENTILE,
    NATIVE_REQUEST_DURATIONS_KEPT,
)


_ZONE_STATE_MAP: dict[NativeZoneState, UnifiedZoneState] = {
    NativeZoneState.STANDBY: UnifiedZoneState.STANDBY,
    NativeZoneState.ALARM: UnifiedZoneState.ALARM,
    NativeZoneState.TAMPER: UnifiedZoneState.TAMPER,
    NativeZoneState.SHORT_CIRCUIT: UnifiedZoneState.SHORT_CIRCUIT,
    NativeZoneState.UNKNOWN: UnifiedZoneState.UNKNOWN,
}

_PARTITION_STATE_MAP: dict[NativePartitionState, UnifiedPartitionState] = {
    NativePartitionState.OK: UnifiedPartitionState.OK,
    NativePartitionState.ALARM: UnifiedPartitionState.ALARM,
    NativePartitionState.TAMPER: UnifiedPartitionState.TAMPER,
}

_ARMING_STATUS_MAP: dict[NativeArmingStatus, UnifiedArmingStatus] = {
    NativeArmingStatus.ARM_AWAY: UnifiedArmingStatus.ARM_AWAY,
    NativeArmingStatus.ARM_STAY: UnifiedArmingStatus.ARM_STAY,
    NativeArmingStatus.ARM_INSTANT: UnifiedArmingStatus.ARM_INSTANT,
    NativeArmingStatus.DISARMED: UnifiedArmingStatus.DISARMED,
}
_UNIFIED_ARMING_STATUS_MAP: dict[UnifiedArmingStatus, NativeArmingStatus] = {v: k for k, v in _ARMING_STATUS_MAP.items()}


def _zone_to_unified(zone: NativeZone, terminal: NativeTerminal) -> UnifiedZone:
    unified_zone: UnifiedZone

    if zone.zone_status is None:
        unified_zone = UnifiedZone(
            zone_id = zone.zone_id,
            terminal_id = terminal.terminal_id,
            label = zone.label,
            partitions = zone.zone_setting.partitions,
            state = None,
            bypass = None,
            alarm_memory = None,
            native_status_bytes = None,
        )
    else:
        unified_zone = UnifiedZone(
            zone_id = zone.zone_id,
            terminal_id = terminal.terminal_id,
            label = zone.label,
            partitions = zone.zone_setting.partitions,
            state = _ZONE_STATE_MAP.get(zone.zone_status.state, UnifiedZoneState.UNKNOWN),
            bypass = zone.zone_status.bypass,
            alarm_memory = zone.zone_status.alarm_memory,
            native_status_bytes = terminal.terminal_status.raw,
            native_state_str = zone.zone_status.state.name,
            tamper_memory = zone.zone_status.tamper_memory,
        )

    return unified_zone


def _partition_to_unified(partition: NativePartition) -> UnifiedPartition:
    unified_partition: UnifiedPartition

    if partition.status is None:
        unified_partition = UnifiedPartition(
            partition_id = partition.partition_id,
            label = partition.label,
            zones = partition.zones,
            arming_status = None,
            partition_state = None,
            alarm_memory = None,
        )
    else:
        unified_partition = UnifiedPartition(
            partition_id = partition.partition_id,
            label = partition.label,
            zones = partition.zones,
            arming_status = _ARMING_STATUS_MAP[partition.status.arming_status],
            partition_state = _PARTITION_STATE_MAP[partition.status.partition_state],
            alarm_memory = partition.status.alarm_memory,
            tamper_memory = partition.status.tamper_memory,
        )

    return unified_partition

def _output_to_unified(output: NativeOutput) -> UnifiedOutput:
    unified_output: UnifiedOutput

    if output.output_status is None:
        unified_output = UnifiedOutput(
            output_id = output.terminal_id,
            label = (output.label or "").strip(),
            state = None,
        )
    else:
        unified_output = UnifiedOutput(
            output_id = output.terminal_id,
            label = (output.label or "").strip(),
            state = output.output_status.state,
        )
    return unified_output


# How often the programmed times are read again (they change only from
# Prime/STUDIO or a keypad).
TIMER_PROGRAM_REFRESH = 1800
# Scenario settings (19 bytes each, one nibble per area in the first 15),
# by firmware major version; same layout as the inim-prime-native library.
SCENARIO_SETTINGS_ADDRESS = {"4": 0x1407DFA8, "5": 0x14099368}
SCENARIO_SETTING_SIZE = 19


_sleep = asyncio.sleep

_LOGGER = logging.getLogger(__name__)

# power supply values: read with every system status (the faults interval,
# 10 s by default), so the Centrale page matches Prime/STUDIO's Power page
POWER_VALUES_INTERVAL = 0
# Bus peripherals: addresses per firmware in inim.prime.native.peripherals
PERIPHERALS_REFRESH = 60
GSM_REFRESH = 300


def _partial_response_bytes(err: BaseException) -> int:
    """Bytes of the panel's answer that had arrived when the connection was
    closed (0 when it was closed before answering at all)."""
    seen = set()
    while err is not None and id(err) not in seen:
        seen.add(id(err))
        if isinstance(err, asyncio.IncompleteReadError):
            return len(err.partial)
        err = err.__cause__ or err.__context__
    return 0


class NativePasswordRejected(ConnectionError):
    """The panel closed a just-opened connection without answering its first
    request: the way it reacts to a connection password it does not accept
    (the password is the encryption key, there is no "wrong password" reply).

    Every such attempt makes the panel drop all its network connections for
    about ten seconds, the ones of other clients included, so the adapter stops
    connecting until the entry is reloaded with the right password."""


PASSWORD_REJECTED_MESSAGE = (
    "The panel does not accept the Native connection password: "
    "connection attempts stopped until the password is entered again"
)


def _closed_without_answer(err: BaseException) -> bool:
    """True when the panel closed the connection before sending a single byte
    of its answer."""
    seen = set()
    while err is not None and id(err) not in seen:
        seen.add(id(err))
        if isinstance(err, asyncio.IncompleteReadError):
            return len(err.partial) == 0
        # only the explicit cause: the implicit context of an error raised
        # while handling another one would point at that earlier error
        err = err.__cause__
    return False


def _undecryptable_answer(err: BaseException) -> bool:
    """True when the panel did answer, but the answer cannot be decrypted with
    our password (the other way a wrong password shows up: some wrong passwords
    get an immediate answer instead of a closed connection)."""
    seen = set()
    while err is not None and id(err) not in seen:
        seen.add(id(err))
        if isinstance(err, ValueError) and "padd" in str(err).lower():
            return True
        err = err.__cause__
    return False


# (host, port) -> the times new connections to that panel were closed without
# an answer, in a row: kept across setups (see NativeAdapter._refusal_confirmed)
REFUSALS_BY_PANEL: dict[tuple[str, int], list[float]] = {}


def password_refused(err: BaseException) -> bool:
    """How a wrong connection password looks on a connection just opened."""
    return _closed_without_answer(err) or _undecryptable_answer(err)


def matches_periodic_drop_cadence(wall_time: float) -> bool:
    """True when wall_time falls on the periodic drop cadence (see const)."""
    offset = (wall_time - PERIODIC_DROP_PHASE) % PERIODIC_DROP_PERIOD
    return min(offset, PERIODIC_DROP_PERIOD - offset) <= PERIODIC_DROP_TOLERANCE

# Default (unconfigured) timer slot, e.g. "TIMER      004". Used to confirm we
# are reading the timer-label table and not, on another firmware layout, the
# codes or scenario labels.
_DEFAULT_TIMER_SLOT = re.compile(r"(?i)^TIMER\s+\d+$")
_DEFAULT_SCENARIO = re.compile(r"(?i)^SCENARIO\s+\d+$")


def _bit(mask: bytes, index: int) -> bool:
    return bool(mask[index // 8] & (1 << (index % 8)))


class NativeAdapter:
    """Wraps a connected inim.prime.native.Client instance."""
    __slots__ = (
        "_init_cache_in",
        "_expected_serial",
        "init_from_cache",
        "_client",
        "_zones",
        "_partitions",
        "_outputs",
        "_already_connected",
        "_reconnect_lock",
        "_last_reconnect_attempt",
        "_fresh_connection",
        "_password_rejected",
        "_refusals",
        "_outage_started",
        "_held_commands",
        "_resumed",
        "_suspended",
        "_link",
        "_request_durations",
        "_outages_seen",
        "_closed",
        "_timer_labels",
        "_timer_program",
        "_timer_program_at",
        "_timers",
        "_thermostat_names",
        "_thermostats",
        "_thermostat_programs",
        "_programs_read_at",
        "_lines",
        "_radio_devices",
        "_radio",
        "_peripherals",
        "_peripherals_at",
        "_isolators",
        "_gsm",
        "_gsm_at",
        "_label_pointers",
        "_labels",
        "_scenario_labels",
        "_programmed_scenarios",
        "_scenario_areas",
        "_scenarios",
        "_system_faults",
        "_power_supported",
        "_power_values",
        "_power_at",
        "_power_fails",
        "_power_flags",
        "_event_types",
        "_commanded_scenario",
        "_commanded_mask",
    )

    def __init__(
        self,
        client: NativeClient,
        *,
        connected: bool = False,
        refusals: list[float] | None = None,
    ) -> None:
        self._client = client
        # True when the client was handed over already connected (setup form).
        self._already_connected = connected
        # the discovery saved at the last start (set_init_cache)
        self._init_cache_in: dict | None = None
        self._expected_serial: str | None = None
        self.init_from_cache = False

        self._zones: dict[int, UnifiedZone] = {}
        self._partitions: dict[int, UnifiedPartition] = {}
        self._outputs: dict[int, UnifiedOutput] = {}

        self._reconnect_lock = asyncio.Lock()
        self._last_reconnect_attempt: float | None = None
        # True from a (re)connection until the first exchange on it succeeds.
        self._fresh_connection = False
        # Set once the panel refused the password (see NativePasswordRejected).
        self._password_rejected = False
        # A wrong password shows as a new connection closed without an answer, but
        # so does a panel whose network is just coming back (a switch turned on
        # again): the times such closings were seen in a row.
        # times new connections were closed without an answer, in a row; the
        # setup hands over the list of its panel, so the count survives a setup
        # that Home Assistant tries again with a new adapter
        self._refusals: list[float] = [] if refusals is None else refusals
        self._outage_started: float | None = None
        # Commands currently waiting for the panel to come back (see _call_command).
        self._held_commands: set = set()
        # Planned pause (see pause/resume): cleared while the connection is
        # deliberately closed, requests wait for it instead of reconnecting.
        self._resumed = asyncio.Event()
        self._resumed.set()
        # Suspended by the user (see suspend): the connection stays closed and
        # nothing is sent until unsuspend(), not even by the cycle pause.
        self._suspended = False
        # Held by the one request that is using the connection: the others
        # queue here, and a pause takes it to close the connection between
        # two requests, never in the middle of one.
        self._link = asyncio.Lock()
        # How long the last requests took, to know how early to stop sending
        # them before a pause (see request_lead).
        self._request_durations: deque = deque(maxlen = NATIVE_REQUEST_DURATIONS_KEPT)
        self._outages_seen = 0
        self._closed = False
        self._timer_labels: dict[int, str] | None = None
        self._timer_program: dict[int, tuple] = {}
        self._timer_program_at: float | None = None
        self._timers: dict[int, UnifiedTimer] = {}
        self._thermostat_names: tuple[dict[int, str], dict[int, str]] | None = None
        self._thermostats: dict = {}
        self._thermostat_programs: dict = {}
        self._programs_read_at: float | None = None
        self._lines: dict[int, TerminalLine] | None = None
        self._radio_devices: dict | None = None
        self._radio: dict = {}
        self._peripherals: list | None = None
        self._peripherals_at: float = 0.0
        # isolator indexes that answered the first probe (None = not probed yet)
        self._isolators: list[int] | None = None
        self._gsm: UnifiedGSM | None = None
        self._gsm_at: float = 0.0
        self._label_pointers: dict[str, int] | None = None
        self._labels: dict[tuple[str, int], str] = {}
        self._scenario_labels: dict[int, str] | None = None
        self._programmed_scenarios: frozenset[int] | None = None
        # Areas each scenario arms (total, partial or instant), read once.
        self._scenario_areas: dict[int, frozenset[int]] | None = None
        self._scenarios: dict[int, UnifiedScenario] = {}
        self._system_faults: UnifiedSystemFaults | None = None
        # None until the first try: panels without the power supply page don't answer
        self._power_supported: bool | None = None
        # read every 5 minutes: they change slowly
        self._power_values: dict | None = None
        self._power_at: float = 0.0
        self._power_flags: dict[str, bool] = {}
        self._power_fails: int = 0
        self._event_types: list | None = None
        self._commanded_scenario: int | None = None
        self._commanded_mask: frozenset[int] | None = None

    @property
    def password_rejected(self) -> bool:
        return self._password_rejected

    @property
    def panel_firmware_and_model(self) -> tuple[str | None, str | None]:
        """Firmware version and model the panel reported at connection."""
        info = self._client.panel_info
        if info is None:
            return None, None
        _, firmware, model = info
        return firmware, model

    def _raise_if_password_rejected(self, err: BaseException | None = None) -> None:
        """Stop for good when the panel refuses the password.

        Recognised by a connection that was just opened and is closed at its
        first request without a byte of answer. During the panel's own short
        network restarts the port refuses the connection instead, so those are
        not taken for a refused password."""
        if err is not None and not (self._fresh_connection and password_refused(err)):
            self._refusals.clear()      # another kind of network error: start again
        if err is not None and self._fresh_connection and password_refused(err):
            if not self._refusal_confirmed(err):
                return
            self._password_rejected = True
            _LOGGER.error(
                "The panel %s at the first request on a new connection: it does "
                "not accept the Native connection password. Connection attempts "
                "are stopped (they can make the panel drop all its network "
                "connections for about ten seconds each). Enter the password "
                "again with Reconfigure",
                "closed the connection without answering" if _closed_without_answer(err)
                else "sent an answer that cannot be decrypted",
            )
            raise NativePasswordRejected(PASSWORD_REJECTED_MESSAGE) from err
        if err is None and self._password_rejected:
            raise NativePasswordRejected(PASSWORD_REJECTED_MESSAGE)

    def _refusal_confirmed(self, err: BaseException) -> bool:
        """Whether a new connection closed without an answer means a refused
        password. An answer that cannot be decrypted does at once. A closed
        connection only when it happens on NATIVE_REFUSALS_TO_CONFIRM new
        connections in a row, at least NATIVE_REFUSAL_SPACING apart: a panel
        whose network is coming back closes new connections the same way, once.
        Seen on a Prime120 4.07 when its switch was turned on again."""
        if _undecryptable_answer(err):
            return True
        now = asyncio.get_running_loop().time()
        if not self._refusals or now - self._refusals[-1] >= NATIVE_REFUSAL_SPACING:
            self._refusals.append(now)
        if len(self._refusals) < NATIVE_REFUSALS_TO_CONFIRM:
            _LOGGER.warning(
                "The panel closed a new connection without answering (%d of %d before "
                "taking it for a refused password): retrying in %.0f s",
                len(self._refusals), NATIVE_REFUSALS_TO_CONFIRM, NATIVE_REFUSAL_SPACING,
            )
            return False
        return True

    @property
    def paused(self) -> bool:
        return not self._resumed.is_set()

    @property
    def suspended(self) -> bool:
        return self._suspended

    async def suspend(self, idle_timeout: float = 30.0) -> None:
        """Close the connection on the user's request (e.g. while Prime/STUDIO
        programs the panel) until unsuspend(). The request in flight ends
        first (waited for at most idle_timeout); the requests that come next
        are refused instead of waiting."""
        if self._suspended:
            return
        self._suspended = True
        self._resumed.clear()
        try:
            await asyncio.wait_for(self._link.acquire(), idle_timeout)
        except TimeoutError:
            # a request that does not end: close under it all the same
            self._client.disconnect()
            return
        try:
            self._client.disconnect()
        finally:
            self._link.release()

    async def unsuspend(self) -> bool:
        """Reopen the connection closed by suspend(). False when the panel
        did not accept it (the usual reconnection then takes over)."""
        if not self._suspended:
            return True
        self._suspended = False
        return await self.resume()

    @property
    def can_pause(self) -> bool:
        """The connection is open and working: there is something to pause."""
        return not (
            self.paused or self._password_rejected
            or self._outage_started is not None or not self._client.is_connected
        )

    @property
    def longest_request(self) -> float | None:
        """Longest of the recently measured requests (seconds), if any."""
        if not self._request_durations:
            return None
        return max(duration for _, duration in self._request_durations)

    @property
    def longest_request_by_kind(self) -> dict[str, float]:
        """Longest recently measured request of each kind (seconds), the
        slowest kind first."""
        longest: dict[str, float] = {}
        for kind, duration in self._request_durations:
            if duration > longest.get(kind, 0.0):
                longest[kind] = duration
        return dict(sorted(longest.items(), key = lambda item: -item[1]))

    @property
    def typical_longest_request(self) -> float | None:
        """Duration that NATIVE_CYCLE_PAUSE_LEAD_PERCENTILE of the recently
        measured requests do not exceed (seconds), if any."""
        if not self._request_durations:
            return None
        durations = sorted(duration for _, duration in self._request_durations)
        index = max(math.ceil(len(durations) * NATIVE_CYCLE_PAUSE_LEAD_PERCENTILE) - 1, 0)
        return durations[index]

    @property
    def request_lead(self) -> float:
        """How long before a planned close no new request should be sent, so
        that the one in flight has ended by then: from the requests measured
        on this panel in the last minutes, a rare slow one left out."""
        typical = self.typical_longest_request
        if typical is None:
            return NATIVE_CYCLE_PAUSE_LEAD_DEFAULT
        lead = typical * NATIVE_CYCLE_PAUSE_LEAD_FACTOR + NATIVE_CYCLE_PAUSE_LEAD_MARGIN
        return min(max(lead, NATIVE_CYCLE_PAUSE_LEAD_MIN), NATIVE_CYCLE_PAUSE_LEAD_MAX)

    async def pause(
            self, close_at: float, idle_timeout: float, close_when_free: bool = False,
    ) -> float | None:
        """Close the connection on purpose at close_at (wall-clock time),
        until resume().

        Called a little before close_at: from this moment no new request is
        sent (they wait for resume(), like the ones already queued), the one
        in flight ends, the connection stays idle and is closed at close_at
        (or at once, with close_when_free).
        A request still in flight at close_at is waited for, at most
        idle_timeout from now, and the connection is closed as soon as it
        ends: never in the middle of one. Nothing is recorded as a drop.

        Returns the wall-clock time the connection was closed at, or None,
        leaving everything as it is, when there is nothing to pause or the
        request in flight did not end in time."""
        if not self.can_pause:
            return None
        self._resumed.clear()
        try:
            await asyncio.wait_for(self._link.acquire(), idle_timeout)
        except TimeoutError:
            self._resumed.set()
            return None
        try:
            while not close_when_free and (remaining := close_at - time.time()) > 0:
                await asyncio.sleep(min(remaining, 0.5))
            self._client.disconnect()
            return time.time()
        except BaseException:
            self._resumed.set()
            raise
        finally:
            self._link.release()

    async def resume(self) -> bool:
        """Reopen the connection closed by pause() and let the requests go on.

        False when the panel did not accept the connection (the usual
        reconnection then takes over at the first request)."""
        if not self.paused:
            return True
        if self._suspended:
            # the cycle pause ending during a suspension: stay closed
            return True
        reopened = False
        try:
            # Not marked as a fresh connection: the password already worked
            # on this link, a failure right after the pause is not a refusal.
            if not self._closed:
                await self._client.connect()
                reopened = True
        except (ConnectionError, TimeoutError, OSError) as err:
            _LOGGER.debug("Reopening the connection after the pause failed (%s)", err)
        finally:
            self._resumed.set()
        return reopened

    async def _on_link(self, coro_factory, kind: str = "other"):
        """Run one request with the connection to itself, outside a pause."""
        while True:
            if self._suspended:
                raise ConnectionError(LINK_SUSPENDED_MESSAGE)
            await self._resumed.wait()
            if self._suspended:
                raise ConnectionError(LINK_SUSPENDED_MESSAGE)
            async with self._link:
                if self.paused:
                    # the pause began while this request was queued: it is
                    # not sent, it waits for the connection to be reopened
                    continue
                started = time.monotonic()
                outages = self._outages_seen
                result = await coro_factory()
                if outages == self._outages_seen and self._outage_started is None:
                    # only ordinary requests: one that went through a
                    # reconnection says nothing about how long they take
                    self._request_durations.append((kind, time.monotonic() - started))
                return result

    async def _call_with_reconnect(
            self, coro_factory, resend_started_answer: bool = True, kind: str = "other",
    ):
        self._raise_if_password_rejected()
        if kind == "debug" and self._suspended:
            return await self._call_while_suspended(coro_factory)
        return await self._on_link(
            lambda: self._call_now(coro_factory, resend_started_answer), kind,
        )

    async def _call_while_suspended(self, coro_factory):
        """A debug request while the user suspended the link: open the
        connection just for it and close it again, so the suspension stays.
        Fails if the panel's single connection is taken (e.g. by Prime/STUDIO)."""
        async with self._link:
            try:
                await self._client.connect()
            except (ConnectionError, TimeoutError, OSError) as err:
                raise ConnectionError(
                    f"Collegamento sospeso e centrale non raggiungibile (Prime/STUDIO collegato?): {err}",
                ) from err
            try:
                return await coro_factory()
            finally:
                self._client.disconnect()

    async def _call_now(self, coro_factory, resend_started_answer: bool):
        try:
            result = await coro_factory()
        except ValueError as err:
            self._raise_if_password_rejected(err)   # only on a fresh connection
            raise
        except (ConnectionError, TimeoutError, OSError) as err:
            self._raise_if_password_rejected(err)
            self._note_outage(err)
            if resend_started_answer is False and _partial_response_bytes(err):
                raise
            await self._ensure_reconnected()
            try:
                result = await coro_factory()
            except (ConnectionError, TimeoutError, OSError, ValueError) as retry_err:
                self._raise_if_password_rejected(retry_err)
                raise
        self._fresh_connection = False
        self._refusals.clear()
        self._note_recovered()
        return result

    async def _call_command(self, coro_factory, key = None):
        """Run a command, waiting for the panel if it is unreachable right now.

        While the connection is known to be down the command is held (up to
        NATIVE_COMMAND_RETRY_WINDOW) and sent once the panel is back, instead
        of failing. It is only held *before* being sent: a command that fails
        halfway is not blindly repeated here, since the panel may have
        executed it (an output pulse sent twice would e.g. stop a gate).

        `key` identifies the command: the same command issued again while the
        first is still held is dropped (a second tap because "nothing
        happened" must not become a second pulse once the panel is back).
        """
        self._raise_if_password_rejected()
        if self._suspended:
            raise ConnectionError(LINK_SUSPENDED_MESSAGE)
        if key is not None and key in self._held_commands:
            _LOGGER.debug(
                "Command %s ignored: the same command is already waiting for the panel", key,
            )
            return None
        loop = asyncio.get_running_loop()
        deadline = loop.time() + NATIVE_COMMAND_RETRY_WINDOW
        held = False
        try:
            while self._outage_started is not None and not self._client.is_connected:
                if not held:
                    held = True
                    if key is not None:
                        self._held_commands.add(key)
                    _LOGGER.debug("Command %s held: the panel is unreachable, waiting", key)
                try:
                    await self._ensure_reconnected()
                except NativePasswordRejected:
                    raise
                except (ConnectionError, TimeoutError, OSError):
                    pass
                if self._client.is_connected:
                    break
                if loop.time() >= deadline:
                    raise ConnectionError(
                        "Panel unreachable: the command was not sent"
                    )
                await _sleep(NATIVE_RECONNECT_MIN_INTERVAL)
        finally:
            self._held_commands.discard(key)
        if held:
            _LOGGER.debug("Command %s sent: the panel is back", key)
        try:
            return await self._call_with_reconnect(
                coro_factory, resend_started_answer = False, kind = "command",
            )
        except ConnectionError as err:
            partial = _partial_response_bytes(err)
            if not partial:
                raise
            # The panel was already answering when it closed the connection:
            # it had received and executed the command. Not an error, and
            # sending it again would repeat it.
            _LOGGER.debug(
                "Command %s: the panel closed the connection after %d bytes of "
                "its answer, the command is considered executed", key, partial,
            )
            return None

    def _note_outage(self, err: BaseException) -> None:
        self._outages_seen += 1
        if self._outage_started is not None:
            return
        self._outage_started = asyncio.get_running_loop().time()
        if matches_periodic_drop_cadence(time.time()):
            _LOGGER.debug(
                "The panel closed the local connection (%s, %d bytes of the "
                "answer received). This matches the "
                "periodic drop seen every ~71.6 minutes (2^32 microseconds), "
                "when the panel restarts its own network connections: it is "
                "how the panel behaves, not a fault. Reconnecting, last state "
                "is kept",
                err, _partial_response_bytes(err),
            )
        else:
            _LOGGER.debug(
                "Connection to the panel lost (%s, %d bytes of the answer "
                "received). Reconnecting, last state is kept",
                err, _partial_response_bytes(err),
            )

    def _note_recovered(self) -> None:
        if self._outage_started is None:
            return
        elapsed = asyncio.get_running_loop().time() - self._outage_started
        self._outage_started = None
        _LOGGER.debug("Connection to the panel restored after %.1fs", elapsed)

    def _reconnect_interval(self, now: float) -> float:
        """Every second during a short drop, slower once the outage drags on;
        after a new connection closed without an answer (maybe a refused
        password), only once every NATIVE_REFUSAL_SPACING seconds, so a wrong
        password does not keep knocking on the panel."""
        if self._refusals:
            return NATIVE_REFUSAL_SPACING
        if (
                self._outage_started is not None and
                now - self._outage_started >= NATIVE_RECONNECT_FAST_WINDOW
        ):
            return max(NATIVE_RECONNECT_MIN_INTERVAL, NATIVE_RECONNECT_SLOW_INTERVAL)
        return NATIVE_RECONNECT_MIN_INTERVAL

    async def _ensure_reconnected(self) -> None:
        async with self._reconnect_lock:
            self._raise_if_password_rejected()
            now = asyncio.get_running_loop().time()
            if (
                    self._last_reconnect_attempt is not None and
                    now - self._last_reconnect_attempt < self._reconnect_interval(now)
            ):
                return
            self._last_reconnect_attempt = now
            try:
                await self._client.reconnect()
            except (ConnectionError, TimeoutError, OSError):
                self._refusals.clear()      # not reachable: a network problem
                raise
            self._fresh_connection = True

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def connect(self) -> None:
        self._raise_if_password_rejected()
        if self._already_connected:
            self._already_connected = False
        else:
            await self._client.connect()
            self._fresh_connection = True
        try:
            # the discovery saved at the last start (names, configuration): no
            # reads; checked against the panel in the background after setup
            cache, self._init_cache_in = self._init_cache_in, None
            if cache and not self._client.is_initialized:
                ok = await self._client.initialize_cached(cache)
                info = self._client.panel_info if ok else None
                if ok and self._expected_serial and info and info[0] != self._expected_serial:
                    ok = False
                    await self._client.initialize()
                self.init_from_cache = ok
            await self._client.ensure_initialized()
        except (ConnectionError, TimeoutError, OSError, ValueError) as err:
            self._raise_if_password_rejected(err)
            raise
        self._fresh_connection = False
        if not self._outputs:
            # the outputs known from the discovery, their state still unknown:
            # the outputs status is read after setup
            self._outputs = {
                output_id: UnifiedOutput(
                    output_id = output_id,
                    label = (output.label or "").strip(),
                    state = None,
                )
                for output_id, output in self._client.outputs.items()
            }

    def set_init_cache(self, cache: dict | None, serial_number: str | None) -> None:
        """The discovery saved at the last start, used by the next connect()."""
        self._init_cache_in = cache if isinstance(cache, dict) else None
        self._expected_serial = serial_number

    @property
    def init_cache(self) -> dict | None:
        """The discovery answers to save for the next start (no PIN)."""
        return self._client.init_cache

    async def check_initialization(self) -> bool:
        """Read the discovery again from the panel: True when nothing changed."""
        # not through the link lock: the status reads and the commands go on
        # between these reads (the connection takes one request at a time)
        if self._suspended or self.paused:
            raise ConnectionError(LINK_SUSPENDED_MESSAGE)
        return await self._client.check_initialization()

    async def close(self) -> None:
        self._closed = True
        self._client.disconnect()
        self._resumed.set()

    async def read_memory(self, address: int, length: int) -> bytes:
        """Read raw panel memory (used e.g. for the module-name table)."""
        return await self._on_link(lambda: self._read_memory(address, length), "memory")

    # Shutter modules ("Modulo tapparella Smart"): the module's status block
    # (at its info record, 256 bytes) holds the position, 0..100. Matched on a
    # module 1.05 by moving it from the INIM app: +0xB6 the current position
    # (it moves during the travel), +0xBA where the last travel started,
    # +0xBB the requested position, +0xBD bit 7 set while it moves.
    # Read only: writing the requested position makes the panel close the
    # connection (and the module does not move).
    _SHUTTER_STATUS_LENGTH = 256
    _SHUTTER_POSITION, _SHUTTER_START, _SHUTTER_TARGET, _SHUTTER_FLAGS = 0xB6, 0xBA, 0xBB, 0xBD

    async def shutter_state(self, module: int) -> dict | None:
        """{position, target, moving} of a shutter module, None if not readable."""
        address = per.info_address(0x0D, module)
        try:
            raw = await self._call_with_reconnect(
                lambda: self._read_memory(address, self._SHUTTER_STATUS_LENGTH),
                resend_started_answer = False, kind = "shutter",
            )
        except Exception as err:  # noqa: BLE001 - the cover falls back to its estimate
            _LOGGER.debug("Shutter module %d status not read: %r", module, err)
            return None
        position, target = raw[self._SHUTTER_POSITION], raw[self._SHUTTER_TARGET]
        if position > 100 or target > 100:
            return None
        return {"position": position, "target": target, "moving": bool(raw[self._SHUTTER_FLAGS] & 0x80)}

    # ------------------------------------------------------------------
    # Thermostats (temperature sensors)
    # ------------------------------------------------------------------
    @property
    def _firmware_major(self) -> str:
        info = getattr(self._client, "panel_info", None)
        return (info[1] or "").strip().split(".", 1)[0] if info else ""

    async def update_thermostats(self) -> dict:
        async def _do() -> dict:
            major = self._firmware_major or "4"
            if self._thermostat_names is None:
                async with self._client._lock:
                    self._thermostat_names = await get_thermostat_labels(self._client._protocol, major)
            keypad, sensor = self._thermostat_names
            async with self._client._lock:
                temperatures = await get_thermostat_temperatures(self._client._protocol, major)
            self._thermostats = {
                index: UnifiedThermostat(index, thermostat_name(index, keypad, sensor), temperature)
                for index, temperature in temperatures.items()
            }
            if major not in ("1", "2", "3"):   # older firmware: temperatures only
                await self._refresh_programs()
            return self._thermostats
        # with the connection to itself and outside a pause, like every other
        # request, but without the reconnection logic (it never had it)
        return await self._on_link(_do, "thermostats")

    @property
    def thermostats(self) -> dict:
        return self._thermostats

    # Thermostat programming (mode, season, set points, programs): read every
    # THERMOSTAT_PROGRAMS_MAX_AGE (they change only when someone reprograms a
    # thermostat at a keypad or from here), one 195-byte record each.
    _PROGRAMS_MAX_AGE = 300

    async def _refresh_programs(self, force: bool = False) -> None:
        if not self._thermostats:
            return
        now = time.monotonic()
        if not force and self._programs_read_at is not None and now - self._programs_read_at < self._PROGRAMS_MAX_AGE:
            return
        try:
            self._thermostat_programs = await self._client.get_thermostat_programs(self._thermostats.keys())
            self._programs_read_at = now
        except (ConnectionError, TimeoutError, OSError):
            raise
        except Exception as err:  # noqa: BLE001 - an unknown layout: no climate control
            _LOGGER.debug("Thermostat programs not read: %r", err)
            self._programs_read_at = now

    @property
    def thermostat_programs(self) -> dict:
        return self._thermostat_programs

    async def set_thermostat(self, index: int, what: str, value, day: int | None = None):
        """Change one thermostat setting and return its record read back:
        what = mode / season / manual / daily / weekly (with day 0..6)."""
        client = self._client
        setters = {
            "mode": lambda: client.set_thermostat_mode(index, value),
            "season": lambda: client.set_thermostat_season(index, value),
            "manual": lambda: client.set_thermostat_manual(index, value),
            "daily": lambda: client.set_thermostat_daily(index, value),
            "weekly": lambda: client.set_thermostat_weekly_day(index, day, value),
        }
        if what not in setters:
            raise ValueError(f"Unknown thermostat setting {what!r}")
        program = await self._call_command(setters[what], ("thermostat", index, what, day))
        if program is not None:
            self._thermostat_programs = {**self._thermostat_programs, index: program}
        return program

    # The panel's 80 icons (the keypads' pictures, 20 x 16 pixels): read on
    # demand for the icon editor, drawn one at a time.
    async def icons(self) -> dict:
        return await self._call_with_reconnect(self._client.get_icons, resend_started_answer = False, kind = "icons")

    async def icon_users(self, scenario_ids, output_ids) -> dict:
        """{icon number: [("scenario", 0-based id) | ("output_on", id) | ("output_off", id) | ("shortcut", 1..38)]}."""
        users = await self._call_with_reconnect(
            lambda: self._client.get_icon_users([s + 1 for s in scenario_ids], output_ids),
            resend_started_answer = False, kind = "icons",
        )
        return {
            n: [(kind, oid - 1 if kind == "scenario" else oid) for kind, oid in items]
            for n, items in users.items()
        }

    async def set_icon(self, number: int, pixels):
        return await self._call_command(
            lambda: self._client.set_icon(number, pixels), ("icon", number),
        )

    # Shutter modules: straight to a position (0/25/50/75/100) with the SDK's
    # "activate multiple outputs" command, as the Inim app does.
    async def set_shutter_position(self, module: int, position: int) -> None:
        await self._call_command(
            lambda: self._client.set_shutter_position(module, position),
            ("shutter", module, position),
        )

    # ------------------------------------------------------------------
    # Zone line resistances (kΩ) and line state (see models.line_resistances)
    # ------------------------------------------------------------------
    async def _load_lines(self) -> dict[int, TerminalLine]:
        """Thresholds and balancing of every wired zone terminal (read once).

        Only terminals whose record looks right are kept: on a firmware with a
        different layout nothing is kept and the feature stays off.
        """
        zone_ids_by_terminal: dict[int, list[int]] = {}
        for zone in sorted(self._zones.values(), key = lambda z: z.zone_id):
            if not is_wired_terminal(zone.terminal_id):
                continue
            zone_ids_by_terminal.setdefault(zone.terminal_id, []).append(zone.zone_id)
        # wireless devices sit on expansion terminals too: no line to read there
        for terminal_id in await self._load_radio_devices():
            zone_ids_by_terminal.pop(terminal_id, None)
        settings = await get_line_settings(
            self._read_memory, zone_ids_by_terminal,
            line_settings_base(getattr(self._client, "_firmware", None)),
        )
        for terminal_id in zone_ids_by_terminal.keys() - settings.keys():
            _LOGGER.debug("Line settings of terminal %s not recognised", terminal_id)
        return {
            terminal_id: TerminalLine(terminal_id, setting, tuple(zone_ids_by_terminal[terminal_id]))
            for terminal_id, setting in settings.items()
        }

    async def update_line_resistances(self) -> dict[int, TerminalLine]:
        async def _do() -> dict[int, TerminalLine]:
            if self._lines is None:
                self._lines = await self._load_lines()
            ohms = await get_terminal_resistances(
                self._read_memory, self._lines,
                panel_resistances_address(getattr(self._client, "_firmware", None)),
            )
            self._lines = {
                terminal_id: replace(line, ohm = ohms.get(terminal_id))
                for terminal_id, line in self._lines.items()
            }
            return self._lines
        return await self._on_link(_do, "line_resistances")

    @property
    def lines(self) -> dict[int, TerminalLine]:
        return self._lines or {}

    # ------------------------------------------------------------------
    # Wireless devices: field (0..7) and battery (%) (see models.radio)
    # ------------------------------------------------------------------
    async def _load_radio_devices(self) -> dict:
        """The receivers' device table, read once (also used by the lines)."""
        if self._radio_devices is None:
            try:
                self._radio_devices = await get_radio_devices(
                    self._read_memory,
                    radio_devices_address(getattr(self._client, "_firmware", None)),
                )
            except Exception as err:  # noqa: BLE001 - optional feature
                _LOGGER.debug("Wireless device table not read: %r", err)
                return {}
        return self._radio_devices

    async def update_radio(self) -> dict:
        """{terminal_id: (RadioDevice, RadioStatus | None)}; device table read once."""
        async def _do() -> dict:
            await self._load_radio_devices()
            status = (
                await get_radio_status(self._read_memory, self._radio_devices)
                if self._radio_devices else {}
            )
            self._radio = {
                terminal_id: (device, status.get(terminal_id))
                for terminal_id, device in self._radio_devices.items()
            }
            return self._radio
        return await self._on_link(_do, "radio")

    @property
    def radio(self) -> dict:
        return self._radio

    # ------------------------------------------------------------------
    # Users: their names and the outputs each one may command
    # ------------------------------------------------------------------
    def _user_table(self) -> tuple[int, int, int] | None:
        firmware, _ = self.panel_firmware_and_model
        return USER_TABLE.get((firmware or "").strip().split(".", 1)[0])

    @property
    def supports_output_user(self) -> bool:
        return self._user_table() is not None

    async def user_names(self) -> dict[int, str]:
        """{user number (1-based): name} for the users of the panel."""
        table = self._user_table()
        if table is None:
            return {}
        count = table[2]

        async def _do() -> dict[int, str]:
            await self._load_labels("user", count)
            return {i + 1: self._labels.get(("user", i)) or f"Utente {i + 1}" for i in range(count)}
        return await self._on_link(_do, "memory")

    async def user_output_terminals(self, user: int) -> frozenset[int] | None:
        """Terminal ids user `user` (1-based) may command, as PrimeLAN shows them."""
        table = self._user_table()
        if table is None or not 1 <= user <= table[2]:
            return None
        start, size, _ = table
        address = start + (user - 1) * size + USER_OUTPUTS_OFFSET

        async def _do() -> bytes:
            return await self._read_memory(address, USER_OUTPUTS_SIZE)
        mask = await self._on_link(_do, "memory")
        return frozenset(
            byte * 8 + bit for byte, value in enumerate(mask) for bit in range(8) if value >> bit & 1
        )

    # ------------------------------------------------------------------
    # Bus peripherals and Nexus (see inim.prime.native.peripherals): read only
    # ------------------------------------------------------------------
    @property
    def peripherals(self) -> list | None:
        return self._peripherals

    async def update_peripherals(self, max_age: float = PERIPHERALS_REFRESH) -> list:
        if self._peripherals is not None and time.monotonic() - self._peripherals_at < max_age:
            return self._peripherals

        firmware, _ = self.panel_firmware_and_model
        major = (firmware or "").strip().split(".", 1)[0]
        layout = per.PERIPHERAL_ADDRESSES.get(major)
        if layout is None:
            self._peripherals = []
            return []

        async def _do() -> list:
            found: list = []
            await self._label("keypad", 0)  # loads the label pointers
            pointers = self._label_pointers or {}
            if "domotic" in layout and "domotic" not in pointers:
                raw = await self._read_memory(per.DOMOTIC_LABEL_POINTER, 4)
                pointers["domotic"] = int.from_bytes(raw, "little")
            if "probe" not in pointers and pointers.get("keypad"):
                pointers["probe"] = pointers["keypad"] + per.PROBE_LABEL_OFFSET
            for kind, (bus_type, _, labels, has_info) in per.PERIPHERAL_KINDS.items():
                if kind not in layout:   # firmware 1.x and 2.x: no home automation modules nor probes
                    continue
                mask_at, status_at = layout[kind]
                size = per.mask_size(major, kind)
                present = per.mask_indexes(await self._read_memory(mask_at, size))
                if not present:
                    continue
                # the two status masks, kept apart: missing and tamper (see
                # PERIPHERAL_MISSING_STATUS and PERIPHERAL_TAMPER_STATUS)
                statuses = [set(per.mask_indexes(await self._read_memory(address, size))) for address in status_at]
                faulty: set[int] = set().union(*statuses)
                for index in present:
                    name = await self._label(labels, index - 1) if labels else None
                    firmware = voltage = extra = None
                    if has_info and bus_type is not None:
                        length = per.NEXUS_INFO_LENGTH if kind == "nexus" else per.PERIPHERAL_INFO_LENGTH
                        try:
                            raw = await self._read_memory(per.info_address(bus_type, index), length)
                            firmware, voltage = per.parse_info(raw, kind)
                            if kind == "nexus":
                                extra = per.parse_nexus(raw)
                        except Exception as err:  # noqa: BLE001 - one device
                            _LOGGER.debug("Peripheral %s %d not read: %r", kind, index, err)
                        if kind == "nexus" and major not in ("1", "2"):
                            commands = await self._sms_commands(index)
                            if commands:
                                extra = {**(extra or {}), "sms_commands": commands}
                        elif kind == "domotic":
                            config = await self._domotic_config(index)
                            if config:
                                extra = {**(extra or {}), **config}
                    elif kind == "siren":
                        try:
                            fw = await self._read_memory(per.siren_address(index, per.SIREN_FIRMWARE_OFFSET), 1)
                            volts = await self._read_memory(per.siren_address(index, per.SIREN_VOLTAGE_OFFSET), 1)
                            firmware, voltage = per.parse_siren(fw[0], volts[0])
                            status = await self._read_memory(per.siren_address(index, per.SIREN_STATUS_OFFSET), 2)
                            extra = {"states": per.parse_siren_status(status)}
                            try:
                                extra.update(await self._siren_realtime(index))
                            except Exception as err:  # noqa: BLE001 - optional detail
                                _LOGGER.debug("Siren %d real-time values not read: %r", index, err)
                            if extra["states"]["alarm"] or extra["states"]["fault"]:
                                faulty.add(index)
                        except Exception as err:  # noqa: BLE001 - one device
                            _LOGGER.debug("Siren %d not read: %r", index, err)
                    extra = {**(extra or {}), "status": [index in bits for bits in statuses]}
                    found.append(per.Peripheral(
                        kind, index, name or ("Nexus" if kind == "nexus" else None),
                        firmware, voltage, index in faulty, None, extra,
                    ))
            found.extend(await self._read_isolators())
            self._peripherals = found
            self._peripherals_at = time.monotonic()
            nexus = next((p for p in found if p.kind == "nexus"), None)
            if nexus is not None:
                self._set_gsm(nexus)
            return found
        return await self._on_link(_do, "peripherals")

    async def _domotic_config(self, index: int) -> dict | None:
        """Function, mode and shutter times of a home automation module.

        The config block's base address is kept in the panel's pointer table
        (DOMOTIC_CONFIG_POINTER): the panel fills it per firmware (verified
        4.07: 0x140F6788, 5.00: 0x1413A1A4), so reading it there works on any
        firmware.
        """
        try:
            base = int.from_bytes(await self._read_memory(per.DOMOTIC_CONFIG_POINTER, 4), "little")
        except Exception as err:  # noqa: BLE001 - optional detail
            _LOGGER.debug("Home automation config pointer not read: %r", err)
            return None
        if not 0x14000000 <= base < 0x14800000:   # unset slot (0xFFFFFFFF) or implausible
            return None
        try:
            raw = await self._read_memory(base + (index - 1) * per.DOMOTIC_CONFIG_LENGTH, per.DOMOTIC_CONFIG_LENGTH)
        except Exception as err:  # noqa: BLE001 - optional detail
            _LOGGER.debug("Home automation module %d settings not read: %r", index, err)
            return None
        return per.parse_domotic_config(raw)

    async def _sms_commands(self, nexus_index: int) -> list[dict]:
        """The Nexus SMS commands, with the scenario or output name."""
        address = per.sms_commands_address(nexus_index)
        size = per.SMS_COMMAND_COUNT * per.SMS_COMMAND_LENGTH
        raw = b""
        try:
            while len(raw) < size:  # 128-byte reads, as Prime/STUDIO does
                raw += await self._read_memory(address + len(raw), min(128, size - len(raw)))
        except Exception as err:  # noqa: BLE001 - optional detail
            _LOGGER.debug("SMS commands not read: %r", err)
            return []
        commands = per.parse_sms_commands(raw)
        for cmd in commands:
            target = cmd.get("target")
            if cmd["action"] == "scenario":
                cmd["target_name"] = (self._scenario_labels or {}).get(target) or f"Scenario {target + 1}"
            elif cmd["action"] == "output":
                output = self._outputs.get(target)
                cmd["target_name"] = output.label if output else f"Uscita {target + 1}"
        return commands

    async def _read_isolators(self) -> list:
        """The isolators: all 16 queried once, then only those that answered."""
        indexes = range(per.ISOLATOR_COUNT) if self._isolators is None else self._isolators
        # an unclear answer keeps the last known state
        previous = {p.index: p.isolated for p in (self._peripherals or []) if p.kind == "isolator"}
        answered: list[int] = []
        found: list = []
        for index in indexes:
            try:
                answer = await self._command(per.isolator_payload(index), per.ISOLATOR_LENGTH)
            except Exception as err:  # noqa: BLE001 - optional page
                _LOGGER.debug("Isolator %d not read: %r", index + 1, err)
                if self._isolators is None:
                    break
                continue
            parsed = per.parse_isolator(answer)
            if parsed is None:
                continue
            answered.append(index)
            firmware, isolated, voltage = parsed
            if isolated is None:
                isolated = previous.get(index + 1)
            found.append(per.Peripheral(
                "isolator", index + 1, None, firmware, voltage, bool(isolated), isolated,
                {"current": per.isolator_current(answer)},
            ))
        if self._isolators is None:
            self._isolators = answered
        return found

    @property
    def gsm(self) -> UnifiedGSM | None:
        return self._gsm

    @property
    def has_nexus(self) -> bool | None:
        """None until the peripherals are read once."""
        if self._peripherals is None:
            return None
        return any(p.kind == "nexus" for p in self._peripherals)

    def _set_gsm(self, nexus) -> None:
        extra = nexus.extra or {}
        self._gsm = UnifiedGSM(
            supply_voltage = nexus.voltage, firmware_version = nexus.firmware,
            operator = extra.get("operator"), signal_strength = extra.get("signal"),
            credit = extra.get("credit"),
        )
        self._gsm_at = time.monotonic()

    async def update_gsm(self) -> UnifiedGSM | None:
        """The Nexus values: the whole peripheral list is read once (to know
        whether there is a Nexus), then only the Nexus record every 5 minutes."""
        if self._peripherals is None:
            await self.update_peripherals()
            return self._gsm
        nexus = next((p for p in self._peripherals if p.kind == "nexus"), None)
        if nexus is None or time.monotonic() - self._gsm_at < GSM_REFRESH:
            return self._gsm

        async def _do() -> UnifiedGSM | None:
            raw = await self._read_memory(per.info_address(0x06, nexus.index), per.NEXUS_INFO_LENGTH)
            firmware, voltage = per.parse_info(raw, "nexus")
            extra = per.parse_nexus(raw)
            if (nexus.extra or {}).get("sms_commands"):
                extra["sms_commands"] = nexus.extra["sms_commands"]
            fresh = replace(nexus, firmware = firmware, voltage = voltage, extra = extra)
            self._peripherals = [fresh if p is nexus else p for p in self._peripherals]
            self._set_gsm(fresh)
            return self._gsm
        return await self._on_link(_do, "gsm")

    # ------------------------------------------------------------------
    # Scenarios, system faults and event log (see inim.prime.native.extras)
    # ------------------------------------------------------------------
    async def _command(self, payload: bytes, length: int) -> bytes:
        async with self._client._lock:
            return await self._client._protocol.exchange_payload(
                payload = payload,
                operation = FrameOperation.COMMAND,
                response_payload_length = length,
            )

    async def _label(self, kind: str, index: int) -> str | None:
        """A name from one of the panel's label tables, read once."""
        from ..const import NATIVE_LABEL_POINTERS, NATIVE_LABEL_POINTERS_ADDRESS
        key = (kind, index)
        if key in self._labels:
            return self._labels[key]
        if self._label_pointers is None:
            raw = await self._read_memory(NATIVE_LABEL_POINTERS_ADDRESS, 72)
            self._label_pointers = {
                name: int.from_bytes(raw[offset:offset + 4], "little")
                for name, offset in NATIVE_LABEL_POINTERS.items()
            }
            if self._firmware_major in ("1", "2"):
                self._label_pointers = {
                    name: extras.label_address(name, pointer, self._firmware_major)
                    for name, pointer in self._label_pointers.items()
                }
        address = self._label_pointers.get(kind)
        if not address:
            return None
        raw = await self._read_memory(address + index * 16, 16)
        label = raw.split(b"\x00", 1)[0].replace(b"\xff", b"").decode("latin-1").strip() or None
        self._labels[key] = label
        return label

    async def _load_labels(self, kind: str, count: int) -> None:
        """Read a whole label table at once into the cache."""
        await self._label(kind, 0)  # loads the pointers
        address = (self._label_pointers or {}).get(kind)
        if not address:
            return
        raw = await self._read_memory(address, count * 16)
        for i in range(count):
            chunk = raw[i * 16:(i + 1) * 16]
            self._labels[(kind, i)] = (
                chunk.split(b"\x00", 1)[0].replace(b"\xff", b"").decode("latin-1").strip() or None
            )

    @property
    def scenarios(self) -> MappingProxyType[int, UnifiedScenario]:
        return MappingProxyType(self._scenarios)

    async def update_scenarios(self) -> MappingProxyType[int, UnifiedScenario]:
        from ..const import NATIVE_SCENARIOS_LENGTH
        async def _do() -> MappingProxyType[int, UnifiedScenario]:
            if self._programmed_scenarios is None:
                answer = await self._command(extras.scenarios_payload(programmed = True), NATIVE_SCENARIOS_LENGTH)
                self._programmed_scenarios = extras.parse_scenario_mask(answer)
            if self._scenario_labels is None:
                await self._load_labels("scenario", 50)
                labels = {}
                for sid in range(50):
                    if self._programmed_scenarios and sid not in self._programmed_scenarios:
                        continue
                    label = await self._label("scenario", sid)
                    # without the programmed list, skip the default names
                    if not self._programmed_scenarios and (not label or _DEFAULT_SCENARIO.match(label)):
                        continue
                    labels[sid] = label or f"Scenario {sid + 1}"
                self._scenario_labels = labels
            if self._scenario_areas is None:
                await self._load_scenario_areas()
            answer = await self._command(extras.scenarios_payload(programmed = False), NATIVE_SCENARIOS_LENGTH)
            active = extras.parse_scenario_mask(answer)
            # The panel marks every scenario whose areas match, and its log
            # lists them in id order: only a scenario activated from here is
            # known for sure. It stays the current one while active, until
            # another scenario turns active (something else was activated).
            commanded = self._commanded_scenario
            if commanded is not None:
                if commanded in active:
                    if self._commanded_mask is None:
                        self._commanded_mask = active
                    elif active - self._commanded_mask:
                        commanded = None
                elif self._commanded_mask is not None:
                    commanded = None
                if commanded is None:
                    self._commanded_scenario = self._commanded_mask = None
            current = commanded if commanded in active else None
            self._scenarios = {
                sid: UnifiedScenario(sid, label, sid in active, sid == current)
                for sid, label in self._scenario_labels.items()
            }
            return self.scenarios
        return await self._call_with_reconnect(_do, kind = "scenarios")

    @property
    def scenario_areas(self) -> dict[int, frozenset[int]]:
        """Areas each scenario arms ({scenario_id: area ids}); empty if unknown."""
        return self._scenario_areas or {}

    async def _load_timer_program(self) -> None:
        """Programmed times of the timers (read only, every 30 minutes).

        Only on firmwares whose table is known; anything that does not decode
        as times leaves the timers without a schedule."""
        now = time.monotonic()
        if self._timer_program_at is not None and now - self._timer_program_at < TIMER_PROGRAM_REFRESH:
            return
        self._timer_program_at = now
        firmware, _ = self.panel_firmware_and_model
        major = (firmware or "").strip().split(".", 1)[0]
        program_address = TIMER_PROGRAM_READ_ADDRESS.get(major)
        astro_address = TIMER_ASTRO_ADDRESS.get(major)
        if program_address is None:
            self._timer_program = {}
            return
        try:
            raw = await self._read_memory(program_address, TIMERS_COUNT * TIMER_PROGRAM_SIZE)
            astro_raw = (
                await self._read_memory(astro_address, TIMERS_COUNT * 8) if astro_address is not None
                else TIMER_ASTRO_UNSET[0].to_bytes(4, "little") * 2 * TIMERS_COUNT
            )
        except Exception:  # noqa: BLE001 - optional detail
            _LOGGER.debug("Timer programming not readable", exc_info=True)
            return
        self._timer_program = _parse_timer_program(raw, astro_raw)

    async def _load_scenario_areas(self) -> None:
        """Read the scenario settings: one nibble per area, as Prime/STUDIO sets them.

        0 = unchanged, 1 total, 2 partial, 3 instant, 4 disarmed. The table
        address depends on the firmware; anything that doesn't decode as a
        scenario table is ignored (the panel then falls back to all open zones).
        """
        self._scenario_areas = {}
        firmware, _ = self.panel_firmware_and_model
        major = (firmware or "").strip().split(".", 1)[0]
        address = SCENARIO_SETTINGS_ADDRESS.get(major)
        if address is None:
            return
        try:
            raw = await self._read_memory(address, 50 * SCENARIO_SETTING_SIZE)
        except Exception:  # noqa: BLE001 - optional detail
            _LOGGER.debug("Scenario settings not readable", exc_info=True)
            return
        areas: dict[int, frozenset[int]] = {}
        for sid in range(50):
            entry = raw[sid * SCENARIO_SETTING_SIZE:sid * SCENARIO_SETTING_SIZE + 15]
            nibbles = [n for b in entry for n in (b & 0x0F, b >> 4)]
            if any(n > 4 for n in nibbles):
                _LOGGER.debug("Scenario settings don't decode (scenario %d: %s)", sid, entry.hex(" "))
                return
            armed = frozenset(i for i, n in enumerate(nibbles) if n in (1, 2, 3))
            if armed:
                areas[sid] = armed
        self._scenario_areas = areas

    async def activate_scenario(self, scenario_id: int) -> None:
        from ..const import (
            NATIVE_SCENARIO_ACTIVATE_LENGTH, NATIVE_SCENARIO_ACTIVATE_LENGTH_PT,
            NATIVE_SCENARIO_PREPARE_LENGTH, NATIVE_SCENARIO_PREPARE_LENGTH_PT,
        )
        if not 0 <= scenario_id < 50:
            raise ValueError(f"Invalid scenario {scenario_id}")

        async def _do() -> None:
            # the same two commands, in the same order, as the Inim app; with
            # the PT protocol (firmware 5) the answers are longer, and a
            # PrimeLAN board sends only the length asked for
            pt = getattr(self._client._protocol, "uses_pt", False)
            await self._command(extras.scenario_prepare_payload(scenario_id),
                                NATIVE_SCENARIO_PREPARE_LENGTH_PT if pt else NATIVE_SCENARIO_PREPARE_LENGTH)
            await self._command(extras.scenario_activate_payload(scenario_id),
                                NATIVE_SCENARIO_ACTIVATE_LENGTH_PT if pt else NATIVE_SCENARIO_ACTIVATE_LENGTH)
        await self._call_command(_do, ("scenario", scenario_id))
        self._commanded_scenario = scenario_id
        self._commanded_mask = None

    @property
    def system_faults(self) -> UnifiedSystemFaults | None:
        return self._system_faults

    async def update_system_faults(self) -> UnifiedSystemFaults:
        from inim.prime.primelan.models.system_faults import SystemFault as PrimelanSystemFault
        from .primelan_adapter import _SYSTEM_FAULT_MAP
        from ..const import NATIVE_SYSTEM_STATUS_LENGTH, NATIVE_SYSTEM_STATUS_OPERATION

        async def _do() -> UnifiedSystemFaults:
            answer = await self._command(
                extras.command_payload(NATIVE_SYSTEM_STATUS_OPERATION), NATIVE_SYSTEM_STATUS_LENGTH,
            )
            bits, voltage = extras.parse_system_status(answer)
            battery_voltage, flags = extras.parse_system_extras(answer)
            faults = frozenset(
                _SYSTEM_FAULT_MAP[fault] for fault in PrimelanSystemFault
                if bits >> fault.value & 1 and fault in _SYSTEM_FAULT_MAP
            )
            if self._power_supported is not False and time.monotonic() - self._power_at >= POWER_VALUES_INTERVAL:
                try:
                    power = await self._command(
                        extras.command_payload(extras.POWER_VALUES_OPERATION), extras.POWER_VALUES_LENGTH,
                    )
                    self._power_values = extras.parse_power_values(power)
                    # battery lights (inim-prime-native 0.3.5)
                    parse_flags = getattr(extras, "parse_power_flags", None)
                    self._power_flags = parse_flags(power) if parse_flags else {}
                    self._power_at = time.monotonic()
                    self._power_supported = True
                except Exception as err:  # noqa: BLE001 - optional page
                    if self._power_supported:
                        raise
                    # never read yet: a busy panel at startup is not a missing page.
                    # Try again in a minute; give up only after 3 failures in a row.
                    self._power_fails += 1
                    self._power_at = time.monotonic() - POWER_VALUES_INTERVAL + 60
                    _LOGGER.debug("Power supply values not read (%d/3): %r", self._power_fails, err)
                    if self._power_fails >= 3:
                        self._power_supported = False
            power = dict(self._power_values or {})
            power_flags = self._power_flags or {}
            if flags is not None and power_flags:
                flags = {**flags, **power_flags}
            if power_flags.get("battery_disconnected"):
                # no battery: what reads as its voltage is the charger's, and
                # its temperature and resistance are not measured
                battery_voltage = None
                for key in ("battery_voltage", "battery_temperature", "battery_resistance"):
                    power.pop(key, None)
            self._system_faults = UnifiedSystemFaults(
                supply_voltage = voltage, faults = faults, battery_voltage = battery_voltage, flags = flags,
                battery_temperature = power.get("battery_temperature"),
                battery_resistance = power.get("battery_resistance"),
                power = power or None,
            )
            return self._system_faults
        return await self._call_with_reconnect(_do, kind = "system_faults")

    async def _load_event_types(self) -> list:
        from ..const import NATIVE_LOG_TABLES_LENGTH, NATIVE_LOG_TABLES_OPERATION, NATIVE_EVENT_TYPE_SIZE
        if self._event_types is None:
            answer = await self._command(
                extras.command_payload(NATIVE_LOG_TABLES_OPERATION), NATIVE_LOG_TABLES_LENGTH,
            )
            address, size = extras.parse_log_tables(answer)
            table = await self._read_memory(address, size)
            await self._label("event_text", 0)  # loads the pointers
            texts_address = (self._label_pointers or {}).get("event_text")
            count = size // NATIVE_EVENT_TYPE_SIZE
            texts = await self._read_memory(texts_address, count * 16) if texts_address else b""
            self._event_types = extras.parse_event_types(table, texts)
            # the names most events use, in a few reads
            for kind, count in (("area", 30), ("keypad", 30), ("scenario", 50)):
                await self._load_labels(kind, count)
        return self._event_types

    async def _object_label(self, kind: str | None, index: int) -> str:
        label = await self._label(kind, index) if kind else None
        return label or str(index + 1)

    async def get_log_events(self, limit: int) -> list[UnifiedLogEvent]:
        """The newest `limit` events, oldest first, worded like PrimeLAN's."""
        return (await self._read_log(limit, 0))[0]

    async def get_log_page(self, offset: int, count: int) -> LogPage:
        events, end, capacity = await self._read_log(count, offset)
        return LogPage(events[::-1], None if end else offset + count, capacity)

    async def search_log(self, search):
        """Run search(read) in one turn on the connection: queued behind the
        other readings once, not at each step. read(offset, count) gives the
        events' times alone, newest first, without names."""
        from ..const import NATIVE_LOG_INFO_LENGTH, NATIVE_LOG_INFO_OPERATION

        async def _do():
            info = extras.parse_log_info(await self._command(
                extras.command_payload(NATIVE_LOG_INFO_OPERATION), NATIVE_LOG_INFO_LENGTH,
            ))
            size = info.record_size

            async def read(offset: int, count: int) -> list[datetime]:
                if not info.capacity or not size:
                    return []
                times = []
                for first, run in extras.contiguous_runs(extras.record_indexes(info, count, offset)):
                    block = await self._read_memory(info.address + first * size, run * size)
                    records = (extras.parse_record(first + i, block[i * size:(i + 1) * size]) for i in range(run))
                    times += [record.timestamp for record in records if record is not None]
                return times[::-1]
            return await search(read)
        return await self._call_with_reconnect(_do, kind = "log_events")

    async def _read_log(self, limit: int, skip: int) -> tuple[list[UnifiedLogEvent], bool, int]:
        """Events (oldest first), whether the log has nothing before them, and
        how many the panel keeps."""
        from ..const import (
            NATIVE_EVENT_OBJECT_KINDS, NATIVE_LOG_INFO_LENGTH, NATIVE_LOG_INFO_OPERATION,
            NATIVE_NO_USER_LABEL, NATIVE_REMOTE_LABEL,
        )

        async def _do() -> tuple[list[UnifiedLogEvent], bool, int]:
            types = await self._load_event_types()
            info = extras.parse_log_info(await self._command(
                extras.command_payload(NATIVE_LOG_INFO_OPERATION), NATIVE_LOG_INFO_LENGTH,
            ))
            if not info.capacity or not info.record_size:
                return [], True, 0
            indexes = extras.record_indexes(info, limit, skip)
            end = skip + limit >= info.capacity
            raws: dict[int, bytes] = {}
            for first, count in extras.contiguous_runs(indexes):
                block = await self._read_memory(
                    info.address + first * info.record_size, count * info.record_size,
                )
                for i in range(count):
                    raws[first + i] = block[i * info.record_size:(i + 1) * info.record_size]
            events: list[UnifiedLogEvent] = []
            for index in indexes:
                record = extras.parse_record(index, raws.get(index, b""))
                if record is None:   # never written: the log is not full yet
                    end = True
                    continue
                found = extras.find_event_type(types, record.code)
                if found is None:
                    continue
                event_type, offset = found
                kind = NATIVE_EVENT_OBJECT_KINDS.get(event_type.kind)
                text = event_type.text
                location = None
                if kind in ("user", "scenario"):
                    location = await self._object_label(kind, offset)
                    text = text.strip()
                elif event_type.count > 1:
                    text = f"{text} - {await self._object_label(kind, offset)}"
                else:
                    text = text.strip()
                if extras.is_restore(record):
                    text = f"Fine {text}"
                user = extras.record_user(event_type, record)
                source = extras.record_source(event_type, record)
                if user is not None and location is None:
                    if user != extras.NO_USER:
                        location = await self._object_label("user", user)
                    elif source == -1:
                        # a remote command without a user code: Home Assistant
                        location = NATIVE_NO_USER_LABEL
                agent = None
                if source == -1:
                    agent = NATIVE_REMOTE_LABEL
                elif source is not None:
                    agent = await self._object_label("keypad", source)
                events.append(UnifiedLogEvent(
                    id = record.index,
                    # panel local time, without the zone like PrimeLAN's
                    timestamp = record.timestamp,
                    type = text,
                    agent = agent,
                    location = location,
                    value = None,
                ))
            return events, end, info.capacity
        return await self._call_with_reconnect(_do, kind = "log_events")

    @property
    def serial_number(self) -> Optional[str]:
        info = self._client.panel_info
        return info[0] if info else None


    # ------------------------------------------------------------------
    #   Properties
    # ------------------------------------------------------------------
    @property
    def zones(self) -> MappingProxyType[int, UnifiedZone]:
        return MappingProxyType[int, UnifiedZone](self._zones)

    @property
    def partitions(self) -> MappingProxyType[int, UnifiedPartition]:
        return MappingProxyType[int, UnifiedPartition](self._partitions)

    @property
    def outputs(self) -> MappingProxyType[int, UnifiedOutput]:
        return MappingProxyType[int, UnifiedOutput](self._outputs)

    @property
    def timers(self) -> MappingProxyType[int, UnifiedTimer]:
        return MappingProxyType(self._timers)

    async def _read_memory(self, address: int, length: int) -> bytes:
        async with self._client._lock:
            return await self._client._protocol.read_memory(address, length)

    async def _read_stable(self, address: int, length: int, attempts: int = 5) -> bytes:
        """Read until two consecutive reads match.

        Right after a restart the panel answered the first read of the timer
        label table with part of the arming scenario labels ("SCENARIO 019"
        ...); a second read returned the right names.
        """
        previous = await self._read_memory(address, length)
        for _ in range(attempts):
            await _sleep(0.3)
            current = await self._read_memory(address, length)
            if current == previous:
                return current
            previous = current
        return previous

    async def _write_memory(self, address: int, data: bytes) -> None:
        """Write raw bytes, as Prime/STUDIO does (without its programming
        session, which makes the panel drop its connections for a while)."""
        header = (
            address.to_bytes(8, "little")
            + len(data).to_bytes(4, "little")
            + len(data).to_bytes(4, "little")
            + b"\x01\x00\x11"
        )
        request = header + bytes([sum(header) & 0xFF]) + data
        async with self._client._lock:
            ack = await self._client._protocol.exchange_payload(request, FrameOperation.READ, 1)
        if not ack or ack[0] != sum(data) & 0xFF:
            raise ConnectionError(f"Panel did not confirm the write at {address:#x}")

    async def set_timer_enabled(self, timer_id: int, enabled: bool) -> None:
        if not 0 <= timer_id < TIMERS_COUNT:
            raise ValueError(f"Invalid timer {timer_id}")

        async def _do() -> None:
            base = self._timers_enabled_address()
            if base is None or not self.timers_writable:
                raise ValueError("Timer enable not supported on this firmware")
            address = base + timer_id // 8
            current = (await self._read_memory(address, 1))[0]
            bit = 1 << (timer_id % 8)
            new = current | bit if enabled else current & ~bit
            if new != current:
                await self._write_memory(address, bytes([new]))
        await self._call_command(_do, ("timer", timer_id, enabled))

    async def set_timer_day(
            self, timer_id: int, day: int, slots: list[tuple[str, str]],
    ) -> tuple[tuple[str, str], ...]:
        """Set the on/off slots (at most two, "HH:MM") of one day (0 = Monday)
        of one timer, then read them back. Only the 8 bytes of that day are
        written, in the timer table of a known firmware."""
        if not 0 <= timer_id < TIMERS_COUNT:
            raise ValueError(f"Invalid timer {timer_id}")
        if not 0 <= day < 7:
            raise ValueError(f"Invalid day {day}")
        if len(slots) > 2:
            raise ValueError("At most two slots per day")
        firmware, _ = self.panel_firmware_and_model
        base = TIMER_PROGRAM_ADDRESS.get((firmware or "").strip().split(".", 1)[0])
        if base is None:
            raise ValueError(f"Timer times are not known on firmware {firmware}")
        hours, minutes = [0xFF] * 4, [0xFF] * 4
        for n, (on, off) in enumerate(slots):
            for pos, value in ((n, on), (n + 2, off)):
                h, m = _parse_hhmm(value)
                hours[pos], minutes[pos] = h, m
        data = bytes(hours + minutes)
        address = base + timer_id * TIMER_PROGRAM_SIZE + _day_offset(day)

        async def _do() -> tuple[tuple[str, str], ...]:
            await self._write_memory(address, data)
            back = await self._read_memory(address, 8)
            if back != data:
                raise ConnectionError(f"Timer {timer_id + 1}: the panel kept {back.hex(' ')}")
            self._timer_program_at = None   # read the table again at the next update
            return tuple(slots)
        return await self._call_command(_do, ("timer_day", timer_id, day, data))

    async def set_timer_astro(self, timer_id: int, offsets: tuple[int, int] | None) -> None:
        """Make a timer astronomical, with minutes after sunset and after sunrise
        (negative = before), or ordinary again (offsets None). Like Prime/STUDIO:
        the two offsets in the astronomical table, 100000 each for an ordinary
        timer; an astronomical one has no day slots."""
        if not 0 <= timer_id < TIMERS_COUNT:
            raise ValueError(f"Invalid timer {timer_id}")
        firmware, _ = self.panel_firmware_and_model
        major = (firmware or "").strip().split(".", 1)[0]
        astro_base, program_base = TIMER_ASTRO_ADDRESS.get(major), TIMER_PROGRAM_ADDRESS.get(major)
        if astro_base is None or program_base is None:
            raise ValueError(f"Timer times are not known on firmware {firmware}")
        if offsets is None:
            values = (TIMER_ASTRO_UNSET[0], TIMER_ASTRO_UNSET[0])
        else:
            if any(not -720 <= m <= 720 for m in offsets):
                raise ValueError("Offsets must be between -720 and 720 minutes")
            values = (offsets[0] * 60, offsets[1] * 60)
        data = b"".join(v.to_bytes(4, "little", signed = True) for v in values)
        address = astro_base + timer_id * 8
        days_address = program_base + timer_id * TIMER_PROGRAM_SIZE

        async def _do() -> None:
            if offsets is not None:
                await self._write_memory(days_address, b"\xff" * 56)   # no day slots
            await self._write_memory(address, data)
            back = await self._read_memory(address, 8)
            if back != data:
                raise ConnectionError(f"Timer {timer_id + 1}: the panel kept {back.hex(' ')}")
            self._timer_program_at = None
        await self._call_command(_do, ("timer_astro", timer_id, data))

    async def set_timer_exceptions(self, timer_id: int, items: list[tuple[str, str, str, str]]) -> None:
        """Replace the 15 exceptions of a timer (date range, then on/off times)."""
        if not 0 <= timer_id < TIMERS_COUNT:
            raise ValueError(f"Invalid timer {timer_id}")
        firmware, _ = self.panel_firmware_and_model
        base = TIMER_PROGRAM_ADDRESS.get((firmware or "").strip().split(".", 1)[0])
        if base is None:
            raise ValueError(f"Timer times are not known on firmware {firmware}")
        data = _build_exceptions(items)
        address = base + timer_id * TIMER_PROGRAM_SIZE + TIMER_EXCEPTIONS_OFFSET

        async def _do() -> None:
            await self._write_memory(address, data)
            back = await self._read_memory(address, len(data))
            if back != data:
                raise ConnectionError(f"Timer {timer_id + 1}: the panel kept other exceptions")
            self._timer_program_at = None
        await self._call_command(_do, ("timer_exceptions", timer_id, data))

    @property
    def timers_writable(self) -> bool:
        return self._firmware_major not in TIMERS_READ_ONLY_MAJORS

    def _timers_enabled_address(self) -> int | None:
        firmware, _ = self.panel_firmware_and_model
        return TIMERS_ENABLED_ADDRESS_BY_MAJOR.get((firmware or "").strip().split(".", 1)[0])

    async def _timer_labels_address(self) -> int:
        """Timer labels from the panel's label pointer table (as STUDIO does),
        the firmware 4 address if the pointer does not look right."""
        try:
            ptr = await self._read_memory(
                extras.LABEL_POINTERS_ADDRESS + extras.LABEL_POINTERS["timer"], 4,
            )
            address = int.from_bytes(ptr, "little")
            if 0x14000000 <= address < 0x14200000:
                return address
        except Exception:  # noqa: BLE001 - fall back to the known address
            pass
        if self._firmware_major in ("1", "2"):
            return extras.LABEL_ADDRESSES_2["timer"]
        return TIMER_LABELS_ADDRESS

    async def _siren_realtime(self, index: int) -> dict:
        """Prime/STUDIO's siren "Tempo reale" page (LeggiTRSirena): 15 bytes at 0x106
        of the siren: battery and line (x 0.0650390625 V), tamper, left and right
        foam (each as a difference of two bytes), temperature (b8*4 + b9, converted
        with the siren's own offset at 0x11E when the type bits of 0x8080 say so)."""
        raw = await self._read_memory(per.siren_address(index, 0x106), 15)
        head = await self._read_memory(per.siren_address(index, 0x8080), 1)
        if len(raw) < 10 or raw[1] == 0xFF:
            return {}
        out = {
            "battery": round(raw[0] * 0.0650390625, 2),
            "line_voltage": round(raw[1] * 0.0650390625, 2),
            "tamper_level": raw[3] - raw[2],
            "foam_left": raw[5] - raw[4],
            "foam_right": raw[7] - raw[6],
        }
        value = raw[8] * 4 + raw[9]
        kind = (head[0] & 0xC0) >> 6 if head else 0
        if kind == 2:
            out["temperature"] = round(value / 10, 1)
        else:
            corr = (await self._read_memory(per.siren_address(index, 0x11E), 1))[0]
            corr = corr - 256 if corr > 127 else corr
            out["temperature"] = round((int(value * 10000 / 4482) - 300 + corr) / 10, 1)
        return out

    async def update_timers(self) -> MappingProxyType[int, UnifiedTimer]:
        async def _do() -> MappingProxyType[int, UnifiedTimer]:
            if self._timer_labels is None:
                raw = await self._read_stable(
                    await self._timer_labels_address(), TIMERS_COUNT * TIMER_LABEL_SIZE,
                )
                labels = {
                    i: raw[i * TIMER_LABEL_SIZE:(i + 1) * TIMER_LABEL_SIZE]
                    # Prime060/120 have 20 timers: the other names are erased memory (0xFF)
                    .replace(b"\xff", b"").decode("latin-1").replace("\x00", "").strip()
                    for i in range(TIMERS_COUNT)
                }
                # The timer-label address differs by firmware/model. If we read
                # the wrong table (e.g. the codes or scenario labels on a layout
                # we don't know yet), the slots are "CODICE 2xx" / "SCENARIO 0xx"
                # instead of the "TIMER 0xx" defaults. Only trust the read when it
                # looks like a timer table, otherwise expose no timers rather than
                # bogus entities.
                looks_like_timers = sum(
                    bool(_DEFAULT_TIMER_SLOT.match(label)) for label in labels.values()
                )
                if looks_like_timers < 3:
                    self._timers = {}
                    return self.timers
                self._timer_labels = labels
            active = await self._read_memory(
                TIMERS_ACTIVE_ADDRESS_BY_MAJOR.get(self._firmware_major, TIMERS_ACTIVE_ADDRESS), TIMERS_MASK_SIZE)
            enabled_at = self._timers_enabled_address()
            enabled = (
                await self._read_memory(enabled_at, TIMERS_MASK_SIZE)
                if enabled_at is not None else bytes(TIMERS_MASK_SIZE)
            )
            await self._load_timer_program()
            self._timers = {
                i: UnifiedTimer(i, label, _bit(active, i), _bit(enabled, i),
                                *self._timer_program.get(i, (None, None, None)))
                for i, label in self._timer_labels.items()
            }
            return self.timers
        return await self._call_with_reconnect(_do, kind = "timers")

    @property
    def count_bypassed_zones(self) -> int:
        return sum(1 for zone in self._zones.values() if zone.bypass == True)

    @property
    def count_zone_alarm_memories(self) -> int:
        return sum(1 for zone in self._zones.values() if zone.alarm_memory == True)

    @property
    def count_partition_alarm_memories(self) -> int:
        return sum(1 for partition in self._partitions.values() if partition.alarm_memory == True)

    def get_zone(self, zone_id: int) -> UnifiedZone | None:
        return self._zones.get(zone_id)

    def get_partition(self, partition_id: int) -> UnifiedPartition | None:
        return self._partitions.get(partition_id)

    # State reported by a panel event (webhook), applied to the cache until the
    # next read replaces it. False when the object is not known.
    def apply_zone_state(self, zone_id: int, state: UnifiedZoneState) -> bool:
        zone = self._zones.get(zone_id)
        if zone is None:
            return False
        self._zones = {**self._zones, zone_id: replace(zone, state = state)}
        return True

    def apply_partition_changes(self, partition_id: int, **changes) -> bool:
        partition = self._partitions.get(partition_id)
        if partition is None:
            return False
        self._partitions = {**self._partitions, partition_id: replace(partition, **changes)}
        return True

    def apply_output_state(self, output_id: int, state: bool) -> bool:
        output = self._outputs.get(output_id)
        if output is None:
            return False
        self._outputs = {**self._outputs, output_id: replace(output, state = state)}
        return True

    # ------------------------------------------------------------------
    # Updaters
    # ------------------------------------------------------------------
    async def update_zones(self) -> MappingProxyType[int, UnifiedZone]:
        async def _do() -> MappingProxyType[int, UnifiedZone]:
            native_zone_terminals = await self._client.update_zone_terminals()

            result: dict[int, UnifiedZone] = {}
            for terminal_id, zone_terminal in native_zone_terminals.items():
                for zone in zone_terminal.zones:
                    result[zone.zone_id] = _zone_to_unified(zone, zone_terminal)

            self._zones = result
            return self.zones

        return await self._call_with_reconnect(_do, kind = "zones")

    async def update_partitions(self) -> MappingProxyType[int, UnifiedPartition]:
        async def _do() -> MappingProxyType[int, UnifiedPartition]:
            native_partitions = await self._client.update_partitions()

            partitions: dict[int, UnifiedPartition] = {}
            for partition_id, partition in native_partitions.items():
                partitions[partition_id] = _partition_to_unified(partition)
            self._partitions = partitions
            return self.partitions
        return await self._call_with_reconnect(_do, kind = "partitions")

    async def update_outputs(self) -> MappingProxyType[int, UnifiedOutput]:
        async def _do() -> MappingProxyType[int, UnifiedOutput]:
            native_outputs = await self._client.update_outputs()

            outputs: dict[int, UnifiedOutput] = {}
            for output_id, output in native_outputs.items():
                outputs[output_id] = _output_to_unified(output)
            self._outputs = outputs
            return self.outputs
        return await self._call_with_reconnect(_do, kind = "outputs")


    # ------------------------------------------------------------------
    # Commands
    # ------------------------------------------------------------------

    ### Zones
    async def set_zone_bypass(self, zone_id: int, bypass: bool) -> None:
        await self._call_command(
            lambda: self._client.set_zone_bypass(zone_id, bypass),
            ("zone_bypass", zone_id, bypass),
        )

    async def set_all_zone_bypasses(self, bypass: bool) -> None:
        await self._call_command(
            lambda: self._client.set_all_zone_bypasses(bypass),
            ("all_zone_bypasses", bypass),
        )

    ### Partition arming status
    async def set_partition_arming_statuses(
            self,
            arming_statuses: dict[int, UnifiedArmingStatus],
    ) -> None:
        native_arming_statuses: dict[int, NativeArmingStatus] = {
            partition_id: _UNIFIED_ARMING_STATUS_MAP[arming_status]
            for partition_id, arming_status in arming_statuses.items()
        }
        await self._call_command(
            lambda: self._client.set_partition_arming_statuses(native_arming_statuses),
            ("arming_statuses", tuple(sorted(arming_statuses.items(), key = lambda item: item[0]))),
        )

    async def set_partition_arming_status(
            self,
            partition_id: int,
            arming_status: UnifiedArmingStatus,
    ) -> None:
        native_arming_status = _UNIFIED_ARMING_STATUS_MAP[arming_status]
        await self._call_command(
            lambda: self._client.set_partition_arming_status(partition_id, native_arming_status),
            ("arming_status", partition_id, arming_status),
        )

    async def set_all_partitions_arming_status(self, arming_status: UnifiedArmingStatus) -> None:
        native_arming_status = _UNIFIED_ARMING_STATUS_MAP[arming_status]
        await self._call_command(
            lambda: self._client.set_all_partitions_arming_status(native_arming_status),
            ("all_arming_status", arming_status),
        )

    ### Reset partition memory
    async def reset_partition_memories(self, partition_ids: set[int]) -> None:
        await self._call_command(
            lambda: self._client.reset_partition_memories(partition_ids),
            ("reset_memories", tuple(sorted(partition_ids))),
        )

    async def reset_partition_memory(self, partition_id: int) -> None:
        await self._call_command(
            lambda: self._client.reset_partition_memory(partition_id),
            ("reset_memory", partition_id),
        )

    async def reset_all_partition_memories(self) -> None:
        await self._call_command(
            self._client.reset_all_partition_memories, ("reset_all_memories",),
        )

    ### Outputs
    async def set_output(self, output_id: int, state: bool) -> None:
        await self._call_command(
            lambda: self._client.set_output(output_id, state),
            ("output", output_id, state),
        )