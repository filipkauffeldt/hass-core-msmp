"""The Minecraft Server integration."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta
import logging
from typing import override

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
    DOMAIN,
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
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key="initialization_failed",
                translation_placeholders={
                    "address": self.config_entry.data[CONF_ADDRESS],
                    "error": str(error),
                },
            ) from error

    @override
    async def _async_update_data(self) -> MinecraftServerData:
        """Get updated data from the server."""
        try:
            return await self._api.async_get_data()
        except MinecraftServerDataError as error:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(error)},
            ) from error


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
        self._connect_lock = asyncio.Lock()

    @override
    async def _async_update_data(self) -> MsmpClientResponse:
        """Fetch all MSMP values, replacing a dead socket if needed."""
        try:
            return await self._async_get_all()
        except MsmpAuthError as error:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="management_auth_failed"
            ) from error
        except MsmpConnectionError as error:
            await self.client.close()
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="management_connection_failed",
                translation_placeholders={"error": str(error)},
            ) from error
        except MsmpError as error:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="management_request_failed",
                translation_placeholders={"error": str(error)},
            ) from error

    async def _async_get_all(self) -> MsmpClientResponse:
        """Fetch over the open socket, or over a new one if that socket fails."""
        if self.client.connected:
            try:
                return await self.client.get_all()
            except MsmpConnectionError:
                # A socket that times out can still look open
                await self.client.close()
        await self._async_ensure_connected()
        return await self.client.get_all()

    async def _async_ensure_connected(self) -> None:
        """Open the socket unless it is open, without racing another caller."""
        async with self._connect_lock:
            if not self.client.connected:
                await self.client.connect()

    async def async_execute[T](
        self,
        action: Callable[[MsmpClient], Awaitable[T]],
        patch: Callable[[MsmpClientResponse, T], MsmpClientResponse] | None = None,
    ) -> T:
        """Run a write action and apply its result to the coordinator data.

        Unlike a poll, a failed write is not retried, since the server may have
        applied it before the socket failed.
        """
        try:
            await self._async_ensure_connected()
            result = await action(self.client)
        except MsmpAuthError as error:
            # Raising ConfigEntryAuthFailed outside a refresh does not start reauth
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="management_auth_failed"
            ) from error
        except MsmpConnectionError as error:
            await self.client.close()
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="management_connection_failed",
                translation_placeholders={"error": str(error)},
            ) from error
        except MsmpRequestError as error:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="management_request_failed",
                translation_placeholders={"error": str(error)},
            ) from error

        if patch is not None:
            await self._async_apply(patch, result)
        return result

    async def _async_apply[T](
        self,
        patch: Callable[[MsmpClientResponse, T], MsmpClientResponse],
        result: T,
    ) -> None:
        """Patch the data with a write result, or poll if the data is stale."""
        if self.data is None or not self.last_update_success:
            await self.async_request_refresh()
            return
        self.async_set_updated_data(patch(self.data, result))

    @override
    async def async_shutdown(self) -> None:
        """Stop polling and close the MSMP socket."""
        await super().async_shutdown()
        await self.client.close()
