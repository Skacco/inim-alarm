"""SmartLiving panels (SmartLAN board) behind the same API the gateway uses
for the Prime native backend: zones, areas, arming, exclusion, memory reset.
"""
from __future__ import annotations

import logging
import time
from dataclasses import replace
from types import MappingProxyType

from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from types import SimpleNamespace

from ..const import LINK_SUSPENDED_MESSAGE
from ..models.gsm import UnifiedGSM
from ..models.system_faults import UnifiedSystemFault, UnifiedSystemFaults
from ..models.log_events import UnifiedLogEvent
from ..models.thermostats import UnifiedThermostat
from inim.prime.native.climate import ThermostatProgram
from inim.prime.native.peripherals import Peripheral
from inim.smartliving import extras as sl_extras
from ..models.timers import UnifiedTimer
from ..models.outputs import UnifiedOutput
from ..models.partitions import UnifiedArmingStatus, UnifiedPartition, UnifiedPartitionState
from ..models.scenarios import UnifiedScenario
from ..models.zones import UnifiedZone, UnifiedZoneState
from inim.smartliving.parsing import plausible_events
from inim.smartliving import (
    AreaState,
    ArmMode,
    Client,
    Configuration,
    InvalidPinError,
    SmartLivingConnectionError,
    SmartLivingError,
    ZoneState,
)

_LOGGER = logging.getLogger(__name__)

# Zones and areas come from the same four reads: when both coordinators poll
# back to back, the second one reuses the first read.
_STATUS_REUSE = 0.3

_AREA_STATE_TO_UNIFIED: dict[AreaState, UnifiedArmingStatus] = {
    AreaState.AWAY: UnifiedArmingStatus.ARM_AWAY,
    AreaState.STAY: UnifiedArmingStatus.ARM_STAY,
    AreaState.INSTANT: UnifiedArmingStatus.ARM_INSTANT,
    AreaState.DISARMED: UnifiedArmingStatus.DISARMED,
}
_UNIFIED_TO_ARM_MODE: dict[UnifiedArmingStatus, ArmMode] = {
    UnifiedArmingStatus.ARM_AWAY: ArmMode.AWAY,
    UnifiedArmingStatus.ARM_STAY: ArmMode.STAY,
    UnifiedArmingStatus.ARM_INSTANT: ArmMode.INSTANT,
    UnifiedArmingStatus.DISARMED: ArmMode.DISARM,
}
_ZONE_STATE_TO_UNIFIED: dict[ZoneState, UnifiedZoneState] = {
    ZoneState.STANDBY: UnifiedZoneState.STANDBY,
    ZoneState.OPEN: UnifiedZoneState.ALARM,
    ZoneState.TAMPER: UnifiedZoneState.TAMPER,
}

# Event names as SmartLeague shows them: the low 7 bits of the code are the
# event type, the top bit is set when the event starts and clear when it is
# restored ("[Ripristino]"); e.g. 0x8A inserimento, 0x9E scenario
_EVENT_NAMES: tuple[str, ...] = (
    'Allarme zona',
    'Sabotaggio terminale',
    'Allarme area',
    'Allarme area inserita in modalità perimetrale',
    'Sabotaggio area',
    'Esclusioni zona',
    'Tempo reale di zona',
    "Area non pronta all'inserimento",
    'Richiesta di inserimento area',
    'Richiesta di inserimento parziale di area',
    'Inserimento effettivo di area',
    'Inserimento effettivo parziale di area',
    'Disinserimento di area',
    'Reset memorie di area',
    'Tempo di uscita area',
    'Tempo di ingresso area',
    'Tempo di preavviso area',
    'Richiesta straordinario su area',
    'Campanello area',
    'Forzatura inserimento area',
    'Mancato inserimento area',
    'Riconoscimento codice utente valido',
    'Riconoscimento chiave valida',
    'Riconoscimento codice su tastiera',
    'Riconoscimento chiave su lettore',
    'Riconoscimento codice su area',
    'Riconoscimento chiave su area',
    'Telefonata fallita',
    'Timer',
    'Termostato su tastiera',
    'Applicazione scenario',
    'Evento programmabile',
    'Tasto di emergenza',
    'Panico',
    'Eventi Periodici',
    'Sabotaggio centrale da antiapertura',
    'Sabotaggio centrale da antistrappo',
    'Guasto fusibile zone',
    'Guasto fusibile ibus',
    'Batteria inefficiente',
    'Mancanza rete a.c.',
    'Sabotaggio espansione',
    'Sabotaggio tastiera',
    'Sabotaggio lettore',
    'Sabotaggio sirena',
    'Sabotaggio Nexus',
    'Sabotaggio LIVPWR100',
    'Sabotaggio sensore video',
    'Scomparsa espansione I/O',
    'Scomparsa tastiera',
    'Scomparsa lettore',
    'Scomparsa sirena',
    'Scomparsa Nexus',
    'Scomparsa LIVPWR100',
    'Scomparsa sensore video',
    'Oscuramento Radio',
    'Batteria bassa zona wireless',
    'Scomparsa zona wireless',
    'Riconoscimento codice installatore',
    'Codice falso',
    'Chiave falsa',
    'Guasto GSM',
    'Guasto linea telefonica',
    'Perdita datario',
    'Coda telefonica piena',
    'Telefonata OK',
    'Ingresso in programmazione',
    'Telefonata in corso',
    'Fallito invio del messaggio sms',
    'Malfunzionamento uscita',
    'Credito scarso',
    "Cambiamento della data e dell'ora",
    'Resistenza interna batteria',
    'Corto circuito batteria',
    'Disconnessione batteria',
    'Sovraccarico alimentatore',
    'Sovratemperatura alimentatore',
    'Difetto di terra',
    'Sovratensione uscita 1',
    'Sovratensione uscita 2',
    'Sovratensione uscita 3',
    'Sovratensione BUS',
    'Tensione bassa uscita 1',
    'Tensione bassa uscita 2',
    'Tensione bassa uscita 3',
    'Tensione bassa uscita BUS',
    'Corto circuito uscita 1',
    'Corto circuito uscita 2',
    'Corto circuito uscita 3',
    'Corto circuito uscita BUS',
    'Sovraccarico uscita 1',
    'Sovraccarico uscita 2',
    'Sovraccarico uscita 3',
    'Sovraccarico uscita BUS',
    'Mancata comunicazione alimentatore',
    'Telefonata su Numero 1 in corso',
    'Telefonata su Numero 15 in corso',
    'Sincronismo dati tra centrale e IP2RX',
    'Connessione IP persa',
    'Connessione GPRS persa',
    'Allarme telecamera Onvif 1',
    'Allarme telecamera Onvif 2',
    'Allarme telecamera Onvif 3',
    'Allarme telecamera Onvif 4',
    'Allarme telecamera Onvif 5',
    'Evento libero 1',
    'Evento libero 2',
    'Evento libero 3',
    'Evento libero 4',
    'Evento libero 5',
    'Evento libero 6',
    'Evento libero 7',
    'Evento libero 8',
    'Evento libero 9',
)


def _event_type(code: int) -> str:
    index = code & 0x7F
    if index >= len(_EVENT_NAMES):
        return f"Evento {code:#04x}"
    return _EVENT_NAMES[index] + ("" if code & 0x80 else " [Ripristino]")


PROGRAMMING_REFRESH = 1800
PROGRAMMING_RETRY = 60       # after a failed read


class SmartLivingLinkDown(HomeAssistantError, ConnectionError):
    """Panel not reachable: a ConnectionError for the coordinators, a readable
    message for who gave the command."""


class SmartLivingCommandRefused(HomeAssistantError):
    """The panel did not take a command: shown to the user as it is."""


def _output_label(config: Configuration, output_id: int | None) -> str | None:
    if output_id is None:
        return None
    output = config.outputs.get(output_id)
    return (output.name if output is not None and output.name else None) or f"Uscita {output_id}"


def _timer_program(program) -> dict:
    """UnifiedTimer fields from a SmartLiving TimerProgram (days Monday
    first, as the Prime; exceptions "dd/mm")."""
    if program is None:
        return {}
    days = []
    for day in range(7):
        slots = program.days[(day + 1) % 7]
        # a slot can have only one of the two times (seen on a real 1050)
        days.append(tuple((on or "", off or "") for on, off in slots if on is not None or off is not None))
    exceptions = tuple(
        (f"{e.start[1]:02d}/{e.start[0]:02d}", f"{e.stop[1]:02d}/{e.stop[0]:02d}", e.on or "", e.off or "")
        for e in program.exceptions
    )
    return {"days": tuple(days), "exceptions": exceptions, "single_times": True}


class SmartLivingPinMissing(HomeAssistantError):
    """A command was asked but no user PIN is configured."""


class SmartLivingAdapter:
    def __init__(self, client: Client, pin: str | None) -> None:
        self._client = client
        self._pin = pin or None
        self._zones: dict[int, UnifiedZone] = {}
        self._partitions: dict[int, UnifiedPartition] = {}
        self._scenarios: dict[int, UnifiedScenario] = {}
        self._outputs: dict[int, UnifiedOutput] = {}
        self._event_log = False
        self._refreshed_at: float | None = None
        # timers, thermostats, radio devices, Nexus (models with `extras`)
        self._timers: dict[int, UnifiedTimer] = {}
        # timer programs, codes and keys change only when the panel is
        # reprogrammed: read again every PROGRAMMING_REFRESH or after a write
        self._timer_programs: dict = {}
        self._codes: dict = {}
        self._keys: dict = {}
        self._programming_at: float | None = None
        self.codes_read = False
        self._zone_values: dict[int, float] = {}
        self._thermostats: dict[int, UnifiedThermostat] = {}
        self._thermostat_programs: dict = {}
        self._radio: dict = {}
        self._gsm: UnifiedGSM | None = None
        self._system_faults: UnifiedSystemFaults | None = None
        self._peripherals: list | None = None
        # Suspended by the user (see suspend): closed, and no reconnection
        # until unsuspend() (the client reconnects by itself at each request)
        self._suspended = False
        protocol = getattr(client, "_protocol", None)
        if protocol is not None and hasattr(protocol, "connect"):
            reconnect = protocol.connect

            async def _connect_unless_suspended() -> None:
                if self._suspended:
                    raise SmartLivingConnectionError(LINK_SUSPENDED_MESSAGE)
                await reconnect()
            protocol.connect = _connect_unless_suspended

    # ------------------------------------------------------------------
    # Connection
    # ------------------------------------------------------------------
    async def connect(self) -> None:
        """Read the configuration (names, zones, areas): the first exchange."""
        try:
            await self._client.read_configuration()
        except SmartLivingConnectionError as err:
            raise SmartLivingLinkDown(str(err)) from err
        await self._refresh(force = True)
        self._event_log = await self._check_event_log()

    async def close(self) -> None:
        await self._client.close()

    @property
    def suspended(self) -> bool:
        return self._suspended

    async def suspend(self) -> None:
        """Close the connection on the user's request (e.g. while SmartLeague
        programs the panel) until unsuspend(): the request in flight ends
        first, the next ones are refused instead of reconnecting."""
        if self._suspended:
            return
        self._suspended = True
        lock = getattr(getattr(self._client, "_protocol", None), "_lock", None)
        if lock is not None:
            async with lock:
                await self._client.close()
        else:
            await self._client.close()

    async def unsuspend(self) -> bool:
        """The client reconnects by itself at the next request."""
        self._suspended = False
        return True

    @property
    def configuration(self) -> Configuration | None:
        return self._client.configuration

    @property
    def has_event_log(self) -> bool:
        return self._event_log

    async def _check_event_log(self) -> bool:
        """The log address is verified on the 1050 only: elsewhere use it only
        if what it returns looks like a real log."""
        model = self._client.model
        if model is None:
            return False
        if model.events:
            return True
        try:
            events = await self._client.read_events(5)
        except SmartLivingError as err:
            _LOGGER.debug("SmartLiving %s: event log not readable (%s)", model.name, err)
            return False
        ok = plausible_events(events, dt_util.now().replace(tzinfo = None))
        _LOGGER.debug("SmartLiving %s: event log %s", model.name, "found" if ok else "not recognised")
        return ok

    # ------------------------------------------------------------------
    # Timers, thermostats, radio devices, Nexus (read only)
    # ------------------------------------------------------------------
    @property
    def supports_extras(self) -> bool:
        """Panel status, battery and Nexus (SmartLeague's "Stato centrale")."""
        if hasattr(self._client, "supports_panel_status"):
            return bool(self._client.supports_panel_status)
        model = self._client.model
        return bool(model is not None and getattr(model, "extras", False))

    def _client_supports(self, name: str) -> bool:
        if hasattr(self._client, name):
            return bool(getattr(self._client, name))
        return self.supports_extras

    @property
    def supports_thermostats(self) -> bool:
        return self._client_supports("supports_thermostats")

    @property
    def supports_radio(self) -> bool:
        return self._client_supports("supports_radio")

    @property
    def supports_peripherals(self) -> bool:
        return self._client_supports("supports_peripherals")

    @property
    def supports_timers(self) -> bool:
        return self._client_supports("supports_timers")

    @property
    def timers(self) -> dict[int, UnifiedTimer]:
        return self._timers

    async def update_timers(self) -> dict[int, UnifiedTimer]:
        timers = await self._client.read_timers()
        await self._update_programming()
        self._timers = {
            t.timer_id: UnifiedTimer(
                timer_id = t.timer_id, label = t.name, active = t.active, enabled = t.enabled,
                **_timer_program(self._timer_programs.get(t.timer_id)),
            )
            for t in timers.values()
        }
        return self._timers

    async def _update_programming(self) -> None:
        """Timer programs, codes and keys, at most every PROGRAMMING_REFRESH."""
        now = time.monotonic()
        if self._programming_at is not None and now - self._programming_at < PROGRAMMING_REFRESH:
            return
        # a failed read is tried again after PROGRAMMING_RETRY, keeping what was read before
        self._programming_at = now - PROGRAMMING_REFRESH + PROGRAMMING_RETRY
        client = self._client
        # not readable on this panel: the timers' state goes on without them
        try:
            if getattr(client, "supports_timer_programs", False):
                self._timer_programs = await client.read_timer_programs()
            if getattr(client, "supports_codes", False):
                codes, keys = await client.read_codes(), await client.read_keys()
                self._codes, self._keys = codes, keys
                self.codes_read = True
            self._programming_at = now
        except SmartLivingError as err:
            _LOGGER.warning("SmartLiving: timer programs, codes or keys not readable: %s", err)

    async def set_timer_enabled(self, timer_id: int, enabled: bool) -> None:
        await self._command(self._client.set_timer_enabled(timer_id, enabled))
        await self.update_timers()

    @property
    def can_write(self) -> bool:
        """Programming writes (timers, codes, keys, thermostats): through a
        SmartLAN/G only; how a SmartLAN/SI takes them is not known."""
        model = self._client.model
        return model is not None and model.config_base == 0xFF0000

    @property
    def supports_timer_programs(self) -> bool:
        return bool(getattr(self._client, "supports_timer_programs", False))

    async def set_timer_day(self, timer_id: int, day: int, slots: list[tuple[str, str]]) -> tuple:
        """One day (0 = Monday, as the Prime) of a timer: up to two (on, off)
        slots; written, read back and returned as read."""
        weekday = (day + 1) % 7          # SmartLiving: 0 = Sunday
        await self._command(self._client.set_timer_day(
            timer_id, weekday, [(on or None, off or None) for on, off in slots]))
        self._programming_at = None
        await self.update_timers()
        timer = self._timers.get(timer_id)
        return timer.days[day] if timer is not None and timer.days is not None else ()

    async def set_timer_exceptions(self, timer_id: int, items: list[tuple[str, str, str, str]]) -> None:
        """All 15 exceptions of a timer from ("dd/mm", "dd/mm", on, off)."""
        exceptions = []
        for start, end, on, off in items:
            (ds, ms), (de, me) = (tuple(int(x) for x in d.split("/")) for d in (start, end))
            exceptions.append(sl_extras.TimerException((ms, ds), (me, de), on or None, off or None))
        await self._command(self._client.set_timer_exceptions(timer_id, exceptions))
        self._programming_at = None
        await self.update_timers()

    @property
    def supports_codes(self) -> bool:
        return bool(getattr(self._client, "supports_codes", False))

    @property
    def codes(self) -> dict:
        return self._codes

    @property
    def keys(self) -> dict:
        return self._keys

    @property
    def supports_zone_values(self) -> bool:
        return self._client_supports("supports_timers")

    @property
    def zone_values(self) -> dict[int, float]:
        return self._zone_values

    async def update_zone_values(self) -> dict[int, float]:
        """{zone: line value %} (SmartLeague's terminal test)."""
        if self._suspended:
            raise SmartLivingLinkDown(LINK_SUSPENDED_MESSAGE)
        # wireless zones have no line to measure
        self._zone_values = {
            z: v for z, v in (await self._client.read_zone_values()).items() if z not in self._radio
        }
        return self._zone_values

    @property
    def thermostats(self) -> dict[int, UnifiedThermostat]:
        return self._thermostats

    async def update_thermostats(self) -> dict[int, UnifiedThermostat]:
        thermostats = await self._client.read_thermostats()
        self._thermostats = {
            k: UnifiedThermostat(index = k, name = t.name, temperature = t.temperature)
            for k, t in thermostats.items() if t.temperature is not None
        }
        # mode, season and set points, for the climate entities
        self._thermostat_programs = {
            k: _thermostat_program(k, t) for k, t in thermostats.items()
            if k in self._thermostats and len(t.program) >= sl_extras.THERMOSTAT_PROGRAM_SIZE
        }
        return self._thermostats

    @property
    def thermostat_programs(self) -> dict:
        return self._thermostat_programs

    async def set_thermostat(self, index: int, what: str, value, day: int | None = None):
        """Mode, season, manual set point or a program (daily, or one day of
        the weekly one) of a keypad thermostat; written and read back."""
        modes = {v: k for k, v in sl_extras.THERMOSTAT_MODES.items()}
        seasons = {v: k for k, v in sl_extras.THERMOSTAT_SEASONS.items()}
        client = self._client
        if what == "mode" and value in modes:
            coro = client.set_thermostat_mode(index, modes[value])
        elif what == "season" and value in seasons:
            coro = client.set_thermostat_season(index, seasons[value])
        elif what == "manual":
            coro = client.set_thermostat_setpoint(index, float(value))
        elif what == "daily":
            coro = client.set_thermostat_daily(index, value)
        elif what == "weekly" and day is not None:
            coro = client.set_thermostat_weekly_day(index, day, value)
        else:
            raise ValueError(f"SmartLiving: thermostat {what} {value!r} not supported")
        await self._command(coro)
        await self.update_thermostats()
        return self._thermostat_programs.get(index)

    @property
    def radio(self) -> dict:
        return self._radio

    async def update_radio(self) -> dict:
        """{zone: (device, status)}, as the Prime's radio table (no serial or model here)."""
        device = SimpleNamespace(serial = None, model = None)
        self._radio = {zone: (device, status) for zone, status in (await self._client.read_radio()).items()}
        return self._radio

    @property
    def gsm(self) -> UnifiedGSM | None:
        return self._gsm

    async def update_gsm(self) -> UnifiedGSM | None:
        nexus = await self._client.read_nexus()
        self._gsm = UnifiedGSM(
            supply_voltage = nexus.voltage, firmware_version = nexus.firmware, operator = nexus.operator,
            signal_strength = nexus.signal, credit = None if nexus.credit is None else str(nexus.credit),
        ) if nexus is not None else None
        return self._gsm

    # ------------------------------------------------------------------
    # Panel status and bus peripherals (SmartLeague's "Stato centrale" and
    # "Dettaglio periferiche"; firmware 6.x)
    # ------------------------------------------------------------------
    @property
    def system_faults(self) -> UnifiedSystemFaults | None:
        return self._system_faults

    async def update_system_faults(self) -> UnifiedSystemFaults:
        status = await self._client.read_panel_status()
        if status is None:
            raise SmartLivingLinkDown("SmartLiving: panel status not readable")
        f = status.flags
        faults = {fault for fault, on in (
            (UnifiedSystemFault.LOW_BATTERY, f["battery"]),
            (UnifiedSystemFault.NETWORK_FAULT, f["mains"]),
            (UnifiedSystemFault.NO_TELEPHONE_LINE, f["phone_line"]),
            (UnifiedSystemFault.RADIO_JAMMING, f["jamming"]),
            (UnifiedSystemFault.LOW_BATTERY_WIRELESS, f["wireless_battery"]),
            (UnifiedSystemFault.WIRELESS_DEVICE_DISAPPEARANCE, f["wireless_missing"]),
            (UnifiedSystemFault.POWER_SUPPLY_FAULT, f["zone_fuse"] or f["ibus_fuse"]),
            # internet: a fault when access is enabled but the panel is not connected
            (UnifiedSystemFault.INTERNET_FAULT, f["internet_access"] and not f["internet"]),
        ) if on}
        self._system_faults = UnifiedSystemFaults(
            supply_voltage = None,
            faults = frozenset(faults),
            battery_voltage = status.battery_voltage,
            flags = {
                "panel_dislodged": f["tamper_wrench"], "panel_open": f["tamper_open"],
                "tamper_readers": f["readers_tamper"], "tamper_keypads": f["keypads_tamper"],
                "tamper_expansions": f["expansions_tamper"], "service_jumper": f["service_jumper"],
                "programming": f["programming"], "battery_inefficient": f["battery"],
                "zone_fuse": f["zone_fuse"], "ibus_fuse": f["ibus_fuse"],
            },
        )
        return self._system_faults

    @property
    def peripherals(self) -> list | None:
        return self._peripherals

    async def update_peripherals(self) -> list:
        """As the Prime's peripherals: kind, index, name, voltage, firmware and
        extra["status"] = [missing, tampered]."""
        # type, firmware and voltage take one read per device (slow on a big
        # SmartLAN/G panel): read again every 5 minutes, kept in between;
        # presence, missing and tampered at every update
        now = time.monotonic()
        details = now - getattr(self, "_periph_details_at", -1e9) > 300 or not getattr(self, "_periph_details", None)
        found = await self._client.read_peripherals(details=details)
        if details:
            self._periph_details_at = now
            self._periph_details = {(p.kind, p.index): p for p in found}
        else:
            cached = getattr(self, "_periph_details", {})
            found = [
                replace(p, voltage=c.voltage, firmware=c.firmware, model=c.model, device_type=c.device_type)
                if (c := cached.get((p.kind, p.index))) is not None else p
                for p in found
            ]
        self._peripherals = [
            Peripheral(
                kind = p.kind, index = p.index, name = p.name, voltage = p.voltage, firmware = p.firmware,
                fault = p.missing or p.tampered,
                extra = {"status": [p.missing, p.tampered], "model": p.model},
            )
            for p in found
        ]
        return self._peripherals

    @property
    def serial_number(self) -> str | None:
        config = self._client.configuration
        return config.info.serial if config is not None else None

    @property
    def panel_firmware_and_model(self) -> tuple[str | None, str | None]:
        config = self._client.configuration
        if config is None:
            return None, None
        return config.info.firmware, config.info.model

    # ------------------------------------------------------------------
    # State
    # ------------------------------------------------------------------
    async def _refresh(self, force: bool = False) -> None:
        if (
            not force and self._refreshed_at is not None
            and time.monotonic() - self._refreshed_at < _STATUS_REUSE
        ):
            return
        try:
            status = await self._client.read_status()
        except SmartLivingConnectionError as err:
            raise SmartLivingLinkDown(str(err)) from err
        config = self._client.configuration
        assert config is not None
        zones: dict[int, UnifiedZone] = {}
        for zone_id, zone in config.zones.items():
            zone_status = status.zones.get(zone_id)
            zones[zone_id] = UnifiedZone(
                zone_id = zone_id,
                terminal_id = zone.physical_index,
                label = zone.name or f"Zona {zone_id}",
                partitions = zone.areas,
                state = (
                    _ZONE_STATE_TO_UNIFIED.get(zone_status.state, UnifiedZoneState.UNKNOWN)
                    if zone_status is not None else None
                ),
                bypass = (not zone_status.enabled) if zone_status is not None else None,
                alarm_memory = zone_status.alarm_memory if zone_status is not None else None,
                native_status_bytes = bytes([zone_status.raw]) if zone_status is not None else None,
            )
        partitions: dict[int, UnifiedPartition] = {}
        for area_id, area_status in status.areas.items():
            if area_status.state is AreaState.NOT_CONFIGURED:
                continue
            partitions[area_id] = UnifiedPartition(
                partition_id = area_id,
                label = config.area_names.get(area_id) or f"Area {area_id}",
                zones = {z.zone_id for z in config.zones.values() if area_id in z.areas},
                arming_status = _AREA_STATE_TO_UNIFIED.get(area_status.state),
                partition_state = (
                    UnifiedPartitionState.ALARM if area_status.alarm else UnifiedPartitionState.OK
                ),
                alarm_memory = area_status.alarm_memory,
            )
        # Scenario ids are 0-based, as with PrimeLAN (the wire number).
        scenarios = {
            sid - 1: UnifiedScenario(
                scenario_id = sid - 1,
                label = scenario.name or f"Scenario {sid}",
                active = sid in status.active_scenarios,
                output = _output_label(config, getattr(scenario, "output", None)),
            )
            for sid, scenario in config.scenarios.items()
        }
        outputs = {
            output_id: UnifiedOutput(
                output_id = output_id,
                label = output.name or f"Uscita {output_id}",
                state = status.outputs.get(output_id),
            )
            for output_id, output in config.outputs.items()
        }
        self._zones = zones
        self._partitions = partitions
        self._scenarios = scenarios
        self._outputs = outputs
        self._refreshed_at = time.monotonic()

    @property
    def scenario_modes(self) -> dict[int, dict[int, str]]:
        """{scenario (0-based): {area: mode}} as programmed."""
        config = self.configuration
        names = {1: "total", 2: "partial", 3: "instant", 4: "disarmed"}
        return {
            sid - 1: {area: names[int(mode)] for area, mode in scenario.modes.items() if int(mode) in names}
            for sid, scenario in config.scenarios.items() if scenario.modes
        } if config is not None else {}

    @property
    def zones(self) -> MappingProxyType[int, UnifiedZone]:
        return MappingProxyType(self._zones)

    @property
    def partitions(self) -> MappingProxyType[int, UnifiedPartition]:
        return MappingProxyType(self._partitions)

    @property
    def outputs(self) -> MappingProxyType[int, UnifiedOutput]:
        return MappingProxyType(self._outputs)

    async def update_outputs(self) -> MappingProxyType[int, UnifiedOutput]:
        await self._refresh()
        return self.outputs

    def apply_output_state(self, output_id: int, state: bool) -> bool:
        output = self._outputs.get(output_id)
        if output is None:
            return False
        self._outputs = {**self._outputs, output_id: replace(output, state = state)}
        return True

    async def get_log_events(self, limit: int) -> list[UnifiedLogEvent]:
        try:
            events = await self._client.read_events(limit)
        except SmartLivingConnectionError as err:
            raise SmartLivingLinkDown(str(err)) from err
        config = self._client.configuration
        area_names = config.area_names if config is not None else {}
        result = []
        for event in events:
            if event.zone is not None:
                zone = self._zones.get(event.zone) or self._outputs.get(event.zone)
                location = zone.label if zone is not None else f"Zona {event.zone}"
            elif event.scenario is not None:
                scenario = self._scenarios.get(event.scenario - 1)
                location = scenario.label if scenario is not None else f"Scenario {event.scenario}"
            elif event.areas:
                location = ", ".join(area_names.get(a) or f"Area {a}" for a in sorted(event.areas))
            else:
                location = None
            result.append(UnifiedLogEvent(
                id = event.index,
                # panel local time
                timestamp = event.timestamp.replace(tzinfo = dt_util.get_default_time_zone()),
                type = _event_type(event.code),
                agent = f"Utente {event.user}" if event.user is not None else None,
                location = location,
                value = None,
            ))
        return result

    @property
    def scenarios(self) -> MappingProxyType[int, UnifiedScenario]:
        return MappingProxyType(self._scenarios)

    async def update_scenarios(self) -> MappingProxyType[int, UnifiedScenario]:
        await self._refresh()
        return self.scenarios

    @property
    def count_bypassed_zones(self) -> int:
        return sum(1 for zone in self._zones.values() if zone.bypass)

    @property
    def count_zone_alarm_memories(self) -> int:
        return sum(1 for zone in self._zones.values() if zone.alarm_memory)

    @property
    def count_partition_alarm_memories(self) -> int:
        return sum(1 for partition in self._partitions.values() if partition.alarm_memory)

    def get_zone(self, zone_id: int) -> UnifiedZone | None:
        return self._zones.get(zone_id)

    def get_partition(self, partition_id: int) -> UnifiedPartition | None:
        return self._partitions.get(partition_id)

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

    async def update_zones(self) -> MappingProxyType[int, UnifiedZone]:
        await self._refresh()
        return self.zones

    async def update_partitions(self) -> MappingProxyType[int, UnifiedPartition]:
        await self._refresh()
        return self.partitions

    # ------------------------------------------------------------------
    # Commands (never retried by the library)
    # ------------------------------------------------------------------
    def _require_pin(self) -> str:
        if not self._pin:
            raise SmartLivingPinMissing("Nessun PIN configurato per i comandi della SmartLiving")
        return self._pin

    async def _command(self, coro) -> None:
        if self._suspended:
            coro.close()
            raise SmartLivingLinkDown(LINK_SUSPENDED_MESSAGE)
        try:
            await coro
        except SmartLivingConnectionError as err:
            raise SmartLivingLinkDown(str(err)) from err
        except InvalidPinError as err:
            raise SmartLivingCommandRefused("La centrale ha rifiutato il PIN") from err
        except SmartLivingError as err:
            raise SmartLivingCommandRefused(f"La centrale non ha eseguito il comando: {err}") from err
        finally:
            # the next poll reads the new state
            self._refreshed_at = None

    async def set_zone_bypass(self, zone_id: int, bypass: bool) -> None:
        await self._command(self._client.set_zone_excluded(self._require_pin(), zone_id, bypass))

    async def set_all_zone_bypasses(self, bypass: bool) -> None:
        pin = self._require_pin()
        for zone_id in list(self._zones):
            await self._command(self._client.set_zone_excluded(pin, zone_id, bypass))

    async def set_partition_arming_statuses(
            self, arming_statuses: dict[int, UnifiedArmingStatus],
    ) -> None:
        modes = {pid: _UNIFIED_TO_ARM_MODE[status] for pid, status in arming_statuses.items()}
        if modes:
            await self._command(self._client.set_areas(self._require_pin(), modes))

    async def set_partition_arming_status(
            self, partition_id: int, arming_status: UnifiedArmingStatus,
    ) -> None:
        await self.set_partition_arming_statuses({partition_id: arming_status})

    async def set_all_partitions_arming_status(self, arming_status: UnifiedArmingStatus) -> None:
        await self.set_partition_arming_statuses({pid: arming_status for pid in self._partitions})

    async def reset_partition_memories(self, partition_ids: set[int]) -> None:
        if partition_ids:
            await self._command(self._client.reset_alarm_memory(self._require_pin(), set(partition_ids)))

    async def reset_partition_memory(self, partition_id: int) -> None:
        await self.reset_partition_memories({partition_id})

    async def reset_all_partition_memories(self) -> None:
        await self.reset_partition_memories(set(self._partitions))

    async def activate_scenario(self, scenario_id: int) -> None:
        if scenario_id not in self._scenarios:
            raise KeyError(f"Unknown scenario id: {scenario_id}")
        await self._command(self._client.activate_scenario(self._require_pin(), scenario_id + 1))

    async def set_output(self, output_id: int, state: bool) -> None:
        await self._command(self._client.set_output(self._require_pin(), output_id, state))


def _thermostat_program(keypad: int, thermostat) -> ThermostatProgram:
    """A SmartLiving keypad thermostat as the climate entities read it (the
    Prime's ThermostatProgram); a set point not programmed reads 10 °C."""
    def point(value):
        return value if value is not None else 10.0
    block = thermostat.program
    return ThermostatProgram(
        index = keypad,
        mode = sl_extras.THERMOSTAT_MODES.get(thermostat.mode, "unknown"),
        season = sl_extras.THERMOSTAT_SEASONS.get(thermostat.season, "unknown"),
        manual = point(sl_extras.setpoint(block[sl_extras.THERMOSTAT_SETPOINT_INDEX])),
        daily = tuple(point(v) for v in sl_extras.program_daily(block)),
        weekly = tuple(tuple(point(v) for v in day) for day in sl_extras.program_weekly(block)),
    )
