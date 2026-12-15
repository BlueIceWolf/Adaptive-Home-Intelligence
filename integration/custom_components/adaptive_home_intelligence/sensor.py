from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CORE_VERSION, DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            AHIEngineVersion(coordinator, entry),
            AHICoreVersion(coordinator, entry),
            AHIProtocolVersion(coordinator, entry),
        ]
    )


class AHIEngineVersion(CoordinatorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "engine_version"

    def __init__(self, coordinator: object, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}-engine-version"

    @property
    def native_value(self) -> str | None:
        data = self.coordinator.data
        if not isinstance(data, dict):
            return None
        return data.get("engine_version")


class AHICoreVersion(CoordinatorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "core_version"

    def __init__(self, coordinator: object, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}-core-version"

    @property
    def native_value(self) -> str:
        return CORE_VERSION


class AHIProtocolVersion(CoordinatorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "protocol_version"

    def __init__(self, coordinator: object, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}-protocol-version"

    @property
    def native_value(self) -> str | None:
        data = self.coordinator.data
        if not isinstance(data, dict):
            return None
        protocol = data.get("protocol")
        if not isinstance(protocol, dict):
            return None
        major = protocol.get("major")
        minor = protocol.get("minor")
        if isinstance(major, int) and isinstance(minor, int):
            return f"{major}.{minor}"
        return None
