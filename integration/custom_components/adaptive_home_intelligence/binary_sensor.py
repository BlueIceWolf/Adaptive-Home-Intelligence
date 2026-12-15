from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            AHIEngineReachable(coordinator, entry),
            AHIAuthenticated(coordinator, entry),
        ]
    )


class AHIEngineReachable(CoordinatorEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_has_entity_name = True
    _attr_translation_key = "engine_reachable"

    def __init__(self, coordinator: object, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}-engine-reachable"

    @property
    def is_on(self) -> bool:
        return not bool(self.coordinator.last_update_success is False)


class AHIAuthenticated(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "connection_authenticated"

    def __init__(self, coordinator: object, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}-connection-authenticated"

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data) and self.coordinator.last_update_success
