"""The Minecraft Server button platform."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, override

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import (
    MinecraftServerConfigEntry,
    MinecraftServerManagementCoordinator,
)
from .entity import MinecraftServerManagementEntity
from .msmp.client import MsmpClient

# The MSMP client handles concurrent calls.
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class MinecraftServerButtonEntityDescription(ButtonEntityDescription):
    """Class describing a server command."""

    press_fn: Callable[[MsmpClient], Awaitable[Any]]


BUTTON_DESCRIPTIONS = [
    MinecraftServerButtonEntityDescription(
        key="save",
        translation_key="save",
        press_fn=lambda client: client.save(),
    ),
    MinecraftServerButtonEntityDescription(
        key="stop",
        translation_key="stop",
        press_fn=lambda client: client.stop(),
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MinecraftServerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Minecraft Server button platform."""
    if (management_coordinator := config_entry.runtime_data.management) is None:
        return

    async_add_entities(
        MinecraftServerButtonEntity(management_coordinator, description, config_entry)
        for description in BUTTON_DESCRIPTIONS
    )


class MinecraftServerButtonEntity(MinecraftServerManagementEntity, ButtonEntity):
    """A server command."""

    entity_description: MinecraftServerButtonEntityDescription

    def __init__(
        self,
        coordinator: MinecraftServerManagementCoordinator,
        description: MinecraftServerButtonEntityDescription,
        config_entry: MinecraftServerConfigEntry,
    ) -> None:
        """Initialize the button entity."""
        super().__init__(coordinator, config_entry)
        self.entity_description = description
        self._attr_unique_id = f"{config_entry.entry_id}-{description.key}"

    @override
    async def async_press(self) -> None:
        """Send the command to the server."""
        await self.coordinator.async_execute(self.entity_description.press_fn)
