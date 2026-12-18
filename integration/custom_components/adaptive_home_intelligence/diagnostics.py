from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .energy import CONF_ENERGY_SOURCES, selection_status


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
        "energy_selection": selection_status(
            getattr(entry, "options", {}).get(CONF_ENERGY_SOURCES, []),
            hass.states.get,
        ).as_dict(),
        "redacted": True,
    }
