"""The Minecraft Server sensor platform."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any, override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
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
from .msmp.models import MsmpClientResponse, MsmpDifficultyName, MsmpGameRules

ATTR_PLAYERS_LIST = "players_list"
ATTR_GAME_RULES = "game_rules"
ATTR_ALLOWLIST = "allowlist"
ATTR_BANS = "bans"
ATTR_IP_BANS = "ip_bans"
ATTR_PLAYERS = "players"
ATTR_OPERATORS = "operators"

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
KEY_MSMP_ALLOWLIST = "allowlist"
KEY_MSMP_BANS = "bans"
KEY_MSMP_IP_BANS = "ip_bans"
KEY_MSMP_PLAYERS = "players"
KEY_MSMP_OPERATORS = "operators"
KEY_MSMP_AUTOSAVE = "autosave"
KEY_MSMP_DIFFICULTY = "difficulty"
KEY_MSMP_ENFORCE_ALLOWLIST = "enforce_allowlist"
KEY_MSMP_USE_ALLOWLIST = "use_allowlist"
KEY_MSMP_MAX_PLAYERS = "max_players"
KEY_MSMP_PAUSE_WHEN_EMPTY_SECONDS = "pause_when_empty_seconds"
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

    data_fn: Callable[[MsmpClientResponse], Any]
    """Return this entity's data, None if its endpoint failed."""
    value_fn: Callable[[Any], StateType]
    attributes_fn: Callable[[Any], dict[str, Any]] | None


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
    game_rules: MsmpGameRules,
) -> dict[str, dict[str, bool | int]]:
    """Return game rules as extra state attributes."""
    return {ATTR_GAME_RULES: {rule.key: rule.value for rule in game_rules.rules}}


def get_extra_state_attributes_entries(
    name: str, entries: list[Any]
) -> dict[str, list[dict[str, Any]]]:
    """Return dataclass entries as a JSON-serializable attribute."""
    return {name: [asdict(entry) for entry in entries]}


SENSOR_DESCRIPTIONS = [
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
        key=KEY_GAME_RULES,
        translation_key=KEY_GAME_RULES,
        data_fn=lambda data: data.game_rules,
        value_fn=lambda game_rules: len(game_rules.rules),
        attributes_fn=get_extra_state_attributes_game_rules,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_PLAYER_IDLE_TIMEOUT,
        translation_key=KEY_MSMP_PLAYER_IDLE_TIMEOUT,
        data_fn=lambda data: data.server_settings.player_idle_timeout,
        value_fn=lambda setting: setting.player_idle_timeout,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_ALLOW_FLIGHT,
        translation_key=KEY_MSMP_ALLOW_FLIGHT,
        data_fn=lambda data: data.server_settings.allow_flight,
        value_fn=lambda setting: setting.allow_flight,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_SPAWN_PROTECTION_RADIUS,
        translation_key=KEY_MSMP_SPAWN_PROTECTION_RADIUS,
        data_fn=lambda data: data.server_settings.spawn_protection_radius,
        value_fn=lambda setting: setting.radius,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_FORCE_GAME_MODE,
        translation_key=KEY_MSMP_FORCE_GAME_MODE,
        data_fn=lambda data: data.server_settings.force_game_mode,
        value_fn=lambda setting: setting.force,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_GAME_MODE,
        translation_key=KEY_MSMP_GAME_MODE,
        data_fn=lambda data: data.server_settings.game_mode,
        value_fn=lambda setting: setting.game_mode,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_VIEW_DISTANCE,
        translation_key=KEY_MSMP_VIEW_DISTANCE,
        data_fn=lambda data: data.server_settings.view_distance,
        value_fn=lambda setting: setting.distance,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_SIMULATION_DISTANCE,
        translation_key=KEY_MSMP_SIMULATION_DISTANCE,
        data_fn=lambda data: data.server_settings.simulation_distance,
        value_fn=lambda setting: setting.distance,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_ACCEPT_TRANSFERS,
        translation_key=KEY_MSMP_ACCEPT_TRANSFERS,
        data_fn=lambda data: data.server_settings.accept_transfers,
        value_fn=lambda setting: setting.accept_transfers,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_STATUS_HEARTBEAT_INTERVAL,
        translation_key=KEY_MSMP_STATUS_HEARTBEAT_INTERVAL,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        data_fn=lambda data: data.server_settings.status_heartbeat_interval,
        value_fn=lambda setting: setting.interval,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_OPERATOR_USER_PERMISSION_LEVEL,
        translation_key=KEY_MSMP_OPERATOR_USER_PERMISSION_LEVEL,
        data_fn=lambda data: data.server_settings.operator_user_permission_level,
        value_fn=lambda setting: setting.level,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_HIDE_ONLINE_PLAYERS,
        translation_key=KEY_MSMP_HIDE_ONLINE_PLAYERS,
        data_fn=lambda data: data.server_settings.hide_online_players,
        value_fn=lambda setting: setting.hide_online_players,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_STATUS_REPLIES,
        translation_key=KEY_MSMP_STATUS_REPLIES,
        data_fn=lambda data: data.server_settings.status_replies,
        value_fn=lambda setting: setting.status_replies,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_ENTITY_BROADCAST_RANGE,
        translation_key=KEY_MSMP_ENTITY_BROADCAST_RANGE,
        native_unit_of_measurement=PERCENTAGE,
        data_fn=lambda data: data.server_settings.entity_broadcast_range,
        value_fn=lambda setting: setting.percentage,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_ALLOWLIST,
        translation_key=KEY_MSMP_ALLOWLIST,
        data_fn=lambda data: data.allowlist,
        value_fn=len,
        attributes_fn=lambda entries: get_extra_state_attributes_entries(
            ATTR_ALLOWLIST, entries
        ),
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_BANS,
        translation_key=KEY_MSMP_BANS,
        data_fn=lambda data: data.bans,
        value_fn=len,
        attributes_fn=lambda entries: get_extra_state_attributes_entries(
            ATTR_BANS, entries
        ),
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_IP_BANS,
        translation_key=KEY_MSMP_IP_BANS,
        data_fn=lambda data: data.ip_bans,
        value_fn=len,
        attributes_fn=lambda entries: get_extra_state_attributes_entries(
            ATTR_IP_BANS, entries
        ),
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_PLAYERS,
        translation_key=KEY_MSMP_PLAYERS,
        native_unit_of_measurement=UNIT_PLAYERS_ONLINE,
        data_fn=lambda data: data.players,
        value_fn=len,
        attributes_fn=lambda entries: get_extra_state_attributes_entries(
            ATTR_PLAYERS, entries
        ),
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_OPERATORS,
        translation_key=KEY_MSMP_OPERATORS,
        data_fn=lambda data: data.operators,
        value_fn=len,
        attributes_fn=lambda entries: get_extra_state_attributes_entries(
            ATTR_OPERATORS, entries
        ),
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_AUTOSAVE,
        translation_key=KEY_MSMP_AUTOSAVE,
        data_fn=lambda data: data.server_settings.autosave,
        value_fn=lambda setting: setting.enabled,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_DIFFICULTY,
        translation_key=KEY_MSMP_DIFFICULTY,
        device_class=SensorDeviceClass.ENUM,
        options=[difficulty.value for difficulty in MsmpDifficultyName],
        data_fn=lambda data: data.server_settings.difficulty,
        value_fn=lambda setting: setting.difficulty,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_ENFORCE_ALLOWLIST,
        translation_key=KEY_MSMP_ENFORCE_ALLOWLIST,
        data_fn=lambda data: data.server_settings.enforce_allowlist,
        value_fn=lambda setting: setting.enforced,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_USE_ALLOWLIST,
        translation_key=KEY_MSMP_USE_ALLOWLIST,
        data_fn=lambda data: data.server_settings.use_allowlist,
        value_fn=lambda setting: setting.used,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_MAX_PLAYERS,
        translation_key=KEY_MSMP_MAX_PLAYERS,
        native_unit_of_measurement=UNIT_PLAYERS_MAX,
        data_fn=lambda data: data.server_settings.max_players,
        value_fn=lambda setting: setting.max_players,
        attributes_fn=None,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementSensorEntityDescription(
        key=KEY_MSMP_PAUSE_WHEN_EMPTY_SECONDS,
        translation_key=KEY_MSMP_PAUSE_WHEN_EMPTY_SECONDS,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        data_fn=lambda data: data.server_settings.pause_when_empty_seconds,
        value_fn=lambda setting: setting.seconds,
        attributes_fn=None,
        entity_registry_enabled_default=False,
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
    def available(self) -> bool:
        """Return True if the last MSMP poll got this entity's data."""
        return super().available and self._data is not None

    @property
    def _data(self) -> Any:
        return self.entity_description.data_fn(self.coordinator.data)

    @property
    @override
    def native_value(self) -> StateType:
        """Return the value from the last successful MSMP poll."""
        return self.entity_description.value_fn(self._data)

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the attributes from the last successful MSMP poll."""
        if (attributes_fn := self.entity_description.attributes_fn) is None:
            return None

        return attributes_fn(self._data)
