"""The Minecraft Server number platform."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, override

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import MinecraftServerConfigEntry
from .entity import MinecraftServerSettingEntity
from .msmp.client import MsmpClient

# The MSMP client handles concurrent calls.
PARALLEL_UPDATES = 0

# The server stores these settings as Java ints
MAX_JAVA_INT = 2**31 - 1

UNIT_BLOCKS = "blocks"
UNIT_CHUNKS = "chunks"
UNIT_PLAYERS = "players"


@dataclass(frozen=True, kw_only=True)
class MinecraftServerNumberEntityDescription(NumberEntityDescription):
    """Class describing an integer server setting."""

    value_fn: Callable[[Any], int]
    set_fn: Callable[[MsmpClient, int], Awaitable[Any]]
    native_min_value: float = 0
    native_max_value: float = MAX_JAVA_INT
    native_step: float = 1
    mode: NumberMode = NumberMode.BOX
    entity_category: EntityCategory | None = EntityCategory.CONFIG


NUMBER_DESCRIPTIONS = [
    MinecraftServerNumberEntityDescription(
        key="player_idle_timeout",
        translation_key="player_idle_timeout",
        device_class=NumberDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=lambda setting: setting.player_idle_timeout,
        set_fn=lambda client, value: client.set_player_idle_timeout(value),
        entity_registry_enabled_default=False,
    ),
    MinecraftServerNumberEntityDescription(
        key="spawn_protection_radius",
        translation_key="spawn_protection_radius",
        native_unit_of_measurement=UNIT_BLOCKS,
        value_fn=lambda setting: setting.radius,
        set_fn=lambda client, value: client.set_spawn_protection_radius(value),
        entity_registry_enabled_default=False,
    ),
    MinecraftServerNumberEntityDescription(
        key="view_distance",
        translation_key="view_distance",
        native_unit_of_measurement=UNIT_CHUNKS,
        native_min_value=3,
        native_max_value=32,
        mode=NumberMode.SLIDER,
        value_fn=lambda setting: setting.distance,
        set_fn=lambda client, value: client.set_view_distance(value),
    ),
    MinecraftServerNumberEntityDescription(
        key="simulation_distance",
        translation_key="simulation_distance",
        native_unit_of_measurement=UNIT_CHUNKS,
        native_min_value=3,
        native_max_value=32,
        mode=NumberMode.SLIDER,
        value_fn=lambda setting: setting.distance,
        set_fn=lambda client, value: client.set_simulation_distance(value),
    ),
    MinecraftServerNumberEntityDescription(
        key="status_heartbeat_interval",
        translation_key="status_heartbeat_interval",
        device_class=NumberDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=lambda setting: setting.interval,
        set_fn=lambda client, value: client.set_status_heartbeat_interval(value),
        entity_registry_enabled_default=False,
    ),
    MinecraftServerNumberEntityDescription(
        key="operator_user_permission_level",
        translation_key="operator_user_permission_level",
        native_max_value=4,
        value_fn=lambda setting: setting.level,
        set_fn=lambda client, value: client.set_operator_user_permission_level(value),
        entity_registry_enabled_default=False,
    ),
    MinecraftServerNumberEntityDescription(
        key="entity_broadcast_range",
        translation_key="entity_broadcast_range",
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=10,
        native_max_value=1000,
        value_fn=lambda setting: setting.percentage,
        set_fn=lambda client, value: client.set_entity_broadcast_range(value),
        entity_registry_enabled_default=False,
    ),
    MinecraftServerNumberEntityDescription(
        key="max_players",
        translation_key="max_players",
        native_unit_of_measurement=UNIT_PLAYERS,
        value_fn=lambda setting: setting.max_players,
        set_fn=lambda client, value: client.set_max_players(value),
    ),
    MinecraftServerNumberEntityDescription(
        key="pause_when_empty_seconds",
        translation_key="pause_when_empty_seconds",
        device_class=NumberDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=lambda setting: setting.seconds,
        set_fn=lambda client, value: client.set_pause_when_empty_seconds(value),
        entity_registry_enabled_default=False,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MinecraftServerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Minecraft Server number platform."""
    if (management_coordinator := config_entry.runtime_data.management) is None:
        return

    async_add_entities(
        MinecraftServerNumberEntity(management_coordinator, description, config_entry)
        for description in NUMBER_DESCRIPTIONS
    )


class MinecraftServerNumberEntity(MinecraftServerSettingEntity, NumberEntity):
    """An integer server setting."""

    entity_description: MinecraftServerNumberEntityDescription

    @property
    @override
    def native_value(self) -> int:
        """Return the setting from the last MSMP poll."""
        return self.entity_description.value_fn(self._setting)

    @override
    async def async_set_native_value(self, value: float) -> None:
        """Change the setting."""
        await self._async_set(
            lambda client: self.entity_description.set_fn(client, int(value))
        )
