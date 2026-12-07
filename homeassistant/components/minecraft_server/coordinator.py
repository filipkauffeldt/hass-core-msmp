"""The Minecraft Server integration."""

from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import Any, override

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_TYPE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
)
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
from .msmp.exceptions import (
    MsmpAuthError,
    MsmpConnectionError,
    MsmpError,
    MsmpRequestError,
)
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
    async def _async_update_data(self) -> MsmpClientResponse:
        """Fetch all MSMP values, replacing a dead socket if needed."""
        try:
            return await self._async_get_all()
        except MsmpAuthError as error:
            raise ConfigEntryAuthFailed from error
        except MsmpConnectionError as error:
            await self.client.close()
            raise UpdateFailed(f"Management connection failed: {error}") from error
        except MsmpError as error:
            raise UpdateFailed(f"Management request failed: {error}") from error

    async def _async_get_all(self) -> MsmpClientResponse:
        """Fetch over the open socket, or over a new one if that socket fails."""
        if self.client.connected:
            try:
                return await self.client.get_all()
            except MsmpConnectionError:
                # A socket that times out can still look open
                await self.client.close()
        await self.client.connect()
        return await self.client.get_all()

    async def async_call(
        self, method: str, params: dict[str, Any] | list[Any] | None = None
    ) -> Any:
        """Call an MSMP method for an action and refresh on success.

        Auth failures start a reauth flow, a lost socket is closed, and
        remaining errors surface as HomeAssistantError for the user.
        """
        try:
            result = await self.client.call(method, params)
        except MsmpAuthError as error:
            raise ConfigEntryAuthFailed from error
        except MsmpConnectionError as error:
            await self.client.close()
            raise HomeAssistantError(
                f"Management connection failed: {error}"
            ) from error
        except MsmpRequestError as error:
            raise HomeAssistantError(f"Management request failed: {error}") from error

        await self.async_request_refresh()
        return result

    @override
    async def async_shutdown(self) -> None:
        """Stop polling and close the MSMP socket."""
        await super().async_shutdown()
        await self.client.close()
