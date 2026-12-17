from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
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
            AHIConnectionStatus(coordinator, entry),
            AHILastSuccessfulConnection(coordinator, entry),
            AHICompatibilityStatus(coordinator, entry),
            AHILastConnectionError(coordinator, entry),
        ]
    )


class AHIEngineVersion(CoordinatorEntity, SensorEntity):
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


class AHICoreVersion(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "core_version"

    def __init__(self, coordinator: object, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}-core-version"

    @property
    def native_value(self) -> str:
        return CORE_VERSION


class AHIProtocolVersion(CoordinatorEntity, SensorEntity):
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


class AHIConnectionStatus(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "connection_status"

    def __init__(self, coordinator: object, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}-connection-status"

    @property
    def native_value(self) -> str:
        if self.coordinator.last_update_success:
            return "connected"
        if self.coordinator.last_update_success is False:
            return "disconnected"
        return "unknown"


class AHILastSuccessfulConnection(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "last_successful_connection"
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: object, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}-last-successful-connection"

    @property
    def native_value(self) -> object:
        return getattr(self.coordinator, "last_successful_update", None)


class AHICompatibilityStatus(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "compatibility_status"

    def __init__(self, coordinator: object, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}-compatibility-status"

    @property
    def native_value(self) -> str:
        data = self.coordinator.data
        if not isinstance(data, dict):
            return "unknown"
        protocol = data.get("protocol")
        if isinstance(protocol, dict) and protocol.get("major") == 1:
            return "compatible"
        return "incompatible"


class AHILastConnectionError(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "last_connection_error"

    def __init__(self, coordinator: object, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}-last-connection-error"

    @property
    def native_value(self) -> str | None:
        return getattr(self.coordinator, "last_error_text", None)
