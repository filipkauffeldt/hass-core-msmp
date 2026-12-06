"""Typed results of MSMP methods.

This module must not import anything from Home Assistant.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Self


def _require_bool(value: object, field: str) -> bool:
    """Validate a boolean response field."""
    if not isinstance(value, bool):
        raise TypeError(f"Expected {field} to be a bool, got {type(value).__name__}")
    return value


def _require_int(value: object, field: str) -> int:
    """Validate an integer response field."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"Expected {field} to be an int, got {type(value).__name__}")
    return value


def _require_str(value: object, field: str) -> str:
    """Validate a string response field."""
    if not isinstance(value, str):
        raise TypeError(f"Expected {field} to be a str, got {type(value).__name__}")
    return value


def _require_dict(value: object, field: str) -> dict[str, Any]:
    """Validate an object response field."""
    if not isinstance(value, dict):
        raise TypeError(f"Expected {field} to be an object, got {type(value).__name__}")
    return value


def _require_list(value: object, field: str) -> list[Any]:
    """Validate an array response field."""
    if not isinstance(value, list):
        raise TypeError(f"Expected {field} to be an array, got {type(value).__name__}")
    return value


@dataclass
class MsmpClientResponse:
    """Contains all responses the MSMP client can produce."""

    server_status: MsmpServerStatus | None = None
    server_settings: MsmpServerSettings | None = None
    game_rules: MsmpGameRules | None = None


@dataclass
class MsmpServerSettings:
    """The `minecraft:serversettings` group contains many endpoints; this class groups those together."""

    player_idle_timeout: MsmpPlayerIdleTimeout | None = None
    allow_flight: MsmpAllowFlight | None = None
    spawn_protection_radius: MsmpSpawnProtectionRadius | None = None
    force_game_mode: MsmpForceGameMode | None = None
    game_mode: MsmpGameMode | None = None
    view_distance: MsmpViewDistance | None = None
    simulation_distance: MsmpSimulationDistance | None = None
    accept_transfers: MsmpAcceptTransfers | None = None
    status_heartbeat_interval: MsmpStatusHeartbeatInterval | None = None
    operator_user_permission_level: MsmpOperatorUserPermissionLevel | None = None
    hide_online_players: MsmpHideOnlinePlayers | None = None
    status_replies: MsmpStatusReplies | None = None
    entity_broadcast_range: MsmpEntityBroadcastRange | None = None


@dataclass
class MsmpGameRule:
    """A typed game rule returned by `minecraft:gamerules`."""

    type: str
    key: str
    value: bool | int

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build a game rule from its JSON representation."""
        result_dict = _require_dict(result, "game rule")
        value = result_dict["value"]
        if not isinstance(value, (bool, int)):
            raise TypeError(
                f"Expected game rule value to be a bool or int, got {type(value).__name__}"
            )
        return cls(
            type=_require_str(result_dict["type"], "game rule type"),
            key=_require_str(result_dict["key"], "game rule key"),
            value=value,
        )


@dataclass
class MsmpGameRules:
    """All game rules returned by `minecraft:gamerules`."""

    rules: list[MsmpGameRule]

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build game rules from the endpoint result."""
        return cls(
            rules=[
                MsmpGameRule.from_result(rule)
                for rule in _require_list(result, "game rules")
            ]
        )


@dataclass
class MsmpPlayer:
    """A player on the server."""

    id: str
    name: str

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build a player from its JSON representation."""
        result_dict = _require_dict(result, "player")
        return cls(
            id=_require_str(result_dict["id"], "player id"),
            name=_require_str(result_dict["name"], "player name"),
        )


@dataclass
class MsmpServerStatus:
    """The state of the server, as returned by `minecraft:server/status`."""

    started: bool
    version_name: str
    protocol_version: int
    players: list[MsmpPlayer]

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the status from the method's result."""
        result_dict = _require_dict(result, "server status")
        version = _require_dict(result_dict["version"], "server version")
        return cls(
            started=_require_bool(result_dict["started"], "started"),
            version_name=_require_str(version["name"], "version name"),
            protocol_version=_require_int(version["protocol"], "protocol version"),
            players=[
                MsmpPlayer.from_result(player)
                for player in _require_list(result_dict["players"], "players")
            ]
            if "players" in result_dict
            else [],
        )


class MsmpGameModeName(StrEnum):
    """The game modes the protocol defines."""

    SURVIVAL = "survival"
    CREATIVE = "creative"
    ADVENTURE = "adventure"
    SPECTATOR = "spectator"


@dataclass
class MsmpGameMode:
    """The game mode of the server, as returned by `minecraft:serversettings/game_mode`."""

    game_mode: MsmpGameModeName

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the game mode from the method's result.

        Raises TypeError if the result is not a string, or ValueError if it is not
        one of the protocol's game modes.
        """
        if not isinstance(result, str):
            raise TypeError(
                f"Expected game mode to be a str, got {type(result).__name__}"
            )
        return cls(game_mode=MsmpGameModeName(result))


@dataclass
class MsmpPlayerIdleTimeout:
    """How many seconds players can stay on the server before being kicked, as returned by `minecraft:serversettings/player_idle_timeout`."""

    player_idle_timeout: int

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the player idle timeout from the method's result."""
        return cls(player_idle_timeout=_require_int(result, "player idle timeout"))


@dataclass
class MsmpAllowFlight:
    """Whether players can fly in Survival gamemode, as returned by `minecraft:serversettings/allow_flight`."""

    allow_flight: bool

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the allow_flight from the method's result."""
        return cls(allow_flight=_require_bool(result, "allow flight"))


@dataclass
class MsmpSpawnProtectionRadius:
    """The spawn protection radius in number of blocks, as returned by `minecraft:serversettings/spawn_protection_radius`."""

    radius: int

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the spawn protection radius from the method's result."""
        return cls(radius=_require_int(result, "spawn protection radius"))


@dataclass
class MsmpForceGameMode:
    """Whether players are forced to use the server's game mode, as returned by `minecraft:serversettings/force_game_mode`."""

    force: bool

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the force_game_mode from the method's result."""
        return cls(force=_require_bool(result, "force game mode"))


@dataclass
class MsmpViewDistance:
    """The view distance in number of chunks, as returned by `minecraft:serversettings/view_distance`."""

    distance: int

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the view distance from the method's result."""
        return cls(distance=_require_int(result, "view distance"))


@dataclass
class MsmpSimulationDistance:
    """The simulation distance in number of chunks, as returned by `minecraft:serversettings/simulation_distance`."""

    distance: int

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the simulation distance from the method's result."""
        return cls(distance=_require_int(result, "simulation distance"))


@dataclass
class MsmpAcceptTransfers:
    """Whether the server accepts players to transfer from other servers, as returned by `minecraft:serversettings/accept_transfers`."""

    accept_transfers: bool

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the accept_transfers from the method's result."""
        return cls(accept_transfers=_require_bool(result, "accept transfers"))


@dataclass
class MsmpStatusHeartbeatInterval:
    """The status heartbeat interval in seconds, as returned by `minecraft:serversettings/status_heartbeat_interval`."""

    interval: int

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the status heartbeat interval from the method's result."""
        return cls(interval=_require_int(result, "status heartbeat interval"))


@dataclass
class MsmpOperatorUserPermissionLevel:
    """The permission level for operators, as returned by `minecraft:serversettings/operator_user_permission_level`."""

    level: int

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the operator user permission level from the method's result."""
        return cls(level=_require_int(result, "operator user permission level"))


@dataclass
class MsmpHideOnlinePlayers:
    """Whether online players are hidden in the server status, as returned by `minecraft:serversettings/hide_online_players`."""

    hide_online_players: bool

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the hide online players setting from the method's result."""
        return cls(hide_online_players=_require_bool(result, "hide online players"))


@dataclass
class MsmpStatusReplies:
    """Whether the server responds to status requests, as returned by `minecraft:serversettings/status_replies`."""

    status_replies: bool

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the status replies setting from the method's result."""
        return cls(status_replies=_require_bool(result, "status replies"))


@dataclass
class MsmpEntityBroadcastRange:
    """The entity broadcast range percentage, as returned by `minecraft:serversettings/entity_broadcast_range`."""

    percentage: int

    @classmethod
    def from_result(cls, result: object) -> Self:
        """Build the entity broadcast range from the method's result."""
        return cls(percentage=_require_int(result, "entity broadcast range"))
