from __future__ import annotations

import logging
from datetime import timedelta
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed

from .base_coordinator import InimPrimeBaseCoordinator
from ..gateway import InimPrimeGateway

if TYPE_CHECKING:
    from ..runtime_data import InimPrimeConfigEntry

_LOGGER = logging.getLogger(__name__)


class InimPrimePeripheralsUpdateCoordinator(InimPrimeBaseCoordinator):
    """Bus peripherals (native): {(kind, index): Peripheral}, for the
    peripheral devices and the summary entities."""

    def __init__(
            self,
            hass: HomeAssistant,
            update_interval: timedelta,
            entry: InimPrimeConfigEntry,
            gateway: InimPrimeGateway,
    ):
        super().__init__(
            hass = hass,
            entry = entry,
            gateway = gateway,
            name = "Inim Alarm Peripherals",
            update_interval = update_interval,
        )
        self.entry = entry

    async def _async_update_data(self) -> dict:
        try:
            found = await self.gateway.update_peripherals()
        except Exception as err:  # noqa: BLE001
            raise UpdateFailed(err) from err
        return {(p.kind, p.index): p for p in found}
