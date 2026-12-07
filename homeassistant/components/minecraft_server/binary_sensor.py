"""The Minecraft Server binary sensor platform."""

from typing import override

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
