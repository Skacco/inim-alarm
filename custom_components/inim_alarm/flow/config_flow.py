from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState, ConfigEntry
from homeassistant.core import callback

from .. import native_handoff
from .connection_test import test_native_connection, test_native_connection_and_get_serial, test_primelan_connection
from .const import (
    DataKey,
    OptionsKey,
)
from .models import NativeConfig, PrimelanConfig, ConfigData, ConfigOptions, clean_alarm_panel, extract_hybrid_sections
from .options_flow import InimPrimeOptionsFlowHandler
from ..adapters.native_adapter import password_refused
from ..port_exposure import async_port_reachable
from .schemas import build_connection_schema, build_options_schema
from ..const import (
    PLANCIA_README_URL,
    DOMAIN,
    ZONES_SCAN_INTERVAL_NATIVE_DEFAULT,
    ZONES_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    PARTITIONS_SCAN_INTERVAL_NATIVE_DEFAULT,
    PARTITIONS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    GSM_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    SYSTEM_FAULTS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    PANEL_LOG_EVENTS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    SCENARIOS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
    PANEL_LOG_EVENTS_FETCH_LIMIT_DEFAULT,
    PRIMELAN_SCAN_INTERVAL_BOTH_DEFAULT,
    SMARTLIVING_DEFAULT_PORT,
    SMARTLIVING_SCAN_INTERVAL_DEFAULT,
    NATIVE_CHECK_PORT_EXPOSED_DEFAULT,
    NATIVE_PORT_CHECK_SERVER_DEFAULT,
)
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from ..entry_data import get_entry_data, get_entry_options
from inim.smartliving import (
    Client as SmartLivingClient,
    SmartLivingConnectionError,
    SmartLivingError,
    UnsupportedModelError,
)

_LOGGER = logging.getLogger(__name__)
_SMARTLIVING_LOG = logging.getLogger("custom_components.inim_alarm.smartliving")


def _describe_error(err: BaseException) -> str:
    """Short, user-readable reason for a failed connection test."""
    if isinstance(err, (asyncio.TimeoutError, TimeoutError)):
        return "timeout (panel not reachable on that address/port, or wrong protocol settings)"
    if isinstance(err, ConnectionRefusedError):
        return "connection refused (port closed)"
    text = str(err).strip()
    return f"{type(err).__name__}: {text}" if text else type(err).__name__


NATIVE_PASSWORD_MAX_LENGTH = 16

# Outcome of the port check, shown at the top of the form when it comes back
# with an error on something else (a placeholder cannot be translated by the
# frontend, hence the texts here).
_PORT_CHECK_PASSED = {
    "it": "✅ Controllo porta Native superato: la porta {port} non è raggiungibile da Internet.",
    "en": "✅ Native port check passed: port {port} cannot be reached from the Internet.",
}


def _port_check_note(hass, port: int) -> str:
    language = (getattr(hass.config, "language", None) or "en").split("-")[0]
    return _PORT_CHECK_PASSED.get(language, _PORT_CHECK_PASSED["en"]).format(port = port)


def _prime_title(data: ConfigData) -> str:
    """Entry title for a Prime panel: 'INIM Prime <model> (serial)', or without
    the model when it isn't known."""
    model = (data.panel_model or "").strip()
    return f"INIM Prime {model} ({data.serial_number})" if model else f"INIM Prime ({data.serial_number})"


async def _run_connection_tests(flow_data: ConfigData, *, get_serial: bool, hass = None) -> tuple[dict[str, str], dict[str, str]]:
    """Test each configured backend separately.

    Returns (errors, placeholders) so the form can say which part failed
    and why.
    """
    errors: dict[str, str] = {}
    placeholders: dict[str, str] = {
        "native_error": "", "primelan_error": "", "status": "", "port": "",
        "port_check": "", "port_check_outcome": "", "max": "",
    }
    password_rejected = False

    # The password is the 16-byte encryption key: a longer one cannot exist on
    # the panel, so say it here instead of failing inside the library.
    if flow_data.native is not None and len((flow_data.native.password or "").encode("utf-8")) > NATIVE_PASSWORD_MAX_LENGTH:
        errors["base"] = "native_password_too_long"
        placeholders["max"] = str(NATIVE_PASSWORD_MAX_LENGTH)
        return errors, placeholders

    # Asked for with the checkbox: a Native port reachable from the Internet
    # stops the form here, before any connection to the panel. So does a check
    # that could not be done (no answer from the service): asked for, it must
    # not be skipped silently.
    if hass is not None and flow_data.native is not None and flow_data.native.check_port_exposed:
        started = time.monotonic()
        reachable = await async_port_reachable(hass, flow_data.native.port_check_server, flow_data.native.port)
        _LOGGER.debug("Connection test: port check answered %s in %.2fs", reachable, time.monotonic() - started)
        placeholders["port"] = str(flow_data.native.port)
        if reachable is not False:
            errors["base"] = "native_port_exposed" if reachable else "native_port_check_failed"
            return errors, placeholders
        placeholders["port_check_outcome"] = "closed"
        placeholders["port_check"] = _port_check_note(hass, flow_data.native.port)

    if flow_data.native is not None:
        started = time.monotonic()
        try:
            if get_serial:
                flow_data.serial_number, flow_data.panel_model = await test_native_connection_and_get_serial(flow_data.native, flow_data.host)
            else:
                flow_data.panel_model = await test_native_connection(flow_data.native, flow_data.host)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("INIM Prime: Native connection test to %s:%s failed", flow_data.host, flow_data.native.port, exc_info = True)
            placeholders["native_error"] = _describe_error(err)
            # every connection of this test is a new one
            password_rejected = password_refused(err)
        _LOGGER.debug("Connection test: Native took %.2fs", time.monotonic() - started)

    if flow_data.primelan is not None:
        started = time.monotonic()
        try:
            await test_primelan_connection(flow_data.primelan, flow_data.host)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("INIM Prime: PrimeLAN connection test to %s failed", flow_data.host, exc_info = True)
            placeholders["primelan_error"] = _describe_error(err)
        _LOGGER.debug("Connection test: PrimeLAN took %.2fs", time.monotonic() - started)

    if placeholders["native_error"] or placeholders["primelan_error"]:
        parts = []
        if flow_data.native is not None:
            parts.append("Native: " + (f"FAILED ({placeholders['native_error']})" if placeholders["native_error"] else "OK"))
        if flow_data.primelan is not None:
            parts.append("PrimeLAN: " + (f"FAILED ({placeholders['primelan_error']})" if placeholders["primelan_error"] else "OK"))
        placeholders["status"] = " | ".join(parts)
        errors["base"] = "connection_failed"
        if password_rejected:
            errors["base"] = "native_password_rejected"
            placeholders["status"] = (
                f" PrimeLAN: FAILED ({placeholders['primelan_error']})" if placeholders["primelan_error"] else ""
            )
    return errors, placeholders


# SmartLAN/SI "Criptazione dati" checkbox (form field and stored flag)
SMARTLIVING_ENCRYPTED = "encrypted"


@config_entries.HANDLERS.register(DOMAIN)
class InimPrimeConfigFlow(config_entries.ConfigFlow, domain = DOMAIN):
    """Handle a config flow for INIM Prime integration.

    Step order:
      user (menu: native_only / primelan_only / both)
        -> [primelan_only] serial_number (manual entry)
        -> connection (shared host + per-backend options; tests the
           connection(s); Native path retrieves the serial number
           automatically here instead of asking for it)
        -> options (scan intervals, defaults adjusted for whether
           Native is active)
        -> create_entry

    self._data accumulates everything gathered so far and is used both
    to build the final entry and to pre-fill forms if the user is sent
    back to a previous step (the HA frontend keeps step history and
    lets the user navigate back; keeping every step's defaults sourced
    from self._data means resubmitting or coming back doesn't lose data).
    """
    VERSION = 2
    MINOR_VERSION = 3

    def __init__(self):
        self._options: ConfigOptions = ConfigOptions()
        self._data: ConfigData = ConfigData()
        self._migrating_from_native: bool | None = None
        self._migrating_from_primelan: bool | None = None

    def _update_migration_flags(self):
        if self._data.use_native:
            self._migrating_from_native = True
        elif self._data.use_primelan:
            self._migrating_from_primelan = True

    # ------------------------------------------------------------------
    # Step 1: backend choice
    # ------------------------------------------------------------------
    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """First the panel family, then (Prime) how to connect to it. With panels
        still under the domain from before 2.0 (inim_prime), moving them over
        comes first."""
        from ..migration import old_entries
        if old_entries(self.hass):
            return self.async_show_menu(step_id = "user", menu_options = ["migrate", "prime", "smartliving"])
        return self.async_show_menu(
            step_id = "user",
            menu_options = ["prime", "smartliving"],
        )

    async def async_step_migrate(self, user_input: dict[str, Any] | None = None):
        """Move the inim_prime entries over (see migration.py)."""
        if user_input is None:
            from ..migration import old_entries
            names = ", ".join(e.title for e in old_entries(self.hass))
            return self.async_show_form(step_id = "migrate", description_placeholders = {"panels": names})
        from ..migration import async_migrate
        moved = await async_migrate(self.hass)
        if not moved:
            return self.async_abort(reason = "migrate_nothing")
        return self.async_abort(
            reason = "migrated", description_placeholders = {"panels": ", ".join(e.title for e in moved)},
        )

    async def async_step_prime(self, user_input: dict[str, Any] | None = None):
        return self.async_show_menu(
            step_id = "prime",
            menu_options = ["native_only", "primelan_only"],
        )

    # ------------------------------------------------------------------
    # SmartLiving panels (SmartLAN board): a path of its own
    # ------------------------------------------------------------------
    async def async_step_smartliving(self, user_input: dict[str, Any] | None = None):
        """Pick the SmartLAN board: /SI (plain) or /G (encrypted)."""
        return self.async_show_menu(
            step_id = "smartliving",
            menu_options = ["smartliving_si", "smartliving_g"],
        )

    async def async_step_smartliving_si(self, user_input: dict[str, Any] | None = None):
        """SmartLAN/SI board: the plain protocol."""
        self._smartliving_is_g = False
        return await self._smartliving_form(user_input)

    async def async_step_smartliving_g(self, user_input: dict[str, Any] | None = None):
        """SmartLAN/G board: same protocol, AES-encrypted, needs a username."""
        self._smartliving_is_g = True
        return await self._smartliving_form(user_input)

    async def _smartliving_form(self, user_input: dict[str, Any] | None = None):
        is_g = getattr(self, "_smartliving_is_g", False)
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {"error": "", "port": ""}
        if user_input is not None:
            host = user_input[DataKey.HOST].strip()
            port = int(user_input[DataKey.Native.PORT])
            username = (user_input.get(DataKey.Native.USERNAME) or "").strip()
            password = (user_input.get(DataKey.Native.PASSWORD) or "").strip()
            pin = (user_input.get(DataKey.Native.PIN) or "").strip()
            check_port = bool(user_input.get(DataKey.Native.CHECK_PORT_EXPOSED))
            port_check_server = (user_input.get(DataKey.Native.PORT_CHECK_SERVER) or "").strip() or None
            # SmartLAN/SI with "Criptazione dati": AES like the /G, key from the password alone
            encrypted = not is_g and bool(user_input.get(SMARTLIVING_ENCRYPTED))
            if is_g and not username:
                errors[DataKey.Native.USERNAME] = "smartliving_g_username_required"
            elif is_g and not password:
                errors[DataKey.Native.PASSWORD] = "smartliving_g_password_required"
            elif encrypted and not password:
                errors[DataKey.Native.PASSWORD] = "smartliving_si_encrypted_password_required"
            elif pin and not (pin.isdigit() and 4 <= len(pin) <= 6):
                errors[DataKey.Native.PIN] = "invalid_pin"
            elif check_port and not is_g and (reachable := await async_port_reachable(self.hass, port_check_server, port)) is not False:
                # asked for: an exposed port (or no answer) stops here, before
                # connecting; the SmartLAN protocol is not encrypted
                errors["base"] = "smartliving_port_exposed" if reachable else "smartliving_port_check_failed"
                placeholders["port"] = str(port)
            else:
                client = SmartLivingClient(host = host, port = port, password = password or None, logger = _SMARTLIVING_LOG, username = username or None, encrypted = encrypted)
                try:
                    config = await client.read_configuration()
                except UnsupportedModelError as err:
                    errors["base"] = "smartliving_unsupported"
                    _LOGGER.warning("SmartLiving connection test on %s:%s failed: %s", host, port, err)
                    placeholders["error"] = f"\n\n{err}"
                except SmartLivingConnectionError as err:
                    errors["base"] = "smartliving_cannot_connect"
                    _LOGGER.warning("SmartLiving connection test on %s:%s failed: %s", host, port, err)
                    placeholders["error"] = f"\n\n{err}"
                except (SmartLivingError, OSError) as err:
                    errors["base"] = "smartliving_cannot_connect"
                    _LOGGER.warning("SmartLiving connection test on %s:%s failed: %s", host, port, err)
                    placeholders["error"] = f"\n\n{err}"
                finally:
                    await client.close()
                if not errors:
                    serial = config.info.serial or f"smartliving_{host}"
                    await self.async_set_unique_id(serial)
                    self._abort_if_unique_id_configured()
                    options = ConfigOptions()
                    options.hide_unused_partitions = True
                    options.zones_scan_interval = SMARTLIVING_SCAN_INTERVAL_DEFAULT
                    options.partitions_scan_interval = SMARTLIVING_SCAN_INTERVAL_DEFAULT
                    self._smartliving_entry = {
                        "title": f"INIM SmartLiving {config.info.model} ({serial})",
                        "data": {
                            DataKey.SERIAL_NUMBER: serial,
                            DataKey.HOST: host,
                            "smartliving": {
                                "port": port,
                                "board": "G" if is_g else "SI",
                                "encrypted": encrypted,
                                "username": username or None,
                                "password": password,
                                "pin": pin or None,
                                "port_check_server": port_check_server,
                            },
                        },
                        "options": options.to_options_dict(),
                    }
                    model = client.model
                    if model is not None and not model.verified:
                        self._smartliving_model = model.name
                        return await self.async_step_smartliving_experimental()
                    return self.async_create_entry(**self._smartliving_entry, description = "plancia", description_placeholders = {"readme_url": PLANCIA_README_URL})
        defaults = user_input or {}
        schema: dict = {
            vol.Required(DataKey.HOST, default = defaults.get(DataKey.HOST, "")): str,
            vol.Required(
                DataKey.Native.PORT, default = defaults.get(DataKey.Native.PORT, SMARTLIVING_DEFAULT_PORT),
            ): vol.All(vol.Coerce(int), vol.Range(min = 1, max = 65535)),
        }
        # SmartLAN/G: the username, with the password, makes the encryption key.
        if is_g:
            schema[vol.Required(
                DataKey.Native.USERNAME,
                description = {"suggested_value": defaults.get(DataKey.Native.USERNAME)},
            )] = str
        schema[vol.Optional(
            DataKey.Native.PASSWORD,
            description = {"suggested_value": defaults.get(DataKey.Native.PASSWORD)},
        )] = TextSelector(TextSelectorConfig(type = TextSelectorType.PASSWORD)) if is_g else str
        if not is_g:
            schema[vol.Required(SMARTLIVING_ENCRYPTED, default = bool(defaults.get(SMARTLIVING_ENCRYPTED)))] = bool
        schema[vol.Optional(
            DataKey.Native.PIN,
            description = {"suggested_value": defaults.get(DataKey.Native.PIN)},
        )] = str
        # The plaintext /SI protocol must not be exposed to the Internet; the
        # /G one is encrypted, so that check does not apply to it.
        if not is_g:
            schema[vol.Required(
                DataKey.Native.CHECK_PORT_EXPOSED,
                default = defaults.get(DataKey.Native.CHECK_PORT_EXPOSED, NATIVE_CHECK_PORT_EXPOSED_DEFAULT),
            )] = bool
            schema[vol.Optional(
                DataKey.Native.PORT_CHECK_SERVER,
                default = defaults.get(DataKey.Native.PORT_CHECK_SERVER) or NATIVE_PORT_CHECK_SERVER_DEFAULT,
            )] = TextSelector(TextSelectorConfig(type = TextSelectorType.URL))
        return self.async_show_form(
            step_id = "smartliving_g" if is_g else "smartliving_si",
            data_schema = vol.Schema(schema),
            errors = errors, description_placeholders = placeholders,
        )

    async def async_step_native_only(self, user_input: dict[str, Any] | None = None):
        self._data.use_native = True
        return await self.async_step_connection()

    async def async_step_primelan_only(self, user_input: dict[str, Any] | None = None):
        self._data.use_primelan = True
        return await self.async_step_serial_number()

    # ------------------------------------------------------------------
    # Step 2 (PrimeLAN-only path): manual serial number
    # ------------------------------------------------------------------
    async def async_step_serial_number(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            self._data.serial_number = user_input[DataKey.SERIAL_NUMBER].strip()
            return await self.async_step_connection()

        schema = vol.Schema(
            {
                vol.Required(DataKey.SERIAL_NUMBER, default = self._data.serial_number): str,
            }
        )
        return self.async_show_form(step_id = "serial_number", data_schema = schema)

    # ------------------------------------------------------------------
    # Step 3: connection details (shared host + per-backend sections)
    # ------------------------------------------------------------------
    async def async_step_connection(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {"native_error": "", "primelan_error": "", "status": "", "port": "", "port_check": "", "max": ""}

        if user_input is not None:
            self._data.host = user_input[DataKey.HOST].strip()
            assert self._data.host is not None

            if self._data.use_native:
                native_conf = user_input[DataKey.NATIVE]
                self._data.native = NativeConfig(
                    port = native_conf[DataKey.Native.PORT],
                    password = native_conf[DataKey.Native.PASSWORD],
                    use_outer_frame = native_conf[DataKey.Native.USE_OUTER_FRAME],
                    pin = native_conf[DataKey.Native.PIN] if native_conf[DataKey.Native.USE_CUSTOM_PIN] else None,
                    check_port_exposed = bool(native_conf.get(DataKey.Native.CHECK_PORT_EXPOSED)),
                    port_check_server = (native_conf.get(DataKey.Native.PORT_CHECK_SERVER) or "").strip() or None,
                )

            if self._data.use_primelan:
                primelan_conf = user_input[DataKey.PRIMELAN]
                self._data.primelan = PrimelanConfig(
                    api_key = primelan_conf[DataKey.Primelan.API_KEY],
                    use_https = primelan_conf[DataKey.Primelan.USE_HTTPS],
                )

            # Native present -> serial number is retrieved here, never asked.
            errors, placeholders = await _run_connection_tests(self._data, get_serial = True, hass = self.hass)
            if not errors:
                try:
                    await self.async_set_unique_id(self._data.serial_number)
                    self._abort_if_unique_id_configured()
                except BaseException:
                    self._drop_parked_native_client()
                    raise
                return self._create_entry_with_defaults()
            # Something failed (e.g. PrimeLAN): don't leave the Native link open.
            self._drop_parked_native_client()

        schema = vol.Schema(
            build_connection_schema(
                flow_data = self._data,
                prefill_secrets = True,
            )
        )

        return self.async_show_form(
            step_id = "connection",
            data_schema = schema,
            errors = errors,
            description_placeholders = placeholders,
        )

    # ------------------------------------------------------------------
    # Finish setup: create the entry with default options
    # ------------------------------------------------------------------
    # The first setup only collects the connection. Everything else (scan
    # intervals, alarm panel, roller shutters, the toggles) has sensible
    # defaults and is tuned afterwards from the integration's Options --
    # where the panel's scenario/partition names and shutter modules are
    # already loaded, so the forms there are far more useful than at setup.
    def _drop_parked_native_client(self) -> None:
        if self._data.native is not None and self._data.host:
            native_handoff.drop(self._data.host, self._data.native.port)

    def _create_entry_with_defaults(self):
        # Keep the previous form default of hiding unused areas.
        self._options.hide_unused_partitions = True
        # Connection-only setup skips the scan-interval form, but the integration
        # needs those intervals present to build its coordinators (zones and
        # partitions always; the PrimeLAN-only pollers when PrimeLAN is used).
        # Seed sensible defaults here; the user tunes them later in Options.
        native = self._data.use_native
        primelan = self._data.use_primelan
        self._options.zones_scan_interval = (
            ZONES_SCAN_INTERVAL_NATIVE_DEFAULT if native
            else ZONES_SCAN_INTERVAL_PRIMELAN_DEFAULT
        )
        self._options.partitions_scan_interval = (
            PARTITIONS_SCAN_INTERVAL_NATIVE_DEFAULT if native
            else PARTITIONS_SCAN_INTERVAL_PRIMELAN_DEFAULT
        )
        if primelan:
            # With both backends the live data comes from Native, so the
            # PrimeLAN-only diagnostics poll slower by default.
            diag_default = (
                PRIMELAN_SCAN_INTERVAL_BOTH_DEFAULT if native
                else SYSTEM_FAULTS_SCAN_INTERVAL_PRIMELAN_DEFAULT
            )
            self._options.gsm_scan_interval = (
                PRIMELAN_SCAN_INTERVAL_BOTH_DEFAULT if native
                else GSM_SCAN_INTERVAL_PRIMELAN_DEFAULT
            )
            self._options.system_faults_scan_interval = diag_default
            self._options.panel_log_events_scan_interval = (
                PRIMELAN_SCAN_INTERVAL_BOTH_DEFAULT if native
                else PANEL_LOG_EVENTS_SCAN_INTERVAL_PRIMELAN_DEFAULT
            )
            self._options.scenarios_scan_interval = SCENARIOS_SCAN_INTERVAL_PRIMELAN_DEFAULT
            self._options.panel_log_events_fetch_limit = PANEL_LOG_EVENTS_FETCH_LIMIT_DEFAULT
        assert self._data.serial_number is not None
        return self.async_create_entry(
            title = _prime_title(self._data),
            data = self._data.to_entry_data(),
            options = self._options.to_options_dict(),
            description = "plancia",
            description_placeholders = {"readme_url": PLANCIA_README_URL},
        )

    @staticmethod
    @callback
    def async_get_options_flow(
            config_entry: ConfigEntry,
    ) -> InimPrimeOptionsFlowHandler:
        return InimPrimeOptionsFlowHandler()



    # ==================================================================
    # Reconfigure flow
    # ==================================================================
    # Entry point invoked by HA when the user picks "Reconfigure" on an
    # existing entry. Mirrors the initial-setup flow above, minus the
    # serial_number step: the panel is already identified, so its serial
    # number is carried over from the existing entry and never re-asked
    # or re-fetched.
    # ------------------------------------------------------------------

    def _init_data_from_entry(self, entry: ConfigEntry) -> None:
        """Pre-fill self._data with the entry's current configuration."""
        data = get_entry_data(entry)
        self._data.serial_number = data["serial_number"]
        self._data.host = data["host"]

        native_conf = data.get("native")
        if native_conf:
            self._data.use_native = True
            self._data.native = NativeConfig(
                port = native_conf["port"],
                password = native_conf["password"],
                use_outer_frame = native_conf["use_outer_frame"],
                pin = native_conf["pin"],
                check_port_exposed = bool(native_conf.get("check_port_exposed", False)),
                port_check_server = native_conf.get("port_check_server"),
            )

        primelan_conf = data.get("primelan")
        if primelan_conf:
            self._data.use_primelan = True
            self._data.primelan = PrimelanConfig(
                api_key = primelan_conf["api_key"],
                use_https = primelan_conf["use_https"],
            )
        elif unused := data.get("primelan_unused"):
            self._data.primelan_unused = PrimelanConfig(
                api_key = unused["api_key"], use_https = unused["use_https"],
            )

    def _init_options_from_entry(self, entry: ConfigEntry) -> None:
        """Pre-fill self._options with the entry's current options."""
        options = get_entry_options(entry)
        scan_intervals = options["scan_intervals"]

        self._options.zones_scan_interval = scan_intervals.get("zones")
        self._options.partitions_scan_interval = scan_intervals.get("partitions")
        self._options.gsm_scan_interval = scan_intervals.get("gsm")
        self._options.system_faults_scan_interval = scan_intervals.get("system_faults")
        self._options.panel_log_events_scan_interval = scan_intervals.get("panel_log_events")
        self._options.outputs_scan_interval = scan_intervals.get("outputs")
        self._options.scenarios_scan_interval = scan_intervals.get("scenarios")
        self._options.line_resistances_scan_interval = scan_intervals.get("line_resistances")
        self._options.panel_log_events_fetch_limit = options.get("panel_log_events_fetch_limit")
        self._options.alarm_panel = options.get("alarm_panel")
        self._options.show_hidden_outputs = options.get("show_hidden_outputs")
        self._options.hide_unused_partitions = options.get("hide_unused_partitions")

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None):
        if get_entry_data(self._get_reconfigure_entry()).get("smartliving"):
            return await self.async_step_reconfigure_smartliving()
        # Populate self._data/self._options from the existing entry only
        # once (first time this flow instance reaches this step).
        if self._data.serial_number is None:
            reconfigure_entry = self._get_reconfigure_entry()
            self._init_data_from_entry(reconfigure_entry)
            self._init_options_from_entry(reconfigure_entry)
            self._update_migration_flags()
        return self.async_show_menu(
            step_id = "reconfigure",
            menu_options = await self._reconfigure_menu(),
        )

    async def async_step_smartliving_experimental(self, user_input: dict[str, Any] | None = None):
        """Models not tried on a real panel yet: say so before creating the entry."""
        if user_input is not None:
            return self.async_create_entry(**self._smartliving_entry, description = "plancia", description_placeholders = {"readme_url": PLANCIA_README_URL})
        return self.async_show_form(
            step_id = "smartliving_experimental",
            data_schema = vol.Schema({}),
            description_placeholders = {"model": self._smartliving_model},
        )

    async def async_step_reconfigure_smartliving(self, user_input: dict[str, Any] | None = None):
        """Same panel, new address, password or PIN."""
        entry = self._get_reconfigure_entry()
        data = get_entry_data(entry)
        current = data["smartliving"]
        is_g = current.get("board") == "G"
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {"error": ""}
        if user_input is not None:
            host = user_input[DataKey.HOST].strip()
            port = int(user_input[DataKey.Native.PORT])
            username = (user_input.get(DataKey.Native.USERNAME) or "").strip()
            password = (user_input.get(DataKey.Native.PASSWORD) or "").strip()
            pin = (user_input.get(DataKey.Native.PIN) or "").strip()
            encrypted = not is_g and bool(user_input.get(SMARTLIVING_ENCRYPTED))
            if is_g and not username:
                errors[DataKey.Native.USERNAME] = "smartliving_g_username_required"
            elif is_g and not password:
                errors[DataKey.Native.PASSWORD] = "smartliving_g_password_required"
            elif encrypted and not password:
                errors[DataKey.Native.PASSWORD] = "smartliving_si_encrypted_password_required"
            elif pin and not (pin.isdigit() and 4 <= len(pin) <= 6):
                errors[DataKey.Native.PIN] = "invalid_pin"
            else:
                client = SmartLivingClient(host = host, port = port, password = password or None, logger = _SMARTLIVING_LOG, username = username or None, encrypted = encrypted)
                try:
                    config = await client.read_configuration()
                except (SmartLivingError, OSError) as err:
                    errors["base"] = "smartliving_cannot_connect"
                    _LOGGER.warning("SmartLiving connection test on %s:%s failed: %s", host, port, err)
                    placeholders["error"] = f"\n\n{err}"
                finally:
                    await client.close()
                if not errors:
                    serial = config.info.serial or f"smartliving_{host}"
                    if serial != entry.unique_id:
                        return self.async_abort(reason = "smartliving_other_panel")
                    return self.async_update_reload_and_abort(
                        entry,
                        data = {
                            **data,
                            DataKey.HOST: host,
                            "smartliving": {
                                **current,
                                "port": port,
                                "encrypted": encrypted,
                                "username": username or None,
                                "password": password,
                                "pin": pin or None,
                            },
                        },
                    )
        values = user_input or {
            DataKey.HOST: data[DataKey.HOST],
            DataKey.Native.PORT: current["port"],
            DataKey.Native.USERNAME: current.get("username") or "",
            DataKey.Native.PASSWORD: current.get("password") or "",
            DataKey.Native.PIN: current.get("pin") or "",
            SMARTLIVING_ENCRYPTED: bool(current.get("encrypted")),
        }
        schema: dict = {
            vol.Required(DataKey.HOST, default = values.get(DataKey.HOST, "")): str,
            vol.Required(DataKey.Native.PORT, default = values.get(DataKey.Native.PORT, SMARTLIVING_DEFAULT_PORT)):
                vol.All(vol.Coerce(int), vol.Range(min = 1, max = 65535)),
        }
        if is_g:
            schema[vol.Required(DataKey.Native.USERNAME, description = {"suggested_value": values.get(DataKey.Native.USERNAME)})] = str
        schema[vol.Optional(DataKey.Native.PASSWORD, description = {"suggested_value": values.get(DataKey.Native.PASSWORD)})] = (
            TextSelector(TextSelectorConfig(type = TextSelectorType.PASSWORD)) if is_g else str
        )
        if not is_g:
            schema[vol.Required(SMARTLIVING_ENCRYPTED, default = bool(values.get(SMARTLIVING_ENCRYPTED)))] = bool
        schema[vol.Optional(DataKey.Native.PIN, description = {"suggested_value": values.get(DataKey.Native.PIN)})] = str
        return self.async_show_form(
            step_id = "reconfigure_smartliving", data_schema = vol.Schema(schema),
            errors = errors, description_placeholders = placeholders,
        )

    async def _reconfigure_menu(self) -> dict[str, str]:
        """The two modes: a full dot on the one in use, an empty one on the other."""
        from homeassistant.helpers.translation import async_get_translations
        entry_data = self._get_reconfigure_entry().data
        current = {
            (True, False): "reconfigure_native_only",
            (False, True): "reconfigure_primelan_only",
        }.get((bool(entry_data.get("native")), bool(entry_data.get("primelan"))))
        texts = await async_get_translations(
            self.hass, self.hass.config.language, "config", [DOMAIN],
        )
        menu: dict[str, str] = {}
        for step in ("reconfigure_native_only", "reconfigure_primelan_only"):
            label = texts.get(
                f"component.{DOMAIN}.config.step.reconfigure.menu_options.{step}", step,
            )
            menu[step] = f"{'●' if step == current else '○'} {label}"
        return menu

    async def async_step_reconfigure_native_only(self, user_input: dict[str, Any] | None = None):
        self._data.use_native = True
        self._data.use_primelan = False
        self._data.primelan_unused = self._data.primelan or self._data.primelan_unused
        self._data.primelan = None
        return await self.async_step_reconfigure_connection()

    async def async_step_reconfigure_primelan_only(self, user_input: dict[str, Any] | None = None):
        self._data.use_native = False
        self._data.use_primelan = True
        self._data.native = None
        # back to PrimeLAN: the key kept aside fills the form
        if self._data.primelan is None:
            self._data.primelan = self._data.primelan_unused
        return await self.async_step_reconfigure_connection()

    async def async_step_reconfigure_connection(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {"native_error": "", "primelan_error": "", "status": "", "port": "", "port_check": "", "max": ""}

        if user_input is not None:
            self._data.host = user_input[DataKey.HOST].strip()
            assert self._data.host is not None

            if self._data.use_native:

                previous_check_server = (
                    self._data.native.port_check_server if self._data.native else None
                )
                native_conf = user_input[DataKey.NATIVE]
                new_password = native_conf[DataKey.Native.PASSWORD] if native_conf.get(DataKey.Native.PASSWORD) is not None else self._data.native.password
                new_pin = None
                if native_conf.get(DataKey.Native.USE_CUSTOM_PIN):
                    new_pin = native_conf[DataKey.Native.PIN] if native_conf.get(DataKey.Native.PIN) is not None else self._data.native.pin

                self._data.native = NativeConfig(
                    port = native_conf[DataKey.Native.PORT],
                    password = new_password,
                    use_outer_frame = native_conf[DataKey.Native.USE_OUTER_FRAME],
                    pin = new_pin,
                    # the port check is an entry of Configure now
                    check_port_exposed = False,
                    port_check_server = previous_check_server,
                )

            if self._data.use_primelan:
                primelan_conf = user_input[DataKey.PRIMELAN]
                self._data.primelan = PrimelanConfig(
                    api_key = primelan_conf[DataKey.Primelan.API_KEY] if primelan_conf.get(DataKey.Primelan.API_KEY) is not None else self._data.primelan.api_key,
                    use_https = primelan_conf[DataKey.Primelan.USE_HTTPS],
                )

            # Reconfigure never touches the serial number, only the
            # connection itself is verified here. The running integration is
            # stopped first: the panel (and a PrimeLAN) serves one connection
            # at a time, and the test must not run beside the integration's own.
            entry = self._get_reconfigure_entry()
            was_loaded = entry.state is ConfigEntryState.LOADED
            if was_loaded:
                await self.hass.config_entries.async_unload(entry.entry_id)
            errors, placeholders = await _run_connection_tests(self._data, get_serial = False, hass = self.hass)
            if not errors:
                # saved: the entry is set up again with the new connection
                return self._finish_reconfigure(
                    port_check_passed = placeholders.get("port_check_outcome") == "closed",
                )
            if was_loaded:
                # the test failed: the integration goes back to what it had
                await self.hass.config_entries.async_setup(entry.entry_id)

        schema = vol.Schema(
            build_connection_schema(
                flow_data = self._data,
                ask_port_check = False,
            )
        )

        return self.async_show_form(
            step_id = "reconfigure_connection",
            data_schema = schema,
            errors = errors,
            description_placeholders = placeholders,
        )

    def _finish_reconfigure(self, port_check_passed: bool = False):
        """Save the new connection and reload; every other option is kept.

        Reconfigure is about the connection and the integration mode only (the
        rest is tuned from Options), so the stored options are left as they are
        and just adjusted to the mode: defaults for what a newly enabled backend
        needs, and no leftovers from a backend that is no longer used.
        """
        entry = self._get_reconfigure_entry()
        native = self._data.use_native
        primelan = self._data.use_primelan
        options = dict(entry.options)
        intervals = dict(options.get("scan_intervals") or {})
        # from PrimeLAN only to Native: the zones and areas still on the
        # PrimeLAN defaults (5 s) take the Native ones (0.5 s); a value the
        # user changed is kept
        if native and not entry.data.get("native"):
            for key, old_default, new_default in (
                ("zones", ZONES_SCAN_INTERVAL_PRIMELAN_DEFAULT, ZONES_SCAN_INTERVAL_NATIVE_DEFAULT),
                ("partitions", PARTITIONS_SCAN_INTERVAL_PRIMELAN_DEFAULT, PARTITIONS_SCAN_INTERVAL_NATIVE_DEFAULT),
            ):
                if intervals.get(key) == old_default:
                    intervals[key] = new_default
        intervals.setdefault("zones", (
            ZONES_SCAN_INTERVAL_NATIVE_DEFAULT if native
            else ZONES_SCAN_INTERVAL_PRIMELAN_DEFAULT
        ))
        intervals.setdefault("partitions", (
            PARTITIONS_SCAN_INTERVAL_NATIVE_DEFAULT if native
            else PARTITIONS_SCAN_INTERVAL_PRIMELAN_DEFAULT
        ))
        if primelan:
            both = PRIMELAN_SCAN_INTERVAL_BOTH_DEFAULT
            intervals.setdefault("gsm", both if native else GSM_SCAN_INTERVAL_PRIMELAN_DEFAULT)
            intervals.setdefault(
                "system_faults", both if native else SYSTEM_FAULTS_SCAN_INTERVAL_PRIMELAN_DEFAULT
            )
            intervals.setdefault(
                "panel_log_events",
                both if native else PANEL_LOG_EVENTS_SCAN_INTERVAL_PRIMELAN_DEFAULT,
            )
            intervals.setdefault("scenarios", SCENARIOS_SCAN_INTERVAL_PRIMELAN_DEFAULT)
            options.setdefault("panel_log_events_fetch_limit", PANEL_LOG_EVENTS_FETCH_LIMIT_DEFAULT)
        else:
            # without PrimeLAN only its own things go: Native (and SmartLiving) has
            # scenarios, faults and the event log too, and its alarm panel runs the
            # scenarios chosen for each command ("alarm_panel")
            intervals.pop("gsm", None)
            for key in ("realtime_push", "webhook_allow_remote"):
                options.pop(key, None)
            if not native:
                for key in ("system_faults", "panel_log_events", "scenarios"):
                    intervals.pop(key, None)
                options.pop("panel_log_events_fetch_limit", None)
        if not native:
            options.pop("alarm_panel_native", None)
            for key in ("native_cycle_pause", "native_cycle_pause_before",
                        "native_cycle_pause_after"):
                options.pop(key, None)
        options["scan_intervals"] = intervals

        assert self._data.serial_number is not None
        if not port_check_passed:
            return self.async_update_reload_and_abort(
                entry,
                title = _prime_title(self._data),
                data = self._data.to_entry_data(),
                options = options,
            )
        # same as above, with the port number in the closing message
        self.hass.config_entries.async_update_entry(
            entry,
            title = _prime_title(self._data),
            data = self._data.to_entry_data(),
            options = options,
        )
        self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_abort(
            reason = "reconfigure_successful_port_closed",
            description_placeholders = {"port": str(self._data.native.port)},
        )

