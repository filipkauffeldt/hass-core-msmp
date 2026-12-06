"""Minimal MSMP WebSocket client.

This module must not import anything from Home Assistant.
"""

from collections.abc import Callable
from typing import Any, Self, TypeVar

import aiohttp

from .exceptions import MsmpRequestError
from .models import (
    MsmpAcceptTransfers,
    MsmpAllowFlight,
    MsmpClientResponse,
    MsmpEntityBroadcastRange,
    MsmpForceGameMode,
    MsmpGameMode,
    MsmpGameRules,
    MsmpHideOnlinePlayers,
    MsmpOperatorUserPermissionLevel,
    MsmpPlayerIdleTimeout,
    MsmpServerSettings,
    MsmpServerStatus,
    MsmpSimulationDistance,
    MsmpSpawnProtectionRadius,
    MsmpStatusHeartbeatInterval,
    MsmpStatusReplies,
    MsmpViewDistance,
)
from .ws_connection import DEFAULT_TLS, WsConnection

_ResultT = TypeVar("_ResultT")


def _parse_result(
    result: object, parser: Callable[[object], _ResultT], description: str
) -> _ResultT:
    """Parse a server response and report malformed results as request errors."""
    try:
        return parser(result)
    except (KeyError, TypeError, ValueError) as err:
        raise MsmpRequestError(
            f"Unexpected {description} response: {result!r}"
        ) from err


class MsmpClient:
    """Client for the Minecraft Server Management Protocol."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        port: int,
        secret: str,
        *,
        tls: bool = DEFAULT_TLS,
    ) -> None:
        """Initialize the client. The session is owned by the caller."""
        self._connection = WsConnection(session, host, port, secret, tls=tls)

    @property
    def connected(self) -> bool:
        """Return True if the WebSocket is open."""
        return self._connection.connected

    async def connect(self) -> None:
        """Open the WebSocket, authenticating with the bearer token."""
        await self._connection.connect()

    async def call(
        self, method: str, params: dict[str, Any] | list[Any] | None = None
    ) -> Any:
        """Call a method and return its result.

        Calls can run concurrently. Raises MsmpRequestError if the server
        answers with an error, and MsmpConnectionError if the connection fails
        or the call times out.
        """
        return await self._connection.call(method, params)

    async def get_server_status(self) -> MsmpServerStatus:
        """Return the state of the server.

        Raises MsmpRequestError if the server's answer is not a valid status.
        """
        result = await self.call("minecraft:server/status")

        return _parse_result(result, MsmpServerStatus.from_result, "server status")

    async def get_game_rules(self) -> MsmpGameRules:
        """Return the server's game rules."""
        result = await self.call("minecraft:gamerules")

        return _parse_result(result, MsmpGameRules.from_result, "game rules")

    async def get_player_idle_timeout(self) -> MsmpPlayerIdleTimeout:
        """Return the number of seconds a player can be inactive before being kicked."""
        result = await self.call("minecraft:serversettings/player_idle_timeout")

        return _parse_result(
            result, MsmpPlayerIdleTimeout.from_result, "player idle timeout"
        )

    async def get_allow_flight(self) -> MsmpAllowFlight:
        """Return whether players are allowed to fly in survival."""
        result = await self.call("minecraft:serversettings/allow_flight")

        return _parse_result(result, MsmpAllowFlight.from_result, "allow flight")

    async def get_spawn_protection_radius(self) -> MsmpSpawnProtectionRadius:
        """Return the spawn protection radius."""
        result = await self.call("minecraft:serversettings/spawn_protection_radius")

        return _parse_result(
            result, MsmpSpawnProtectionRadius.from_result, "spawn protection radius"
        )

    async def get_force_game_mode(self) -> MsmpForceGameMode:
        """Return whether players are forced to use the server's default game mode."""
        result = await self.call("minecraft:serversettings/force_game_mode")

        return _parse_result(result, MsmpForceGameMode.from_result, "force game mode")

    async def get_game_mode(self) -> MsmpGameMode:
        """Return the game mode.

        Raises MsmpRequestError if the server's answer is not a valid game mode.
        """
        result = await self.call("minecraft:serversettings/game_mode")

        return _parse_result(result, MsmpGameMode.from_result, "server game mode")

    async def get_view_distance(self) -> MsmpViewDistance:
        """Return server's view distance in chunks."""
        result = await self.call("minecraft:serversettings/view_distance")

        return _parse_result(result, MsmpViewDistance.from_result, "view distance")

    async def get_simulation_distance(self) -> MsmpSimulationDistance:
        """Return server's simulation distance in chunks."""
        result = await self.call("minecraft:serversettings/simulation_distance")

        return _parse_result(
            result, MsmpSimulationDistance.from_result, "simulation distance"
        )

    async def get_accept_transfers(self) -> MsmpAcceptTransfers:
        """Return whether player transfers from other servers are accepted."""
        result = await self.call("minecraft:serversettings/accept_transfers")

        return _parse_result(
            result, MsmpAcceptTransfers.from_result, "accept transfers"
        )

    async def get_status_heartbeat_interval(self) -> MsmpStatusHeartbeatInterval:
        """Return the status heartbeat interval in seconds."""
        result = await self.call("minecraft:serversettings/status_heartbeat_interval")

        return _parse_result(
            result, MsmpStatusHeartbeatInterval.from_result, "status heartbeat interval"
        )

    async def get_operator_user_permission_level(
        self,
    ) -> MsmpOperatorUserPermissionLevel:
        """Return the permission level assigned to server operators."""
        result = await self.call(
            "minecraft:serversettings/operator_user_permission_level"
        )

        return _parse_result(
            result,
            MsmpOperatorUserPermissionLevel.from_result,
            "operator user permission level",
        )

    async def get_hide_online_players(self) -> MsmpHideOnlinePlayers:
        """Return whether online players are hidden in the server status."""
        result = await self.call("minecraft:serversettings/hide_online_players")

        return _parse_result(
            result, MsmpHideOnlinePlayers.from_result, "hide online players"
        )

    async def get_status_replies(self) -> MsmpStatusReplies:
        """Return whether the server responds to status requests."""
        result = await self.call("minecraft:serversettings/status_replies")

        return _parse_result(result, MsmpStatusReplies.from_result, "status replies")

    async def get_entity_broadcast_range(self) -> MsmpEntityBroadcastRange:
        """Return the entity broadcast range percentage."""
        result = await self.call("minecraft:serversettings/entity_broadcast_range")

        return _parse_result(
            result, MsmpEntityBroadcastRange.from_result, "entity broadcast range"
        )

    async def get_all(self) -> MsmpClientResponse:
        """Return all available endpoints.

        Raises MsmpRequestError if any server's answer is not valid.
        """
        return MsmpClientResponse(
            server_status=await self.get_server_status(),
            game_rules=await self.get_game_rules(),
            server_settings=MsmpServerSettings(
                player_idle_timeout=await self.get_player_idle_timeout(),
                allow_flight=await self.get_allow_flight(),
                spawn_protection_radius=await self.get_spawn_protection_radius(),
                force_game_mode=await self.get_force_game_mode(),
                game_mode=await self.get_game_mode(),
                view_distance=await self.get_view_distance(),
                simulation_distance=await self.get_simulation_distance(),
                accept_transfers=await self.get_accept_transfers(),
                status_heartbeat_interval=await self.get_status_heartbeat_interval(),
                operator_user_permission_level=await self.get_operator_user_permission_level(),
                hide_online_players=await self.get_hide_online_players(),
                status_replies=await self.get_status_replies(),
                entity_broadcast_range=await self.get_entity_broadcast_range(),
            ),
        )

    async def close(self) -> None:
        """Close the WebSocket cleanly. Safe to call more than once."""
        await self._connection.close()

    async def __aenter__(self) -> Self:
        """Connect when entering the context."""
        await self.connect()
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        """Close when leaving the context."""
        await self.close()
