from typing import Final

import inim.prime.native.const

DOMAIN: Final[str] = "inim_alarm"
# the domain before 2.0: its config entries are moved over at startup (migration.py)
OLD_DOMAIN: Final[str] = "inim_prime"


PANEL_LOG_EVENTS_FETCH_LIMIT_DEFAULT: Final[int] = 30
PANEL_LOG_EVENTS_FETCH_LIMIT_TRIGGER: Final[int] = 3
PANEL_LOG_EVENTS_FETCH_LIMIT_MIN: Final[int] = 10
PANEL_LOG_EVENTS_FETCH_LIMIT_MAX: Final[int] = 100

# After a failed reconnect, wait this long before the next attempt (seconds).
NATIVE_RECONNECT_MIN_INTERVAL = 1.0
# Once the panel has been unreachable for NATIVE_RECONNECT_FAST_WINDOW the
# outage is not a short drop: reconnect attempts slow down to this interval.
NATIVE_RECONNECT_FAST_WINDOW = 30.0
NATIVE_RECONNECT_SLOW_INTERVAL = 5.0
# A refused password is taken for sure only after this many new connections in
# a row closed without an answer, at least NATIVE_REFUSAL_SPACING seconds apart
NATIVE_REFUSALS_TO_CONFIRM = 3
NATIVE_REFUSAL_SPACING = 50.0
# A command issued while the panel is unreachable waits this long for the
# connection to come back before giving up (seconds).
NATIVE_COMMAND_RETRY_WINDOW = 15.0
# On a reload (options saved, Reconfigure) the Native connection is closed
# and opened again: the panel is given this long to release the old one.
NATIVE_REOPEN_DELAY = 1.0
# A new connection closed without an answer this soon after our own close is
# the panel still releasing the old one, not a refused password: retried.
NATIVE_REOPEN_GRACE = 30.0
# Same for PrimeLAN: a command whose connection cannot even be opened (the
# panel resets new connections for a few seconds during a drop) is retried
# for this long (seconds).
PRIMELAN_COMMAND_RETRY_WINDOW = 15.0
PRIMELAN_COMMAND_RETRY_INTERVAL = 1.0
# Entities keep their last state for this long when the panel stops answering,
# so a short drop does not flip everything to "unavailable" (seconds).
CONNECTION_GRACE_PERIOD = 30.0
# Inim panels were seen closing the local connection for ~10 s on a fixed
# wall-clock cadence of 2^32 microseconds (~71.6 min), at the same instant on
# unrelated installations. A capture showed the panel closing all its
# connections at that instant, its own link to the Inim servers included,
# and reopening them ~10 s later: it restarts its network side by itself.
# Only used to label the drop in the log.
PERIODIC_DROP_PERIOD = 4294.967296
PERIODIC_DROP_PHASE = 2147.483648
PERIODIC_DROP_TOLERANCE = 5.0
# The panel restarts its network at those instants only when a local
# connection is open then: with Native, the connection is closed shortly
# before each instant and reopened shortly after (seconds). Measured on two
# Prime panels: closing up to 3s ahead and reopening from 0.5s after was clean.
# Closed exactly this long before the instant, on any panel (clean cycles
# were seen closing 0.6-1.2s ahead).
NATIVE_CYCLE_PAUSE_BEFORE = 0.7
# Reopened this long after. Now and then the panel restarts its network right
# after the reopening wherever it is (drops seen starting 0.54s, 0.83s and
# 1.03s past the instant with 0.5s, 0.8s and 1.0s, about as often): a later
# reopening does not avoid it, so the shortest pause is kept.
NATIVE_CYCLE_PAUSE_AFTER = 0.5
# The connection is closed exactly the configured time before the instant,
# whatever the size of the installation. For that no new request is sent
# from a little earlier: the longest request measured on this panel, times
# this factor plus this margin (seconds), within these bounds.
NATIVE_CYCLE_PAUSE_LEAD_FACTOR = 1.2
NATIVE_CYCLE_PAUSE_LEAD_MARGIN = 0.1
NATIVE_CYCLE_PAUSE_LEAD_MIN = 0.2
NATIVE_CYCLE_PAUSE_LEAD_MAX = 3.0
# True: the connection is closed as soon as the request in flight has ended,
# so anywhere between the moment the requests stop and the configured time
# (the configured time is then the latest it can be closed at). False: it
# stays open and idle until the configured time and is closed exactly then.
NATIVE_CYCLE_PAUSE_CLOSE_WHEN_FREE = False
# The lead is taken from this share of the measured requests: a rare slow one
# does not lengthen every pause (it is waited for, and reported, when it
# happens to be running at the planned time).
NATIVE_CYCLE_PAUSE_LEAD_PERCENTILE = 0.98
# Used until enough requests have been measured.
NATIVE_CYCLE_PAUSE_LEAD_DEFAULT = 0.6
# Requests whose duration is remembered for the measure (a few minutes' worth).
NATIVE_REQUEST_DURATIONS_KEPT = 2000
# PrimeLAN requests whose duration is remembered for its pause's lead
# (they are fewer than Native's: a few every ten seconds).
PRIMELAN_REQUEST_DURATIONS_KEPT = 500
# Upper bound to a PrimeLAN command's expected duration (seconds): the
# client's own timeout is longer; before anything is measured, this.
PRIMELAN_EXPECTED_MAX = 10.0

# Native defaults
NATIVE_PORT_DEFAULT: Final[int] = inim.prime.native.const.Panel.DEFAULT_PORT
NATIVE_USE_OUTER_FRAME_DEFAULT: Final[bool] = False
NATIVE_PASSWORD_DEFAULT: Final[str] = inim.prime.native.const.Panel.DEFAULT_PASSWORD
# Optional check, in the connection form, that the Native port cannot be reached from the
# Internet. Off by default: it asks an external service to try the port on the
# public address this request comes from (any server running "echoip").
NATIVE_CHECK_PORT_EXPOSED_DEFAULT: Final[bool] = False
NATIVE_PORT_CHECK_SERVER_DEFAULT: Final[str] = "https://ifconfig.co"
NATIVE_USE_CUSTOM_PIN_DEFAULT: Final[bool] = False
NATIVE_PIN_MAX_CHARACTERS: Final[int] = inim.prime.native.const.Panel.MAX_PIN_CHARACTERS

# Primelan defaults
PRIMELAN_USE_HTTPS_DEFAULT: Final[bool] = True

# --- Defaults (custom per coordinator) ---
ZONES_SCAN_INTERVAL_NATIVE_DEFAULT: Final[int] = 500
PARTITIONS_SCAN_INTERVAL_NATIVE_DEFAULT: Final[int] = 500
# SmartLiving: zones and areas share the same reads; the board wants >= 0.5 s.
SMARTLIVING_SCAN_INTERVAL_DEFAULT: Final[int] = 1000
SMARTLIVING_DEFAULT_PORT: Final[int] = 5004

ZONES_SCAN_INTERVAL_PRIMELAN_DEFAULT: Final[int] = 5000
PARTITIONS_SCAN_INTERVAL_PRIMELAN_DEFAULT: Final[int] = 5000
GSM_SCAN_INTERVAL_PRIMELAN_DEFAULT: Final[int] = 30000
SYSTEM_FAULTS_SCAN_INTERVAL_PRIMELAN_DEFAULT: Final[int] = 15000
PANEL_LOG_EVENTS_SCAN_INTERVAL_PRIMELAN_DEFAULT: Final[int] = 15000

SCAN_INTERVAL_MIN: Final[int] = 1
# Scenarios, faults, event log and GSM: never faster than once a second (a
# value typed in seconds by mistake would flood the panel).
SCAN_INTERVAL_MIN_SLOW: Final[int] = 1000
SCAN_INTERVAL_MAX: Final[int] = 300000

STORAGE_KEY_LAST_PANEL_EVENT_LOGS = "last_panel_event_logs"
STORAGE_KEY_OUTPUT_LABELS = "primelan_output_labels"

INIM_PRIME_DEVICE_MANUFACTURER = "Inim"
INIM_PRIME_MODEL_ZONE = "Prime Zone"

# Outputs / scenarios
OUTPUTS_SCAN_INTERVAL_PRIMELAN_DEFAULT: Final[int] = 30000
OUTPUTS_SCAN_INTERVAL_NATIVE_DEFAULT: Final[int] = 500
SCENARIOS_SCAN_INTERVAL_PRIMELAN_DEFAULT: Final[int] = 10000
# When BOTH backends are configured, the live data comes from Native, so the
# PrimeLAN-only pollers (GSM, system faults, event log) can run much slower by
# default to cut PrimeLAN traffic. Scenarios stay faster (they drive the alarm
# panel). The user can still override any of these in the options.
PRIMELAN_SCAN_INTERVAL_BOTH_DEFAULT: Final[int] = 60000
TIMERS_SCAN_INTERVAL_DEFAULT: Final[int] = 10000

# Domotic-module description table (native memory): one 16-byte label per
# module, module 1 first. Used to auto-name the shutters ("TENDA SALA", ...).
# Found by decrypting a Prime/STUDIO "Moduli domotici" read.
MODULE_LABELS_ADDRESS: Final[int] = 335799424
MODULE_LABEL_SIZE: Final[int] = 16
MODULE_LABELS_COUNT: Final[int] = 30

# Thermostats (temperature sensors): command and label tables are in the
# inim-prime-native library (inim.prime.native.models.thermostats).
THERMOSTATS_SCAN_INTERVAL_DEFAULT: Final[int] = 30000

# Native scenarios, system status and event log: protocol constants in the
# inim-prime-native library (inim.prime.native.extras).
from inim.prime.native import extras as _native_extras  # noqa: E402

NATIVE_MASTER_PIN = _native_extras.MASTER_PIN
NATIVE_SCENARIOS_OPERATION = _native_extras.SCENARIOS_OPERATION
NATIVE_SCENARIOS_PARTITION_MASK = _native_extras.SCENARIOS_PARTITION_MASK
NATIVE_SCENARIOS_LENGTH = _native_extras.SCENARIOS_LENGTH
NATIVE_SCENARIOS_MASK_OFFSET = _native_extras.SCENARIOS_MASK_OFFSET
NATIVE_SCENARIOS_MASK_SIZE = _native_extras.SCENARIOS_MASK_SIZE
NATIVE_SCENARIO_PREPARE_OPERATION = _native_extras.SCENARIO_PREPARE_OPERATION
NATIVE_SCENARIO_PREPARE_LENGTH = _native_extras.SCENARIO_PREPARE_LENGTH
NATIVE_SCENARIO_ACTIVATE_OPERATION = _native_extras.SCENARIO_ACTIVATE_OPERATION
NATIVE_SCENARIO_ACTIVATE_LENGTH = _native_extras.SCENARIO_ACTIVATE_LENGTH
NATIVE_SCENARIO_PREPARE_LENGTH_PT = getattr(_native_extras, "SCENARIO_PREPARE_LENGTH_PT", 400)
NATIVE_SCENARIO_ACTIVATE_LENGTH_PT = getattr(_native_extras, "SCENARIO_ACTIVATE_LENGTH_PT", 401)
NATIVE_SYSTEM_STATUS_OPERATION = _native_extras.SYSTEM_STATUS_OPERATION
NATIVE_SYSTEM_STATUS_LENGTH = _native_extras.SYSTEM_STATUS_LENGTH
NATIVE_FAULTS_OFFSET = _native_extras.FAULTS_OFFSET
NATIVE_SUPPLY_VOLTAGE_OFFSET = _native_extras.SUPPLY_VOLTAGE_OFFSET
NATIVE_LOG_INFO_OPERATION = _native_extras.LOG_INFO_OPERATION
NATIVE_LOG_INFO_LENGTH = _native_extras.LOG_INFO_LENGTH
NATIVE_LOG_TABLES_OPERATION = _native_extras.LOG_TABLES_OPERATION
NATIVE_LOG_TABLES_LENGTH = _native_extras.LOG_TABLES_LENGTH
NATIVE_EVENT_TYPE_SIZE = _native_extras.EVENT_TYPE_SIZE
NATIVE_LABEL_POINTERS_ADDRESS = _native_extras.LABEL_POINTERS_ADDRESS
NATIVE_LABEL_POINTERS = _native_extras.LABEL_POINTERS
NATIVE_EVENT_OBJECT_KINDS = _native_extras.EVENT_OBJECT_KINDS

# Users not in the code table (e.g. 255) are commands without a user code:
# Home Assistant itself.
NATIVE_NO_USER_LABEL: Final[str] = "Home Assistant"
NATIVE_REMOTE_LABEL: Final[str] = "Da remoto"
SCENARIOS_SCAN_INTERVAL_NATIVE_DEFAULT: Final[int] = 2000
SYSTEM_FAULTS_SCAN_INTERVAL_NATIVE_DEFAULT: Final[int] = 10000
PANEL_LOG_EVENTS_SCAN_INTERVAL_NATIVE_DEFAULT: Final[int] = 10000

# shown at the end of the setup and of the options (dashboard reminder)
PLANCIA_README_URL: Final[str] = "https://github.com/Skacco/inim-alarm#pannello-allarme"

# Suspension of the connection on the user's request (e.g. while Prime/STUDIO
# programs or updates the panel): it ends by itself after the time chosen
# (minutes; see LINK_SUSPEND_DURATIONS for the choices).
LINK_SUSPEND_DEFAULT_MINUTES = 60
LINK_SUSPENDED_MESSAGE = "Collegamento con la centrale sospeso dall'utente"

# Bus peripherals: each kind has two status masks, one bit per peripheral.
# The index (0 or 1) of each, once tested on a panel; None = the entities
# are not created. Tested on a PR060 firmware 5 with its keypad 1: its cover
# opened set its bit in the second mask (0x10089DF6), the keypad taken off
# the bus in the first one (0x10089E3E).
PERIPHERAL_TAMPER_STATUS: int | None = 1
PERIPHERAL_MISSING_STATUS: int | None = 0
# every 5 minutes (seconds)
PERIPHERALS_SCAN_INTERVAL = 300
