import logging
from datetime import UTC, datetime, timedelta

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .credentials import get_pairing_client
from .pairing import PairingError


class AHIDataUpdateCoordinator(DataUpdateCoordinator[dict[str, object]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            logger=logging.getLogger(__name__),
            name="Adaptive Home Intelligence",
            update_interval=timedelta(seconds=30),
        )
        self.entry = entry
        self.pairing = get_pairing_client(hass, entry.data)
        self.last_successful_update: datetime | None = None
        self.last_error_text: str | None = None

    async def _async_update_data(self) -> dict[str, object]:
        try:
            await self.pairing.async_pair()
            data = self.pairing.last_protocol
        except PairingError as error:
            self.last_error_text = "Engine authorization requires attention"
            if str(error) == "authorization_required":
                raise ConfigEntryAuthFailed(
                    "Engine requires administrator authorization"
                ) from error
            raise UpdateFailed("Engine pairing could not be completed") from error
        except (TimeoutError, aiohttp.ClientError) as error:
            self.last_error_text = "Engine connection failed"
            raise UpdateFailed("Engine connection failed") from error
        except (OSError, HomeAssistantError, ValueError) as error:
            self.last_error_text = "Pairing journal could not be saved"
            raise UpdateFailed("Pairing journal could not be saved") from error

        self.last_successful_update = datetime.now(UTC)
        self.last_error_text = None
        return data
