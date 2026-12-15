from datetime import UTC, datetime, timedelta

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .const import (
    CONF_ACCESS_KEY,
    CONF_CERTIFICATE_FINGERPRINT,
    CONF_INSTALLATION_ID,
    CONF_URL,
)
from .url_validation import validate_https_url


class AHIDataUpdateCoordinator(DataUpdateCoordinator[dict[str, object]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            logger=__import__("logging").getLogger(__name__),
            name="Adaptive Home Intelligence",
            update_interval=timedelta(seconds=30),
        )
        self.entry = entry
        self.last_successful_update: datetime | None = None
        self.last_error_text: str | None = None

    async def _async_update_data(self) -> dict[str, object]:
        url = validate_https_url(str(self.entry.data[CONF_URL]))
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
        try:
            session = async_get_clientsession(self.hass)
            async with session.get(
                f"{url}/protocol",
                headers=headers,
                timeout=timeout,
                ssl=aiohttp.Fingerprint(fingerprint),
                allow_redirects=False,
            ) as response:
                if response.status == 401:
                    raise ConfigEntryAuthFailed("Engine access key was rejected")
                if response.status != 200:
                    raise UpdateFailed(
                        f"Engine returned HTTP {response.status}"
                    )
                data = await response.json()
        except TimeoutError as err:
            self.last_error_text = "Engine connection timed out"
            raise UpdateFailed("Engine connection timed out") from err
        except aiohttp.ClientError as err:
            self.last_error_text = "Engine connection failed"
            raise UpdateFailed("Engine connection failed") from err

        if not isinstance(data, dict):
            raise UpdateFailed("Engine returned an invalid protocol response")
        protocol = data.get("protocol")
        if not isinstance(protocol, dict):
            raise UpdateFailed("Engine protocol information is missing")
        if protocol.get("major") != 1:
            self.last_error_text = "Incompatible protocol version"
            raise UpdateFailed("Engine protocol major version is incompatible")
        self.last_successful_update = datetime.now(UTC)
        self.last_error_text = None
        return data
