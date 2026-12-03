"""Base entities for the Minecraft Server integration."""

from homeassistant.const import CONF_TYPE
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import MinecraftServerType
from .const import DOMAIN
from .coordinator import (
    MinecraftServerConfigEntry,
    MinecraftServerCoordinator,
    MinecraftServerManagementCoordinator,
)

MANUFACTURER = "Mojang Studios"


def build_device_info(config_entry: MinecraftServerConfigEntry) -> DeviceInfo:
    """Return the device info shared by all entities of the config entry."""
    server_type = config_entry.data.get(CONF_TYPE, MinecraftServerType.JAVA_EDITION)
    status_data = config_entry.runtime_data.status.data

    return DeviceInfo(
        identifiers={(DOMAIN, config_entry.entry_id)},
        manufacturer=MANUFACTURER,
        model=f"Minecraft Server ({server_type})",
        name=config_entry.title,
        sw_version=f"{status_data.version} ({status_data.protocol_version})",
    )


class MinecraftServerEntity(CoordinatorEntity[MinecraftServerCoordinator]):
    """Representation of a Minecraft Server base entity."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: MinecraftServerCoordinator,
        config_entry: MinecraftServerConfigEntry,
    ) -> None:
        """Initialize base entity."""
        super().__init__(coordinator)
        self._attr_device_info = build_device_info(config_entry)


class MinecraftServerManagementEntity(
    CoordinatorEntity[MinecraftServerManagementCoordinator]
):
    """Base entity for values the server reports through MSMP."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: MinecraftServerManagementCoordinator,
        config_entry: MinecraftServerConfigEntry,
    ) -> None:
        """Initialize base entity."""
        super().__init__(coordinator)
        self._attr_device_info = build_device_info(config_entry)
