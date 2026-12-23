"""Reconfigure (e.g. to type the Native password again) keeps the alarm panel's scenarios.

Native only builds the hybrid panel from "alarm_panel" (a scenario per command) and
"alarm_panel_native": reconfigure used to drop "alarm_panel" as PrimeLAN-only, leaving
the panel with the area-only commands (Prime120 4.07: only "Vacanza" left).
"""
from types import SimpleNamespace
from unittest.mock import MagicMock

from custom_components.inim_alarm.flow.config_flow import InimPrimeConfigFlow
from custom_components.inim_alarm.flow.models import ConfigData


def _finish(options: dict, *, native: bool, primelan: bool) -> dict:
    flow = InimPrimeConfigFlow()
    flow._data = ConfigData(serial_number = "1", host = "192.0.2.10", use_native = native, use_primelan = primelan)
    entry = SimpleNamespace(options = options, data = {"native": {"port": 6004}})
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


def test_saved_output_no_longer_offered_stays_in_the_form():
    """An output saved for a command but no longer offered (outputs user changed)
    stays selectable, so the form accepts its own values and can be saved."""
    from custom_components.inim_alarm.flow.const import OptionsKey
    from custom_components.inim_alarm.flow.schemas import build_alarm_partitions_schema

    fields = build_alarm_partitions_schema(
        "arm_vacation", {"total": [0], "outputs": [31, 42]}, [(0, "Vol. Terra")], [(31, "CHIUSURA CASA")],
    )
    selector = next(v for k, v in fields.items() if str(k) == OptionsKey.AlarmPanel.NATIVE_OUTPUT)
    values = [o["value"] for o in selector.config["options"]]
    assert values == ["31", "42"]
    assert selector(["31", "42"]) == ["31", "42"]
