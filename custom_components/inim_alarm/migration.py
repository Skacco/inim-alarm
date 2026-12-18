"""Moving over from the domain this integration had before 1.7 (inim_prime).

Home Assistant only loads an integration that has config entries, so after the
update nothing would start this code by itself: the move is started by hand,
from "Add integration → Inim Alarm" (config flow, step "migrate"). For each old
entry it:

1. unloads it (when the old folder is still there and loaded it);
2. adds a new entry with the same title, data, options and unique id, disabled
   for the moment so it is not set up yet;
3. moves the devices (same device id: automations by device keep working) and
   the entities (same entity id, history, names, areas) to the new entry;
4. copies the files the old domain kept in .storage (favorites, floor plans,
   zone changes, ...), with the old entry id replaced by the new one;
5. removes the old entry and enables the new one, which then starts.

Last, a repair asks to delete custom_components/inim_prime and restart.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from homeassistant.config_entries import ConfigEntry, ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN, OLD_DOMAIN

_LOGGER = logging.getLogger(__name__)

# .storage files of the old domain: "inim_prime.<name>" and "inim_prime_<serial>_<name>",
# plus the sidebar dashboard ("lovelace.inim_prime", see sidebar.py)
_STORE_PREFIXES = (f"{OLD_DOMAIN}.", f"{OLD_DOMAIN}_", f"lovelace.{OLD_DOMAIN}")
# names inside them that changed: the dashboard strategy
_TEXT_RENAMES = {"custom:inim-prime": "custom:inim-alarm"}
# alarm snapshots under www/ (alarm_notify.py)
_OLD_SHOTS, _NEW_SHOTS = "inim_prime_alarm", "inim_alarm"

ISSUE_OLD_FOLDER = "old_folder"
ISSUE_MIGRATE = "migrate_from_old_domain"


@callback
def old_entries(hass: HomeAssistant) -> list[ConfigEntry]:
    """The config entries still under the old domain."""
    return hass.config_entries.async_entries(OLD_DOMAIN)


def _old_folder(hass: HomeAssistant) -> Path:
    return Path(hass.config.path("custom_components", OLD_DOMAIN))


def _copy_stores(storage: Path, ids: dict[str, str]) -> list[str]:
    """Copy the old domain's .storage files under the new name (executor)."""
    copied = []
    if not storage.is_dir():
        return copied
    for path in sorted(storage.iterdir()):
        name = path.name
        if not path.is_file() or not name.startswith(_STORE_PREFIXES):
            continue
        new_name = name.replace(OLD_DOMAIN, DOMAIN, 1)
        for old_id, new_id in ids.items():
            new_name = new_name.replace(old_id, new_id)
        target = storage / new_name
        if target.exists():
            continue                    # already there: never overwritten
        text = path.read_text(encoding = "utf-8")
        for old_id, new_id in {**ids, **_TEXT_RENAMES}.items():
            text = text.replace(old_id, new_id)
        try:
            content = json.loads(text)
        except ValueError:
            continue
        if isinstance(content, dict) and isinstance(content.get("key"), str):
            content["key"] = new_name
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(content), encoding = "utf-8")
        os.replace(tmp, target)
        copied.append(new_name)
    return copied


def _move_shots(www: Path) -> None:
    """The alarm snapshots folder under its new name (executor)."""
    old, new = www / _OLD_SHOTS, www / _NEW_SHOTS
    if old.is_dir() and not new.exists():
        os.replace(old, new)


async def async_migrate(hass: HomeAssistant) -> list[ConfigEntry]:
    """Move every old entry over. Returns the new entries."""
    olds = old_entries(hass)
    if not olds:
        return []
    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    moved: list[tuple[ConfigEntry, ConfigEntry]] = []

    for old in olds:
        if old.state is ConfigEntryState.LOADED:
            await hass.config_entries.async_unload(old.entry_id)
        existing = next((e for e in hass.config_entries.async_entries(DOMAIN)
                         if old.unique_id and e.unique_id == old.unique_id), None)
        if existing is not None:
            _LOGGER.warning("%s: %s is already configured, old entry left as it is", DOMAIN, old.title)
            continue
        new = ConfigEntry(
            data = dict(old.data),
            disabled_by = ConfigEntryDisabler.USER,      # not set up until moved
            discovery_keys = old.discovery_keys,
            domain = DOMAIN,
            minor_version = old.minor_version,
            options = dict(old.options),
            pref_disable_new_entities = old.pref_disable_new_entities,
            pref_disable_polling = old.pref_disable_polling,
            source = old.source,
            subentries_data = None,
            title = old.title,
            unique_id = old.unique_id,
            version = old.version,
        )
        await hass.config_entries.async_add(new)

        # entities first: a device moved to another entry takes away the entities
        # still on the old one. Same entity ids, then same device ids.
        for entity in er.async_entries_for_config_entry(ent_reg, old.entry_id):
            ent_reg.async_update_entity_platform(
                entity.entity_id, DOMAIN, new_config_entry_id = new.entry_id,
            )
        for device in dr.async_entries_for_config_entry(dev_reg, old.entry_id):
            identifiers = {(DOMAIN if d == OLD_DOMAIN else d, v) for d, v in device.identifiers}
            dev_reg.async_update_device(
                device.id,
                new_config_entry_id = new.entry_id,
                new_identifiers = identifiers,
            )
        moved.append((old, new))

    if not moved:
        return []
    ids = {old.entry_id: new.entry_id for old, new in moved}
    copied = await hass.async_add_executor_job(_copy_stores, Path(hass.config.path(".storage")), ids)
    await hass.async_add_executor_job(_move_shots, Path(hass.config.path("www")))
    _LOGGER.info("%s: moved %d entries from %s, stores %s", DOMAIN, len(moved), OLD_DOMAIN, copied)

    for old, new in moved:
        await hass.config_entries.async_remove(old.entry_id)
        await hass.config_entries.async_set_disabled_by(new.entry_id, None)

    ir.async_delete_issue(hass, DOMAIN, ISSUE_MIGRATE)
    await async_check_old_folder(hass)
    return [new for _old, new in moved]


async def async_check_old_folder(hass: HomeAssistant) -> None:
    """A repair while custom_components/inim_prime is still there."""
    exists = await hass.async_add_executor_job(_old_folder(hass).is_dir)
    if exists:
        ir.async_create_issue(
            hass, DOMAIN, ISSUE_OLD_FOLDER, is_fixable = False,
            severity = ir.IssueSeverity.WARNING, translation_key = ISSUE_OLD_FOLDER,
            translation_placeholders = {"folder": str(_old_folder(hass))},
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, ISSUE_OLD_FOLDER)


@callback
def async_check_pending(hass: HomeAssistant) -> None:
    """A repair while entries are still under the old domain."""
    if old_entries(hass):
        ir.async_create_issue(
            hass, DOMAIN, ISSUE_MIGRATE, is_fixable = False,
            severity = ir.IssueSeverity.WARNING, translation_key = ISSUE_MIGRATE,
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, ISSUE_MIGRATE)


@callback
def async_alias_old_services(hass: HomeAssistant) -> None:
    """The services also under the old domain, for automations that still call
    inim_prime.*: each one calls the same service of the new domain. Not done
    while the old integration itself is loaded (its own services are there)."""
    if OLD_DOMAIN in hass.config.components:
        return
    for name in hass.services.async_services_for_domain(DOMAIN):
        if hass.services.has_service(OLD_DOMAIN, name):
            continue

        async def _forward(call: ServiceCall, _name: str = name):
            return await hass.services.async_call(
                DOMAIN, _name, dict(call.data), blocking = True,
                context = call.context, return_response = call.return_response,
            )

        hass.services.async_register(OLD_DOMAIN, name, _forward, supports_response = SupportsResponse.OPTIONAL)
