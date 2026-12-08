"""Base entities for the Minecraft Server integration."""

from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Any, override

from homeassistant.const import CONF_TYPE
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import MinecraftServerType
from .const import DOMAIN
from .coordinator import (
    MinecraftServerConfigEntry,
    MinecraftServerCoordinator,
    MinecraftServerManagementCoordinator,
)
from .msmp.client import MsmpClient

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


class MinecraftServerSettingEntity(MinecraftServerManagementEntity):
    """Base entity for a server setting that can be changed through MSMP.

    The description key is the setting's field in MsmpServerSettings.
    """

    def __init__(
        self,
        coordinator: MinecraftServerManagementCoordinator,
        description: EntityDescription,
        config_entry: MinecraftServerConfigEntry,
    ) -> None:
        """Initialize the setting entity."""
        super().__init__(coordinator, config_entry)
        self.entity_description = description
        self._attr_unique_id = f"{config_entry.entry_id}-{description.key}"

    @property
    @override
    def available(self) -> bool:
        """Return True if the last MSMP poll got this setting."""
        return super().available and self._setting is not None

    @property
    def _setting(self) -> Any:
        """Return the setting from the last MSMP poll, None if it failed."""
        return getattr(
            self.coordinator.data.server_settings, self.entity_description.key
        )

    async def _async_set(self, setter: Callable[[MsmpClient], Awaitable[Any]]) -> None:
        """Change the setting and show the value the server confirms."""
        key = self.entity_description.key
        await self.coordinator.async_execute(
            setter,
            lambda data, setting: replace(
                data, server_settings=replace(data.server_settings, **{key: setting})
            ),
        )
