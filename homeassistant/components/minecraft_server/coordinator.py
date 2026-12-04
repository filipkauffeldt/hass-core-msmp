"""The Minecraft Server integration."""

from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import override

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_TYPE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    MinecraftServer,
    MinecraftServerAddressError,
    MinecraftServerData,
    MinecraftServerDataError,
    MinecraftServerType,
)
from .const import (
    CONF_MANAGEMENT_HOST,
    CONF_MANAGEMENT_PORT,
    CONF_MANAGEMENT_SECRET,
    CONF_MANAGEMENT_TLS,
)
from .msmp.client import MsmpClient
from .msmp.exceptions import MsmpAuthError, MsmpConnectionError, MsmpError
from .msmp.models import MsmpClientResponse


@dataclass
class MinecraftServerRuntimeData:
    """The coordinators of a Minecraft Server config entry."""

    status: MinecraftServerCoordinator
    management: MinecraftServerManagementCoordinator | None


type MinecraftServerConfigEntry = ConfigEntry[MinecraftServerRuntimeData]

SCAN_INTERVAL = timedelta(seconds=60)
MANAGEMENT_SCAN_INTERVAL = timedelta(seconds=60)

_LOGGER = logging.getLogger(__name__)


class MinecraftServerCoordinator(DataUpdateCoordinator[MinecraftServerData]):
    """Coordinator for the status the server reports through mcstatus."""

    config_entry: MinecraftServerConfigEntry
    _api: MinecraftServer

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: MinecraftServerConfigEntry,
    ) -> None:
        """Initialize coordinator instance."""

        super().__init__(
            hass=hass,
            name=config_entry.title,
            config_entry=config_entry,
            logger=_LOGGER,
            update_interval=SCAN_INTERVAL,
        )

    @override
    async def _async_setup(self) -> None:
        """Set up the Minecraft Server data coordinator."""
        self._api = MinecraftServer(
            self.hass,
            self.config_entry.data.get(CONF_TYPE, MinecraftServerType.JAVA_EDITION),
            self.config_entry.data[CONF_ADDRESS],
        )

        try:
            await self._api.async_initialize()
        except MinecraftServerAddressError as error:
            raise ConfigEntryNotReady(f"Initialization failed: {error}") from error

    @override
    async def _async_update_data(self) -> MinecraftServerData:
        """Get updated data from the server."""
        try:
            return await self._api.async_get_data()
        except MinecraftServerDataError as error:
            raise UpdateFailed(error) from error


class MinecraftServerManagementCoordinator(DataUpdateCoordinator[MsmpClientResponse]):
    """Coordinator for the data the server reports through MSMP."""

    config_entry: MinecraftServerConfigEntry
    client: MsmpClient

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: MinecraftServerConfigEntry,
    ) -> None:
        """Initialize the coordinator and its MSMP client."""
        super().__init__(
            hass=hass,
            name=f"{config_entry.title} management",
            config_entry=config_entry,
            logger=_LOGGER,
            update_interval=MANAGEMENT_SCAN_INTERVAL,
        )

        self.client = MsmpClient(
            async_get_clientsession(self.hass),
            self.config_entry.data[CONF_MANAGEMENT_HOST],
            self.config_entry.data[CONF_MANAGEMENT_PORT],
            self.config_entry.data[CONF_MANAGEMENT_SECRET],
            tls=self.config_entry.data[CONF_MANAGEMENT_TLS],
        )

    @override
    async def _async_setup(self) -> None:
        """Set up the Minecraft Server management data coordinator."""
        await self.client.connect()

    @override
    async def _async_update_data(self) -> MsmpClientResponse:
        """Reconnect if the socket was closed, then fetch all MSMP values."""
        try:
            await self._async_connect_if_disconnected()
            return await self.client.get_all()
        except MsmpAuthError as error:
            raise UpdateFailed(f"Management secret was rejected: {error}") from error
        except MsmpConnectionError as error:
            # A timed-out socket can still look open, so force a new one next poll
            await self.client.close()
            raise UpdateFailed(f"Management connection failed: {error}") from error
        except MsmpError as error:
            raise UpdateFailed(f"Management request failed: {error}") from error

    async def _async_connect_if_disconnected(self) -> None:
        """Open a new socket if there is none or the server closed it."""
        if not self.client.connected:
            await self.client.connect()

    @override
    async def async_shutdown(self) -> None:
        """Stop polling and close the MSMP socket."""
        await super().async_shutdown()
        await self.client.close()
