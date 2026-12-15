from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    return {
        "entry": {
            "entry_id": entry.entry_id,
            "title": entry.title,
            "domain": entry.domain,
        },
        "connection": {
            "last_update_success": coordinator.last_update_success,
            "last_update_time": (
                coordinator.last_successful_update.isoformat()
                if coordinator.last_successful_update is not None
                else None
            ),
        },
        "redacted": True,
    }
