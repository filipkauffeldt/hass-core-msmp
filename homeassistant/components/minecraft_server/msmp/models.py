"""Typed results of MSMP methods.

This module must not import anything from Home Assistant.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Self


def _as_int(value: Any) -> int:
    if type(value) is not int:
        raise TypeError(f"Expected an int, got {value!r}")
    return value


def _as_bool(value: Any) -> bool:
    if type(value) is not bool:
        raise TypeError(f"Expected a bool, got {value!r}")
    return value


def _as_str(value: Any) -> str:
    if type(value) is not str:
        raise TypeError(f"Expected a str, got {value!r}")
    return value


def _as_optional_str(value: Any) -> str | None:
    return None if value is None else _as_str(value)


def _as_optional_int(value: Any) -> int | None:
    return None if value is None else _as_int(value)


def _as_optional_bool(value: Any) -> bool | None:
    return None if value is None else _as_bool(value)


def _as_list(value: Any) -> list[Any]:
    if type(value) is not list:
        raise TypeError(f"Expected a list, got {value!r}")
    return value


@dataclass
class MsmpClientResponse:
    """Contains all responses the MSMP client can produce."""

    server_status: MsmpServerStatus
    server_settings: MsmpServerSettings
    game_rules: MsmpGameRules | None
    allowlist: list[MsmpPlayer] | None
    bans: list[MsmpUserBan] | None
    ip_bans: list[MsmpIpBan] | None
    players: list[MsmpPlayer] | None
    operators: list[MsmpOperator] | None


@dataclass
class MsmpServerSettings:
    """The `minecraft:serversettings` group contains many endpoints; this class groups those together."""

    player_idle_timeout: MsmpPlayerIdleTimeout | None
    allow_flight: MsmpAllowFlight | None
    spawn_protection_radius: MsmpSpawnProtectionRadius | None
    force_game_mode: MsmpForceGameMode | None
    game_mode: MsmpGameMode | None
    view_distance: MsmpViewDistance | None
    simulation_distance: MsmpSimulationDistance | None
    accept_transfers: MsmpAcceptTransfers | None
    status_heartbeat_interval: MsmpStatusHeartbeatInterval | None
    operator_user_permission_level: MsmpOperatorUserPermissionLevel | None
    hide_online_players: MsmpHideOnlinePlayers | None
    status_replies: MsmpStatusReplies | None
    entity_broadcast_range: MsmpEntityBroadcastRange | None
    autosave: MsmpAutosave | None
    difficulty: MsmpDifficulty | None
    enforce_allowlist: MsmpEnforceAllowlist | None
    use_allowlist: MsmpUseAllowlist | None
    max_players: MsmpMaxPlayers | None
    pause_when_empty_seconds: MsmpPauseWhenEmptySeconds | None
    motd: MsmpMotd | None


@dataclass
class MsmpGameRule:
    """A typed game rule returned by `minecraft:gamerules`."""

    type: str
    key: str
    value: bool | int

    @classmethod
    def from_result(cls, result: dict[str, Any]) -> Self:
        """Build a game rule from its JSON representation."""
        if type(result["value"]) not in (bool, int):
            raise TypeError(f"Expected a bool or an int, got {result['value']!r}")
        return cls(
            type=_as_str(result["type"]),
            key=_as_str(result["key"]),
            value=result["value"],
        )


@dataclass
class MsmpGameRules:
    """All game rules returned by `minecraft:gamerules`."""

    rules: list[MsmpGameRule]

    @classmethod
    def from_result(cls, result: list[dict[str, Any]]) -> Self:
        """Build game rules from the endpoint result."""
        return cls(rules=[MsmpGameRule.from_result(rule) for rule in _as_list(result)])


@dataclass
class MsmpPlayer:
    """A player on the server. The protocol may leave out the ID or the name."""

    id: str | None
    name: str | None

    @classmethod
    def from_result(cls, result: dict[str, Any]) -> Self:
        """Build a player from its JSON representation."""
        return cls(
            id=_as_optional_str(result.get("id")),
            name=_as_optional_str(result.get("name")),
        )


@dataclass
class MsmpOperator:
    """An operator on the server. The protocol may leave out everything but the player."""

    player: MsmpPlayer
    permission_level: int | None
    bypasses_player_limit: bool | None

    @classmethod
    def from_result(cls, result: dict[str, Any]) -> Self:
        """Build an operator from its JSON representation."""
        return cls(
            player=MsmpPlayer.from_result(result["player"]),
            permission_level=_as_optional_int(result.get("permissionLevel")),
            bypasses_player_limit=_as_optional_bool(result.get("bypassesPlayerLimit")),
        )


@dataclass
class MsmpUserBan:
    """A banned player."""

    player: MsmpPlayer
    reason: str | None
    source: str | None
    expires: str | None

    @classmethod
    def from_result(cls, result: dict[str, Any]) -> Self:
        """Build a banned player from its JSON representation."""
        return cls(
            player=MsmpPlayer.from_result(result["player"]),
            reason=_as_optional_str(result.get("reason")),
            source=_as_optional_str(result.get("source")),
            expires=_as_optional_str(result.get("expires")),
        )


@dataclass
class MsmpIpBan:
    """A banned IP address."""

    ip: str
    reason: str | None
    source: str | None
    expires: str | None

    @classmethod
    def from_result(cls, result: dict[str, Any]) -> Self:
        """Build a banned IP address from its JSON representation."""
        return cls(
            ip=_as_str(result["ip"]),
            reason=_as_optional_str(result.get("reason")),
            source=_as_optional_str(result.get("source")),
            expires=_as_optional_str(result.get("expires")),
        )


@dataclass
class MsmpServerStatus:
    """The state of the server, as returned by `minecraft:server/status`."""

    started: bool
    version_name: str
    protocol_version: int
    players: list[MsmpPlayer]

    @classmethod
    def from_result(cls, result: dict[str, Any]) -> Self:
        """Build the status from the method's result."""
        return cls(
            started=_as_bool(result["started"]),
            version_name=_as_str(result["version"]["name"]),
            protocol_version=_as_int(result["version"]["protocol"]),
            players=[
                MsmpPlayer.from_result(player)
                for player in _as_list(result.get("players", []))
            ],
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
    def from_result(cls, result: str) -> Self:
        """Build the game mode from the method's result.

        Raises TypeError if the result is not a string, and ValueError if it
        is not one of the protocol's game modes.
        """
        return cls(game_mode=MsmpGameModeName(_as_str(result)))


@dataclass
class MsmpPlayerIdleTimeout:
    """How many minutes players can be idle before being kicked, as returned by `minecraft:serversettings/player_idle_timeout`."""

    player_idle_timeout: int

    @classmethod
    def from_result(cls, result: int) -> Self:
        """Build the player idle timeout from the method's result."""
        return cls(player_idle_timeout=_as_int(result))


@dataclass
class MsmpAllowFlight:
    """Whether players can fly in Survival gamemode, as returned by `minecraft:serversettings/allow_flight`."""

    allow_flight: bool

    @classmethod
    def from_result(cls, result: bool) -> Self:
        """Build the allow_flight from the method's result."""
        return cls(allow_flight=_as_bool(result))


@dataclass
class MsmpSpawnProtectionRadius:
    """The spawn protection radius in number of blocks, as returned by `minecraft:serversettings/spawn_protection_radius`."""

    radius: int

    @classmethod
    def from_result(cls, result: int) -> Self:
        """Build the spawn protection radius from the method's result."""
        return cls(radius=_as_int(result))


@dataclass
class MsmpForceGameMode:
    """Whether players are forced to use the server's game mode, as returned by `minecraft:serversettings/force_game_mode`."""

    force: bool

    @classmethod
    def from_result(cls, result: bool) -> Self:
        """Build the force_game_mode from the method's result."""
        return cls(force=_as_bool(result))


@dataclass
class MsmpViewDistance:
    """The view distance in number of chunks, as returned by `minecraft:serversettings/view_distance`."""

    distance: int

    @classmethod
    def from_result(cls, result: int) -> Self:
        """Build the view distance from the method's result."""
        return cls(distance=_as_int(result))


@dataclass
class MsmpSimulationDistance:
    """The simulation distance in number of chunks, as returned by `minecraft:serversettings/simulation_distance`."""

    distance: int

    @classmethod
    def from_result(cls, result: int) -> Self:
        """Build the simulation distance from the method's result."""
        return cls(distance=_as_int(result))


@dataclass
class MsmpAcceptTransfers:
    """Whether the server accepts players to transfer from other servers, as returned by `minecraft:serversettings/accept_transfers`."""

    accept_transfers: bool

    @classmethod
    def from_result(cls, result: bool) -> Self:
        """Build the accept_transfers from the method's result."""
        return cls(accept_transfers=_as_bool(result))


@dataclass
class MsmpStatusHeartbeatInterval:
    """The status heartbeat interval in seconds, as returned by `minecraft:serversettings/status_heartbeat_interval`."""

    interval: int

    @classmethod
    def from_result(cls, result: int) -> Self:
        """Build the status heartbeat interval from the method's result."""
        return cls(interval=_as_int(result))


@dataclass
class MsmpOperatorUserPermissionLevel:
    """The permission level for operators, as returned by `minecraft:serversettings/operator_user_permission_level`."""

    level: int

    @classmethod
    def from_result(cls, result: int) -> Self:
        """Build the operator user permission level from the method's result."""
        return cls(level=_as_int(result))


@dataclass
class MsmpHideOnlinePlayers:
    """Whether online players are hidden in the server status, as returned by `minecraft:serversettings/hide_online_players`."""

    hide_online_players: bool

    @classmethod
    def from_result(cls, result: bool) -> Self:
        """Build the hide online players setting from the method's result."""
        return cls(hide_online_players=_as_bool(result))


@dataclass
class MsmpStatusReplies:
    """Whether the server responds to status requests, as returned by `minecraft:serversettings/status_replies`."""

    status_replies: bool

    @classmethod
    def from_result(cls, result: bool) -> Self:
        """Build the status replies setting from the method's result."""
        return cls(status_replies=_as_bool(result))


@dataclass
class MsmpEntityBroadcastRange:
    """The entity broadcast range percentage, as returned by `minecraft:serversettings/entity_broadcast_range`."""

    percentage: int

    @classmethod
    def from_result(cls, result: int) -> Self:
        """Build the entity broadcast range from the method's result."""
        return cls(percentage=_as_int(result))


@dataclass
class MsmpAutosave:
    """Whether automatic world saving is enabled, as returned by `minecraft:serversettings/autosave`."""

    enabled: bool

    @classmethod
    def from_result(cls, result: bool) -> Self:
        """Build the autosave setting from the method's result."""
        return cls(enabled=_as_bool(result))


class MsmpDifficultyName(StrEnum):
    """The difficulty levels the protocol defines."""

    PEACEFUL = "peaceful"
    EASY = "easy"
    NORMAL = "normal"
    HARD = "hard"


@dataclass
class MsmpDifficulty:
    """The difficulty level of the server, as returned by `minecraft:serversettings/difficulty`."""

    difficulty: MsmpDifficultyName

    @classmethod
    def from_result(cls, result: str) -> Self:
        """Build the difficulty from the method's result.

        Raises ValueError if the result is not one of the protocol's difficulty levels.
        """
        return cls(difficulty=MsmpDifficultyName(result))


@dataclass
class MsmpEnforceAllowlist:
    """Whether the allowlist is enforced, as returned by `minecraft:serversettings/enforce_allowlist`."""

    enforced: bool

    @classmethod
    def from_result(cls, result: bool) -> Self:
        """Build the enforce allowlist setting from the method's result."""
        return cls(enforced=_as_bool(result))


@dataclass
class MsmpUseAllowlist:
    """Whether the allowlist is used, as returned by `minecraft:serversettings/use_allowlist`."""

    used: bool

    @classmethod
    def from_result(cls, result: bool) -> Self:
        """Build the use allowlist setting from the method's result."""
        return cls(used=_as_bool(result))


@dataclass
class MsmpMaxPlayers:
    """The maximum number of players, as returned by `minecraft:serversettings/max_players`."""

    max_players: int

    @classmethod
    def from_result(cls, result: int) -> Self:
        """Build the maximum number of players from the method's result."""
        return cls(max_players=_as_int(result))


@dataclass
class MsmpPauseWhenEmptySeconds:
    """The seconds before pausing an empty server, as returned by `minecraft:serversettings/pause_when_empty_seconds`."""

    seconds: int

    @classmethod
    def from_result(cls, result: int) -> Self:
        """Build the pause when empty setting from the method's result."""
        return cls(seconds=_as_int(result))


@dataclass
class MsmpMotd:
    """The message of the day, as returned by `minecraft:serversettings/motd`."""

    message: str

    @classmethod
    def from_result(cls, result: str) -> Self:
        """Build the message of the day from the method's result."""
        return cls(message=_as_str(result))
