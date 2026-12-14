"""Typed shapes for entry.data / entry.options as persisted to disk.

Pure data description -- no dependency on coordinators, gateway, or
anything else in this integration, so it's safe to import from any
module without risk of a circular import.
"""
from __future__ import annotations

from typing import TypedDict, NotRequired, cast

from homeassistant.config_entries import ConfigEntry


class NativeConfigData(TypedDict):
    port: int
    password: str
    use_outer_frame: bool
    pin: str | None
    check_port_exposed: NotRequired[bool]
    port_check_server: NotRequired[str]


class PrimelanConfigData(TypedDict):
    api_key: str
    use_https: bool


class SmartlivingConfigData(TypedDict):
    port: int
    password: str          # TCP password of the SmartLAN board, "" when off
    pin: str | None        # user code for the commands


class InimPrimeConfigData(TypedDict):
    """Shape of entry.data as actually stored on disk."""
    serial_number: str
    host: str
    native: NotRequired[NativeConfigData]
    primelan: NotRequired[PrimelanConfigData]
    smartliving: NotRequired[SmartlivingConfigData]


class ScanIntervalsData(TypedDict):
    zones: int
    partitions: int
    gsm: NotRequired[int]
    system_faults: NotRequired[int]
    panel_log_events: NotRequired[int]
    outputs: NotRequired[int]
    scenarios: NotRequired[int]
    line_resistances: NotRequired[int]


class InimPrimeOptionsData(TypedDict):
    scan_intervals: ScanIntervalsData
    alarm_panel: NotRequired[dict[str, int]]
    show_hidden_outputs: NotRequired[bool]
    hide_unused_partitions: NotRequired[bool]
    panel_log_events_fetch_limit: NotRequired[int]
    realtime_push: NotRequired[bool]
    webhook_id: NotRequired[str]
    webhook_allow_remote: NotRequired[bool]
    alarm_pin_panel: NotRequired[bool]
    alarm_pin: NotRequired[str]


def get_entry_data(entry: ConfigEntry) -> InimPrimeConfigData:
    return cast(InimPrimeConfigData, cast(object, entry.data))


def get_entry_options(entry: ConfigEntry) -> InimPrimeOptionsData:
    return cast(InimPrimeOptionsData, cast(object, entry.options))