"""The alarm notifications say the time (the phone may get them late)."""
import asyncio
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from custom_components.inim_alarm import alarm_notify as an


def _run(event, *, old=None, new=None, who=None, fault=None):
    call = AsyncMock()
    hass = SimpleNamespace(
        data={},
        services=SimpleNamespace(has_service=lambda *_: True, async_call=call),
        states=SimpleNamespace(get=lambda _: None),
        config_entries=SimpleNamespace(async_get_entry=lambda _: SimpleNamespace(entry_id="01AAAAAAAAAAAA", options={})),
    )
    settings = {"sent": {}, "data": {"e1": {}}}
    entry = SimpleNamespace(entry_id="e1", title="Casa")
    with patch.object(an, "_settings", AsyncMock(return_value=settings)), \
         patch.object(an, "_who", AsyncMock(return_value=who)), \
         patch.object(an, "_phones", lambda _: {"notify.tel": [event]}), \
         patch.object(an, "_muted_until", lambda *_: None), \
         patch.object(an, "_camera", AsyncMock(return_value=None)), \
         patch("custom_components.inim_alarm.websocket.entities_for_entry", lambda *_: {"zones": []}), \
         patch.object(an.dt_util, "now", lambda: datetime(2026, 12, 25, 9, 5)):
        asyncio.run(an._on_fault(hass, entry, fault) if fault else an._on_alarm(hass, entry, old, new))
    data = call.call_args.args[2]
    return data["title"], data["message"]


def test_disarmed():
    assert _run("disarmed", old="armed_away", new="disarmed") == ("Allarme disinserito", "09:05")
    assert _run("disarmed", old="armed_away", new="disarmed", who="Anna") == ("Allarme disinserito", "09:05 · da Anna")


def test_armed():
    title, message = _run("armed", old="disarmed", new="armed_away", who="Anna")
    assert title == "Allarme inserito"
    assert message == f"09:05 · {an._MODES['armed_away']} · da Anna"


def test_alarm_and_fault():
    assert _run("triggered", old="armed_away", new="triggered")[1] == "09:05 · Allarme in corso"
    assert _run("faults", fault="Batteria scarica")[1] == "09:05 · Batteria scarica"
