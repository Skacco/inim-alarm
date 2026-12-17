"""Reconfigure (e.g. to type the Native password again) keeps the alarm panel's scenarios.

Native only builds the hybrid panel from "alarm_panel" (a scenario per command) and
"alarm_panel_native": reconfigure used to drop "alarm_panel" as PrimeLAN-only, leaving
the panel with the area-only commands (Prime120 4.07: only "Vacanza" left).
"""
from types import SimpleNamespace
from unittest.mock import MagicMock

from custom_components.inim_prime.flow.config_flow import InimPrimeConfigFlow
from custom_components.inim_prime.flow.models import ConfigData


def _finish(options: dict, *, native: bool, primelan: bool) -> dict:
    flow = InimPrimeConfigFlow()
    flow._data = ConfigData(serial_number = "1", host = "192.0.2.10", use_native = native, use_primelan = primelan)
    entry = SimpleNamespace(options = options)
    flow._get_reconfigure_entry = lambda: entry
    saved = {}

    def update(_entry, **kwargs):
        saved.update(kwargs["options"])
        return {"type": "abort"}

    flow.async_update_reload_and_abort = update
    flow.hass = MagicMock()
    flow._finish_reconfigure()
    return saved


OPTIONS = {
    "alarm_panel": {"disarm": 0, "arm_away": 1, "arm_home": 2, "arm_night": 3},
    "alarm_panel_native": {"arm_vacation": {"total": [0, 1]}},
    "panel_log_events_fetch_limit": 40,
    "realtime_push": True,
    "scan_intervals": {"zones": 500, "partitions": 500, "scenarios": 2000,
                       "system_faults": 5000, "panel_log_events": 5000, "gsm": 60000},
}


def test_native_only_keeps_scenarios_and_native_intervals():
    after = _finish(dict(OPTIONS), native = True, primelan = False)
    assert after["alarm_panel"] == OPTIONS["alarm_panel"]
    assert after["alarm_panel_native"] == OPTIONS["alarm_panel_native"]
    assert after["panel_log_events_fetch_limit"] == 40
    assert "realtime_push" not in after                      # PrimeLAN push only
    intervals = after["scan_intervals"]
    assert "gsm" not in intervals                            # PrimeLAN only
    assert {"scenarios", "system_faults", "panel_log_events"} <= set(intervals)


def test_primelan_only_drops_the_native_settings():
    after = _finish(dict(OPTIONS), native = False, primelan = True)
    assert after["alarm_panel"] == OPTIONS["alarm_panel"]
    assert "alarm_panel_native" not in after
