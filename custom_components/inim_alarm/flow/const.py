from typing import Final


class DataKey:
    SERIAL_NUMBER: Final = "serial_number"
    HOST: Final = "host"
    NATIVE: Final = "native"
    PRIMELAN: Final = "primelan"

    class Native:
        PORT: Final = "port"
        USE_OUTER_FRAME: Final = "use_outer_frame"
        USERNAME: Final = "username"          # SmartLAN/G only
        PASSWORD: Final = "password"
        USE_CUSTOM_PIN: Final = "use_custom_pin"
        PIN: Final = "pin"
        CHECK_PORT_EXPOSED: Final = "check_port_exposed"
        PORT_CHECK_SERVER: Final = "port_check_server"

    class Primelan:
        API_KEY: Final = "api_key"
        USE_HTTPS: Final = "use_https"

class OptionsKey:
    PANEL_LOG_EVENTS_FETCH_LIMIT: Final = "panel_log_events_fetch_limit"
    SHOW_HIDDEN_OUTPUTS: Final = "show_hidden_outputs"
    OUTPUT_USER: Final = "output_user"
    HIDE_UNUSED_PARTITIONS: Final = "hide_unused_partitions"
    SCAN_INTERVALS: Final = "scan_intervals"
    ALARM_PANEL: Final = "alarm_panel"        # scenario mapping (PrimeLAN)
    ALARM_PANEL_TYPE: Final = "alarm_panel_type"    # "scenari" | "aree"
    ALARM_PANEL_NATIVE: Final = "alarm_panel_native"  # per-arm partition sets
    REALTIME_PUSH: Final = "realtime_push"    # opt-in local webhook push
    WEBHOOK_ID: Final = "webhook_id"          # generated secret / bearer token
    WEBHOOK_ALLOW_REMOTE: Final = "webhook_allow_remote"  # accept non-local hits
    ALARM_PIN_PANEL: Final = "alarm_pin_panel"  # extra PIN-protected alarm entity
    ALARM_PIN: Final = "alarm_pin"            # PIN required to disarm that entity
    SIDEBAR_PANEL: Final = "sidebar_panel"          # "Allarme" panel in the sidebar (default on)
    SIDEBAR_DASHBOARD: Final = "sidebar_dashboard"  # generated Lovelace dashboard in the sidebar (default off)
    SIDEBAR_SEPARATE: Final = "sidebar_separate"   # a sidebar page of its own, with several panels (default off)
    SIDEBAR_TITLE: Final = "sidebar_title"          # name of the panel in the sidebar (default "Allarme")
    SIDEBAR_ADMIN_ONLY: Final = "sidebar_admin_only"  # panel shown to administrators only (default off)
    # former options of the cycle pause, only removed from old entries now
    NATIVE_CYCLE_PAUSE: Final = "native_cycle_pause"
    NATIVE_CYCLE_PAUSE_BEFORE: Final = "native_cycle_pause_before"   # seconds
    NATIVE_CYCLE_PAUSE_AFTER: Final = "native_cycle_pause_after"     # seconds

    class AlarmPanel:
        """Scenario id activated by each alarm panel command (PrimeLAN)."""
        DISARM: Final[str] = "disarm"
        ARM_AWAY: Final[str] = "arm_away"
        ARM_HOME: Final[str] = "arm_home"
        ARM_NIGHT: Final[str] = "arm_night"
        ARM_VACATION: Final[str] = "arm_vacation"
        ARM_CUSTOM_BYPASS: Final[str] = "arm_custom_bypass"

        ALL: Final[tuple[str, ...]] = (
            DISARM, ARM_AWAY, ARM_HOME, ARM_NIGHT, ARM_VACATION, ARM_CUSTOM_BYPASS,
        )
        # Arm commands offered by the Native (partition-based) panel: each maps
        # to per-mode sets of partitions (disarm = all partitions off).
        NATIVE_ARMS: Final[tuple[str, ...]] = (
            ARM_AWAY, ARM_HOME, ARM_NIGHT, ARM_VACATION,
        )
        # Arming modes a partition can be set to for a command. Not listed in any
        # mode -> that partition stays disarmed for that command.
        NATIVE_MODES: Final[tuple[str, ...]] = ("total", "stay", "instant")
        # Pseudo-mode holding the outputs a command also activates (the panel
        # self-releases monostable outputs). Disarm can trigger outputs too.
        NATIVE_OUTPUT: Final[str] = "outputs"
        NATIVE_OUTPUT_COMMANDS: Final[tuple[str, ...]] = (
            DISARM, ARM_AWAY, ARM_HOME, ARM_NIGHT, ARM_VACATION,
        )
        # Per-command field (hybrid, both backends): a scenario id. When set, the
        # command runs that scenario; when empty, it arms its partitions.
        SCENARIO_FIELD: Final[str] = "scenario"
        # Per-partition single-select value meaning "leave this partition off".
        NATIVE_MODE_OFF: Final[str] = "disarmed"

    class PanelType:
        SCENARI: Final[str] = "scenari"
        AREE: Final[str] = "aree"

    class ScanIntervals:
        ZONES: Final[str] = "zones"
        PARTITIONS: Final[str] = "partitions"
        GSM: Final[str] = "gsm"
        SYSTEM_FAULTS: Final[str] = "system_faults"
        PANEL_LOG_EVENTS: Final[str] = "panel_log_events"
        OUTPUTS: Final[str] = "outputs"
        SCENARIOS: Final[str] = "scenarios"
        LINE_RESISTANCES: Final[str] = "line_resistances"


