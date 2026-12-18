import logging

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError

from .const import CONF_ACCESS_KEY, CONF_ENGINE_ID, DOMAIN
from .coordinator import AHIDataUpdateCoordinator
from .credentials import async_import_legacy, get_pairing_client
from .dashboard import async_setup_dashboard, async_show_dashboard, hide_dashboard
from .pairing import PairingError


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    await async_setup_dashboard(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    try:
        await async_import_legacy(hass, entry.data)
    except (OSError, HomeAssistantError, ValueError) as error:
        raise ConfigEntryNotReady("Pairing journal could not be saved") from error
    if CONF_ACCESS_KEY in entry.data:
        data = dict(entry.data)
        del data[CONF_ACCESS_KEY]
        hass.config_entries.async_update_entry(entry, data=data)
    coordinator = AHIDataUpdateCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(
        entry, ["binary_sensor", "sensor"]
    )
    await async_show_dashboard(hass)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if entry.version == 1:
        engine_id = entry.data.get(CONF_ENGINE_ID)
        unique_id = (
            f"engine:{engine_id}"
            if isinstance(engine_id, str) and engine_id
            else entry.unique_id
        )
        hass.config_entries.async_update_entry(
            entry,
            version=2,
            unique_id=unique_id,
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(
        entry, ["binary_sensor", "sensor"]
    )
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
        hide_dashboard(hass)
    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    try:
        await async_import_legacy(hass, entry.data)
        await get_pairing_client(hass, entry.data).async_remove()
    except (
        OSError,
        HomeAssistantError,
        ValueError,
        aiohttp.ClientError,
        TimeoutError,
        PairingError,
    ):
        logging.getLogger(__name__).warning(
            "Engine unpairing could not be completed. Pairing data is retained where possible; reconnect the Engine and retry removal, or explicitly recover the credential before setting it up again."
        )
