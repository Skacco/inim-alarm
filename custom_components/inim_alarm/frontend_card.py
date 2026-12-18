"""Serve and register the inim-zone-gauge Lovelace card (no manual resource)."""
from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.core import HomeAssistant

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

CARD_FILE = Path(__file__).parent / "www" / "inim-zone-gauge.js"
CARD_URL = f"/{DOMAIN}/inim-zone-gauge.js"
_REGISTERED = f"{DOMAIN}_card_registered"


async def async_register_card(hass: HomeAssistant) -> None:
    """Once per Home Assistant run; best effort, never breaks the setup."""
    if hass.data.get(_REGISTERED) or "frontend" not in hass.config.components:
        return
    try:
        from homeassistant.components.frontend import add_extra_js_url
        from homeassistant.components.http import StaticPathConfig

        await hass.http.async_register_static_paths(
            [StaticPathConfig(CARD_URL, str(CARD_FILE), cache_headers = False)]
        )
        # the file's mtime busts the browser cache after an update
        version = int(CARD_FILE.stat().st_mtime)
        url = f"{CARD_URL}?v={version}"
        # As a Lovelace resource the browser asks for it every time it loads
        # the dashboards; an "extra JS" is listed only in the page it got at
        # start, so a page opened while Home Assistant was still starting had
        # no strategy ("Timeout waiting for strategy element"). The extra JS
        # stays for dashboards in YAML mode, where resources can't be added.
        if not await _async_register_resource(hass, url):
            add_extra_js_url(hass, url)
        hass.data[_REGISTERED] = True
    except Exception as err:  # noqa: BLE001 - the card is optional
        _LOGGER.debug("inim-zone-gauge card not registered: %s", err)


async def _async_register_resource(hass: HomeAssistant, url: str) -> bool:
    """Add (or update to this version) our Lovelace resource; False if not possible."""
    data = hass.data.get("lovelace")
    if data is None:
        return False
    resources = getattr(data, "resources", None)
    if resources is None and isinstance(data, dict):
        resources = data.get("resources")
    if resources is None or not hasattr(resources, "async_create_item"):
        return False            # resources in YAML: they can't be changed from here
    await resources.async_get_info()        # loads the stored resources
    for item in resources.async_items():
        if str(item.get("url", "")).split("?", 1)[0] == CARD_URL:
            if item.get("url") != url:
                await resources.async_update_item(item["id"], {"res_type": "module", "url": url})
            return True
    await resources.async_create_item({"res_type": "module", "url": url})
    _LOGGER.info("Lovelace resource %s added (card and dashboard strategies)", CARD_URL)
    return True
