"""The Minecraft Server sensor platform."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, override

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.const import CONF_TYPE, PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType

from .api import MinecraftServerData, MinecraftServerType
from .const import KEY_LATENCY, KEY_MOTD
from .coordinator import (
    MinecraftServerConfigEntry,
    MinecraftServerCoordinator,
    MinecraftServerManagementCoordinator,
)
from .entity import MinecraftServerEntity, MinecraftServerManagementEntity
from .msmp.models import MsmpClientResponse

ATTR_PLAYERS_LIST = "players_list"
ATTR_GAME_RULES = "game_rules"

KEY_EDITION = "edition"
KEY_GAME_MODE = "game_mode"
KEY_MAP_NAME = "map_name"
KEY_PLAYERS_MAX = "players_max"
KEY_PLAYERS_ONLINE = "players_online"
KEY_PROTOCOL_VERSION = "protocol_version"
KEY_VERSION = "version"

KEY_MSMP_PLAYER_IDLE_TIMEOUT = "player_idle_timeout"
KEY_MSMP_ALLOW_FLIGHT = "allow_flight"
KEY_MSMP_SPAWN_PROTECTION_RADIUS = "spawn_protection_radius"
KEY_MSMP_FORCE_GAME_MODE = "force_game_mode"
KEY_MSMP_GAME_MODE = "msmp_game_mode"
KEY_MSMP_VIEW_DISTANCE = "view_distance"
KEY_MSMP_SIMULATION_DISTANCE = "simulation_distance"
KEY_MSMP_ACCEPT_TRANSFERS = "accept_transfers"
KEY_MSMP_STATUS_HEARTBEAT_INTERVAL = "status_heartbeat_interval"
KEY_MSMP_OPERATOR_USER_PERMISSION_LEVEL = "operator_user_permission_level"
KEY_MSMP_HIDE_ONLINE_PLAYERS = "hide_online_players"
KEY_MSMP_STATUS_REPLIES = "status_replies"
KEY_MSMP_ENTITY_BROADCAST_RANGE = "entity_broadcast_range"
KEY_GAME_RULES = "game_rules"

UNIT_PLAYERS_MAX = "players"
UNIT_PLAYERS_ONLINE = "players"

# Coordinator is used to centralize the data updates.
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class MinecraftServerSensorEntityDescription(SensorEntityDescription):
    """Class describing Minecraft Server sensor entities."""

    value_fn: Callable[[MinecraftServerData], StateType]
    attributes_fn: Callable[[MinecraftServerData], dict[str, Any]] | None
    supported_server_types: set[MinecraftServerType]


@dataclass(frozen=True, kw_only=True)
class MinecraftServerManagementSensorEntityDescription(SensorEntityDescription):
    """Class describing Minecraft Server sensor entities fed by MSMP."""

    value_fn: Callable[[MsmpClientResponse], StateType]


def get_extra_state_attributes_players_list(
    data: MinecraftServerData,
) -> dict[str, list[str]]:
    """Return players list as extra state attributes, if available."""
    extra_state_attributes: dict[str, Any] = {}
    players_list = data.players_list

    if players_list is not None and len(players_list) != 0:
        extra_state_attributes[ATTR_PLAYERS_LIST] = players_list

    return extra_state_attributes


def get_extra_state_attributes_game_rules(
    data: MinecraftServerData,
) -> dict[str, dict[str, bool | int]]:
    """Return game rules as extra state attributes, if available."""
    if data.management is None or data.management.game_rules is None:
        return {}

    return {
        ATTR_GAME_RULES: {
            rule.key: rule.value for rule in data.management.game_rules.rules
        }
    }


SENSOR_DESCRIPTIONS = [
    MinecraftServerSensorEntityDescription(
        key=KEY_GAME_RULES,
        translation_key=KEY_GAME_RULES,
        value_fn=lambda data: (
            len(data.management.game_rules.rules)
            if data.management is not None and data.management.game_rules is not None
            else None
        ),
        attributes_fn=get_extra_state_attributes_game_rules,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_PLAYER_IDLE_TIMEOUT,
        translation_key=KEY_MSMP_PLAYER_IDLE_TIMEOUT,
        value_fn=lambda data: (
            data.management.server_settings.player_idle_timeout.player_idle_timeout
            if data.management is not None
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_ALLOW_FLIGHT,
        translation_key=KEY_MSMP_ALLOW_FLIGHT,
        value_fn=lambda data: (
            data.management.server_settings.allow_flight.allow_flight
            if data.management is not None
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_SPAWN_PROTECTION_RADIUS,
        translation_key=KEY_MSMP_SPAWN_PROTECTION_RADIUS,
        value_fn=lambda data: (
            data.management.server_settings.spawn_protection_radius.radius
            if data.management is not None
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_FORCE_GAME_MODE,
        translation_key=KEY_MSMP_FORCE_GAME_MODE,
        value_fn=lambda data: (
            data.management.server_settings.force_game_mode.force
            if data.management is not None
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_GAME_MODE,
        translation_key=KEY_MSMP_GAME_MODE,
        value_fn=lambda data: (
            data.management.server_settings.game_mode.game_mode
            if data.management is not None
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_VIEW_DISTANCE,
        translation_key=KEY_MSMP_VIEW_DISTANCE,
        value_fn=lambda data: (
            data.management.server_settings.view_distance.distance
            if data.management is not None
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_SIMULATION_DISTANCE,
        translation_key=KEY_MSMP_SIMULATION_DISTANCE,
        value_fn=lambda data: (
            data.management.server_settings.simulation_distance.distance
            if data.management is not None
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_ACCEPT_TRANSFERS,
        translation_key=KEY_MSMP_ACCEPT_TRANSFERS,
        value_fn=lambda data: (
            data.management.server_settings.accept_transfers.accept_transfers
            if data.management is not None
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_STATUS_HEARTBEAT_INTERVAL,
        translation_key=KEY_MSMP_STATUS_HEARTBEAT_INTERVAL,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        value_fn=lambda data: (
            data.management.server_settings.status_heartbeat_interval.interval
            if data.management is not None
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_OPERATOR_USER_PERMISSION_LEVEL,
        translation_key=KEY_MSMP_OPERATOR_USER_PERMISSION_LEVEL,
        value_fn=lambda data: (
            data.management.server_settings.operator_user_permission_level.level
            if (
                data.management is not None
                and data.management.server_settings.operator_user_permission_level
                is not None
            )
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_HIDE_ONLINE_PLAYERS,
        translation_key=KEY_MSMP_HIDE_ONLINE_PLAYERS,
        value_fn=lambda data: (
            data.management.server_settings.hide_online_players.hide_online_players
            if (
                data.management is not None
                and data.management.server_settings.hide_online_players is not None
            )
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_STATUS_REPLIES,
        translation_key=KEY_MSMP_STATUS_REPLIES,
        value_fn=lambda data: (
            data.management.server_settings.status_replies.status_replies
            if (
                data.management is not None
                and data.management.server_settings.status_replies is not None
            )
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MSMP_ENTITY_BROADCAST_RANGE,
        translation_key=KEY_MSMP_ENTITY_BROADCAST_RANGE,
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda data: (
            data.management.server_settings.entity_broadcast_range.percentage
            if (
                data.management is not None
                and data.management.server_settings.entity_broadcast_range is not None
            )
            else None
        ),
        attributes_fn=None,
        supported_server_types={MinecraftServerType.JAVA_EDITION},
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_VERSION,
        translation_key=KEY_VERSION,
        value_fn=lambda data: data.version,
        attributes_fn=None,
        supported_server_types={
            MinecraftServerType.JAVA_EDITION,
            MinecraftServerType.BEDROCK_EDITION,
            MinecraftServerType.LEGACY_JAVA_EDITION,
        },
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_PROTOCOL_VERSION,
        translation_key=KEY_PROTOCOL_VERSION,
        value_fn=lambda data: data.protocol_version,
        attributes_fn=None,
        supported_server_types={
            MinecraftServerType.JAVA_EDITION,
            MinecraftServerType.BEDROCK_EDITION,
            MinecraftServerType.LEGACY_JAVA_EDITION,
        },
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_PLAYERS_MAX,
        translation_key=KEY_PLAYERS_MAX,
        native_unit_of_measurement=UNIT_PLAYERS_MAX,
        value_fn=lambda data: data.players_max,
        attributes_fn=None,
        supported_server_types={
            MinecraftServerType.JAVA_EDITION,
            MinecraftServerType.BEDROCK_EDITION,
            MinecraftServerType.LEGACY_JAVA_EDITION,
        },
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_LATENCY,
        translation_key=KEY_LATENCY,
        native_unit_of_measurement=UnitOfTime.MILLISECONDS,
        suggested_display_precision=0,
        value_fn=lambda data: data.latency,
        attributes_fn=None,
        supported_server_types={
            MinecraftServerType.JAVA_EDITION,
            MinecraftServerType.BEDROCK_EDITION,
            MinecraftServerType.LEGACY_JAVA_EDITION,
        },
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MOTD,
        translation_key=KEY_MOTD,
        value_fn=lambda data: data.motd,
        attributes_fn=None,
        supported_server_types={
            MinecraftServerType.JAVA_EDITION,
            MinecraftServerType.BEDROCK_EDITION,
            MinecraftServerType.LEGACY_JAVA_EDITION,
        },
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_PLAYERS_ONLINE,
        translation_key=KEY_PLAYERS_ONLINE,
        native_unit_of_measurement=UNIT_PLAYERS_ONLINE,
        value_fn=lambda data: data.players_online,
        attributes_fn=get_extra_state_attributes_players_list,
        supported_server_types={
            MinecraftServerType.JAVA_EDITION,
            MinecraftServerType.BEDROCK_EDITION,
            MinecraftServerType.LEGACY_JAVA_EDITION,
        },
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_EDITION,
        translation_key=KEY_EDITION,
        value_fn=lambda data: data.edition,
        attributes_fn=None,
        supported_server_types={
            MinecraftServerType.BEDROCK_EDITION,
        },
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_GAME_MODE,
        translation_key=KEY_GAME_MODE,
        value_fn=lambda data: data.game_mode,
        attributes_fn=None,
        supported_server_types={
            MinecraftServerType.BEDROCK_EDITION,
        },
    ),
    MinecraftServerSensorEntityDescription(
        key=KEY_MAP_NAME,
        translation_key=KEY_MAP_NAME,
        value_fn=lambda data: data.map_name,
        attributes_fn=None,
        supported_server_types={
            MinecraftServerType.BEDROCK_EDITION,
        },
    ),
]

MANAGEMENT_SENSOR_DESCRIPTIONS = [
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_GAME_MODE,
        translation_key=KEY_MSMP_GAME_MODE,
        value_fn=lambda data: data.server_settings.game_mode.game_mode,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MinecraftServerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Minecraft Server sensor platform."""
    status_coordinator = config_entry.runtime_data.status
    management_coordinator = config_entry.runtime_data.management
    server_type = config_entry.data.get(CONF_TYPE, MinecraftServerType.JAVA_EDITION)

    entities: list[SensorEntity] = [
        MinecraftServerSensorEntity(status_coordinator, description, config_entry)
        for description in SENSOR_DESCRIPTIONS
        if server_type in description.supported_server_types
    ]
    if management_coordinator is not None:
        entities.extend(
            MinecraftServerManagementSensorEntity(
                management_coordinator, description, config_entry
            )
            for description in MANAGEMENT_SENSOR_DESCRIPTIONS
        )

    async_add_entities(entities)


class MinecraftServerSensorEntity(MinecraftServerEntity, SensorEntity):
    """Representation of a Minecraft Server sensor base entity."""

    entity_description: MinecraftServerSensorEntityDescription

    def __init__(
        self,
        coordinator: MinecraftServerCoordinator,
        description: MinecraftServerSensorEntityDescription,
        config_entry: MinecraftServerConfigEntry,
    ) -> None:
        """Initialize sensor base entity."""
        super().__init__(coordinator, config_entry)
        self.entity_description = description
        self._attr_unique_id = f"{config_entry.entry_id}-{description.key}"
        self._update_properties()

    @callback
    @override
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self._update_properties()
        self.async_write_ha_state()

    @callback
    def _update_properties(self) -> None:
        """Update sensor properties."""
        self._attr_native_value = self.entity_description.value_fn(
            self.coordinator.data
        )

        if func := self.entity_description.attributes_fn:
            self._attr_extra_state_attributes = func(self.coordinator.data)


class MinecraftServerManagementSensorEntity(
    MinecraftServerManagementEntity, SensorEntity
):
    """Representation of a Minecraft Server sensor fed by MSMP."""

    entity_description: MinecraftServerManagementSensorEntityDescription

    def __init__(
        self,
        coordinator: MinecraftServerManagementCoordinator,
        description: MinecraftServerManagementSensorEntityDescription,
        config_entry: MinecraftServerConfigEntry,
    ) -> None:
        """Initialize the MSMP sensor entity."""
        super().__init__(coordinator, config_entry)
        self.entity_description = description
        self._attr_unique_id = f"{config_entry.entry_id}-{description.key}"

    @property
    @override
    def native_value(self) -> StateType:
        """Return the value from the last successful MSMP poll."""
        return self.entity_description.value_fn(self.coordinator.data)
