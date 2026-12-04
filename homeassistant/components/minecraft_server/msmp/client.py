"""Minimal MSMP WebSocket client.

This module must not import anything from Home Assistant.
"""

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

    async def get_server_status(self) -> MsmpServerStatus:
        """Return the state of the server.

        Raises MsmpRequestError if the server's answer is not a valid status.
        """
        result = await self.call("minecraft:server/status")

        try:
            return MsmpServerStatus.from_result(result)
        except (KeyError, TypeError) as err:
            raise MsmpRequestError(
                f"Unexpected server status response: {result!r}"
            ) from err

    async def get_game_rules(self) -> MsmpGameRules:
        """Return the server's game rules."""
        result = await self.call("minecraft:gamerules")

        try:
            return MsmpGameRules.from_result(result)
        except (KeyError, TypeError) as err:
            raise MsmpRequestError(
                f"Unexpected game rules response: {result!r}"
            ) from err

    async def get_allowlist(self) -> list[MsmpPlayer]:
        """Return the players on the allowlist."""
        result = await self.call("minecraft:allowlist")

        return [MsmpPlayer.from_result(player) for player in result]

    async def get_bans(self) -> list[MsmpUserBan]:
        """Return the banned players."""
        result = await self.call("minecraft:bans")

        return [MsmpUserBan.from_result(ban) for ban in result]

    async def get_ip_bans(self) -> list[MsmpIpBan]:
        """Return the banned IP addresses."""
        result = await self.call("minecraft:ip_bans")

        return [MsmpIpBan.from_result(ip_ban) for ip_ban in result]

    async def get_players(self) -> list[MsmpPlayer]:
        """Return the connected players."""
        result = await self.call("minecraft:players")

        return [MsmpPlayer.from_result(player) for player in result]

    async def get_operators(self) -> list[MsmpOperator]:
        """Return the server's operators."""
        result = await self.call("minecraft:operators")

        return [MsmpOperator.from_result(operator) for operator in result]

    async def get_player_idle_timeout(self) -> MsmpPlayerIdleTimeout:
        """Return the number of seconds a player can be inactive before being kicked."""
        result = await self.call("minecraft:serversettings/player_idle_timeout")

        return MsmpPlayerIdleTimeout.from_result(result)

    async def get_allow_flight(self) -> MsmpAllowFlight:
        """Return whether players are allowed to fly in survival."""
        result = await self.call("minecraft:serversettings/allow_flight")

        return MsmpAllowFlight.from_result(result)

    async def get_spawn_protection_radius(self) -> MsmpSpawnProtectionRadius:
        """Return the spawn protection radius."""
        result = await self.call("minecraft:serversettings/spawn_protection_radius")

        return MsmpSpawnProtectionRadius.from_result(result)

    async def get_force_game_mode(self) -> MsmpForceGameMode:
        """Return whether players are forced to use the server's default game mode."""
        result = await self.call("minecraft:serversettings/force_game_mode")

        return MsmpForceGameMode.from_result(result)

    async def get_game_mode(self) -> MsmpGameMode:
        """Return the game mode.

        Raises MsmpRequestError if the server's answer is not a valid game mode.
        """
        result = await self.call("minecraft:serversettings/game_mode")

        try:
            return MsmpGameMode.from_result(result)
        except (KeyError, TypeError, ValueError) as err:
            raise MsmpRequestError(
                f"Unexpected server game mode response: {result!r}"
            ) from err

    async def get_view_distance(self) -> MsmpViewDistance:
        """Return server's view distance in chunks."""
        result = await self.call("minecraft:serversettings/view_distance")

        return MsmpViewDistance.from_result(result)

    async def get_simulation_distance(self) -> MsmpSimulationDistance:
        """Return server's simulation distance in chunks."""
        result = await self.call("minecraft:serversettings/simulation_distance")

        return MsmpSimulationDistance.from_result(result)

    async def get_accept_transfers(self) -> MsmpAcceptTransfers:
        """Return whether player transfers from other servers are accepted."""
        result = await self.call("minecraft:serversettings/accept_transfers")

        return MsmpAcceptTransfers.from_result(result)

    async def get_status_heartbeat_interval(self) -> MsmpStatusHeartbeatInterval:
        """Return the status heartbeat interval in seconds."""
        result = await self.call("minecraft:serversettings/status_heartbeat_interval")

        return MsmpStatusHeartbeatInterval.from_result(result)

    async def get_operator_user_permission_level(
        self,
    ) -> MsmpOperatorUserPermissionLevel:
        """Return the permission level assigned to server operators."""
        result = await self.call(
            "minecraft:serversettings/operator_user_permission_level"
        )

        return MsmpOperatorUserPermissionLevel.from_result(result)

    async def get_hide_online_players(self) -> MsmpHideOnlinePlayers:
        """Return whether online players are hidden in the server status."""
        result = await self.call("minecraft:serversettings/hide_online_players")

        return MsmpHideOnlinePlayers.from_result(result)

    async def get_status_replies(self) -> MsmpStatusReplies:
        """Return whether the server responds to status requests."""
        result = await self.call("minecraft:serversettings/status_replies")

        return MsmpStatusReplies.from_result(result)

    async def get_entity_broadcast_range(self) -> MsmpEntityBroadcastRange:
        """Return the entity broadcast range percentage."""
        result = await self.call("minecraft:serversettings/entity_broadcast_range")

        return MsmpEntityBroadcastRange.from_result(result)

    async def get_autosave(self) -> MsmpAutosave:
        """Return whether automatic world saving is enabled."""
        result = await self.call("minecraft:serversettings/autosave")

        return MsmpAutosave.from_result(result)

    async def get_difficulty(self) -> MsmpDifficulty:
        """Return the difficulty level.

        Raises MsmpRequestError if the server's answer is not a valid difficulty.
        """
        result = await self.call("minecraft:serversettings/difficulty")

        try:
            return MsmpDifficulty.from_result(result)
        except (TypeError, ValueError) as err:
            raise MsmpRequestError(
                f"Unexpected server difficulty response: {result!r}"
            ) from err

    async def get_enforce_allowlist(self) -> MsmpEnforceAllowlist:
        """Return whether the allowlist is enforced."""
        result = await self.call("minecraft:serversettings/enforce_allowlist")

        return MsmpEnforceAllowlist.from_result(result)

    async def get_use_allowlist(self) -> MsmpUseAllowlist:
        """Return whether the allowlist is used."""
        result = await self.call("minecraft:serversettings/use_allowlist")

        return MsmpUseAllowlist.from_result(result)

    async def get_max_players(self) -> MsmpMaxPlayers:
        """Return the maximum number of players allowed on the server."""
        result = await self.call("minecraft:serversettings/max_players")

        return MsmpMaxPlayers.from_result(result)

    async def get_pause_when_empty_seconds(self) -> MsmpPauseWhenEmptySeconds:
        """Return the seconds before the game pauses when no players are online."""
        result = await self.call("minecraft:serversettings/pause_when_empty_seconds")

        return MsmpPauseWhenEmptySeconds.from_result(result)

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
