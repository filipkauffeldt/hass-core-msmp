"""The Minecraft Server select platform."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, override

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import MinecraftServerConfigEntry
from .entity import MinecraftServerSettingEntity
from .msmp.client import MsmpClient
from .msmp.models import MsmpDifficultyName, MsmpGameModeName

# The MSMP client handles concurrent calls.
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class MinecraftServerSelectEntityDescription(SelectEntityDescription):
    """Class describing a server setting with a fixed set of options."""

    current_option_fn: Callable[[Any], str]
    select_fn: Callable[[MsmpClient, str], Awaitable[Any]]


SELECT_DESCRIPTIONS = [
    MinecraftServerSelectEntityDescription(
        key="difficulty",
        translation_key="difficulty",
        options=[difficulty.value for difficulty in MsmpDifficultyName],
        current_option_fn=lambda setting: setting.difficulty,
        select_fn=lambda client, option: client.set_difficulty(
            MsmpDifficultyName(option)
        ),
        entity_category=EntityCategory.CONFIG,
    ),
    MinecraftServerSelectEntityDescription(
        key="game_mode",
        translation_key="game_mode",
        options=[game_mode.value for game_mode in MsmpGameModeName],
        current_option_fn=lambda setting: setting.game_mode,
        select_fn=lambda client, option: client.set_game_mode(MsmpGameModeName(option)),
        entity_category=EntityCategory.CONFIG,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MinecraftServerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Minecraft Server select platform."""
    if (management_coordinator := config_entry.runtime_data.management) is None:
        return

    async_add_entities(
        MinecraftServerSelectEntity(management_coordinator, description, config_entry)
        for description in SELECT_DESCRIPTIONS
    )


class MinecraftServerSelectEntity(MinecraftServerSettingEntity, SelectEntity):
    """A server setting with a fixed set of options."""

    entity_description: MinecraftServerSelectEntityDescription

    @property
    @override
    def current_option(self) -> str:
        """Return the setting from the last MSMP poll."""
        return self.entity_description.current_option_fn(self._setting)

    @override
    async def async_select_option(self, option: str) -> None:
        """Change the setting."""
        await self._async_set(
            lambda client: self.entity_description.select_fn(client, option)
        )
