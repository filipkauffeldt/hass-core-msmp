"""Minimal MSMP WebSocket client.

This module must not import anything from Home Assistant.
"""

from collections.abc import Callable
from typing import Any, Self

import aiohttp

from .exceptions import MsmpRequestError
from .models import (
    MsmpAcceptTransfers,
    MsmpAllowFlight,
    MsmpAutosave,
    MsmpClientResponse,
    MsmpDifficulty,
    MsmpEnforceAllowlist,
    MsmpEntityBroadcastRange,
    MsmpForceGameMode,
    MsmpGameMode,
    MsmpGameRules,
    MsmpHideOnlinePlayers,
    MsmpIpBan,
    MsmpMaxPlayers,
    MsmpOperator,
    MsmpOperatorUserPermissionLevel,
    MsmpPauseWhenEmptySeconds,
    MsmpPlayer,
    MsmpPlayerIdleTimeout,
    MsmpServerSettings,
    MsmpServerStatus,
    MsmpSimulationDistance,
    MsmpSpawnProtectionRadius,
    MsmpStatusHeartbeatInterval,
    MsmpStatusReplies,
    MsmpUseAllowlist,
    MsmpUserBan,
    MsmpViewDistance,
)
from .ws_connection import DEFAULT_TLS, WsConnection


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

    async def _get[T](self, method: str, parse: Callable[[Any], T]) -> T:
        """Call a method and parse its result.

        Raises MsmpRequestError if the result does not have the expected shape.
        """
        result = await self.call(method)
        try:
            return parse(result)
        except (KeyError, TypeError, ValueError) as err:
            raise MsmpRequestError(f"Unexpected {method} response: {result!r}") from err

    async def get_server_status(self) -> MsmpServerStatus:
        """Return the state of the server."""
        return await self._get("minecraft:server/status", MsmpServerStatus.from_result)

    async def get_game_rules(self) -> MsmpGameRules:
        """Return the server's game rules."""
        return await self._get("minecraft:gamerules", MsmpGameRules.from_result)

    async def get_allowlist(self) -> list[MsmpPlayer]:
        """Return the players on the allowlist."""
        return await self._get(
            "minecraft:allowlist",
            lambda result: [MsmpPlayer.from_result(entry) for entry in result],
        )

    async def get_bans(self) -> list[MsmpUserBan]:
        """Return the banned players."""
        return await self._get(
            "minecraft:bans",
            lambda result: [MsmpUserBan.from_result(entry) for entry in result],
        )

    async def get_ip_bans(self) -> list[MsmpIpBan]:
        """Return the banned IP addresses."""
        return await self._get(
            "minecraft:ip_bans",
            lambda result: [MsmpIpBan.from_result(entry) for entry in result],
        )

    async def get_players(self) -> list[MsmpPlayer]:
        """Return the connected players."""
        return await self._get(
            "minecraft:players",
            lambda result: [MsmpPlayer.from_result(entry) for entry in result],
        )

    async def get_operators(self) -> list[MsmpOperator]:
        """Return the server's operators."""
        return await self._get(
            "minecraft:operators",
            lambda result: [MsmpOperator.from_result(entry) for entry in result],
        )

    async def get_player_idle_timeout(self) -> MsmpPlayerIdleTimeout:
        """Return the number of seconds a player can be inactive before being kicked."""
        return await self._get(
            "minecraft:serversettings/player_idle_timeout",
            MsmpPlayerIdleTimeout.from_result,
        )

    async def get_allow_flight(self) -> MsmpAllowFlight:
        """Return whether players are allowed to fly in survival."""
        return await self._get(
            "minecraft:serversettings/allow_flight", MsmpAllowFlight.from_result
        )

    async def get_spawn_protection_radius(self) -> MsmpSpawnProtectionRadius:
        """Return the spawn protection radius."""
        return await self._get(
            "minecraft:serversettings/spawn_protection_radius",
            MsmpSpawnProtectionRadius.from_result,
        )

    async def get_force_game_mode(self) -> MsmpForceGameMode:
        """Return whether players are forced to use the server's default game mode."""
        return await self._get(
            "minecraft:serversettings/force_game_mode", MsmpForceGameMode.from_result
        )

    async def get_game_mode(self) -> MsmpGameMode:
        """Return the game mode.

        Raises MsmpRequestError if the server's answer is not a valid game mode.
        """
        return await self._get(
            "minecraft:serversettings/game_mode", MsmpGameMode.from_result
        )

    async def get_view_distance(self) -> MsmpViewDistance:
        """Return server's view distance in chunks."""
        return await self._get(
            "minecraft:serversettings/view_distance", MsmpViewDistance.from_result
        )

    async def get_simulation_distance(self) -> MsmpSimulationDistance:
        """Return server's simulation distance in chunks."""
        return await self._get(
            "minecraft:serversettings/simulation_distance",
            MsmpSimulationDistance.from_result,
        )

    async def get_accept_transfers(self) -> MsmpAcceptTransfers:
        """Return whether player transfers from other servers are accepted."""
        return await self._get(
            "minecraft:serversettings/accept_transfers", MsmpAcceptTransfers.from_result
        )

    async def get_status_heartbeat_interval(self) -> MsmpStatusHeartbeatInterval:
        """Return the status heartbeat interval in seconds."""
        return await self._get(
            "minecraft:serversettings/status_heartbeat_interval",
            MsmpStatusHeartbeatInterval.from_result,
        )

    async def get_operator_user_permission_level(
        self,
    ) -> MsmpOperatorUserPermissionLevel:
        """Return the permission level assigned to server operators."""
        return await self._get(
            "minecraft:serversettings/operator_user_permission_level",
            MsmpOperatorUserPermissionLevel.from_result,
        )

    async def get_hide_online_players(self) -> MsmpHideOnlinePlayers:
        """Return whether online players are hidden in the server status."""
        return await self._get(
            "minecraft:serversettings/hide_online_players",
            MsmpHideOnlinePlayers.from_result,
        )

    async def get_status_replies(self) -> MsmpStatusReplies:
        """Return whether the server responds to status requests."""
        return await self._get(
            "minecraft:serversettings/status_replies", MsmpStatusReplies.from_result
        )

    async def get_entity_broadcast_range(self) -> MsmpEntityBroadcastRange:
        """Return the entity broadcast range percentage."""
        return await self._get(
            "minecraft:serversettings/entity_broadcast_range",
            MsmpEntityBroadcastRange.from_result,
        )

    async def get_autosave(self) -> MsmpAutosave:
        """Return whether automatic world saving is enabled."""
        return await self._get(
            "minecraft:serversettings/autosave", MsmpAutosave.from_result
        )

    async def get_difficulty(self) -> MsmpDifficulty:
        """Return the difficulty level.

        Raises MsmpRequestError if the server's answer is not a valid difficulty.
        """
        return await self._get(
            "minecraft:serversettings/difficulty", MsmpDifficulty.from_result
        )

    async def get_enforce_allowlist(self) -> MsmpEnforceAllowlist:
        """Return whether the allowlist is enforced."""
        return await self._get(
            "minecraft:serversettings/enforce_allowlist",
            MsmpEnforceAllowlist.from_result,
        )

    async def get_use_allowlist(self) -> MsmpUseAllowlist:
        """Return whether the allowlist is used."""
        return await self._get(
            "minecraft:serversettings/use_allowlist", MsmpUseAllowlist.from_result
        )

    async def get_max_players(self) -> MsmpMaxPlayers:
        """Return the maximum number of players allowed on the server."""
        return await self._get(
            "minecraft:serversettings/max_players", MsmpMaxPlayers.from_result
        )

    async def get_pause_when_empty_seconds(self) -> MsmpPauseWhenEmptySeconds:
        """Return the seconds before the game pauses when no players are online."""
        return await self._get(
            "minecraft:serversettings/pause_when_empty_seconds",
            MsmpPauseWhenEmptySeconds.from_result,
        )

    async def get_all(self) -> MsmpClientResponse:
        """Return all available endpoints.

        Raises MsmpRequestError if any server's answer is not valid.
        """
        return MsmpClientResponse(
            server_status=await self.get_server_status(),
            game_rules=await self.get_game_rules(),
            allowlist=await self.get_allowlist(),
            bans=await self.get_bans(),
            ip_bans=await self.get_ip_bans(),
            players=await self.get_players(),
            operators=await self.get_operators(),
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
                autosave=await self.get_autosave(),
                difficulty=await self.get_difficulty(),
                enforce_allowlist=await self.get_enforce_allowlist(),
                use_allowlist=await self.get_use_allowlist(),
                max_players=await self.get_max_players(),
                pause_when_empty_seconds=await self.get_pause_when_empty_seconds(),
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
