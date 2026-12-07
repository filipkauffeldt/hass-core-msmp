"""Tests for the MSMP models."""

from collections.abc import Callable
from typing import Any

import pytest

from homeassistant.components.minecraft_server.msmp.models import (
    MsmpAcceptTransfers,
    MsmpAllowFlight,
    MsmpDifficulty,
    MsmpDifficultyName,
    MsmpEntityBroadcastRange,
    MsmpForceGameMode,
    MsmpGameMode,
    MsmpGameModeName,
    MsmpGameRule,
    MsmpGameRules,
    MsmpHideOnlinePlayers,
    MsmpIpBan,
    MsmpOperator,
    MsmpOperatorUserPermissionLevel,
    MsmpPlayer,
    MsmpPlayerIdleTimeout,
    MsmpServerStatus,
    MsmpSimulationDistance,
    MsmpSpawnProtectionRadius,
    MsmpStatusHeartbeatInterval,
    MsmpStatusReplies,
    MsmpUserBan,
    MsmpViewDistance,
)

PLAYER_RESULT = {"id": "853c80ef-3c37-49fd-aa49-938b674adae6", "name": "jeb_"}
PLAYER = MsmpPlayer(id=PLAYER_RESULT["id"], name="jeb_")
STATUS_RESULT = {
    "started": True,
    "version": {"name": "1.21.9", "protocol": 773},
    "players": [PLAYER_RESULT],
}
SCALAR_PARSERS = [
    pytest.param(MsmpPlayerIdleTimeout.from_result, 60, True, id="idle-timeout"),
    pytest.param(MsmpAllowFlight.from_result, True, 1, id="allow-flight"),
    pytest.param(MsmpSpawnProtectionRadius.from_result, 16, False, id="spawn-radius"),
    pytest.param(MsmpForceGameMode.from_result, False, 1, id="force-game-mode"),
    pytest.param(MsmpViewDistance.from_result, 12, True, id="view-distance"),
    pytest.param(
        MsmpSimulationDistance.from_result, 32, False, id="simulation-distance"
    ),
    pytest.param(MsmpAcceptTransfers.from_result, True, 1, id="accept-transfers"),
    pytest.param(
        MsmpStatusHeartbeatInterval.from_result, 60, False, id="heartbeat-interval"
    ),
    pytest.param(
        MsmpOperatorUserPermissionLevel.from_result, 4, True, id="operator-level"
    ),
    pytest.param(MsmpHideOnlinePlayers.from_result, True, 1, id="hide-online-players"),
    pytest.param(MsmpStatusReplies.from_result, False, 1, id="status-replies"),
    pytest.param(
        MsmpEntityBroadcastRange.from_result, 100, True, id="entity-broadcast-range"
    ),
]


@pytest.mark.parametrize(("parser", "valid_result", "invalid_result"), SCALAR_PARSERS)
def test_scalar_from_result_validates_type(
    parser: Callable[[object], object], valid_result: object, invalid_result: object
) -> None:
    """Test scalar endpoint results are validated without treating bools as ints."""
    assert parser(valid_result) is not None

    with pytest.raises(TypeError):
        parser(invalid_result)


@pytest.mark.parametrize(
    "result",
    [
        pytest.param({"type": 1, "key": "doDaylightCycle", "value": True}, id="type"),
        pytest.param({"type": "boolean", "key": 1, "value": True}, id="key"),
        pytest.param(
            {"type": "boolean", "key": "doDaylightCycle", "value": "true"},
            id="value",
        ),
        pytest.param([], id="not-an-object"),
    ],
)
def test_game_rule_from_result_validates_fields(result: object) -> None:
    """Test game rule fields are validated against their response types."""
    with pytest.raises(TypeError):
        MsmpGameRule.from_result(result)


@pytest.mark.parametrize(
    "result",
    [
        pytest.param({"type": "boolean", "key": "doDaylightCycle", "value": True}),
        pytest.param({"type": "integer", "key": "randomTickSpeed", "value": 3}),
    ],
)
def test_game_rule_from_result_accepts_bool_and_int_values(result: object) -> None:
    """Test boolean and integer game rule values are accepted."""
    assert isinstance(MsmpGameRule.from_result(result), MsmpGameRule)


@pytest.mark.parametrize(
    "result",
    [
        pytest.param({}, id="object"),
        pytest.param(None, id="none"),
        pytest.param([{"type": "boolean", "key": "valid", "value": "yes"}], id="rule"),
    ],
)
def test_game_rules_from_result_validates_array_and_items(result: object) -> None:
    """Test the game rules response and each rule are validated."""
    with pytest.raises(TypeError):
        MsmpGameRules.from_result(result)


@pytest.mark.parametrize(
    "result",
    [
        pytest.param({**STATUS_RESULT, "started": 1}, id="started"),
        pytest.param(
            {**STATUS_RESULT, "version": {"name": 1, "protocol": 773}},
            id="version-name",
        ),
        pytest.param(
            {**STATUS_RESULT, "version": {"name": "1.21.9", "protocol": True}},
            id="protocol-version",
        ),
        pytest.param({**STATUS_RESULT, "players": {}}, id="players"),
        pytest.param(
            {
                **STATUS_RESULT,
                "players": [{"id": "uuid", "name": 1}],
            },
            id="player-name",
        ),
    ],
)
def test_server_status_from_result_validates_field_types(result: object) -> None:
    """Test server status fields and nested player data are type-checked."""
    with pytest.raises(TypeError):
        MsmpServerStatus.from_result(result)


@pytest.mark.parametrize(
    ("result", "game_mode_name"),
    [
        pytest.param("survival", MsmpGameModeName.SURVIVAL, id="survival"),
        pytest.param("creative", MsmpGameModeName.CREATIVE, id="creative"),
        pytest.param("adventure", MsmpGameModeName.ADVENTURE, id="adventure"),
        pytest.param("spectator", MsmpGameModeName.SPECTATOR, id="spectator"),
    ],
)
def test_game_mode_from_result(result: str, game_mode_name: MsmpGameModeName) -> None:
    """Test each game mode the protocol defines is accepted."""
    assert MsmpGameMode.from_result(result) == MsmpGameMode(game_mode=game_mode_name)


@pytest.mark.parametrize(
    ("result", "error"),
    [
        pytest.param("hardcore", ValueError, id="unknown-game-mode"),
        pytest.param("Survival", ValueError, id="wrong-case"),
        pytest.param("", ValueError, id="empty-string"),
        pytest.param(1, TypeError, id="number"),
        pytest.param(["survival"], TypeError, id="list"),
        pytest.param({"mode": "survival"}, TypeError, id="object"),
        pytest.param(None, TypeError, id="none"),
    ],
)
def test_game_mode_from_result_invalid(result: object, error: type[Exception]) -> None:
    """Test everything except the protocol's game modes is rejected."""
    with pytest.raises(error):
        MsmpGameMode.from_result(result)


def test_server_status_from_result() -> None:
    """Test the nested status result is flattened into a typed status."""
    assert MsmpServerStatus.from_result(STATUS_RESULT) == MsmpServerStatus(
        started=True,
        version_name="1.21.9",
        protocol_version=773,
        players=[MsmpPlayer(id=PLAYER_RESULT["id"], name="jeb_")],
    )


def test_server_status_from_result_empty_players() -> None:
    """Test an empty players list is an empty server, not an error."""
    status = MsmpServerStatus.from_result({**STATUS_RESULT, "players": []})

    assert status.players == []


def test_server_status_from_result_missing_players() -> None:
    """Test a status without a players key means no players are online."""
    result = {"started": True, "version": {"name": "26.3", "protocol": 777}}

    assert MsmpServerStatus.from_result(result) == MsmpServerStatus(
        started=True, version_name="26.3", protocol_version=777, players=[]
    )


def test_server_status_from_result_no_mutation() -> None:
    """Test building a status leaves the server's result untouched."""
    result = {"started": True, "version": {"name": "26.3", "protocol": 777}}

    MsmpServerStatus.from_result(result)

    assert "players" not in result


@pytest.mark.parametrize(
    ("model", "result", "expected"),
    [
        pytest.param(
            MsmpOperator,
            {
                "player": PLAYER_RESULT,
                "permissionLevel": 4,
                "bypassesPlayerLimit": True,
            },
            MsmpOperator(player=PLAYER, permission_level=4, bypasses_player_limit=True),
            id="operator",
        ),
        pytest.param(
            MsmpOperator,
            {"player": PLAYER_RESULT},
            MsmpOperator(
                player=PLAYER, permission_level=None, bypasses_player_limit=None
            ),
            id="operator-without-details",
        ),
        pytest.param(
            MsmpServerStatus,
            {**STATUS_RESULT, "players": [{"name": "jeb_"}]},
            MsmpServerStatus(
                started=True,
                version_name="1.21.9",
                protocol_version=773,
                players=[MsmpPlayer(id=None, name="jeb_")],
            ),
            id="status-player-without-id",
        ),
        pytest.param(
            MsmpUserBan,
            {
                "player": PLAYER_RESULT,
                "reason": "Griefing",
                "source": "Server",
                "expires": "2026-12-31T00:00:00Z",
            },
            MsmpUserBan(
                player=PLAYER,
                reason="Griefing",
                source="Server",
                expires="2026-12-31T00:00:00Z",
            ),
            id="user-ban",
        ),
        pytest.param(
            MsmpIpBan,
            {
                "ip": "192.168.0.1",
                "reason": "Griefing",
                "source": "Server",
                "expires": "",
            },
            MsmpIpBan(ip="192.168.0.1", reason="Griefing", source="Server", expires=""),
            id="ip-ban",
        ),
        pytest.param(
            MsmpUserBan,
            {"player": PLAYER_RESULT},
            MsmpUserBan(player=PLAYER, reason=None, source=None, expires=None),
            id="permanent-user-ban-without-details",
        ),
    ],
)
def test_entry_from_result(model: Any, result: dict[str, Any], expected: Any) -> None:
    """Test the list endpoints' entries are parsed into typed models."""
    assert model.from_result(result) == expected


@pytest.mark.parametrize(
    ("result", "difficulty"),
    [
        pytest.param("peaceful", MsmpDifficultyName.PEACEFUL, id="peaceful"),
        pytest.param("easy", MsmpDifficultyName.EASY, id="easy"),
        pytest.param("normal", MsmpDifficultyName.NORMAL, id="normal"),
        pytest.param("hard", MsmpDifficultyName.HARD, id="hard"),
    ],
)
def test_difficulty_from_result(result: str, difficulty: MsmpDifficultyName) -> None:
    """Test each difficulty the protocol defines is accepted."""
    assert MsmpDifficulty.from_result(result) == MsmpDifficulty(difficulty=difficulty)


def test_difficulty_from_result_invalid() -> None:
    """Test a difficulty the protocol does not define is rejected."""
    with pytest.raises(ValueError, match="is not a valid MsmpDifficultyName"):
        MsmpDifficulty.from_result("hardcore")
