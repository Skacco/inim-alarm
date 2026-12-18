"""Switch that suspends the connection with the panel on the user's request,
e.g. while Prime/STUDIO or SmartLeague programs or updates it, so the
integration does not interfere. While on, the connections are closed, the entities keep their
last values and commands are refused; it turns itself off after
the time chosen with LinkSuspendDurationSelect, so the alarm is never left
unwatched by mistake."""
from __future__ import annotations

from datetime import datetime, timezone

from homeassistant.components.select import SelectEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.restore_state import RestoreEntity

from .panel import create_panel_device_info


class LinkSuspendSwitch(SwitchEntity):
    _attr_has_entity_name = True
    _attr_name = "Sospendi collegamento"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False

    def __init__(self, gateway, serial_number: str) -> None:
        self._gateway = gateway
        self._attr_unique_id = f"{serial_number}_link_suspend"
        self._attr_device_info = create_panel_device_info(serial_number)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._gateway.add_suspend_listener(self.async_write_ha_state))

    @property
    def is_on(self) -> bool:
        return self._gateway.link_suspended

    @property
    def icon(self) -> str:
        return "mdi:lan-disconnect" if self.is_on else "mdi:lan-connect"

    @property
    def extra_state_attributes(self) -> dict:
        until = self._gateway.link_suspended_until
        return {
            "fino_alle": datetime.fromtimestamp(until, timezone.utc).isoformat() if until else None,
            "durata_minuti": self._gateway.link_suspend_minutes,
        }

    async def async_turn_on(self, **kwargs) -> None:
        await self._gateway.suspend_link(self._gateway.link_suspend_minutes * 60)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        await self._gateway.resume_link()
        self.async_write_ha_state()


# the durations offered (minutes), with their names
LINK_SUSPEND_DURATIONS: dict[str, int] = {
    "15 minuti": 15, "30 minuti": 30, "1 ora": 60, "2 ore": 120, "4 ore": 240, "8 ore": 480,
}


class LinkSuspendDurationSelect(SelectEntity, RestoreEntity):
    """How long a suspension lasts before the connection is resumed by itself."""

    _attr_has_entity_name = True
    _attr_name = "Durata sospensione collegamento"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:timer-lock-open-outline"
    _attr_options = list(LINK_SUSPEND_DURATIONS)
    _attr_should_poll = False

    def __init__(self, gateway, serial_number: str) -> None:
        self._gateway = gateway
        self._attr_unique_id = f"{serial_number}_link_suspend_duration"
        self._attr_device_info = create_panel_device_info(serial_number)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state in LINK_SUSPEND_DURATIONS:
            self._gateway.link_suspend_minutes = LINK_SUSPEND_DURATIONS[last.state]

    @property
    def current_option(self) -> str | None:
        minutes = self._gateway.link_suspend_minutes
        return next((name for name, value in LINK_SUSPEND_DURATIONS.items() if value == minutes), None)

    @property
    def extra_state_attributes(self) -> dict:
        return {"minuti": self._gateway.link_suspend_minutes}

    async def async_select_option(self, option: str) -> None:
        self._gateway.link_suspend_minutes = LINK_SUSPEND_DURATIONS[option]
        self.async_write_ha_state()
