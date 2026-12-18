"""When each zone last opened or closed, kept on disk.

Home Assistant's own last_changed restarts with Home Assistant, so after a
restart every zone would read "closed for 2 minutes". The time of the last real
change (closed ↔ open) is kept here instead, per config entry, and survives a
restart of Home Assistant or of its host.

The first time (no saved times yet) each zone's time is taken from the recorder:
the last switch between on and off in the history, skipping the unavailable /
unknown states a restart leaves behind.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from ..const import DOMAIN

_LOGGER = logging.getLogger(__name__)

_SAVE_DELAY = 10            # s: a few changes together are one write
_SEED_DAYS = 10             # how far back the recorder is searched (its default keep_days)
_SEED_LIMIT = 300           # rows per zone


class ZoneChanges:
    """{zone id: (when, "on"/"off")}: when the zone last changed and to what.

    The state is kept too, so a zone that changed while Home Assistant was off
    is seen at the first reading (its time is then that reading's).
    """

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._hass = hass
        self._store: Store[dict[str, list]] = Store(hass, 1, f"{DOMAIN}.zone_changes.{entry_id}")
        self._times: dict[str, list] = {}
        self._loaded = False

    async def async_load(self) -> None:
        if not self._loaded:
            self._times = await self._store.async_load() or {}
            self._loaded = True

    def get(self, zone_id: int) -> tuple[str | None, str | None] | None:
        """(when or None if unknown, state), or None if never recorded."""
        value = self._times.get(str(zone_id))
        return (value[0], value[1]) if value else None

    def set(self, zone_id: int, state: str, when: datetime | None) -> None:
        self._times[str(zone_id)] = [when.isoformat() if when else None, state]
        self._store.async_delay_save(lambda: dict(self._times), _SAVE_DELAY)


async def async_get_zone_changes(hass: HomeAssistant, entry_id: str) -> ZoneChanges:
    trackers: dict[str, ZoneChanges] = hass.data.setdefault(DOMAIN, {}).setdefault("zone_changes", {})
    tracker = trackers.get(entry_id)
    if tracker is None:
        tracker = trackers[entry_id] = ZoneChanges(hass, entry_id)
    await tracker.async_load()
    return tracker


def last_switch(states: list) -> tuple[datetime | None, str | None]:
    """The last on ↔ off change in a list of states, newest first: (when, to
    which state). When is None if the history has no change."""
    run = None              # the oldest state of the newest run of equal values
    for state in states:
        if state.state not in ("on", "off"):
            continue
        if run is not None and state.state != run.state:
            return run.last_changed, run.state
        run = state
    return None, run.state if run else None


async def async_seed_from_recorder(hass: HomeAssistant, entity_id: str) -> tuple[datetime | None, str | None]:
    if "recorder" not in hass.config.components:
        return None, None
    from homeassistant.components.recorder import get_instance, history

    start = dt_util.utcnow() - timedelta(days = _SEED_DAYS)
    try:
        recorded = await get_instance(hass).async_add_executor_job(
            lambda: history.state_changes_during_period(
                hass, start, None, entity_id,
                no_attributes = True, descending = True, limit = _SEED_LIMIT,
            )
        )
    except Exception:  # noqa: BLE001 - only a starting value
        _LOGGER.debug("Could not read the history of %s", entity_id, exc_info = True)
        return None, None
    return last_switch(recorded.get(entity_id, []))
