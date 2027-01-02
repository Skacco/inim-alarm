"""Sidebar entries, both optional (integration options, General parameters).

* "Allarme" (url /inim-alarm, on by default): our own panel,
  www/inim-alarm-panel.js, registered as a custom panel. One page for all the
  panels (config entries), which it lets choose; an entry can ask for a page of
  its own instead (url /inim-alarm-<end of the entry id>, option "separate").
* "Allarme (plancia)" (url /inim-alarm-plancia, off by default): a Lovelace dashboard
  whose default content is the ``custom:inim-alarm`` strategy. It behaves like
  a dashboard made by the user in storage mode: "Take control" and edits are
  saved (in .storage/lovelace.inim_alarm), so a customised dashboard survives
  restarts.

An entry is shown when at least one loaded config entry wants it. Both are
best effort: the dashboard uses Lovelace internals that Home Assistant may
change, so a failure is logged at debug level and the setup goes on.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .flow.const import OptionsKey

_LOGGER = logging.getLogger(__name__)

DASHBOARD_URL_PATH = "inim-alarm-plancia"
DASHBOARD_TITLE = {"it": "Allarme (plancia)", "en": "Alarm (dashboard)"}
DASHBOARD_ICON = "mdi:view-dashboard-variant"
DASHBOARD_STORAGE_ID = "inim_alarm"
DEFAULT_DASHBOARD = {"strategy": {"type": "custom:inim-alarm"}}

PANEL_URL_PATH = "inim-alarm"
PANEL_TITLE = {"it": "Allarme", "en": "Alarm"}
PANEL_ICON = "mdi:shield-home"
# shown instead when something needs a look: alarm memories, faults, tampered terminals
PANEL_ICON_ALERT = "mdi:shield-alert"
_TAMPER_STATES = ("corto", "taglio", "sabotaggio")
PANEL_ELEMENT = "inim-alarm-panel"
PANEL_FILE = Path(__file__).parent / "www" / "inim-alarm-panel.js"
PANEL_URL = f"/{DOMAIN}/inim-alarm-panel.js"
LOADER_FILE = Path(__file__).parent / "www" / "inim-alarm-loader.js"
LOADER_URL = f"/{DOMAIN}/inim-alarm-loader.js"
VERSION_URL = f"/{DOMAIN}/panel_version"

_STATE = f"{DOMAIN}_sidebar"


def _title(hass: HomeAssistant, titles: dict[str, str]) -> str:
    return titles["it" if str(hass.config.language or "").lower().startswith("it") else "en"]


def is_separate(entry) -> bool:
    """The entry has a sidebar page of its own."""
    return bool(entry.options.get(OptionsKey.SIDEBAR_SEPARATE)) and _has_panel(entry)


def panel_path(entry) -> str:
    """Url path of the sidebar page that shows this entry."""
    return f"{PANEL_URL_PATH}-{entry.entry_id[-8:].lower()}" if is_separate(entry) else PANEL_URL_PATH


def _has_panel(entry) -> bool:
    return entry.options.get(OptionsKey.SIDEBAR_PANEL, True) is not False


def _own_title(entry) -> str:
    return str(entry.options.get(OptionsKey.SIDEBAR_TITLE) or "").strip()


def _sharing(hass: HomeAssistant, path: str) -> list:
    """The entries shown by the page at this path."""
    return [e for e in hass.config_entries.async_entries(DOMAIN) if panel_path(e) == path]


def _panel_title(hass: HomeAssistant, path: str) -> str:
    """The name chosen in the options (the first entry that has one), else the
    entry's own for a page of its own and "Allarme" for the common one."""
    entries = _sharing(hass, path)
    title = next((name for e in entries if (name := _own_title(e))), "")
    if not title and path != PANEL_URL_PATH and entries:
        title = entries[0].title
    return title or _title(hass, PANEL_TITLE)


def _admin_only(hass: HomeAssistant, path: str) -> bool:
    """The page for administrators only, if an entry it shows asks for it."""
    return any(e.options.get(OptionsKey.SIDEBAR_ADMIN_ONLY) for e in _sharing(hass, path))


def _active(entry, unloading: str | None = None) -> bool:
    # an entry updates the sidebar at the end of its own setup, still "in progress"
    return entry.entry_id != unloading and entry.state in (
        ConfigEntryState.LOADED, ConfigEntryState.SETUP_IN_PROGRESS)


def _wanted(hass: HomeAssistant, unloading: str | None) -> tuple[set[str], bool]:
    """(paths of the pages, dashboard) wanted by at least one loaded entry."""
    active = [e for e in hass.config_entries.async_entries(DOMAIN) if _active(e, unloading)]
    return (
        {panel_path(e) for e in active if _has_panel(e)},
        any(e.options.get(OptionsKey.SIDEBAR_DASHBOARD, False) for e in active),
    )


async def async_update_sidebar(hass: HomeAssistant, unloading: str | None = None) -> None:
    """Add or remove the sidebar entries to match the options."""
    if "frontend" not in hass.config.components:
        return
    state = hass.data.setdefault(_STATE, {"pages": {}, "dashboard": False, "static": False})
    want_pages, want_dashboard = _wanted(hass, unloading)
    if not state["static"]:
        # the panel's script also holds the dashboard card (custom:inim-alarm-card):
        # served even with the sidebar panel turned off
        hass.http.register_view(_PanelScriptView())
        hass.http.register_view(_LoaderView())
        hass.http.register_view(_VersionView())
        state["static"] = True
    try:
        pages = state["pages"]
        for path in set(pages) - want_pages:
            _remove_panel(hass, path)
            if unsub := pages.pop(path).get("unsub"):
                unsub()
        for path in sorted(want_pages):
            page = pages.setdefault(path, {})
            # also when it is already there: the options (name, administrators
            # only) may have changed
            _register_page(hass, path, page.setdefault("icon", PANEL_ICON))
            _track_icon(hass, path, page)
    except Exception as err:  # noqa: BLE001 - optional
        _LOGGER.debug("Sidebar panel not updated: %r", err)
    try:
        if want_dashboard and not state["dashboard"]:
            state["dashboard"] = _register_dashboard(hass)
        elif not want_dashboard and state["dashboard"]:
            _remove_dashboard(hass)
            state["dashboard"] = False
    except Exception as err:  # noqa: BLE001 - optional
        _LOGGER.debug("Sidebar dashboard not updated: %r", err)


def _remove_panel(hass: HomeAssistant, url_path: str) -> None:
    from homeassistant.components import frontend

    frontend.async_remove_panel(hass, url_path, warn_if_unknown = False)


def _register_dashboard(hass: HomeAssistant) -> bool:
    from homeassistant.components import frontend
    from homeassistant.components.lovelace.const import LOVELACE_DATA
    from homeassistant.components.lovelace.dashboard import LovelaceStorage

    data = hass.data.get(LOVELACE_DATA)
    if data is None:
        return False
    if DASHBOARD_URL_PATH in data.dashboards or frontend.async_panel_exists(hass, DASHBOARD_URL_PATH):
        # the user already has a dashboard at this address: keep it
        _LOGGER.debug("Dashboard /%s already exists, not replaced", DASHBOARD_URL_PATH)
        return False

    class InimDashboard(LovelaceStorage):
        """Storage dashboard whose content defaults to our strategy."""

        async def _load(self) -> dict[str, Any]:
            data = await self._store.async_load()
            self._data = data if data and data.get("config") else {"config": dict(DEFAULT_DASHBOARD)}
            return self._data

        async def async_delete(self) -> None:
            # "delete" brings the generated dashboard back
            await self._store.async_remove()
            self._data = None
            self._json_config = None
            self._config_updated()

    title = _title(hass, DASHBOARD_TITLE)
    data.dashboards[DASHBOARD_URL_PATH] = InimDashboard(
        hass,
        {
            "id": DASHBOARD_STORAGE_ID,
            "url_path": DASHBOARD_URL_PATH,
            "title": title,
            "icon": DASHBOARD_ICON,
            "show_in_sidebar": True,
            "require_admin": False,
        },
    )
    frontend.async_register_built_in_panel(
        hass,
        "lovelace",
        sidebar_title = title,
        sidebar_icon = DASHBOARD_ICON,
        frontend_url_path = DASHBOARD_URL_PATH,
        config = {"mode": "storage"},
        require_admin = False,
    )
    return True


def _remove_dashboard(hass: HomeAssistant) -> None:
    from homeassistant.components.lovelace.const import LOVELACE_DATA

    _remove_panel(hass, DASHBOARD_URL_PATH)
    data = hass.data.get(LOVELACE_DATA)
    if data is not None:
        data.dashboards.pop(DASHBOARD_URL_PATH, None)


class _PanelScriptView(HomeAssistantView):
    """The panel's script, revalidated by the browser at every load ("no-cache",
    304 when unchanged): an updated panel shows up with a page reload."""

    url = PANEL_URL
    name = f"{DOMAIN}:panel_script"
    requires_auth = False

    async def get(self, request: web.Request) -> web.FileResponse:
        return web.FileResponse(PANEL_FILE, headers = {"Cache-Control": "no-cache"})


class _LoaderView(HomeAssistantView):
    """The panel's loader (see www/inim-alarm-loader.js): it loads the script's current version."""

    url = LOADER_URL
    name = f"{DOMAIN}:panel_loader"
    requires_auth = False

    async def get(self, request: web.Request) -> web.FileResponse:
        return web.FileResponse(LOADER_FILE, headers = {"Cache-Control": "no-cache"})


class _VersionView(HomeAssistantView):
    """The script's version now (its file's time): asked at every load, never kept."""

    url = VERSION_URL
    name = f"{DOMAIN}:panel_version"
    requires_auth = False

    async def get(self, request: web.Request) -> web.Response:
        try:
            from homeassistant.helpers.http import KEY_HASS
            hass = request.app[KEY_HASS]
        except (ImportError, KeyError):
            hass = request.app["hass"]
        version = await hass.async_add_executor_job(lambda: int(PANEL_FILE.stat().st_mtime))
        return web.Response(text = str(version), headers = {"Cache-Control": "no-store, max-age=0"})


def _register_page(hass: HomeAssistant, path: str, icon: str) -> None:
    from homeassistant.components import frontend

    # the loader, which loads the script's current version: no restart after an update
    version = int(LOADER_FILE.stat().st_mtime)
    own = next((e.entry_id for e in _sharing(hass, path) if is_separate(e)), None)
    frontend.async_register_built_in_panel(
        hass,
        "custom",
        sidebar_title = _panel_title(hass, path),
        sidebar_icon = icon,
        frontend_url_path = path,
        require_admin = _admin_only(hass, path),
        config = {
            "_panel_custom": {
                "name": PANEL_ELEMENT,
                "module_url": f"{LOADER_URL}?v={version}",
                "embed_iframe": False,
                "trust_external": False,
            },
            # the only panel this page shows; None: all those without a page of their own
            "entry_id": own,
        },
        update = frontend.async_panel_exists(hass, path),
    )


def _watched(hass: HomeAssistant, path: str) -> dict[str, list[str]]:
    """Entities that decide the sidebar icon, by kind."""
    from .websocket import entities_for_entry

    out: dict[str, list[str]] = {"count": [], "on": [], "terminal": []}
    for entry in _sharing(hass, path):
        if not _active(entry):
            continue
        roles = entities_for_entry(hass, entry)
        panel = roles["panel"]
        out["count"] += [panel[k] for k in ("zone_alarm_memories", "partition_alarm_memories") if k in panel]
        out["on"] += roles["faults"] + [panel[k] for k in ("tamper_memory",) if k in panel]
        out["terminal"] += [t["resistance"] for t in roles["terminals"]]
    return out


def _needs_attention(hass: HomeAssistant, watched: dict[str, list[str]]) -> bool:
    def num(entity_id: str) -> float:
        try:
            return float(hass.states.get(entity_id).state)
        except (AttributeError, TypeError, ValueError):
            return 0.0

    if any(num(e) > 0 for e in watched["count"]):
        return True
    if any((st := hass.states.get(e)) is not None and st.state == "on" for e in watched["on"]):
        return True
    for entity_id in watched["terminal"]:
        st = hass.states.get(entity_id)
        if st is not None and (
            st.attributes.get("stato") in _TAMPER_STATES or st.attributes.get("stato_zona_2") in _TAMPER_STATES
        ):
            return True
    return False


def _track_icon(hass: HomeAssistant, path: str, page: dict) -> None:
    """Swap the sidebar icon (shield / shield with "!") as things need a look."""
    from homeassistant.core import callback
    from homeassistant.helpers.event import async_track_state_change_event

    if page.get("unsub"):
        page.pop("unsub")()
    watched = _watched(hass, path)
    ids = [e for kind in watched.values() for e in kind]

    @callback
    def _refresh(_event=None) -> None:
        icon = PANEL_ICON_ALERT if _needs_attention(hass, watched) else PANEL_ICON
        if icon != page.get("icon"):
            page["icon"] = icon
            _register_page(hass, path, icon)

    if ids:
        page["unsub"] = async_track_state_change_event(hass, ids, _refresh)
    _refresh()
