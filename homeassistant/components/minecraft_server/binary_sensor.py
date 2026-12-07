"""The Minecraft Server binary sensor platform."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, override

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import (
    MinecraftServerConfigEntry,
    MinecraftServerCoordinator,
    MinecraftServerManagementCoordinator,
)
from .entity import MinecraftServerEntity, MinecraftServerManagementEntity
from .msmp.models import MsmpClientResponse

KEY_STATUS = "status"
KEY_MANAGEMENT_STATUS = "management_status"


BINARY_SENSOR_DESCRIPTIONS = [
    BinarySensorEntityDescription(
        key=KEY_STATUS,
        translation_key=KEY_STATUS,
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
    ),
]

MANAGEMENT_STATUS_DESCRIPTION = BinarySensorEntityDescription(
    key=KEY_MANAGEMENT_STATUS,
    translation_key=KEY_MANAGEMENT_STATUS,
    device_class=BinarySensorDeviceClass.CONNECTIVITY,
    entity_category=EntityCategory.DIAGNOSTIC,
)


@dataclass(frozen=True, kw_only=True)
class MinecraftServerManagementBinarySensorEntityDescription(
    BinarySensorEntityDescription
):
    """Class describing Minecraft Server binary sensor entities fed by MSMP."""

    data_fn: Callable[[MsmpClientResponse], Any]
    """Return this entity's data, None if its endpoint failed."""
    is_on_fn: Callable[[Any], bool]


MANAGEMENT_BINARY_SENSOR_DESCRIPTIONS = [
    MinecraftServerManagementBinarySensorEntityDescription(
        key="accept_transfers",
        translation_key="accept_transfers",
        data_fn=lambda data: data.server_settings.accept_transfers,
        is_on_fn=lambda setting: setting.accept_transfers,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementBinarySensorEntityDescription(
        key="allow_flight",
        translation_key="allow_flight",
        data_fn=lambda data: data.server_settings.allow_flight,
        is_on_fn=lambda setting: setting.allow_flight,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    MinecraftServerManagementBinarySensorEntityDescription(
        key="autosave",
        translation_key="autosave",
        data_fn=lambda data: data.server_settings.autosave,
        is_on_fn=lambda setting: setting.enabled,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    MinecraftServerManagementBinarySensorEntityDescription(
        key="enforce_allowlist",
        translation_key="enforce_allowlist",
        data_fn=lambda data: data.server_settings.enforce_allowlist,
        is_on_fn=lambda setting: setting.enforced,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    MinecraftServerManagementBinarySensorEntityDescription(
        key="force_game_mode",
        translation_key="force_game_mode",
        data_fn=lambda data: data.server_settings.force_game_mode,
        is_on_fn=lambda setting: setting.force,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementBinarySensorEntityDescription(
        key="hide_online_players",
        translation_key="hide_online_players",
        data_fn=lambda data: data.server_settings.hide_online_players,
        is_on_fn=lambda setting: setting.hide_online_players,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementBinarySensorEntityDescription(
        key="status_replies",
        translation_key="status_replies",
        data_fn=lambda data: data.server_settings.status_replies,
        is_on_fn=lambda setting: setting.status_replies,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    MinecraftServerManagementBinarySensorEntityDescription(
        key="use_allowlist",
        translation_key="use_allowlist",
        data_fn=lambda data: data.server_settings.use_allowlist,
        is_on_fn=lambda setting: setting.used,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
]

# Coordinator is used to centralize the data updates.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: MinecraftServerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the Minecraft Server binary sensor platform."""
    status_coordinator = config_entry.runtime_data.status
    management_coordinator = config_entry.runtime_data.management

    entities: list[BinarySensorEntity] = [
        MinecraftServerBinarySensorEntity(status_coordinator, description, config_entry)
        for description in BINARY_SENSOR_DESCRIPTIONS
    ]
    if management_coordinator is not None:
        entities.append(
            MinecraftServerManagementStatusBinarySensorEntity(
                management_coordinator, MANAGEMENT_STATUS_DESCRIPTION, config_entry
            )
        )
        entities.extend(
            MinecraftServerManagementBinarySensorEntity(
                management_coordinator, description, config_entry
            )
            for description in MANAGEMENT_BINARY_SENSOR_DESCRIPTIONS
        )

    async_add_entities(entities)


class MinecraftServerBinarySensorEntity(MinecraftServerEntity, BinarySensorEntity):
    """Representation of a Minecraft Server binary sensor base entity."""

    def __init__(
        self,
        coordinator: MinecraftServerCoordinator,
        description: BinarySensorEntityDescription,
        config_entry: MinecraftServerConfigEntry,
    ) -> None:
        """Initialize binary sensor base entity."""
        super().__init__(coordinator, config_entry)
        self.entity_description = description
        self._attr_unique_id = f"{config_entry.entry_id}-{description.key}"
        self._attr_is_on = False

    @property
    @override
    def available(self) -> bool:
        """Return binary sensor availability."""
        return True

    @property
    @override
    def is_on(self) -> bool:
        """Return binary sensor state."""
        return self.coordinator.last_update_success


class MinecraftServerManagementStatusBinarySensorEntity(
    MinecraftServerManagementEntity, BinarySensorEntity
):
    """Whether the last MSMP poll reached the server."""

    def __init__(
        self,
        coordinator: MinecraftServerManagementCoordinator,
        description: BinarySensorEntityDescription,
        config_entry: MinecraftServerConfigEntry,
    ) -> None:
        """Initialize the management status binary sensor."""
        super().__init__(coordinator, config_entry)
        self.entity_description = description
        self._attr_unique_id = f"{config_entry.entry_id}-{description.key}"

    @property
    @override
    def available(self) -> bool:
        """Stay available so a lost connection shows as off."""
        return True

    @property
    @override
    def is_on(self) -> bool:
        """Return True if the last MSMP poll succeeded."""
        return self.coordinator.last_update_success


class MinecraftServerManagementBinarySensorEntity(
    MinecraftServerManagementEntity, BinarySensorEntity
):
    """Representation of a Minecraft Server binary sensor fed by MSMP."""

    entity_description: MinecraftServerManagementBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: MinecraftServerManagementCoordinator,
        description: MinecraftServerManagementBinarySensorEntityDescription,
        config_entry: MinecraftServerConfigEntry,
    ) -> None:
        """Initialize the MSMP binary sensor entity."""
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
    def is_on(self) -> bool:
        """Return the value from the last successful MSMP poll."""
        return self.entity_description.is_on_fn(self._data)
