"""Minimal MSMP WebSocket client.

This module must not import anything from Home Assistant.
"""

import asyncio
from collections.abc import Awaitable, Callable
import logging
from typing import Any, Self, TypeVar

import aiohttp

from .exceptions import MsmpError, MsmpRequestError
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

_ResultT = TypeVar("_ResultT")
_LOGGER = logging.getLogger(__name__)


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


def _parse_list_result(
    result: object, parser: Callable[[object], _ResultT], description: str
) -> list[_ResultT]:
    """Parse a server response array and report malformed results as request errors."""
    if not isinstance(result, list):
        raise MsmpRequestError(f"Unexpected {description} response: {result!r}")

    try:
        return [parser(entry) for entry in result]
    except (KeyError, TypeError, ValueError) as err:
        raise MsmpRequestError(
            f"Unexpected {description} response: {result!r}"
        ) from err


def _unwrap_endpoint_result(result: _ResultT | MsmpError | None) -> _ResultT | None:
    """Re-raise an MSMP error returned by an endpoint task."""
    if isinstance(result, MsmpError):
        raise result
    return result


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

    async def get_allowlist(self) -> list[MsmpPlayer]:
        """Return the players on the allowlist."""
        result = await self.call("minecraft:allowlist")

        return _parse_list_result(result, MsmpPlayer.from_result, "allowlist")

    async def get_bans(self) -> list[MsmpUserBan]:
        """Return the banned players."""
        result = await self.call("minecraft:bans")

        return _parse_list_result(result, MsmpUserBan.from_result, "bans")

    async def get_ip_bans(self) -> list[MsmpIpBan]:
        """Return the banned IP addresses."""
        result = await self.call("minecraft:ip_bans")

        return _parse_list_result(result, MsmpIpBan.from_result, "IP bans")

    async def get_players(self) -> list[MsmpPlayer]:
        """Return the connected players."""
        result = await self.call("minecraft:players")

        return _parse_list_result(result, MsmpPlayer.from_result, "players")

    async def get_operators(self) -> list[MsmpOperator]:
        """Return the server's operators."""
        result = await self.call("minecraft:operators")

        return _parse_list_result(result, MsmpOperator.from_result, "operators")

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

    async def _get_endpoint(
        self, getter: Callable[[], Awaitable[_ResultT]], description: str
    ) -> _ResultT | MsmpError | None:
        """Convert request errors to None and return other MSMP errors."""
        try:
            return await getter()
        except MsmpRequestError as err:
            _LOGGER.warning("MSMP endpoint %s failed: %s", description, err)
            return None
        except MsmpError as err:
            return err

    async def get_autosave(self) -> MsmpAutosave:
        """Return whether automatic world saving is enabled."""
        result = await self.call("minecraft:serversettings/autosave")

        return _parse_result(result, MsmpAutosave.from_result, "autosave")

    async def get_difficulty(self) -> MsmpDifficulty:
        """Return the difficulty level.

        Raises MsmpRequestError if the server's answer is not a valid difficulty.
        """
        result = await self.call("minecraft:serversettings/difficulty")

        return _parse_result(result, MsmpDifficulty.from_result, "server difficulty")

    async def get_enforce_allowlist(self) -> MsmpEnforceAllowlist:
        """Return whether the allowlist is enforced."""
        result = await self.call("minecraft:serversettings/enforce_allowlist")

        return _parse_result(
            result, MsmpEnforceAllowlist.from_result, "enforce allowlist"
        )

    async def get_use_allowlist(self) -> MsmpUseAllowlist:
        """Return whether the allowlist is used."""
        result = await self.call("minecraft:serversettings/use_allowlist")

        return _parse_result(result, MsmpUseAllowlist.from_result, "use allowlist")

    async def get_max_players(self) -> MsmpMaxPlayers:
        """Return the maximum number of players allowed on the server."""
        result = await self.call("minecraft:serversettings/max_players")

        return _parse_result(result, MsmpMaxPlayers.from_result, "max players")

    async def get_pause_when_empty_seconds(self) -> MsmpPauseWhenEmptySeconds:
        """Return the seconds before the game pauses when no players are online."""
        result = await self.call("minecraft:serversettings/pause_when_empty_seconds")

        return _parse_result(
            result, MsmpPauseWhenEmptySeconds.from_result, "pause when empty seconds"
        )

    async def get_all(self) -> MsmpClientResponse:
        """Return all endpoints, leaving failed request-level results as None.

        Connection errors still propagate so the caller can reconnect.
        """
        async with asyncio.TaskGroup() as task_group:
            server_status = task_group.create_task(
                self._get_endpoint(self.get_server_status, "server status")
            )
            game_rules = task_group.create_task(
                self._get_endpoint(self.get_game_rules, "game rules")
            )
            player_idle_timeout = task_group.create_task(
                self._get_endpoint(self.get_player_idle_timeout, "player idle timeout")
            )
            allow_flight = task_group.create_task(
                self._get_endpoint(self.get_allow_flight, "allow flight")
            )
            spawn_protection_radius = task_group.create_task(
                self._get_endpoint(
                    self.get_spawn_protection_radius, "spawn protection radius"
                )
            )
            force_game_mode = task_group.create_task(
                self._get_endpoint(self.get_force_game_mode, "force game mode")
            )
            game_mode = task_group.create_task(
                self._get_endpoint(self.get_game_mode, "game mode")
            )
            view_distance = task_group.create_task(
                self._get_endpoint(self.get_view_distance, "view distance")
            )
            simulation_distance = task_group.create_task(
                self._get_endpoint(self.get_simulation_distance, "simulation distance")
            )
            accept_transfers = task_group.create_task(
                self._get_endpoint(self.get_accept_transfers, "accept transfers")
            )
            status_heartbeat_interval = task_group.create_task(
                self._get_endpoint(
                    self.get_status_heartbeat_interval, "status heartbeat interval"
                )
            )
            operator_user_permission_level = task_group.create_task(
                self._get_endpoint(
                    self.get_operator_user_permission_level,
                    "operator user permission level",
                )
            )
            hide_online_players = task_group.create_task(
                self._get_endpoint(self.get_hide_online_players, "hide online players")
            )
            status_replies = task_group.create_task(
                self._get_endpoint(self.get_status_replies, "status replies")
            )
            entity_broadcast_range = task_group.create_task(
                self._get_endpoint(
                    self.get_entity_broadcast_range, "entity broadcast range"
                )
            )
            allowlist = task_group.create_task(
                self._get_endpoint(self.get_allowlist, "allowlist")
            )
            bans = task_group.create_task(self._get_endpoint(self.get_bans, "bans"))
            ip_bans = task_group.create_task(
                self._get_endpoint(self.get_ip_bans, "IP bans")
            )
            players = task_group.create_task(
                self._get_endpoint(self.get_players, "players")
            )
            operators = task_group.create_task(
                self._get_endpoint(self.get_operators, "operators")
            )
            autosave = task_group.create_task(
                self._get_endpoint(self.get_autosave, "autosave")
            )
            difficulty = task_group.create_task(
                self._get_endpoint(self.get_difficulty, "difficulty")
            )
            enforce_allowlist = task_group.create_task(
                self._get_endpoint(self.get_enforce_allowlist, "enforce allowlist")
            )
            use_allowlist = task_group.create_task(
                self._get_endpoint(self.get_use_allowlist, "use allowlist")
            )
            max_players = task_group.create_task(
                self._get_endpoint(self.get_max_players, "max players")
            )
            pause_when_empty_seconds = task_group.create_task(
                self._get_endpoint(
                    self.get_pause_when_empty_seconds, "pause when empty seconds"
                )
            )

        return MsmpClientResponse(
            server_status=_unwrap_endpoint_result(server_status.result()),
            game_rules=_unwrap_endpoint_result(game_rules.result()),
            allowlist=_unwrap_endpoint_result(allowlist.result()),
            bans=_unwrap_endpoint_result(bans.result()),
            ip_bans=_unwrap_endpoint_result(ip_bans.result()),
            players=_unwrap_endpoint_result(players.result()),
            operators=_unwrap_endpoint_result(operators.result()),
            server_settings=MsmpServerSettings(
                player_idle_timeout=_unwrap_endpoint_result(
                    player_idle_timeout.result()
                ),
                allow_flight=_unwrap_endpoint_result(allow_flight.result()),
                spawn_protection_radius=_unwrap_endpoint_result(
                    spawn_protection_radius.result()
                ),
                force_game_mode=_unwrap_endpoint_result(force_game_mode.result()),
                game_mode=_unwrap_endpoint_result(game_mode.result()),
                view_distance=_unwrap_endpoint_result(view_distance.result()),
                simulation_distance=_unwrap_endpoint_result(
                    simulation_distance.result()
                ),
                accept_transfers=_unwrap_endpoint_result(accept_transfers.result()),
                status_heartbeat_interval=_unwrap_endpoint_result(
                    status_heartbeat_interval.result()
                ),
                operator_user_permission_level=_unwrap_endpoint_result(
                    operator_user_permission_level.result()
                ),
                hide_online_players=_unwrap_endpoint_result(
                    hide_online_players.result()
                ),
                status_replies=_unwrap_endpoint_result(status_replies.result()),
                entity_broadcast_range=_unwrap_endpoint_result(
                    entity_broadcast_range.result()
                ),
                autosave=_unwrap_endpoint_result(autosave.result()),
                difficulty=_unwrap_endpoint_result(difficulty.result()),
                enforce_allowlist=_unwrap_endpoint_result(enforce_allowlist.result()),
                use_allowlist=_unwrap_endpoint_result(use_allowlist.result()),
                max_players=_unwrap_endpoint_result(max_players.result()),
                pause_when_empty_seconds=_unwrap_endpoint_result(
                    pause_when_empty_seconds.result()
                ),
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
