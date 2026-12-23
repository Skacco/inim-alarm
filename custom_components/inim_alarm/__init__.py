import asyncio
import logging
import time
from datetime import timedelta

from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from . import connection_drops, debug_services, native_handoff, timer_services  # noqa: F401  (must run before native clients initialize)
from inim.prime.native.client import Client as NativeClient
from inim.prime.primelan.client import InimPrimeClient as PrimelanClient
from .adapters.native_adapter import (
    REFUSALS_BY_PANEL,
    NativeAdapter,
    NativePasswordRejected,
    password_refused,
)
from .repairs_helpers import clear_password_rejected, report_password_rejected
from .port_exposure import clear_port_exposed_notice
from .cycle_pause import setup_cycle_pause
from .const import NATIVE_REOPEN_DELAY, NATIVE_REOPEN_GRACE, PERIPHERALS_SCAN_INTERVAL

# entry_id -> time.monotonic() of the last unload that closed a Native connection
_NATIVE_CLOSED_AT = "inim_alarm_native_closed_at"
from .adapters.primelan_adapter import PrimelanAdapter
from .adapters.smartliving_adapter import SmartLivingAdapter
from inim.smartliving import Client as SmartLivingClient
from .const import (
    DOMAIN,
    STORAGE_KEY_OUTPUT_LABELS,
    INIM_PRIME_DEVICE_MANUFACTURER,
    ZONES_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    PARTITIONS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    GSM_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    SYSTEM_FAULTS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    PANEL_LOG_EVENTS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    PANEL_LOG_EVENTS_FETCH_LIMIT_DEFAULT,
    OUTPUTS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    OUTPUTS_SCAN_INTERVAL_NATIVE_DEFAULT,
    SCENARIOS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    SCENARIOS_SCAN_INTERVAL_NATIVE_DEFAULT,
    PRIMELAN_SCAN_INTERVAL_BOTH_DEFAULT,
    SCAN_INTERVAL_MIN_SLOW,
    SYSTEM_FAULTS_SCAN_INTERVAL_NATIVE_DEFAULT,
    PANEL_LOG_EVENTS_SCAN_INTERVAL_NATIVE_DEFAULT,
    TIMERS_SCAN_INTERVAL_DEFAULT,
    THERMOSTATS_SCAN_INTERVAL_DEFAULT,
)
from .coordinators import (
    InimPrimeGSMUpdateCoordinator,
    InimPrimePartitionsUpdateCoordinator,
    InimPrimeZonesUpdateCoordinator,
    InimPrimePanelLogEventsCoordinator,
    InimPrimeSystemFaultsUpdateCoordinator,
    InimPrimeOutputsUpdateCoordinator,
    InimPrimeScenariosUpdateCoordinator,
    InimPrimeTimersUpdateCoordinator,
    InimPrimeThermostatsUpdateCoordinator,
    InimPrimeRadioUpdateCoordinator,
    InimPrimePeripheralsUpdateCoordinator,
    InimPrimeLineResistancesUpdateCoordinator,
)
from .entry_data import (
    get_entry_options,
    get_entry_data,
    InimPrimeConfigData,
    PrimelanConfigData, InimPrimeOptionsData, ScanIntervalsData,
)
from .gateway import InimPrimeGateway
from .cover import discover_shutters
from .models.line_resistances import LINE_RESISTANCES_SCAN_INTERVAL_MIN
from .runtime_data import (
    InimPrimeConfigEntry,
    InimPrimeCoordinators,
    InimPrimeRuntimeData,
)

PLATFORMS = [
    "binary_sensor",
    "sensor",
    "switch",
    "select",
    "button",
    "event",
    "light",
    "alarm_control_panel",
    "cover",
    "climate",
]


_LOGGER = logging.getLogger(__name__)

# seconds after a Home Assistant start before the saved discovery is checked
NATIVE_DISCOVERY_CHECK_DELAY = 120


def _build_gateway(data: InimPrimeConfigData) -> InimPrimeGateway:
    """Construct adapters for whichever backend(s) are configured on this entry.

    Presence of the "native" / "primelan" keys in entry.data is what decides
    whether each backend is active -- there's no separate enable flag.
    """
    native_adapter = None
    primelan_adapter = None

    host = data["host"]
    native_conf = data.get("native")
    primelan_conf = data.get("primelan")
    smartliving_conf = data.get("smartliving")

    if smartliving_conf:
        client = SmartLivingClient(
            host = host,
            port = smartliving_conf["port"],
            password = smartliving_conf.get("password") or None,
            # a username is a SmartLAN/G board (AES-encrypted transport)
            username = smartliving_conf.get("username") or None,
            # SmartLAN/SI with "Criptazione dati": AES, key from the password alone
            encrypted = bool(smartliving_conf.get("encrypted")),
            # debug logging of the integration also shows the library's
            logger = logging.getLogger(f"{__name__}.smartliving"),
        )
        return InimPrimeGateway(
            smartliving = SmartLivingAdapter(client, smartliving_conf.get("pin")),
        )

    if native_conf:
        # Right after the setup form the client it opened is still connected
        # and initialised: use it instead of connecting a second time.
        native_client = native_handoff.take(host, native_conf["port"])
        if native_client is not None and native_client.is_initialized:
            _LOGGER.debug("Setup: reusing the Native connection opened by the setup form")
            native_adapter = NativeAdapter(native_client, connected = True)
        else:
            if native_client is not None:
                native_client.disconnect()
            native_client = NativeClient(
                host = host,
                password = native_conf["password"],
                use_outer_frame = native_conf["use_outer_frame"],
                port = native_conf["port"],
                pin = native_conf["pin"],
                # debug logging of the integration also shows the library's (frames, errors)
                logger = logging.getLogger(f"{__name__}.native"),
            )
            native_adapter = NativeAdapter(
                native_client,
                refusals = REFUSALS_BY_PANEL.setdefault((host, native_conf["port"]), []),
            )


    # Native and PrimeLAN don't run together: with Native, PrimeLAN is not used
    if primelan_conf and not native_conf:
        primelan_client = PrimelanClient(
            host = host,
            api_key = primelan_conf["api_key"],
            use_https = primelan_conf["use_https"],
            logger = logging.getLogger(f"{__name__}.primelan"),
        )
        primelan_adapter = PrimelanAdapter(primelan_client)

    return InimPrimeGateway(native = native_adapter, primelan = primelan_adapter)


CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

# wireless field and battery change slowly: read every 5 minutes
RADIO_SCAN_INTERVAL = 300_000


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register the card and the dashboard strategies as early as possible.

    The browser loads the extra JS only with the page: registered at the end of
    the entry setup (after the panel probes) it could come after Home Assistant
    already served the frontend, and a plancia with ``custom:inim-alarm`` then
    failed with "Timeout waiting for strategy element" until a page reload.
    """
    from .frontend_card import async_register_card
    from .websocket import async_register as async_register_websocket
    await async_register_card(hass)
    async_register_websocket(hass)
    # entries left under the domain from before 2.0, or its folder: a repair each
    from .migration import async_check_old_folder, async_check_pending
    async_check_pending(hass)
    await async_check_old_folder(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: InimPrimeConfigEntry) -> bool:
    """Set up INIM Prime integration."""
    hass.data.setdefault(DOMAIN, {})

    # Get the data as typed dict
    data = get_entry_data(entry)
    options = get_entry_options(entry)

    # --- Register the panel device ---
    device_registry = dr.async_get(hass)
    device_registry.async_get_or_create(
        config_entry_id = entry.entry_id,
        identifiers = {(DOMAIN, data["serial_number"])},
        name = "Centrale Inim",
        model = "Centrale Inim SmartLiving" if data.get("smartliving") else "Centrale Inim Prime",
        manufacturer = INIM_PRIME_DEVICE_MANUFACTURER,
        serial_number = data["serial_number"],
    )

    inim_gateway = _build_gateway(data)
    inim_gateway.show_hidden_outputs = bool(entry.options.get("show_hidden_outputs", False))
    inim_gateway.output_user = int(entry.options.get("output_user") or 0)
    inim_gateway.hide_unused_partitions = bool(entry.options.get("hide_unused_partitions", False))
    # Native: while Home Assistant starts, the discovery (names, configuration)
    # saved last time, so the start does not wait for those reads; checked
    # against the panel 2 minutes later (see below). A reload (or options,
    # reconfigure) reads everything from the panel: the way to take in a
    # programming changed with Prime/STUDIO.
    native_init_store = Store(hass, 1, f"{DOMAIN}_{data['serial_number']}_native_init")
    if inim_gateway.native_adapter is not None and hass.state is not CoreState.running:
        inim_gateway.native_adapter.set_init_cache(
            await native_init_store.async_load(), data["serial_number"],
        )
    # The panel can reset the native TCP link (one client at a time) or drop
    # the PrimeLAN HTTP connection. Treat a connect failure as "not ready" so
    # Home Assistant retries with backoff instead of leaving the entry failed.
    # After an options save the entry reloads and the panel may not have
    # released the previous native connection yet: wait a moment and retry a
    # few times before reporting the error.
    # On a reload the panel can take a while to free the previous Native
    # connection (one client at a time), so retry for ~30s before giving up and
    # showing the "not ready" error.
    attempts = 10
    closed_at = hass.data.get(_NATIVE_CLOSED_AT, {}).get(entry.entry_id)
    if closed_at is not None and data.get("native"):
        wait = NATIVE_REOPEN_DELAY - (time.monotonic() - closed_at)
        if wait > 0:
            _LOGGER.debug(
                "Setup: waiting %.2fs for the panel to release the previous Native connection", wait,
            )
            await asyncio.sleep(wait)
    setup_started = time.monotonic()
    clear_password_rejected(hass, entry.entry_id)
    for attempt in range(1, attempts + 1):
        try:
            await inim_gateway.connect()
            _LOGGER.debug(
                "Setup: connected in %.2fs (attempt %s)",
                time.monotonic() - setup_started, attempt,
            )
            break
        except NativePasswordRejected as err:
            try:
                await inim_gateway.close()
            except Exception:  # noqa: BLE001 - best effort cleanup
                pass
            if closed_at is not None and time.monotonic() - closed_at < NATIVE_REOPEN_GRACE:
                # We closed a connection to this panel moments ago (reload):
                # the panel was still releasing it, the password is not the
                # problem. Home Assistant tries the setup again shortly.
                _LOGGER.debug(
                    "Setup: the panel closed the new Native connection %.1fs after "
                    "the previous one was closed, trying again",
                    time.monotonic() - closed_at,
                )
                raise ConfigEntryNotReady(
                    "The panel is still releasing the previous Native connection"
                ) from err
            # Not retried: every attempt with a refused password makes the
            # panel drop all its network connections for about ten seconds.
            report_password_rejected(hass, entry.entry_id)
            raise ConfigEntryError(
                translation_domain = DOMAIN,
                translation_key = "native_password_rejected",
            ) from err
        except (ConnectionError, OSError, asyncio.TimeoutError, TimeoutError) as err:
            if password_refused(err):
                # closed without an answer, not yet taken for a refused password:
                # no quick retries (each one makes the panel drop its network
                # connections for a while), Home Assistant tries again later
                try:
                    await inim_gateway.close()
                except Exception:  # noqa: BLE001 - best effort cleanup
                    pass
                raise ConfigEntryNotReady(
                    "The panel closed the new Native connection without an answer"
                ) from err
            if attempt == attempts:
                raise ConfigEntryNotReady(
                    f"Cannot connect to the Inim panel yet: {err}"
                ) from err
            _LOGGER.debug(
                "Connect attempt %s/%s failed (%s), retrying", attempt, attempts, err
            )
            try:
                await inim_gateway.close()
            except Exception:  # noqa: BLE001 - best effort cleanup
                pass
            await asyncio.sleep(3)

    ###
    ### Coordinators
    ###

    scan_intervals = dict(options["scan_intervals"])
    # never faster than SCAN_INTERVAL_MIN_SLOW for these (older entries could
    # hold any value)
    for key in ("scenarios", "system_faults", "panel_log_events", "gsm"):
        if key in scan_intervals and scan_intervals[key] < SCAN_INTERVAL_MIN_SLOW:
            scan_intervals[key] = SCAN_INTERVAL_MIN_SLOW

    zones_coordinator: InimPrimeZonesUpdateCoordinator | None = None
    partitions_coordinator: InimPrimePartitionsUpdateCoordinator | None = None
    system_faults_coordinator: InimPrimeSystemFaultsUpdateCoordinator | None = None
    gsm_coordinator: InimPrimeGSMUpdateCoordinator | None = None
    panel_log_events_coordinator: InimPrimePanelLogEventsCoordinator | None = None
    outputs_coordinator: InimPrimeOutputsUpdateCoordinator | None = None
    scenarios_coordinator: InimPrimeScenariosUpdateCoordinator | None = None
    timers_coordinator: InimPrimeTimersUpdateCoordinator | None = None
    thermostats_coordinator: InimPrimeThermostatsUpdateCoordinator | None = None

    if inim_gateway.supports_zones:
        zones_coordinator = InimPrimeZonesUpdateCoordinator(
            hass = hass,
            update_interval = timedelta(milliseconds = scan_intervals["zones"]),
            entry = entry,
            gateway = inim_gateway,
        )

    if inim_gateway.supports_partitions:
        partitions_coordinator = InimPrimePartitionsUpdateCoordinator(
            hass = hass,
            update_interval = timedelta(milliseconds = scan_intervals["partitions"]),
            entry = entry,
            gateway = inim_gateway,
        )

    # Native also reads scenarios, faults and the event log (faster defaults).
    has_native = bool(data.get("native"))

    if inim_gateway.supports_system_faults:
        system_faults_coordinator = InimPrimeSystemFaultsUpdateCoordinator(
            hass = hass,
            update_interval = timedelta(milliseconds = scan_intervals.get(
                "system_faults",
                SYSTEM_FAULTS_SCAN_INTERVAL_NATIVE_DEFAULT if has_native else SYSTEM_FAULTS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
            )),
            entry = entry,
            gateway = inim_gateway,
        )

    if inim_gateway.supports_gsm:
       gsm_coordinator = InimPrimeGSMUpdateCoordinator(
            hass = hass,
            # SmartLiving and Prime Native entries have no "gsm" interval saved
            update_interval = timedelta(milliseconds = scan_intervals.get("gsm", GSM_SCAN_INTERVAL_PRIMELAN_DEFAULT)),
            entry = entry,
            gateway = inim_gateway,
        )

    if inim_gateway.supports_log_events:
        panel_log_events_coordinator = InimPrimePanelLogEventsCoordinator(
            hass = hass,
            update_interval = timedelta(milliseconds = scan_intervals.get(
                "panel_log_events",
                PANEL_LOG_EVENTS_SCAN_INTERVAL_NATIVE_DEFAULT if has_native else PANEL_LOG_EVENTS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
            )),
            entry = entry,
            gateway = inim_gateway,
        )

    if inim_gateway.supports_outputs:
        default_outputs_interval = (
            OUTPUTS_SCAN_INTERVAL_NATIVE_DEFAULT
            if data.get("native") else OUTPUTS_SCAN_INTERVAL_PRIMELAN_DEFAULT
        )
        outputs_coordinator = InimPrimeOutputsUpdateCoordinator(
            hass = hass,
            update_interval = timedelta(milliseconds = scan_intervals.get("outputs", default_outputs_interval)),
            entry = entry,
            gateway = inim_gateway,
        )

    if inim_gateway.supports_scenarios:
        scenarios_coordinator = InimPrimeScenariosUpdateCoordinator(
            hass = hass,
            update_interval = timedelta(milliseconds = scan_intervals.get(
                "scenarios",
                SCENARIOS_SCAN_INTERVAL_NATIVE_DEFAULT if has_native else SCENARIOS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
            )),
            entry = entry,
            gateway = inim_gateway,
        )

    if inim_gateway.supports_timers:
        timers_coordinator = InimPrimeTimersUpdateCoordinator(
            hass = hass,
            update_interval = timedelta(milliseconds = TIMERS_SCAN_INTERVAL_DEFAULT),
            entry = entry,
            gateway = inim_gateway,
        )

    # Load the two backends concurrently. The Native TCP link and the PrimeLAN
    # HTTP API are independent connections, so running each backend's initial
    # refreshes as its own sequential chain -- and the two chains in parallel --
    # cuts startup time roughly to the slower of the two instead of their sum.
    # Each chain stays sequential internally: the Native protocol handles one
    # command at a time, so its coordinators must not overlap each other.
    # SmartLiving reads like Native: one TCP link, one request at a time.
    prefer_native = bool(data.get("native") or data.get("smartliving"))
    # Outputs must be refreshed before platform setup, in every mode. The output
    # list is populated by the outputs refresh (update_outputs), NOT by connect()
    # -- the Native adapter's connect() only opens the link, leaving the output
    # list empty. Deferring the refresh would build the switch/light/cover
    # entities from an empty list (none created), and the empty-group cleanup
    # below would then delete the Uscite / Tapparelle devices entirely.
    # the outputs of the chosen panel user only (one memory read)
    await inim_gateway.load_output_user()
    # Native: the outputs are known from the discovery, their status is read
    # after setup (they are "unknown" for a moment)
    defer_outputs = inim_gateway.native_adapter is not None
    state_coordinators = [
        c for c in (zones_coordinator, partitions_coordinator)
        if c is not None
    ]
    if outputs_coordinator is not None and not defer_outputs:
        state_coordinators.append(outputs_coordinator)
    native_chain = list(state_coordinators) if prefer_native else []
    primelan_chain = [] if prefer_native else list(state_coordinators)
    # timers: read after setup, their entities are added then
    # Scenarios block setup: the scenario buttons and the active-scenario sensor
    # are built from the scenario list during platform setup, so it must be loaded
    # first. Outputs, GSM, system faults and the event log are loaded in the
    # background (see below), so they don't gate startup.
    primelan_chain.extend(
        c for c in (scenarios_coordinator,)
        if c is not None
    )

    thermostats_probe: dict = {}
    radio_probe: dict = {}
    lines_probe: dict = {}
    # Zone line resistances: off unless an interval is set (never faster
    # than LINE_RESISTANCES_SCAN_INTERVAL_MIN).
    lines_interval = int(scan_intervals.get("line_resistances") or 0)
    if 0 < lines_interval < LINE_RESISTANCES_SCAN_INTERVAL_MIN:
        lines_interval = LINE_RESISTANCES_SCAN_INTERVAL_MIN

    async def _timed_first_refresh(coordinator) -> None:
        started = time.monotonic()
        await coordinator.async_config_entry_first_refresh()
        _LOGGER.debug(
            "Setup: first read of %s took %.2fs",
            coordinator.name, time.monotonic() - started,
        )

    async def _run_native() -> None:
        for coordinator in native_chain:
            await _timed_first_refresh(coordinator)
        # Thermostats are Native-only and optional. Probe here (inside the native
        # chain, so it overlaps the PrimeLAN loads) and keep the coordinator only
        # if the panel actually returns thermostats (the status command fails
        # cleanly on panels without any).
        if inim_gateway.supports_thermostats:
            probe = InimPrimeThermostatsUpdateCoordinator(
                hass = hass,
                update_interval = timedelta(milliseconds = THERMOSTATS_SCAN_INTERVAL_DEFAULT),
                entry = entry,
                gateway = inim_gateway,
            )
            probe_started = time.monotonic()
            await probe.async_refresh()
            _LOGGER.debug(
                "Setup: thermostat probe took %.2fs", time.monotonic() - probe_started
            )
            if probe.last_update_success and inim_gateway.thermostats:
                thermostats_probe["coordinator"] = probe
        # Line resistances: read after setup (see below), their sensors added
        # once the panel memory layout is recognised.
        if lines_interval and inim_gateway.supports_line_resistances:
            lines_probe["coordinator"] = InimPrimeLineResistancesUpdateCoordinator(
                hass = hass,
                update_interval = timedelta(milliseconds = lines_interval),
                entry = entry,
                gateway = inim_gateway,
            )

        # Wireless devices (field and battery): kept only if the receiver's
        # device table is known for this firmware and lists zone devices.
        if inim_gateway.supports_radio:
            probe = InimPrimeRadioUpdateCoordinator(
                hass = hass,
                update_interval = timedelta(milliseconds = RADIO_SCAN_INTERVAL),
                entry = entry,
                gateway = inim_gateway,
            )
            await probe.async_refresh()
            if probe.last_update_success and inim_gateway.radio:
                radio_probe["coordinator"] = probe

    async def _run_primelan() -> None:
        for coordinator in primelan_chain:
            await _timed_first_refresh(coordinator)
        # Output names/filter from PrimeLAN: read here, after the scenarios,
        # so it doesn't run next to another PrimeLAN request (the panel is
        # much slower when it serves two at once) nor hold up the Native reads.
        started = time.monotonic()
        try:
            await inim_gateway.load_primelan_output_labels()
        finally:
            inim_gateway.defer_output_labels = False
        _LOGGER.debug(
            "Setup: PrimeLAN output names took %.2fs", time.monotonic() - started
        )

    # The PrimeLAN output names/filter change only when the panel is
    # reprogrammed, and reading them takes 7-10s: start from the ones saved
    # last time and re-read them in the background (see below).
    labels_store = Store(
        hass, 1, f"{DOMAIN}_{data['serial_number']}_{STORAGE_KEY_OUTPUT_LABELS}"
    )
    cached_labels: dict[int, str] | None = None
    if inim_gateway.uses_primelan_output_labels:
        stored = await labels_store.async_load()
        if isinstance(stored, dict) and isinstance(stored.get("labels"), dict):
            cached_labels = {int(k): v for k, v in stored["labels"].items()}
            inim_gateway.set_primelan_output_labels(cached_labels)
            _LOGGER.debug("Setup: using %d saved PrimeLAN output names", len(cached_labels))

    inim_gateway.defer_output_labels = True

    reads_started = time.monotonic()
    await asyncio.gather(_run_native(), _run_primelan())
    _LOGGER.debug(
        "Setup: all first reads done in %.2fs", time.monotonic() - reads_started
    )
    thermostats_coordinator = thermostats_probe.get("coordinator")
    line_resistances_coordinator = lines_probe.get("coordinator")

    # Bus peripherals (native): first read in the background when the
    # platforms add their entities (see entities/peripheral.py)
    peripherals_coordinator = None
    if inim_gateway.supports_peripherals:
        peripherals_coordinator = InimPrimePeripheralsUpdateCoordinator(
            hass = hass,
            update_interval = timedelta(seconds = PERIPHERALS_SCAN_INTERVAL),
            entry = entry,
            gateway = inim_gateway,
        )

    # Typed, no hass.data[DOMAIN][entry.entry_id] bookkeeping, no manual
    # cleanup of a dict key on unload -- HA clears runtime_data for us.
    entry.runtime_data = InimPrimeRuntimeData(
        gateway = inim_gateway,
        coordinators = InimPrimeCoordinators(
            zones = zones_coordinator,
            partitions = partitions_coordinator,
            gsm = gsm_coordinator,
            system_faults = system_faults_coordinator,
            panel_log_events = panel_log_events_coordinator,
            outputs = outputs_coordinator,
            scenarios = scenarios_coordinator,
            timers = timers_coordinator,
            thermostats = thermostats_coordinator,
            line_resistances = line_resistances_coordinator,
            radio = radio_probe.get("coordinator"),
            peripherals = peripherals_coordinator,
        ),
    )


    platforms_started = time.monotonic()
    await hass.config_entries.async_forward_entry_setups(
        entry = entry,
        platforms = PLATFORMS,
    )
    _LOGGER.debug(
        "Setup: entities created in %.2fs; ready %.2fs after start",
        time.monotonic() - platforms_started, time.monotonic() - setup_started,
    )

    _link_child_devices(hass, entry)
    # card and dashboard strategies (inim-zone-gauge, custom:inim-alarm, ...)
    from .frontend_card import async_register_card
    from .websocket import async_register as async_register_websocket
    await async_register_card(hass)
    async_register_websocket(hass)
    debug_services.async_register(hass)
    connection_drops.async_register(hass)
    timer_services.async_register(hass)
    # the port check now runs only in the connection form
    clear_port_exposed_notice(hass, entry.entry_id)
    _setup_realtime_webhook(hass, entry)
    setup_cycle_pause(hass, entry, inim_gateway.native_adapter, inim_gateway.primelan_adapter)
    _remove_stale_output_entities(hass, entry, inim_gateway)
    _remove_hidden_partition_entities(hass, entry, inim_gateway)
    _remove_hidden_zone_entities(hass, entry, inim_gateway)
    _remove_renamed_state_entities(hass, entry)
    _remove_old_connectivity_entities(hass, entry)
    _remove_stale_number_entities(hass, entry)
    _remove_old_grouped_devices(hass, entry)
    # After the stale-entity cleanups above, drop any optional grouping device
    # (Uscite, Tapparelle, Termostati) now left without entities. Timer and
    # Terminali: after their first read (below).
    _remove_empty_group_devices(hass, entry, exclude = ("timers", "terminals"))

    # PrimeLAN diagnostics are slow and don't need to gate startup: load system
    # faults and GSM, then the event log (the slowest single fetch), in one
    # background task after setup. Their entities are already created and show
    # "unavailable" until this fills them in, so setup finishes as soon as the
    # fast Native chain (and the blocking scenarios refresh) are done.
    # Outputs first (native status read: switches/lights/covers go from
    # "unavailable" to their real state as soon as it lands), then the PrimeLAN
    # diagnostics, then the event log (slowest).
    deferred = [
        c for c in (
            outputs_coordinator if defer_outputs else None,
            system_faults_coordinator,
            gsm_coordinator,
        )
        if c is not None
    ]
    native_adapter = inim_gateway.native_adapter

    async def _first_reads_after_setup() -> None:
        """Timers and line resistances, read after setup: their entities are
        added when they land; then the cleanups that need them."""
        if timers_coordinator is not None:
            started = time.monotonic()
            await timers_coordinator.async_refresh()
            _LOGGER.debug("Timers: first read after setup took %.2fs", time.monotonic() - started)
            if timers_coordinator.last_update_success:
                _remove_stale_timer_entities(hass, entry, inim_gateway)
                groups = ["timers"]
                if inim_gateway.codes_read or not inim_gateway.supports_codes:
                    # never after a failed read: it would delete them all
                    _remove_stale_code_entities(hass, entry, inim_gateway)
                    groups += ["codes", "keys"]
                _remove_empty_group_devices(hass, entry, only = tuple(groups))
        if line_resistances_coordinator is not None:
            started = time.monotonic()
            await line_resistances_coordinator.async_refresh()
            _LOGGER.debug("Line resistances: first read after setup took %.2fs", time.monotonic() - started)
            if not line_resistances_coordinator.last_update_success:
                return
            if not inim_gateway.line_resistances:
                _LOGGER.warning(
                    "Zone line resistances enabled, but the panel memory layout "
                    "was not recognised: no line sensor created"
                )
            _remove_stale_line_entities(hass, entry)
            _remove_empty_group_devices(hass, entry, only = ("terminals",))
        elif not lines_interval:   # turned off in the options
            _remove_stale_line_entities(hass, entry)
            _remove_empty_group_devices(hass, entry, only = ("terminals",))

    async def _check_native_discovery() -> None:
        """The discovery taken from the cache: read it again from the panel
        2 minutes after the start, save it, and reload if terminals, names or
        configuration changed. Read from the panel: save it."""
        if native_adapter is None:
            return
        if native_adapter.init_from_cache:
            await asyncio.sleep(NATIVE_DISCOVERY_CHECK_DELAY)
            started = time.monotonic()
            try:
                same = await native_adapter.check_initialization()
            except Exception:  # noqa: BLE001 - checked again at the next start
                _LOGGER.debug("Discovery check failed", exc_info = True)
                return
            _LOGGER.debug("Discovery checked in %.2fs, unchanged: %s", time.monotonic() - started, same)
            if native_adapter.init_cache:
                await native_init_store.async_save(native_adapter.init_cache)
            if not same:
                _LOGGER.info("Panel terminals, names or configuration changed: reloading")
                hass.config_entries.async_schedule_reload(entry.entry_id)
        elif native_adapter.init_cache:
            await native_init_store.async_save(native_adapter.init_cache)
    refresh_labels = inim_gateway.uses_primelan_output_labels

    async def _refresh_output_labels() -> None:
        """Re-read the PrimeLAN output names; reload once if they changed."""
        started = time.monotonic()
        try:
            fresh = await inim_gateway.fetch_primelan_output_labels()
        except Exception:  # noqa: BLE001 - keep what we have, retry next start
            _LOGGER.debug("PrimeLAN output names: background read failed", exc_info = True)
            return
        _LOGGER.debug(
            "PrimeLAN output names: background read took %.2fs", time.monotonic() - started
        )
        if not fresh or fresh == inim_gateway.primelan_output_labels:
            return
        await labels_store.async_save({"labels": {str(k): v for k, v in fresh.items()}})
        if cached_labels is not None:
            # They were built from the saved names: rebuild with the new ones.
            _LOGGER.info("PrimeLAN outputs changed on the panel: reloading")
            hass.config_entries.async_schedule_reload(entry.entry_id)

    if refresh_labels and cached_labels is None and inim_gateway.primelan_output_labels:
        # First start: the names were just read (blocking). Save them.
        await labels_store.async_save(
            {"labels": {str(k): v for k, v in inim_gateway.primelan_output_labels.items()}}
        )
        refresh_labels = False

    # Native present -> shutter module names can be read ahead (see below).
    warm_module_names = inim_gateway.supports_timers

    async def _warm_module_names() -> None:
        """Read the names of all shutter modules once (the covers are named
        after them), ahead of the cover platform."""
        started = time.monotonic()
        shutters = discover_shutters(dict(inim_gateway.all_outputs or {}))
        if not shutters:
            return
        await inim_gateway.module_labels(max(shutters))
        _LOGGER.debug(
            "Shutter module names read ahead in %.2fs", time.monotonic() - started
        )

    if (
            deferred or panel_log_events_coordinator is not None
            or refresh_labels or warm_module_names
            or timers_coordinator is not None or line_resistances_coordinator is not None
            or native_adapter is not None
    ):
        async def _load_deferred() -> None:
            # the outputs status first (shown "unknown" until then)
            if outputs_coordinator is not None and defer_outputs:
                await outputs_coordinator.async_refresh()
            await _first_reads_after_setup()
            if warm_module_names:
                try:
                    await _warm_module_names()
                except Exception:  # noqa: BLE001 - names are cosmetic
                    _LOGGER.debug("Shutter module names: read ahead failed", exc_info = True)
            for coordinator in deferred:
                if coordinator is outputs_coordinator and defer_outputs:
                    continue
                await coordinator.async_refresh()
            if refresh_labels:
                await _refresh_output_labels()
            if panel_log_events_coordinator is not None:
                await panel_log_events_coordinator.async_startup()
                await panel_log_events_coordinator.async_refresh()

        entry.async_create_background_task(
            hass, _load_deferred(), "inim_alarm_deferred"
        )
    if native_adapter is not None:
        entry.async_create_background_task(
            hass, _check_native_discovery(), "inim_alarm_discovery_check"
        )

    # the programming read ahead for the Centrale page (Native only)
    if getattr(inim_gateway, "_native", None) is not None:
        from .websocket import async_warm_programming
        async_warm_programming(hass, entry)

    from .sidebar import async_update_sidebar
    await async_update_sidebar(hass)
    return True


def _remove_stale_line_entities(hass: HomeAssistant, entry: InimPrimeConfigEntry) -> None:
    """Drop the line resistance sensors no longer read (feature turned off,
    or a terminal not recognised any more), so the Terminali device goes away
    with them instead of holding unavailable entities."""
    serial_number = entry.data["serial_number"]
    prefix = f"{serial_number}_line_"
    coordinator = entry.runtime_data.coordinators.line_resistances
    keep = {
        f"{prefix}{terminal_id}{suffix}"
        for terminal_id in (coordinator.data or {})
        for suffix in ("", "_config")
    } if coordinator is not None else set()
    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        if entity.unique_id.startswith(prefix) and entity.unique_id not in keep:
            entity_registry.async_remove(entity.entity_id)


def _remove_empty_group_devices(
        hass: HomeAssistant, entry: InimPrimeConfigEntry,
        exclude: tuple[str, ...] = (), only: tuple[str, ...] | None = None,
) -> None:
    """Drop optional grouping devices left without any entity.

    Timer, Uscite, Tapparelle and Termostati create their entities only when the
    panel actually has those items; on a panel without them (or after they go
    away) the grouping device would otherwise linger empty. Run after the
    platforms are set up, so the entity registry reflects what was created."""
    serial_number = entry.data["serial_number"]
    optional_ids = {
        f"{serial_number}_{kind}"
        for kind in ("timers", "outputs", "shutters", "thermostats", "terminals", "radio", "codes", "keys")
        if kind not in exclude and (only is None or kind in only)
    }
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        identifiers = {ident for domain, ident in device.identifiers if domain == DOMAIN}
        if not identifiers & optional_ids:
            continue
        entities = er.async_entries_for_device(
            entity_registry, device.id, include_disabled_entities = True
        )
        if not entities:
            device_registry.async_remove_device(device.id)


def _remove_old_grouped_devices(hass: HomeAssistant, entry: InimPrimeConfigEntry) -> None:
    """Remove the old per-item devices now that zones, partitions, shutters and
    thermostats each hold their entities on a single grouping device.

    The entities move by unique_id to the group device ({serial}_zones,
    {serial}_partitions, {serial}_shutters, {serial}_thermostats), leaving the
    old per-item devices ({serial}_zone_<id>, _partition_<id>, _shutter_<module>,
    _thermostat_<index>) empty, so drop them from this entry. The group ids end
    in a plural with no trailing "_<number>", so they are never matched here."""
    serial_number = entry.data["serial_number"]
    prefixes = tuple(
        f"{serial_number}_{kind}_"
        for kind in ("zone", "partition", "shutter", "thermostat")
    )
    device_registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        for domain, identifier in device.identifiers:
            if domain != DOMAIN:
                continue
            for prefix in prefixes:
                if identifier.startswith(prefix) and identifier[len(prefix):].isdigit():
                    device_registry.async_remove_device(device.id)
                    break


def _remove_old_connectivity_entities(hass: HomeAssistant, entry: InimPrimeConfigEntry) -> None:
    """Remove the "Connessione … ultimo aggiornamento" timestamp sensors, in
    both generations of their unique_id. They duplicated the 'ultimo_ok'
    attribute of the connectivity binary sensors and wrote a new state to the
    recorder at every poll."""
    serial_number = entry.data["serial_number"]
    old_ids = {
        f"{serial_number}_last_update_native",
        f"{serial_number}_last_update_primelan",
        f"{serial_number}_native_last_update",
        f"{serial_number}_primelan_last_update",
    }
    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        if entity.unique_id in old_ids:
            entity_registry.async_remove(entity.entity_id)


def _remove_renamed_state_entities(hass: HomeAssistant, entry: InimPrimeConfigEntry) -> None:
    """Remove the old zone/partition State sensors and zone Bypass switch after
    their unique_id was renamed (_state -> _stato, _bypass -> _esclusione).

    HA keeps an entity's first display name (original_name) and even restores it
    for 30 days if the same unique_id comes back, so the old English/"Bypass"
    names were stuck. Giving those entities a new unique_id makes HA create them
    fresh as "Stato"/"Esclusione"; drop the now-orphaned old ones here."""
    serial_number = entry.data["serial_number"]
    zone_prefix = f"{serial_number}_zone_"
    partition_prefix = f"{serial_number}_partition_"
    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        uid = entity.unique_id
        if uid.startswith(zone_prefix) and (uid.endswith("_state") or uid.endswith("_bypass")):
            entity_registry.async_remove(entity.entity_id)
        elif uid.startswith(partition_prefix) and uid.endswith("_state"):
            entity_registry.async_remove(entity.entity_id)


def _remove_hidden_zone_entities(hass: HomeAssistant, entry: InimPrimeConfigEntry, gateway) -> None:
    """Remove entities of zones no longer exposed (e.g. the domotic modules'
    internal T01/T02 terminals, which aren't real zones). Zones share one
    device now, so the stale items are entities, not devices."""
    shown = set(gateway.zones)
    prefix = f"{entry.data['serial_number']}_zone_"
    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        if not entity.unique_id.startswith(prefix):
            continue
        zid = entity.unique_id[len(prefix):].split("_", 1)[0]
        if zid.isdigit() and int(zid) not in shown:
            entity_registry.async_remove(entity.entity_id)


def _remove_stale_number_entities(hass: HomeAssistant, entry: InimPrimeConfigEntry) -> None:
    """Remove the old per-shutter travel-time numbers (the number platform is
    gone now that shutters are command-driven)."""
    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        if entity.domain == "number":
            entity_registry.async_remove(entity.entity_id)


def _remove_hidden_partition_entities(hass: HomeAssistant, entry: InimPrimeConfigEntry, gateway) -> None:
    """Remove entities of partitions hidden as unused. Partitions share one
    device now, so the stale items are entities, not devices."""
    shown = set(gateway.partitions)
    hidden = set(gateway.all_partitions) - shown
    if not hidden:
        return
    prefix = f"{entry.data['serial_number']}_partition_"
    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        if not entity.unique_id.startswith(prefix):
            continue
        pid = entity.unique_id[len(prefix):].split("_", 1)[0]
        if pid.isdigit() and int(pid) in hidden:
            entity_registry.async_remove(entity.entity_id)


def _remove_stale_timer_entities(hass: HomeAssistant, entry: InimPrimeConfigEntry, gateway) -> None:
    """Delete timer entities of timers no longer exposed (unused or renamed)."""
    timers = gateway.timers if gateway.supports_timers else None
    if timers is None:
        return
    prefix = f"{entry.data['serial_number']}_timer_"
    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        if entity.domain not in ("binary_sensor", "switch") or not entity.unique_id.startswith(prefix):
            continue
        suffix = entity.unique_id[len(prefix):].removesuffix("_enabled")
        # a switch where the enable can be written, a binary sensor elsewhere
        other = "binary_sensor" if gateway.supports_timer_control else "switch"
        if (suffix.isdigit() and int(suffix) not in timers) or (
                entity.domain == other and entity.unique_id.endswith("_enabled")):
            entity_registry.async_remove(entity.entity_id)
    if gateway.smartliving_read_only:   # the thermostats' climate entities of 2.0.0b18
        for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
            if entity.domain == "climate":
                entity_registry.async_remove(entity.entity_id)


def _remove_stale_code_entities(hass: HomeAssistant, entry: InimPrimeConfigEntry, gateway) -> None:
    """Delete code and key switches no longer exposed (name removed, key
    deleted, or a panel without codes)."""
    serial_number = entry.data["serial_number"]
    keep = {f"{serial_number}_code_{c.code_id}" for c in gateway.codes.values() if c.name}
    keep |= {f"{serial_number}_key_{k.key_id}" for k in gateway.keys.values() if k.programmed}
    prefixes = (f"{serial_number}_code_", f"{serial_number}_key_")
    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        if entity.domain == "switch" and entity.unique_id.startswith(prefixes) and entity.unique_id not in keep:
            entity_registry.async_remove(entity.entity_id)


def _remove_stale_output_entities(hass: HomeAssistant, entry: InimPrimeConfigEntry, gateway) -> None:
    """Delete output entities the integration no longer exposes.

    E.g. after turning off "show outputs not available via PrimeLAN": those
    entities would otherwise stay in the registry as unavailable. They are
    created again if the outputs come back.
    """
    outputs = gateway.outputs
    if outputs is None:
        return
    # Motor relays of shutter covers are no longer offered as switches. Discover
    # from the full set so the Mod.dom terminals are caught even when shown.
    shutter_terminals = {
        oid
        for terminals in discover_shutters(dict(gateway.all_outputs or {})).values()
        for oid in terminals.values()
    }
    prefix = f"{entry.data['serial_number']}_output_"
    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        if entity.domain not in ("switch", "light") or not entity.unique_id.startswith(prefix):
            continue
        suffix = entity.unique_id[len(prefix):]
        if suffix.isdigit() and (int(suffix) not in outputs or int(suffix) in shutter_terminals):
            entity_registry.async_remove(entity.entity_id)


def _link_child_devices(hass: HomeAssistant, entry: InimPrimeConfigEntry) -> None:
    """Hang the grouping devices off the panel: Panel > Zones / Partitions /
    Shutters / Timers / Thermostats / GSM.

    Zones, partitions and shutters each live on a single grouping device that
    holds all their entities (named per item). Home Assistant no longer accepts
    ``via_device`` in DeviceInfo, so the links are set on the device registry
    once the devices exist.
    """
    device_registry = dr.async_get(hass)
    serial_number = entry.data["serial_number"]
    devices = dr.async_entries_for_config_entry(device_registry, entry.entry_id)
    panel = next((d for d in devices if (DOMAIN, serial_number) in d.identifiers), None)
    if panel is None:
        return

    def group(key: str, name: str):
        device = device_registry.async_get_or_create(
            config_entry_id = entry.entry_id,
            identifiers = {(DOMAIN, f"{serial_number}_{key}")},
            name = name,
            manufacturer = INIM_PRIME_DEVICE_MANUFACTURER,
            model = f"Inim {name}",
        )
        if device.via_device_id != panel.id:
            device = device_registry.async_update_device(device.id, via_device_id = panel.id)
        return device

    zones_group = group("zones", "Zone")
    partitions_group = group("partitions", "Aree")
    group_ids = {zones_group.id, partitions_group.id}

    # The Shutters group exists only when the panel has shutters (its cover
    # entities create it), so link it without creating an empty one.
    # async_get_device(identifiers=...) is deprecated from HA 2026.x in favour of
    # async_get_device_by_identifier(identifier, config_entry_id=...). Use the new
    # API when available, and fall back to the old one on any signature mismatch
    # or on older cores -- never let this lookup break setup.
    shutters_identifier = (DOMAIN, f"{serial_number}_shutters")
    try:
        shutters_group = device_registry.async_get_device_by_identifier(
            shutters_identifier, config_entry_id = entry.entry_id
        )
    except (AttributeError, TypeError):
        shutters_group = device_registry.async_get_device(identifiers = {shutters_identifier})
    if shutters_group is not None:
        if shutters_group.via_device_id != panel.id:
            device_registry.async_update_device(shutters_group.id, via_device_id = panel.id)
        group_ids.add(shutters_group.id)

    # Zones, partitions and shutters now hold their entities directly on the
    # grouping device above, so there are no per-item child devices left to
    # re-parent; any other device (GSM, Timers, Thermostats, ...) hangs off the
    # panel.
    for device in devices:
        if device.id == panel.id or device.id in group_ids:
            continue
        if device.via_device_id != panel.id:
            device_registry.async_update_device(device.id, via_device_id = panel.id)


async def async_remove_config_entry_device(
        hass: HomeAssistant,
        config_entry: InimPrimeConfigEntry,
        device_entry: DeviceEntry,
) -> bool:
    """Allow removing sub-devices but not the panel."""
    for domain, dev_id in device_entry.identifiers:
        # Prevent deleting the panel itself
        data = get_entry_data(config_entry)
        if dev_id == data["serial_number"]:
            return False

    return True


def _setup_realtime_webhook(hass: HomeAssistant, entry: InimPrimeConfigEntry) -> None:
    """Register the optional realtime-push webhook.

    Off unless the user enabled "realtime push" in the options. The webhook URL
    stays visible in the Options screen (General parameters); a one-time
    notification with it is shown by the options flow on first activation."""
    from .webhook import async_register_webhook

    async_register_webhook(hass, entry)


async def async_unload_entry(hass: HomeAssistant, entry: InimPrimeConfigEntry) -> bool:
    from .webhook import async_unregister_webhook
    async_unregister_webhook(hass, entry)
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        for coordinator in entry.runtime_data.coordinators.all():
            if hasattr(coordinator, "async_shutdown"):
                await coordinator.async_shutdown()
        await entry.runtime_data.gateway.close()
        if entry.data.get("native"):
            hass.data.setdefault(_NATIVE_CLOSED_AT, {})[entry.entry_id] = time.monotonic()
        from .sidebar import async_update_sidebar
        await async_update_sidebar(hass, unloading = entry.entry_id)

    return unload_ok

async def async_migrate_entry(hass: HomeAssistant, entry: InimPrimeConfigEntry) -> bool:
    """Migrate old (flat, PrimeLAN-only) entries to the native/primelan split schema.

    v1 entries always predate the native backend, so they're unconditionally
    PrimeLAN-only: {serial_number, host, api_key, use_https} becomes
    {serial_number, primelan: {host, api_key, use_https}}.

    Unique IDs and entity unique_ids are keyed off serial_number and
    zone/partition IDs, not the backend, so this migration doesn't touch
    entity registry entries, names, or history.
    """
    if entry.version == 1:
        new_data = InimPrimeConfigData(
            serial_number = entry.data["serial_number"],
            host = entry.data["host"],
            primelan = PrimelanConfigData(
                api_key = entry.data["api_key"],
                use_https = entry.data["use_https"],
            )
        )

        new_options = InimPrimeOptionsData(
            scan_intervals = ScanIntervalsData(
                zones = entry.options["zones_scan_interval"] * 1000 if entry.options.get("zones_scan_interval") is not None else ZONES_SCAN_INTERVAL_PRIMELAN_DEFAULT,
                partitions = entry.options["partitions_scan_interval"] * 1000 if entry.options.get("partitions_scan_interval") is not None else PARTITIONS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
                gsm = entry.options["gsm_scan_interval"] * 1000 if entry.options.get("gsm_scan_interval") is not None else GSM_SCAN_INTERVAL_PRIMELAN_DEFAULT,
                system_faults = entry.options["system_faults_scan_interval"] * 1000 if entry.options.get("system_faults_scan_interval") is not None else SYSTEM_FAULTS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
                panel_log_events = entry.options["panel_log_events_scan_interval"] * 1000 if entry.options.get("panel_log_events_scan_interval") is not None else PANEL_LOG_EVENTS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
            ),
            panel_log_events_fetch_limit = entry.options.get("panel_log_events_fetch_limit", PANEL_LOG_EVENTS_FETCH_LIMIT_DEFAULT),
        )

        @callback
        def update_unique_id(entity_entry: er.RegistryEntry) -> dict | None:
            new_unique_id = None
            # Zones
            if (
                    entity_entry.unique_id.endswith("_exclusion") and
                    "zone" in entity_entry.unique_id
            ):
                new_unique_id = entity_entry.unique_id.removesuffix("_exclusion") + "_esclusione"
            # Partitions
            elif (
                    entity_entry.unique_id.endswith("_mode") and
                    "partition" in entity_entry.unique_id
            ):
                new_unique_id = entity_entry.unique_id.removesuffix("_mode") + "_arming_status"
            elif (
                    entity_entry.unique_id.endswith("_clear_alarm_memory") and
                    "partition" in entity_entry.unique_id
            ):
                new_unique_id = entity_entry.unique_id.removesuffix("_clear_alarm_memory") + "_reset_memory"
            # Panel
            elif entity_entry.unique_id.endswith("_excluded_zones_count"):
                new_unique_id = entity_entry.unique_id.removesuffix("_excluded_zones_count") + "_count_bypassed_zones"
            elif entity_entry.unique_id.endswith("_include_all_zones"):
                new_unique_id = entity_entry.unique_id.removesuffix("_include_all_zones") + "_disable_all_zone_bypasses"
            elif entity_entry.unique_id.endswith("_clear_all_partitions_alarm_memory"):
                new_unique_id = entity_entry.unique_id.removesuffix("_clear_all_partitions_alarm_memory") + "_reset_all_partition_memories"
            elif entity_entry.unique_id.endswith("_zones_alarm_memory_count"):
                new_unique_id = entity_entry.unique_id.removesuffix("_zones_alarm_memory_count") + "_count_zone_alarm_memories"
            elif entity_entry.unique_id.endswith("_partitions_alarm_memory_count"):
                new_unique_id = entity_entry.unique_id.removesuffix("_partitions_alarm_memory_count") + "_count_partition_alarm_memories"

            if new_unique_id is not None:
                return {"new_unique_id": new_unique_id}
            else:
                return None

        await er.async_migrate_entries(hass, entry.entry_id, update_unique_id)



        # dentro async_migrate_entry, quando rilevi il cambio enum:
        ir.async_create_issue(
            hass,
            DOMAIN,
            "partition_state_enum_renamed_v2",
            is_fixable = False,
            severity = ir.IssueSeverity.WARNING,
            translation_key = "partition_state_enum_renamed",
        )

        ir.async_create_issue(
            hass,
            DOMAIN,
            "partition_arming_status_enum_renamed_v2",
            is_fixable = False,
            severity = ir.IssueSeverity.WARNING,
            translation_key = "partition_arming_status_enum_renamed",
        )

        ir.async_create_issue(
            hass,
            DOMAIN,
            "zone_state_enum_renamed_v2",
            is_fixable = False,
            severity = ir.IssueSeverity.WARNING,
            translation_key = "zone_state_enum_renamed",
        )

        hass.config_entries.async_update_entry(
            entry,
            data = new_data,
            options = new_options,
            version = 2,
            minor_version = 0,
        )

    if entry.version == 2 and entry.minor_version < 2:
        # 2.1/2.2: with Native, scenarios, faults and the event log come from it.
        # Intervals still at the old PrimeLAN defaults take the Native ones;
        # values the user chose stay as they are.
        options = dict(entry.options)
        intervals = dict(options.get("scan_intervals") or {})
        if entry.data.get("native"):
            for key, old, new in (
                    ("system_faults", PRIMELAN_SCAN_INTERVAL_BOTH_DEFAULT, SYSTEM_FAULTS_SCAN_INTERVAL_NATIVE_DEFAULT),
                    ("panel_log_events", PRIMELAN_SCAN_INTERVAL_BOTH_DEFAULT, PANEL_LOG_EVENTS_SCAN_INTERVAL_NATIVE_DEFAULT),
                    ("scenarios", SCENARIOS_SCAN_INTERVAL_PRIMELAN_DEFAULT, SCENARIOS_SCAN_INTERVAL_NATIVE_DEFAULT),
            ):
                if intervals.get(key) == old:
                    intervals[key] = new
            options["scan_intervals"] = intervals
        hass.config_entries.async_update_entry(entry, options = options, minor_version = 2)

    if entry.version == 2 and entry.minor_version < 3:
        # 2.3: Native and PrimeLAN no longer run together. With Native,
        # PrimeLAN only filtered and named the outputs: entries with both keep
        # Native; the PrimeLAN settings are kept aside ("primelan_unused", read
        # by nothing but Reconfigure, to switch back without retyping the key).
        # The outputs are all of the panel's (or the chosen user's).
        data = dict(entry.data)
        options = dict(entry.options)
        if data.get("native") and data.get("primelan"):
            data["primelan_unused"] = data.pop("primelan")
            options.pop("show_hidden_outputs", None)
            ir.async_create_issue(
                hass, DOMAIN, f"primelan_dropped_{entry.entry_id}",
                is_fixable = False, severity = ir.IssueSeverity.WARNING,
                translation_key = "primelan_dropped",
                translation_placeholders = {"title": entry.title},
            )
        hass.config_entries.async_update_entry(entry, data = data, options = options, minor_version = 3)

    return True
