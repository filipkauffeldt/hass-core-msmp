"""Minimal MSMP WebSocket client.

This module must not import anything from Home Assistant.
"""

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from datetime import UTC, datetime
import logging
from typing import Any, Self

import aiohttp

from .exceptions import MsmpConnectionError, MsmpError, MsmpRequestError
from .models import (
    MsmpAcceptTransfers,
    MsmpAllowFlight,
    MsmpAutosave,
    MsmpClientResponse,
    MsmpDifficulty,
    MsmpDifficultyName,
    MsmpEnforceAllowlist,
    MsmpEntityBroadcastRange,
    MsmpForceGameMode,
    MsmpGameMode,
    MsmpGameModeName,
    MsmpGameRule,
    MsmpGameRules,
    MsmpHideOnlinePlayers,
    MsmpIpBan,
    MsmpMaxPlayers,
    MsmpMotd,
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

_LOGGER = logging.getLogger(__name__)


def _players(names: Iterable[str]) -> list[dict[str, str]]:
    """Return players for a request, selected by name."""
    return [{"name": name} for name in names]


def _list_of[T](parse: Callable[[Any], T]) -> Callable[[Any], list[T]]:
    """Return a parser for a list whose entries are parsed by `parse`."""

    def parse_list(result: Any) -> list[T]:
        if type(result) is not list:
            raise TypeError(f"Expected a list, got {result!r}")
        return [parse(entry) for entry in result]

    return parse_list


def _as_bool(result: Any) -> bool:
    if type(result) is not bool:
        raise TypeError(f"Expected a bool, got {result!r}")
    return result


def _ban_details(reason: str | None, expires: datetime | None) -> dict[str, str]:
    """Return the optional fields shared by player and IP bans."""
    details: dict[str, str] = {}
    if reason is not None:
        details["reason"] = reason
    if expires is not None:
        # The server parses a Java Instant, which wants a Z suffix
        details["expires"] = expires.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return details


async def _none_on_error[T](getter: Callable[[], Awaitable[T]]) -> T | None:
    """Return the getter's result, or None if it fails."""
    try:
        return await getter()
    except MsmpError as err:
        _LOGGER.debug("Optional MSMP call failed: %s", err)
        return None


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
        return self._parse(method, await self.call(method), parse)

    async def _set[T](self, method: str, param: Any, parse: Callable[[Any], T]) -> T:
        """Call a write method with its one parameter and parse the result.

        Every write method takes a single parameter, sent positionally.
        """
        return self._parse(method, await self.call(method, [param]), parse)

    @staticmethod
    def _parse[T](method: str, result: Any, parse: Callable[[Any], T]) -> T:
        try:
            return parse(result)
        except (AttributeError, KeyError, TypeError, ValueError) as err:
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
        """Return the number of minutes a player can be idle before being kicked."""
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

    async def get_motd(self) -> MsmpMotd:
        """Return the server's message of the day."""
        return await self._get("minecraft:serversettings/motd", MsmpMotd.from_result)

    async def set_player_idle_timeout(self, minutes: int) -> MsmpPlayerIdleTimeout:
        """Set the minutes a player can be idle before being kicked."""
        return await self._set(
            "minecraft:serversettings/player_idle_timeout/set",
            minutes,
            MsmpPlayerIdleTimeout.from_result,
        )

    async def set_allow_flight(self, allowed: bool) -> MsmpAllowFlight:
        """Set whether players are allowed to fly in survival."""
        return await self._set(
            "minecraft:serversettings/allow_flight/set",
            allowed,
            MsmpAllowFlight.from_result,
        )

    async def set_spawn_protection_radius(
        self, radius: int
    ) -> MsmpSpawnProtectionRadius:
        """Set the spawn protection radius."""
        return await self._set(
            "minecraft:serversettings/spawn_protection_radius/set",
            radius,
            MsmpSpawnProtectionRadius.from_result,
        )

    async def set_force_game_mode(self, force: bool) -> MsmpForceGameMode:
        """Set whether players are forced to use the server's default game mode."""
        return await self._set(
            "minecraft:serversettings/force_game_mode/set",
            force,
            MsmpForceGameMode.from_result,
        )

    async def set_game_mode(self, mode: MsmpGameModeName) -> MsmpGameMode:
        """Set the game mode."""
        return await self._set(
            "minecraft:serversettings/game_mode/set",
            mode.value,
            MsmpGameMode.from_result,
        )

    async def set_view_distance(self, distance: int) -> MsmpViewDistance:
        """Set the server's view distance in chunks."""
        return await self._set(
            "minecraft:serversettings/view_distance/set",
            distance,
            MsmpViewDistance.from_result,
        )

    async def set_simulation_distance(self, distance: int) -> MsmpSimulationDistance:
        """Set the server's simulation distance in chunks."""
        return await self._set(
            "minecraft:serversettings/simulation_distance/set",
            distance,
            MsmpSimulationDistance.from_result,
        )

    async def set_accept_transfers(self, accept: bool) -> MsmpAcceptTransfers:
        """Set whether player transfers from other servers are accepted."""
        return await self._set(
            "minecraft:serversettings/accept_transfers/set",
            accept,
            MsmpAcceptTransfers.from_result,
        )

    async def set_status_heartbeat_interval(
        self, seconds: int
    ) -> MsmpStatusHeartbeatInterval:
        """Set the status heartbeat interval in seconds."""
        return await self._set(
            "minecraft:serversettings/status_heartbeat_interval/set",
            seconds,
            MsmpStatusHeartbeatInterval.from_result,
        )

    async def set_operator_user_permission_level(
        self, level: int
    ) -> MsmpOperatorUserPermissionLevel:
        """Set the permission level assigned to server operators."""
        return await self._set(
            "minecraft:serversettings/operator_user_permission_level/set",
            level,
            MsmpOperatorUserPermissionLevel.from_result,
        )

    async def set_hide_online_players(self, hide: bool) -> MsmpHideOnlinePlayers:
        """Set whether online players are hidden in the server status."""
        return await self._set(
            "minecraft:serversettings/hide_online_players/set",
            hide,
            MsmpHideOnlinePlayers.from_result,
        )

    async def set_status_replies(self, enable: bool) -> MsmpStatusReplies:
        """Set whether the server responds to status requests."""
        return await self._set(
            "minecraft:serversettings/status_replies/set",
            enable,
            MsmpStatusReplies.from_result,
        )

    async def set_entity_broadcast_range(
        self, percentage: int
    ) -> MsmpEntityBroadcastRange:
        """Set the entity broadcast range percentage."""
        return await self._set(
            "minecraft:serversettings/entity_broadcast_range/set",
            percentage,
            MsmpEntityBroadcastRange.from_result,
        )

    async def set_autosave(self, enable: bool) -> MsmpAutosave:
        """Set whether automatic world saving is enabled."""
        return await self._set(
            "minecraft:serversettings/autosave/set", enable, MsmpAutosave.from_result
        )

    async def set_difficulty(self, difficulty: MsmpDifficultyName) -> MsmpDifficulty:
        """Set the difficulty level."""
        return await self._set(
            "minecraft:serversettings/difficulty/set",
            difficulty.value,
            MsmpDifficulty.from_result,
        )

    async def set_enforce_allowlist(self, enforce: bool) -> MsmpEnforceAllowlist:
        """Set whether the allowlist is enforced."""
        return await self._set(
            "minecraft:serversettings/enforce_allowlist/set",
            enforce,
            MsmpEnforceAllowlist.from_result,
        )

    async def set_use_allowlist(self, use: bool) -> MsmpUseAllowlist:
        """Set whether the allowlist is used."""
        return await self._set(
            "minecraft:serversettings/use_allowlist/set",
            use,
            MsmpUseAllowlist.from_result,
        )

    async def set_max_players(self, max_players: int) -> MsmpMaxPlayers:
        """Set the maximum number of players allowed on the server."""
        return await self._set(
            "minecraft:serversettings/max_players/set",
            max_players,
            MsmpMaxPlayers.from_result,
        )

    async def set_pause_when_empty_seconds(
        self, seconds: int
    ) -> MsmpPauseWhenEmptySeconds:
        """Set the seconds before the game pauses when no players are online."""
        return await self._set(
            "minecraft:serversettings/pause_when_empty_seconds/set",
            seconds,
            MsmpPauseWhenEmptySeconds.from_result,
        )

    async def set_motd(self, message: str) -> MsmpMotd:
        """Set the server's message of the day."""
        return await self._set(
            "minecraft:serversettings/motd/set", message, MsmpMotd.from_result
        )

    async def add_to_allowlist(self, names: Iterable[str]) -> list[MsmpPlayer]:
        """Add players to the allowlist and return the new allowlist."""
        return await self._set(
            "minecraft:allowlist/add",
            _players(names),
            _list_of(MsmpPlayer.from_result),
        )

    async def remove_from_allowlist(self, names: Iterable[str]) -> list[MsmpPlayer]:
        """Remove players from the allowlist and return the new allowlist."""
        return await self._set(
            "minecraft:allowlist/remove",
            _players(names),
            _list_of(MsmpPlayer.from_result),
        )

    async def ban_players(
        self,
        names: Iterable[str],
        *,
        reason: str | None = None,
        expires: datetime | None = None,
    ) -> list[MsmpUserBan]:
        """Ban players and return the new ban list."""
        details = _ban_details(reason, expires)
        return await self._set(
            "minecraft:bans/add",
            [{"player": player, **details} for player in _players(names)],
            _list_of(MsmpUserBan.from_result),
        )

    async def unban_players(self, names: Iterable[str]) -> list[MsmpUserBan]:
        """Unban players and return the new ban list."""
        return await self._set(
            "minecraft:bans/remove",
            _players(names),
            _list_of(MsmpUserBan.from_result),
        )

    async def ban_ips(
        self,
        *,
        ips: Iterable[str] = (),
        player_names: Iterable[str] = (),
        reason: str | None = None,
        expires: datetime | None = None,
    ) -> list[MsmpIpBan]:
        """Ban IP addresses and return the new IP ban list.

        A player name bans the IP address that player is connected from.
        """
        details = _ban_details(reason, expires)
        entries: list[dict[str, Any]] = [{"ip": ip, **details} for ip in ips]
        entries.extend(
            {"player": player, **details} for player in _players(player_names)
        )
        return await self._set(
            "minecraft:ip_bans/add", entries, _list_of(MsmpIpBan.from_result)
        )

    async def unban_ips(self, ips: Iterable[str]) -> list[MsmpIpBan]:
        """Unban IP addresses and return the new IP ban list."""
        return await self._set(
            "minecraft:ip_bans/remove", list(ips), _list_of(MsmpIpBan.from_result)
        )

    async def add_operators(
        self,
        names: Iterable[str],
        *,
        permission_level: int | None = None,
        bypasses_player_limit: bool | None = None,
    ) -> list[MsmpOperator]:
        """Make players operators and return the new operator list."""
        details: dict[str, Any] = {}
        if permission_level is not None:
            details["permissionLevel"] = permission_level
        if bypasses_player_limit is not None:
            details["bypassesPlayerLimit"] = bypasses_player_limit
        return await self._set(
            "minecraft:operators/add",
            [{"player": player, **details} for player in _players(names)],
            _list_of(MsmpOperator.from_result),
        )

    async def remove_operators(self, names: Iterable[str]) -> list[MsmpOperator]:
        """Remove players as operators and return the new operator list."""
        return await self._set(
            "minecraft:operators/remove",
            _players(names),
            _list_of(MsmpOperator.from_result),
        )

    async def kick_players(
        self, names: Iterable[str], *, message: str | None = None
    ) -> list[MsmpPlayer]:
        """Kick players and return the players that were kicked."""
        details = {} if message is None else {"message": {"literal": message}}
        return await self._set(
            "minecraft:players/kick",
            [{"player": player, **details} for player in _players(names)],
            _list_of(MsmpPlayer.from_result),
        )

    async def save(self, *, flush: bool = False) -> bool:
        """Save the world and return whether the server is saving."""
        return await self._set("minecraft:server/save", flush, _as_bool)

    async def stop(self) -> bool:
        """Stop the server and return whether it is stopping."""
        return await self._get("minecraft:server/stop", _as_bool)

    async def send_system_message(
        self,
        message: str,
        *,
        overlay: bool = False,
        player_names: Iterable[str] | None = None,
    ) -> bool:
        """Send a message to players, or to everyone if no players are given.

        An overlay message is shown above the hotbar instead of in the chat.
        """
        system_message: dict[str, Any] = {
            "message": {"literal": message},
            "overlay": overlay,
        }
        if player_names is not None:
            system_message["receivingPlayers"] = _players(player_names)
        return await self._set(
            "minecraft:server/system_message", system_message, _as_bool
        )

    async def update_game_rule(self, key: str, value: bool | int) -> MsmpGameRule:
        """Set a game rule and return it as the server now has it."""
        return await self._set(
            "minecraft:gamerules/update",
            {"key": key, "value": value},
            MsmpGameRule.from_result,
        )

    async def get_all(self) -> MsmpClientResponse:
        """Return all available endpoints, calling them concurrently.

        Raises if the server status fails or the connection is lost. Any other
        endpoint that fails is None in the response.
        """
        try:
            async with asyncio.TaskGroup() as tg:

                def optional[T](
                    getter: Callable[[], Awaitable[T]],
                ) -> asyncio.Task[T | None]:
                    return tg.create_task(_none_on_error(getter))

                status = tg.create_task(self.get_server_status())
                game_rules = optional(self.get_game_rules)
                allowlist = optional(self.get_allowlist)
                bans = optional(self.get_bans)
                ip_bans = optional(self.get_ip_bans)
                players = optional(self.get_players)
                operators = optional(self.get_operators)
                player_idle_timeout = optional(self.get_player_idle_timeout)
                allow_flight = optional(self.get_allow_flight)
                spawn_protection_radius = optional(self.get_spawn_protection_radius)
                force_game_mode = optional(self.get_force_game_mode)
                game_mode = optional(self.get_game_mode)
                view_distance = optional(self.get_view_distance)
                simulation_distance = optional(self.get_simulation_distance)
                accept_transfers = optional(self.get_accept_transfers)
                status_heartbeat_interval = optional(self.get_status_heartbeat_interval)
                operator_user_permission_level = optional(
                    self.get_operator_user_permission_level
                )
                hide_online_players = optional(self.get_hide_online_players)
                status_replies = optional(self.get_status_replies)
                entity_broadcast_range = optional(self.get_entity_broadcast_range)
                autosave = optional(self.get_autosave)
                difficulty = optional(self.get_difficulty)
                enforce_allowlist = optional(self.get_enforce_allowlist)
                use_allowlist = optional(self.get_use_allowlist)
                max_players = optional(self.get_max_players)
                pause_when_empty_seconds = optional(self.get_pause_when_empty_seconds)
                motd = optional(self.get_motd)
        except* MsmpError as group:
            # Only the status task can raise an MsmpError
            raise group.exceptions[0] from None

        if not self.connected:
            raise MsmpConnectionError("Connection lost during the poll")

        return MsmpClientResponse(
            server_status=status.result(),
            game_rules=game_rules.result(),
            allowlist=allowlist.result(),
            bans=bans.result(),
            ip_bans=ip_bans.result(),
            players=players.result(),
            operators=operators.result(),
            server_settings=MsmpServerSettings(
                player_idle_timeout=player_idle_timeout.result(),
                allow_flight=allow_flight.result(),
                spawn_protection_radius=spawn_protection_radius.result(),
                force_game_mode=force_game_mode.result(),
                game_mode=game_mode.result(),
                view_distance=view_distance.result(),
                simulation_distance=simulation_distance.result(),
                accept_transfers=accept_transfers.result(),
                status_heartbeat_interval=status_heartbeat_interval.result(),
                operator_user_permission_level=operator_user_permission_level.result(),
                hide_online_players=hide_online_players.result(),
                status_replies=status_replies.result(),
                entity_broadcast_range=entity_broadcast_range.result(),
                autosave=autosave.result(),
                difficulty=difficulty.result(),
                enforce_allowlist=enforce_allowlist.result(),
                use_allowlist=use_allowlist.result(),
                max_players=max_players.result(),
                pause_when_empty_seconds=pause_when_empty_seconds.result(),
                motd=motd.result(),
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
