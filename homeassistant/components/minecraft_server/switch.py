"""The Minecraft Server switch platform."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, override

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import MinecraftServerConfigEntry
from .entity import MinecraftServerSettingEntity
from .msmp.client import MsmpClient

# The MSMP client handles concurrent calls.
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class MinecraftServerSwitchEntityDescription(SwitchEntityDescription):
    """Class describing a boolean server setting."""

    is_on_fn: Callable[[Any], bool]
    set_fn: Callable[[MsmpClient, bool], Awaitable[Any]]


SWITCH_DESCRIPTIONS = [
    MinecraftServerSwitchEntityDescription(
        key="accept_transfers",
        translation_key="accept_transfers",
        is_on_fn=lambda setting: setting.accept_transfers,
        set_fn=lambda client, on: client.set_accept_transfers(on),
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSwitchEntityDescription(
        key="allow_flight",
        translation_key="allow_flight",
        is_on_fn=lambda setting: setting.allow_flight,
        set_fn=lambda client, on: client.set_allow_flight(on),
        entity_category=EntityCategory.CONFIG,
    ),
    MinecraftServerSwitchEntityDescription(
        key="autosave",
        translation_key="autosave",
        is_on_fn=lambda setting: setting.enabled,
        set_fn=lambda client, on: client.set_autosave(on),
        entity_category=EntityCategory.CONFIG,
    ),
    MinecraftServerSwitchEntityDescription(
        key="enforce_allowlist",
        translation_key="enforce_allowlist",
        is_on_fn=lambda setting: setting.enforced,
        set_fn=lambda client, on: client.set_enforce_allowlist(on),
        entity_category=EntityCategory.CONFIG,
    ),
    MinecraftServerSwitchEntityDescription(
        key="force_game_mode",
        translation_key="force_game_mode",
        is_on_fn=lambda setting: setting.force,
        set_fn=lambda client, on: client.set_force_game_mode(on),
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSwitchEntityDescription(
        key="hide_online_players",
        translation_key="hide_online_players",
        is_on_fn=lambda setting: setting.hide_online_players,
        set_fn=lambda client, on: client.set_hide_online_players(on),
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSwitchEntityDescription(
        key="status_replies",
        translation_key="status_replies",
        is_on_fn=lambda setting: setting.status_replies,
        set_fn=lambda client, on: client.set_status_replies(on),
        entity_category=EntityCategory.CONFIG,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSwitchEntityDescription(
        key="use_allowlist",
        translation_key="use_allowlist",
        is_on_fn=lambda setting: setting.used,
        set_fn=lambda client, on: client.set_use_allowlist(on),
        entity_category=EntityCategory.CONFIG,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MinecraftServerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Minecraft Server switch platform."""
    if (management_coordinator := config_entry.runtime_data.management) is None:
        return

    async_add_entities(
        MinecraftServerSwitchEntity(management_coordinator, description, config_entry)
        for description in SWITCH_DESCRIPTIONS
    )


class MinecraftServerSwitchEntity(MinecraftServerSettingEntity, SwitchEntity):
    """A boolean server setting."""

    entity_description: MinecraftServerSwitchEntityDescription

    @property
    @override
    def is_on(self) -> bool:
        """Return the setting from the last MSMP poll."""
        return self.entity_description.is_on_fn(self._setting)

    @override
    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the setting on."""
        await self._async_set(
            lambda client: self.entity_description.set_fn(client, True)
        )

    @override
    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the setting off."""
        await self._async_set(
            lambda client: self.entity_description.set_fn(client, False)
        )
