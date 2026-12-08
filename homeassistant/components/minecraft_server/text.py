"""The Minecraft Server text platform."""

from typing import override

from homeassistant.components.text import TextEntity, TextEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import MinecraftServerConfigEntry
from .entity import MinecraftServerSettingEntity

# The MSMP client handles concurrent calls.
PARALLEL_UPDATES = 0

MOTD_DESCRIPTION = TextEntityDescription(
    key="motd",
    translation_key="motd",
    native_max=255,
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MinecraftServerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Minecraft Server text platform."""
    if (management_coordinator := config_entry.runtime_data.management) is None:
        return

    async_add_entities(
        [
            MinecraftServerMotdEntity(
                management_coordinator, MOTD_DESCRIPTION, config_entry
            )
        ]
    )


class MinecraftServerMotdEntity(MinecraftServerSettingEntity, TextEntity):
    """The server's message of the day."""

    @property
    @override
    def native_value(self) -> str:
        """Return the message from the last MSMP poll."""
        message: str = self._setting.message
        return message

    @override
    async def async_set_value(self, value: str) -> None:
        """Change the message."""
        await self._async_set(lambda client: client.set_motd(value))
