from datetime import datetime, timezone
from types import SimpleNamespace as S

from custom_components.inim_prime.helpers.zone_changes import last_switch


def _st(state, hour):
    return S(state = state, last_changed = datetime(2026, 12, 7, hour, tzinfo = timezone.utc))


def test_last_switch_skips_restarts():
    # newest first: closed since 10, with two restarts after it
    states = [_st("off", 20), _st("unavailable", 19), _st("off", 15), _st("unknown", 14), _st("off", 10), _st("on", 9)]
    assert last_switch(states) == (datetime(2026, 12, 7, 10, tzinfo = timezone.utc), "off")


def test_last_switch_no_change():
    assert last_switch([_st("off", 20), _st("unavailable", 19), _st("off", 15)]) == (None, "off")
    assert last_switch([]) == (None, None)
