import asyncio
from datetime import timedelta

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .const import CONF_ACCESS_KEY, CONF_INSTALLATION_ID, CONF_URL
from .const import CONF_CERTIFICATE_FINGERPRINT


class AHIDataUpdateCoordinator(DataUpdateCoordinator[dict[str, object]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            logger=__import__("logging").getLogger(__name__),
            name="Adaptive Home Intelligence",
            update_interval=timedelta(seconds=30),
        )
        self.entry = entry

    async def _async_update_data(self) -> dict[str, object]:
        url = str(self.entry.data[CONF_URL]).rstrip("/")
        installation_id = str(self.entry.data[CONF_INSTALLATION_ID])
        access_key = str(self.entry.data[CONF_ACCESS_KEY])
        headers = {
            "X-AHI-Installation-ID": installation_id,
            "X-AHI-Access-Key": access_key,
        }
        timeout = aiohttp.ClientTimeout(total=10)
        fingerprint = bytes.fromhex(
            str(self.entry.data[CONF_CERTIFICATE_FINGERPRINT])
        )
        connector = aiohttp.TCPConnector(
            ssl=aiohttp.Fingerprint(fingerprint)
        )
        try:
            async with aiohttp.ClientSession(
                timeout=timeout, connector=connector
            ) as session:
                async with session.get(
                    f"{url}/protocol", headers=headers
                ) as response:
                    if response.status == 401:
                        raise ConfigEntryAuthFailed("Engine access key was rejected")
                    if response.status != 200:
                        raise UpdateFailed(
                            f"Engine returned HTTP {response.status}"
                        )
                    data = await response.json()
        except asyncio.TimeoutError as err:
            raise UpdateFailed("Engine connection timed out") from err
        except aiohttp.ClientError as err:
            raise UpdateFailed("Engine connection failed") from err

        if not isinstance(data, dict):
            raise UpdateFailed("Engine returned an invalid protocol response")
        protocol = data.get("protocol")
        if not isinstance(protocol, dict):
            raise UpdateFailed("Engine protocol information is missing")
        if protocol.get("major") != 1:
            raise UpdateFailed("Engine protocol major version is incompatible")
        return data
