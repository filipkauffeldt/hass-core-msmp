"""Tests for the MSMP client."""

import asyncio
from collections.abc import AsyncGenerator
from datetime import datetime, timedelta, timezone
from functools import partial
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import aiohttp
from freezegun.api import FrozenDateTimeFactory
import pytest
from yarl import URL

from homeassistant.components.minecraft_server.msmp.client import MsmpClient
from homeassistant.components.minecraft_server.msmp.exceptions import (
    MsmpAuthError,
    MsmpConnectionError,
    MsmpRequestError,
)
from homeassistant.components.minecraft_server.msmp.models import (
    MsmpAcceptTransfers,
    MsmpAllowFlight,
    MsmpAutosave,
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
    MsmpServerStatus,
    MsmpSimulationDistance,
    MsmpSpawnProtectionRadius,
    MsmpStatusHeartbeatInterval,
    MsmpStatusReplies,
    MsmpUseAllowlist,
    MsmpUserBan,
    MsmpViewDistance,
)
from homeassistant.components.minecraft_server.msmp.ws_connection import (
    DEFAULT_REQUEST_TIMEOUT,
)
from homeassistant.core import HomeAssistant

from .test_ws_connection import FakeWs

from tests.common import async_fire_time_changed

HOST = "localhost"
PORT = 25585
SECRET = "super-secret-token"
PLAYER_ID = "853c80ef-3c37-49fd-aa49-938b674adae6"
PLAYER_NAME = "jeb_"
PLAYER_RESULT = {"id": PLAYER_ID, "name": PLAYER_NAME}
STATUS_RESULT = {
    "started": True,
    "version": {"name": "1.21.9", "protocol": 773},
    "players": [PLAYER_RESULT],
}
USER_BAN_RESULT = {
    "player": PLAYER_RESULT,
    "reason": "Banned by an operator.",
    "source": "Server",
    "expires": "",
}
IP_BAN_RESULT = {
    "ip": "192.168.0.1",
    "reason": "Banned by an operator.",
    "source": "Server",
    "expires": "",
}
OPERATOR_RESULT = {
    "player": PLAYER_RESULT,
    "permissionLevel": 4,
    "bypassesPlayerLimit": True,
}


ALL_RESULTS: dict[str, Any] = {
    "minecraft:server/status": STATUS_RESULT,
    "minecraft:gamerules": [],
    "minecraft:allowlist": [],
    "minecraft:bans": [],
    "minecraft:ip_bans": [],
    "minecraft:players": [],
    "minecraft:operators": [],
    "minecraft:serversettings/player_idle_timeout": 5,
    "minecraft:serversettings/allow_flight": True,
    "minecraft:serversettings/spawn_protection_radius": 16,
    "minecraft:serversettings/force_game_mode": False,
    "minecraft:serversettings/game_mode": "creative",
    "minecraft:serversettings/view_distance": 10,
    "minecraft:serversettings/simulation_distance": 10,
    "minecraft:serversettings/accept_transfers": False,
    "minecraft:serversettings/status_heartbeat_interval": 0,
    "minecraft:serversettings/operator_user_permission_level": 4,
    "minecraft:serversettings/hide_online_players": False,
    "minecraft:serversettings/status_replies": True,
    "minecraft:serversettings/entity_broadcast_range": 100,
    "minecraft:serversettings/autosave": True,
    "minecraft:serversettings/difficulty": "hard",
    "minecraft:serversettings/enforce_allowlist": False,
    "minecraft:serversettings/use_allowlist": True,
    "minecraft:serversettings/max_players": 7,
    "minecraft:serversettings/pause_when_empty_seconds": 30,
    "minecraft:serversettings/motd": "A Minecraft Server",
}


def create_mock_ws() -> MagicMock:
    """Return a mock WebSocket that flips `closed` when closed and never receives."""
    mock_ws = MagicMock(spec=aiohttp.ClientWebSocketResponse)
    mock_ws.closed = False

    async def _close(*args: object, **kwargs: object) -> bool:
        mock_ws.closed = True
        return True

    async def _receive_forever(*args: object, **kwargs: object) -> None:
        await asyncio.Event().wait()

    mock_ws.close = AsyncMock(side_effect=_close)
    mock_ws.receive = AsyncMock(side_effect=_receive_forever)
    return mock_ws


@pytest.fixture
def ws() -> MagicMock:
    """Return a mock WebSocket."""
    return create_mock_ws()


@pytest.fixture
def session(ws: MagicMock) -> MagicMock:
    """Return a mock aiohttp session whose ws_connect returns the mock socket."""
    mock_session = MagicMock(spec=aiohttp.ClientSession)
    mock_session.ws_connect = AsyncMock(return_value=ws)
    return mock_session


@pytest.fixture
async def client(session: MagicMock) -> AsyncGenerator[MsmpClient]:
    """Return a client using the mock session."""
    msmp_client = MsmpClient(session, HOST, PORT, SECRET)

    yield msmp_client

    await msmp_client.close()


@pytest.fixture
async def fake_ws_client() -> AsyncGenerator[tuple[MsmpClient, FakeWs]]:
    """Return a connected client together with the fake socket it talks to."""
    fake_ws = FakeWs()
    mock_session = MagicMock(spec=aiohttp.ClientSession)
    mock_session.ws_connect = AsyncMock(return_value=fake_ws)

    async with MsmpClient(mock_session, HOST, PORT, SECRET) as msmp_client:
        yield msmp_client, fake_ws


async def test_connect_sends_token_and_subprotocol(
    client: MsmpClient, session: MagicMock
) -> None:
    """Test connect uses the bearer token and the minecraft-v1 subprotocol."""
    await client.connect()

    session.ws_connect.assert_awaited_once()
    args, kwargs = session.ws_connect.call_args
    assert args[0] == URL(f"ws://{HOST}:{PORT}")
    assert kwargs["headers"] == {"Authorization": f"Bearer {SECRET}"}
    assert kwargs["protocols"] == ("minecraft-v1",)
    assert client.connected


async def test_connect_uses_wss_when_tls_enabled(session: MagicMock) -> None:
    """Test the wss scheme is used when TLS is enabled."""
    async with MsmpClient(session, HOST, PORT, SECRET, tls=True):
        assert session.ws_connect.call_args.args[0] == URL(f"wss://{HOST}:{PORT}")


async def test_connect_is_noop_when_already_connected(
    client: MsmpClient, session: MagicMock
) -> None:
    """Test calling connect twice only opens one socket."""
    await client.connect()
    await client.connect()

    session.ws_connect.assert_awaited_once()


@pytest.mark.parametrize(
    "error",
    [
        aiohttp.ClientError("boom"),
        aiohttp.WSServerHandshakeError(MagicMock(), (), status=401),
        TimeoutError(),
        OSError("connection refused"),
    ],
    ids=["client_error", "handshake_rejected", "timeout", "os_error"],
)
async def test_connect_failure_raises_msmp_connection_error(
    client: MsmpClient, session: MagicMock, error: Exception
) -> None:
    """Test connection failures are wrapped in MsmpConnectionError."""
    session.ws_connect.side_effect = error

    with pytest.raises(MsmpConnectionError) as exc_info:
        await client.connect()

    assert exc_info.value.__cause__ is error
    assert not client.connected


async def test_connect_failure_does_not_leak_secret(
    client: MsmpClient, session: MagicMock
) -> None:
    """Test the secret never appears in the error message."""
    session.ws_connect.side_effect = aiohttp.ClientError("boom")

    with pytest.raises(MsmpConnectionError) as exc_info:
        await client.connect()

    assert SECRET not in str(exc_info.value)


async def test_close_closes_socket_once(client: MsmpClient, ws: MagicMock) -> None:
    """Test close shuts the socket and is safe to call repeatedly."""
    await client.connect()

    await client.close()
    await client.close()

    ws.close.assert_awaited_once()
    assert not client.connected


async def test_close_without_connect(client: MsmpClient, session: MagicMock) -> None:
    """Test close before connect is a harmless no-op."""
    await client.close()

    session.ws_connect.assert_not_awaited()
    assert not client.connected


async def test_reconnect_after_close(client: MsmpClient, session: MagicMock) -> None:
    """Test the client can connect again after being closed."""
    await client.connect()
    await client.close()

    # A real ws_connect returns a fresh socket on every call
    session.ws_connect.return_value = create_mock_ws()

    await client.connect()

    assert session.ws_connect.await_count == 2
    assert client.connected


async def test_connected_reflects_socket_closed_state(
    client: MsmpClient, ws: MagicMock
) -> None:
    """Test connected follows the socket's own closed flag."""
    await client.connect()
    ws.closed = True

    assert not client.connected


async def test_context_manager(client: MsmpClient, ws: MagicMock) -> None:
    """Test the async context manager connects and closes."""
    async with client as entered:
        assert entered is client
        assert client.connected

    ws.close.assert_awaited_once()
    assert not client.connected


async def test_connect_401_raises_auth_error(
    client: MsmpClient, session: MagicMock
) -> None:
    """Test a 401 handshake response is reported as an auth error."""
    session.ws_connect.side_effect = aiohttp.WSServerHandshakeError(
        MagicMock(), (), status=401
    )

    with pytest.raises(MsmpAuthError):
        await client.connect()

    assert not client.connected


async def test_connect_other_http_error_is_not_auth_error(
    client: MsmpClient, session: MagicMock
) -> None:
    """Test non-401 handshake failures stay generic connection errors."""
    session.ws_connect.side_effect = aiohttp.WSServerHandshakeError(
        MagicMock(), (), status=500
    )

    with pytest.raises(MsmpConnectionError) as exc_info:
        await client.connect()

    assert not isinstance(exc_info.value, MsmpAuthError)


async def test_concurrent_calls_get_their_own_replies_when_answered_out_of_order(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test each concurrent call receives the reply carrying its own ID."""
    client, fake_ws = fake_ws_client
    allowlist_call = asyncio.create_task(client.call("minecraft:allowlist"))
    bans_call = asyncio.create_task(client.call("minecraft:bans"))
    sent_requests = [await fake_ws.outgoing.get(), await fake_ws.outgoing.get()]
    request_ids = {request["method"]: request["id"] for request in sent_requests}

    await fake_ws.send_from_server(request_ids["minecraft:bans"], ["Herobrine"])
    await fake_ws.send_from_server(request_ids["minecraft:allowlist"], ["Player1"])

    allowlist, bans = await asyncio.wait_for(
        asyncio.gather(allowlist_call, bans_call), timeout=1
    )
    assert allowlist == ["Player1"]
    assert bans == ["Herobrine"]


async def test_call_raises_request_error_with_call_id_when_server_answers_with_error(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test a server error is raised for its own call and names the call ID."""
    client, fake_ws = fake_ws_client
    call = asyncio.create_task(client.call("minecraft:allowlist"))
    request = await fake_ws.outgoing.get()

    await fake_ws.send_error_from_server(request["id"], -32602, "Invalid parameters")

    with pytest.raises(
        MsmpRequestError,
        match=rf"Request \(ID: {request['id']}\) to minecraft:allowlist failed.*Invalid parameters",
    ):
        await asyncio.wait_for(call, timeout=1)


async def test_get_server_status_returns_typed_status(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the status result is returned as a typed status."""
    client, fake_ws = fake_ws_client
    status_call = asyncio.create_task(client.get_server_status())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], STATUS_RESULT)

    assert request["method"] == "minecraft:server/status"
    assert await asyncio.wait_for(status_call, timeout=1) == MsmpServerStatus(
        started=True,
        version_name="1.21.9",
        protocol_version=773,
        players=[MsmpPlayer(id="853c80ef-3c37-49fd-aa49-938b674adae6", name="jeb_")],
    )


async def test_get_server_status_without_players(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test a status result without players is a status with no players."""
    client, fake_ws = fake_ws_client
    status_call = asyncio.create_task(client.get_server_status())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(
        request["id"], {"started": True, "version": {"name": "26.3", "protocol": 777}}
    )

    assert await asyncio.wait_for(status_call, timeout=1) == MsmpServerStatus(
        started=True, version_name="26.3", protocol_version=777, players=[]
    )


async def test_get_game_rules(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test gamerules are parsed as a list of typed key-value rules."""
    client, fake_ws = fake_ws_client
    call = asyncio.create_task(client.get_game_rules())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(
        request["id"],
        [
            {"type": "boolean", "key": "doDaylightCycle", "value": True},
            {"type": "integer", "key": "randomTickSpeed", "value": 3},
        ],
    )

    assert request["method"] == "minecraft:gamerules"
    assert await asyncio.wait_for(call, timeout=1) == MsmpGameRules(
        rules=[
            MsmpGameRule(type="boolean", key="doDaylightCycle", value=True),
            MsmpGameRule(type="integer", key="randomTickSpeed", value=3),
        ]
    )


@pytest.mark.parametrize(
    "malformed_result",
    [
        pytest.param([{"type": "boolean"}], id="missing-key"),
        pytest.param(
            [{"type": "boolean", "key": "doDaylightCycle"}], id="missing-value"
        ),
        pytest.param({"type": "boolean"}, id="not-a-list"),
    ],
)
async def test_get_game_rules_invalid_result(
    malformed_result: list[dict[str, Any]] | dict[str, str],
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test a game rule without a key and value is a request error."""
    client, fake_ws = fake_ws_client
    call = asyncio.create_task(client.get_game_rules())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], malformed_result)

    with pytest.raises(
        MsmpRequestError, match="Unexpected minecraft:gamerules response"
    ):
        await asyncio.wait_for(call, timeout=1)


async def test_get_game_mode_returns_typed_game_mode(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the game mode result is returned as a typed game mode."""
    client, fake_ws = fake_ws_client
    game_mode_call = asyncio.create_task(client.get_game_mode())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], "survival")

    assert request["method"] == "minecraft:serversettings/game_mode"
    assert await asyncio.wait_for(game_mode_call, timeout=1) == MsmpGameMode(
        game_mode=MsmpGameModeName.SURVIVAL
    )


@pytest.mark.parametrize(
    "malformed_result",
    [
        pytest.param("hardcore", id="unknown-game-mode"),
        pytest.param({"mode": "survival"}, id="wrapped-in-object"),
        pytest.param(None, id="no-result"),
    ],
)
async def test_get_game_mode_invalid_result(
    malformed_result: str | dict[str, str] | None,
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test a result that is not one of the protocol's game modes is a request error."""
    client, fake_ws = fake_ws_client
    game_mode_call = asyncio.create_task(client.get_game_mode())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], malformed_result)

    with pytest.raises(
        MsmpRequestError, match="Unexpected minecraft:serversettings/game_mode response"
    ):
        await asyncio.wait_for(game_mode_call, timeout=1)


@pytest.mark.parametrize(
    "malformed_result",
    [
        pytest.param("hardcore", id="unknown-difficulty"),
        pytest.param({"difficulty": "hard"}, id="wrapped-in-object"),
        pytest.param(None, id="no-result"),
    ],
)
async def test_get_difficulty_invalid_result(
    malformed_result: str | dict[str, str] | None,
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test a result that is not a protocol difficulty is a request error."""
    client, fake_ws = fake_ws_client
    difficulty_call = asyncio.create_task(client.get_difficulty())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], malformed_result)

    with pytest.raises(
        MsmpRequestError,
        match="Unexpected minecraft:serversettings/difficulty response",
    ):
        await asyncio.wait_for(difficulty_call, timeout=1)


@pytest.mark.parametrize(
    "malformed_result",
    [
        pytest.param({"message": "Hello"}, id="wrapped-in-object"),
        pytest.param(5, id="not-a-string"),
        pytest.param(None, id="no-result"),
    ],
)
async def test_get_motd_invalid_result(
    malformed_result: dict[str, str] | int | None,
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test a result that is not a string is a request error."""
    client, fake_ws = fake_ws_client
    motd_call = asyncio.create_task(client.get_motd())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], malformed_result)

    with pytest.raises(
        MsmpRequestError, match="Unexpected minecraft:serversettings/motd response"
    ):
        await asyncio.wait_for(motd_call, timeout=1)


@pytest.mark.parametrize(
    "malformed_result",
    [
        pytest.param({}, id="empty-object"),
        pytest.param({"started": True, "players": []}, id="missing-version"),
        pytest.param(
            {"started": True, "version": {"name": "1.21.9"}, "players": []},
            id="missing-protocol",
        ),
        pytest.param(
            {
                "started": True,
                "version": {"name": "1.21.9", "protocol": 773},
                "players": ["jeb_"],
            },
            id="player-not-an-object",
        ),
        pytest.param(["not", "an", "object"], id="not-an-object"),
        pytest.param(None, id="no-result"),
    ],
)
async def test_get_server_status_raises_request_error_when_result_is_malformed(
    malformed_result: dict[str, object] | list[str] | None,
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test a status result that does not fit the status shape is a request error."""
    client, fake_ws = fake_ws_client
    status_call = asyncio.create_task(client.get_server_status())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], malformed_result)

    with pytest.raises(
        MsmpRequestError, match="Unexpected minecraft:server/status response"
    ):
        await asyncio.wait_for(status_call, timeout=1)


@pytest.mark.parametrize(
    ("client_method", "method", "result", "expected"),
    [
        pytest.param(
            "get_player_idle_timeout",
            "minecraft:serversettings/player_idle_timeout",
            60,
            MsmpPlayerIdleTimeout(60),
            id="player_idle_timeout",
        ),
        pytest.param(
            "get_allow_flight",
            "minecraft:serversettings/allow_flight",
            True,
            MsmpAllowFlight(True),
            id="allow_flight",
        ),
        pytest.param(
            "get_spawn_protection_radius",
            "minecraft:serversettings/spawn_protection_radius",
            16,
            MsmpSpawnProtectionRadius(16),
            id="spawn_protection_radius",
        ),
        pytest.param(
            "get_force_game_mode",
            "minecraft:serversettings/force_game_mode",
            False,
            MsmpForceGameMode(False),
            id="force_game_mode",
        ),
        pytest.param(
            "get_view_distance",
            "minecraft:serversettings/view_distance",
            12,
            MsmpViewDistance(12),
            id="view_distance",
        ),
        pytest.param(
            "get_simulation_distance",
            "minecraft:serversettings/simulation_distance",
            32,
            MsmpSimulationDistance(32),
            id="simulation_distance",
        ),
        pytest.param(
            "get_accept_transfers",
            "minecraft:serversettings/accept_transfers",
            False,
            MsmpAcceptTransfers(False),
            id="accept_transfers",
        ),
        pytest.param(
            "get_status_heartbeat_interval",
            "minecraft:serversettings/status_heartbeat_interval",
            60,
            MsmpStatusHeartbeatInterval(60),
            id="status_heartbeat_interval",
        ),
        pytest.param(
            "get_operator_user_permission_level",
            "minecraft:serversettings/operator_user_permission_level",
            4,
            MsmpOperatorUserPermissionLevel(4),
            id="operator_user_permission_level",
        ),
        pytest.param(
            "get_hide_online_players",
            "minecraft:serversettings/hide_online_players",
            True,
            MsmpHideOnlinePlayers(True),
            id="hide_online_players",
        ),
        pytest.param(
            "get_status_replies",
            "minecraft:serversettings/status_replies",
            True,
            MsmpStatusReplies(True),
            id="status_replies",
        ),
        pytest.param(
            "get_entity_broadcast_range",
            "minecraft:serversettings/entity_broadcast_range",
            100,
            MsmpEntityBroadcastRange(100),
            id="entity_broadcast_range",
        ),
        pytest.param(
            "get_autosave",
            "minecraft:serversettings/autosave",
            True,
            MsmpAutosave(True),
            id="autosave",
        ),
        pytest.param(
            "get_difficulty",
            "minecraft:serversettings/difficulty",
            "hard",
            MsmpDifficulty(MsmpDifficultyName.HARD),
            id="difficulty",
        ),
        pytest.param(
            "get_enforce_allowlist",
            "minecraft:serversettings/enforce_allowlist",
            False,
            MsmpEnforceAllowlist(False),
            id="enforce_allowlist",
        ),
        pytest.param(
            "get_use_allowlist",
            "minecraft:serversettings/use_allowlist",
            True,
            MsmpUseAllowlist(True),
            id="use_allowlist",
        ),
        pytest.param(
            "get_max_players",
            "minecraft:serversettings/max_players",
            20,
            MsmpMaxPlayers(20),
            id="max_players",
        ),
        pytest.param(
            "get_pause_when_empty_seconds",
            "minecraft:serversettings/pause_when_empty_seconds",
            60,
            MsmpPauseWhenEmptySeconds(60),
            id="pause_when_empty_seconds",
        ),
        pytest.param(
            "get_motd",
            "minecraft:serversettings/motd",
            "A Minecraft Server",
            MsmpMotd("A Minecraft Server"),
            id="motd",
        ),
    ],
)
async def test_get_server_setting(
    fake_ws_client: tuple[MsmpClient, FakeWs],
    client_method: str,
    method: str,
    result: Any,
    expected: Any,
) -> None:
    """Test each single value endpoint returns a typed response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(getattr(client, client_method)())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], result)

    assert request["method"] == method
    assert await asyncio.wait_for(call, timeout=1) == expected


@pytest.mark.parametrize(
    ("client_method", "method", "result", "expected"),
    [
        pytest.param(
            "get_allowlist",
            "minecraft:allowlist",
            [PLAYER_RESULT],
            [MsmpPlayer(id=PLAYER_ID, name=PLAYER_NAME)],
            id="allowlist",
        ),
        pytest.param(
            "get_bans",
            "minecraft:bans",
            [USER_BAN_RESULT],
            [
                MsmpUserBan(
                    player=MsmpPlayer(id=PLAYER_ID, name=PLAYER_NAME),
                    reason="Banned by an operator.",
                    source="Server",
                    expires="",
                )
            ],
            id="bans",
        ),
        pytest.param(
            "get_ip_bans",
            "minecraft:ip_bans",
            [IP_BAN_RESULT],
            [
                MsmpIpBan(
                    ip="192.168.0.1",
                    reason="Banned by an operator.",
                    source="Server",
                    expires="",
                )
            ],
            id="ip_bans",
        ),
        pytest.param(
            "get_players",
            "minecraft:players",
            [PLAYER_RESULT],
            [MsmpPlayer(id=PLAYER_ID, name=PLAYER_NAME)],
            id="players",
        ),
        pytest.param(
            "get_operators",
            "minecraft:operators",
            [OPERATOR_RESULT],
            [
                MsmpOperator(
                    player=MsmpPlayer(id=PLAYER_ID, name=PLAYER_NAME),
                    permission_level=4,
                    bypasses_player_limit=True,
                )
            ],
            id="operators",
        ),
    ],
)
async def test_get_list_endpoint(
    fake_ws_client: tuple[MsmpClient, FakeWs],
    client_method: str,
    method: str,
    result: list[dict[str, Any]],
    expected: list[Any],
) -> None:
    """Test each endpoint that returns a list is parsed into typed entries."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(getattr(client, client_method)())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], result)

    assert request["method"] == method
    assert await asyncio.wait_for(call, timeout=1) == expected


@pytest.mark.parametrize(
    ("client_method", "result"),
    [
        pytest.param("get_max_players", True, id="bool-for-int"),
        pytest.param(
            "get_game_rules",
            [{"type": "boolean", "key": "doDaylightCycle", "value": "on"}],
            id="str-game-rule-value",
        ),
        pytest.param("get_autosave", None, id="none-for-bool"),
        pytest.param("get_view_distance", "10", id="str-for-int"),
        pytest.param("get_allowlist", [{"id": 1, "name": PLAYER_NAME}], id="int-id"),
        pytest.param("get_bans", [{"reason": "Griefing"}], id="ban-without-player"),
        pytest.param(
            "get_operators",
            [{**OPERATOR_RESULT, "permissionLevel": "4"}],
            id="operator-level-str",
        ),
    ],
)
async def test_getter_rejects_invalid_result(
    fake_ws_client: tuple[MsmpClient, FakeWs],
    client_method: str,
    result: Any,
) -> None:
    """Test a result of the wrong type is a request error."""
    client, fake_ws = fake_ws_client
    call = asyncio.create_task(getattr(client, client_method)())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], result)

    with pytest.raises(MsmpRequestError, match=f"Unexpected {request['method']}"):
        await asyncio.wait_for(call, timeout=1)


async def test_get_all_returns_every_endpoint(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test get_all requests every endpoint and returns them in one response."""
    client, fake_ws = fake_ws_client
    results = ALL_RESULTS

    call = asyncio.create_task(client.get_all())

    requested: set[str] = set()
    for _ in range(len(results)):
        request = await asyncio.wait_for(fake_ws.outgoing.get(), timeout=1)
        requested.add(request["method"])
        await fake_ws.send_from_server(request["id"], results[request["method"]])

    response = await asyncio.wait_for(call, timeout=1)

    assert requested == set(results)
    assert response.server_status.version_name == "1.21.9"
    assert response.allowlist == []
    assert response.server_settings.player_idle_timeout.player_idle_timeout == 5
    assert response.server_settings.game_mode.game_mode is MsmpGameModeName.CREATIVE
    assert response.server_settings.difficulty.difficulty is MsmpDifficultyName.HARD
    assert response.server_settings.max_players.max_players == 7


async def test_get_all_optional_endpoint_fails(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test a failing optional endpoint is None while the others are filled."""
    client, fake_ws = fake_ws_client
    call = asyncio.create_task(client.get_all())

    replies = {
        method: partial(fake_ws.send_from_server, output=result)
        for method, result in ALL_RESULTS.items()
    } | {
        "minecraft:bans": partial(
            fake_ws.send_error_from_server, code=-32601, message="Method not found"
        )
    }

    for _ in range(len(ALL_RESULTS)):
        request = await asyncio.wait_for(fake_ws.outgoing.get(), timeout=1)
        await replies[request["method"]](request["id"])
    response = await asyncio.wait_for(call, timeout=1)

    assert response.bans is None
    assert response.allowlist == []
    assert response.server_settings.max_players == MsmpMaxPlayers(7)


async def test_get_all_optional_endpoint_times_out(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test a timing-out optional endpoint is None while the others are filled."""
    client, fake_ws = fake_ws_client
    call = asyncio.create_task(client.get_all())

    for _ in range(len(ALL_RESULTS)):
        request = await fake_ws.outgoing.get()
        if request["method"] != "minecraft:bans":
            await fake_ws.send_from_server(
                request["id"], ALL_RESULTS[request["method"]]
            )
    while client._connection.pending_requests_count > 1:
        await asyncio.sleep(0)
    freezer.tick(DEFAULT_REQUEST_TIMEOUT)
    async_fire_time_changed(hass)
    response = await call

    assert response.bans is None
    assert response.allowlist == []
    assert response.server_settings.motd == MsmpMotd(message="A Minecraft Server")
    assert response.server_settings.max_players == MsmpMaxPlayers(7)


async def test_get_all_raises_when_status_fails(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test a failing status fails get_all."""
    client, fake_ws = fake_ws_client
    call = asyncio.create_task(client.get_all())
    await asyncio.wait_for(
        fake_ws.wait_for_n_outgoing_messages(len(ALL_RESULTS)), timeout=1
    )
    # The status call is created first, so it is sent first
    status_id = fake_ws.outgoing.get_nowait()["id"]

    await fake_ws.send_error_from_server(status_id, -32601, "Not found")

    with pytest.raises(MsmpRequestError, match="minecraft:server/status"):
        await asyncio.wait_for(call, timeout=1)


async def test_get_all_raises_when_connection_is_lost(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test a socket closed mid-poll fails get_all even after the status arrived."""
    client, fake_ws = fake_ws_client
    call = asyncio.create_task(client.get_all())
    await asyncio.wait_for(
        fake_ws.wait_for_n_outgoing_messages(len(ALL_RESULTS)), timeout=1
    )
    # The status call is created first, so it is sent first
    await fake_ws.send_from_server(fake_ws.outgoing.get_nowait()["id"], STATUS_RESULT)

    fake_ws.closed = True
    await fake_ws.send_raw_from_server(
        aiohttp.WSMessage(type=aiohttp.WSMsgType.CLOSED, data=None, extra=None)
    )

    with pytest.raises(MsmpConnectionError, match="Connection lost"):
        await asyncio.wait_for(call, timeout=1)


def _setting_param(client_method: str, value: Any, result: Any, expected: Any) -> Any:
    """Return a test case for a server setting setter.

    The server answers with the value it was sent.
    """
    setting = client_method.removeprefix("set_")
    return pytest.param(
        client_method,
        (value,),
        {},
        f"minecraft:serversettings/{setting}/set",
        [result],
        result,
        expected,
        id=setting,
    )


@pytest.mark.parametrize(
    ("client_method", "args", "kwargs", "method", "params", "result", "expected"),
    [
        _setting_param("set_player_idle_timeout", 10, 10, MsmpPlayerIdleTimeout(10)),
        _setting_param("set_allow_flight", True, True, MsmpAllowFlight(True)),
        _setting_param(
            "set_spawn_protection_radius", 8, 8, MsmpSpawnProtectionRadius(8)
        ),
        _setting_param("set_force_game_mode", True, True, MsmpForceGameMode(True)),
        _setting_param(
            "set_game_mode",
            MsmpGameModeName.CREATIVE,
            "creative",
            MsmpGameMode(MsmpGameModeName.CREATIVE),
        ),
        _setting_param("set_view_distance", 12, 12, MsmpViewDistance(12)),
        _setting_param("set_simulation_distance", 8, 8, MsmpSimulationDistance(8)),
        _setting_param("set_accept_transfers", True, True, MsmpAcceptTransfers(True)),
        _setting_param(
            "set_status_heartbeat_interval", 30, 30, MsmpStatusHeartbeatInterval(30)
        ),
        _setting_param(
            "set_operator_user_permission_level",
            2,
            2,
            MsmpOperatorUserPermissionLevel(2),
        ),
        _setting_param(
            "set_hide_online_players", True, True, MsmpHideOnlinePlayers(True)
        ),
        _setting_param("set_status_replies", False, False, MsmpStatusReplies(False)),
        _setting_param(
            "set_entity_broadcast_range", 200, 200, MsmpEntityBroadcastRange(200)
        ),
        _setting_param("set_autosave", False, False, MsmpAutosave(False)),
        _setting_param(
            "set_difficulty",
            MsmpDifficultyName.HARD,
            "hard",
            MsmpDifficulty(MsmpDifficultyName.HARD),
        ),
        _setting_param("set_enforce_allowlist", True, True, MsmpEnforceAllowlist(True)),
        _setting_param("set_use_allowlist", False, False, MsmpUseAllowlist(False)),
        _setting_param("set_max_players", 50, 50, MsmpMaxPlayers(50)),
        _setting_param(
            "set_pause_when_empty_seconds", 120, 120, MsmpPauseWhenEmptySeconds(120)
        ),
        _setting_param("set_motd", "Welcome", "Welcome", MsmpMotd("Welcome")),
        pytest.param(
            "add_to_allowlist",
            ([PLAYER_NAME],),
            {},
            "minecraft:allowlist/add",
            [[{"name": PLAYER_NAME}]],
            [PLAYER_RESULT],
            [MsmpPlayer(PLAYER_ID, PLAYER_NAME)],
            id="allowlist_add",
        ),
        pytest.param(
            "remove_from_allowlist",
            ([PLAYER_NAME],),
            {},
            "minecraft:allowlist/remove",
            [[{"name": PLAYER_NAME}]],
            [],
            [],
            id="allowlist_remove",
        ),
        pytest.param(
            "ban_players",
            ([PLAYER_NAME],),
            {},
            "minecraft:bans/add",
            [[{"player": {"name": PLAYER_NAME}}]],
            [USER_BAN_RESULT],
            [MsmpUserBan.from_result(USER_BAN_RESULT)],
            id="ban_players",
        ),
        pytest.param(
            "ban_players",
            ([PLAYER_NAME],),
            {
                "reason": "Griefing",
                "expires": datetime(
                    2027, 1, 1, 13, 30, tzinfo=timezone(timedelta(hours=1))
                ),
            },
            "minecraft:bans/add",
            [
                [
                    {
                        "player": {"name": PLAYER_NAME},
                        "reason": "Griefing",
                        "expires": "2027-01-01T12:30:00Z",
                    }
                ]
            ],
            [USER_BAN_RESULT],
            [MsmpUserBan.from_result(USER_BAN_RESULT)],
            id="ban_players_with_details",
        ),
        pytest.param(
            "unban_players",
            ([PLAYER_NAME],),
            {},
            "minecraft:bans/remove",
            [[{"name": PLAYER_NAME}]],
            [],
            [],
            id="unban_players",
        ),
        pytest.param(
            "ban_ips",
            (),
            {"ips": ["192.168.0.1"], "player_names": [PLAYER_NAME], "reason": "Spam"},
            "minecraft:ip_bans/add",
            [
                [
                    {"ip": "192.168.0.1", "reason": "Spam"},
                    {"player": {"name": PLAYER_NAME}, "reason": "Spam"},
                ]
            ],
            [IP_BAN_RESULT],
            [MsmpIpBan.from_result(IP_BAN_RESULT)],
            id="ban_ips",
        ),
        pytest.param(
            "unban_ips",
            (["192.168.0.1"],),
            {},
            "minecraft:ip_bans/remove",
            [["192.168.0.1"]],
            [],
            [],
            id="unban_ips",
        ),
        pytest.param(
            "add_operators",
            ([PLAYER_NAME],),
            {},
            "minecraft:operators/add",
            [[{"player": {"name": PLAYER_NAME}}]],
            [OPERATOR_RESULT],
            [MsmpOperator.from_result(OPERATOR_RESULT)],
            id="add_operators",
        ),
        pytest.param(
            "add_operators",
            ([PLAYER_NAME],),
            {"permission_level": 2, "bypasses_player_limit": False},
            "minecraft:operators/add",
            [
                [
                    {
                        "player": {"name": PLAYER_NAME},
                        "permissionLevel": 2,
                        "bypassesPlayerLimit": False,
                    }
                ]
            ],
            [OPERATOR_RESULT],
            [MsmpOperator.from_result(OPERATOR_RESULT)],
            id="add_operators_with_details",
        ),
        pytest.param(
            "remove_operators",
            ([PLAYER_NAME],),
            {},
            "minecraft:operators/remove",
            [[{"name": PLAYER_NAME}]],
            [],
            [],
            id="remove_operators",
        ),
        pytest.param(
            "kick_players",
            ([PLAYER_NAME],),
            {"message": "Bye"},
            "minecraft:players/kick",
            [[{"player": {"name": PLAYER_NAME}, "message": {"literal": "Bye"}}]],
            [PLAYER_RESULT],
            [MsmpPlayer(PLAYER_ID, PLAYER_NAME)],
            id="kick_players",
        ),
        pytest.param(
            "save",
            (),
            {},
            "minecraft:server/save",
            [False],
            True,
            True,
            id="save",
        ),
        pytest.param(
            "send_system_message",
            ("Hello",),
            {},
            "minecraft:server/system_message",
            [{"message": {"literal": "Hello"}, "overlay": False}],
            True,
            True,
            id="system_message_to_everyone",
        ),
        pytest.param(
            "send_system_message",
            ("Hello",),
            {"overlay": True, "player_names": [PLAYER_NAME]},
            "minecraft:server/system_message",
            [
                {
                    "message": {"literal": "Hello"},
                    "overlay": True,
                    "receivingPlayers": [{"name": PLAYER_NAME}],
                }
            ],
            True,
            True,
            id="system_message_to_players",
        ),
        pytest.param(
            "update_game_rule",
            ("minecraft:spawn_mobs", False),
            {},
            "minecraft:gamerules/update",
            [{"key": "minecraft:spawn_mobs", "value": False}],
            {"type": "boolean", "key": "minecraft:spawn_mobs", "value": False},
            MsmpGameRule(type="boolean", key="minecraft:spawn_mobs", value=False),
            id="update_game_rule",
        ),
    ],
)
async def test_write_method(
    fake_ws_client: tuple[MsmpClient, FakeWs],
    client_method: str,
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
    method: str,
    params: list[Any],
    result: Any,
    expected: Any,
) -> None:
    """Test each write method sends its parameter and parses the server's answer."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(getattr(client, client_method)(*args, **kwargs))
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], result)

    assert request["method"] == method
    assert request["params"] == params
    assert await asyncio.wait_for(call, timeout=1) == expected


async def test_stop_sends_no_params(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test stopping the server sends no parameters."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.stop())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], True)

    assert request["method"] == "minecraft:server/stop"
    assert "params" not in request
    assert await asyncio.wait_for(call, timeout=1) is True


@pytest.mark.parametrize(
    ("client_method", "args", "result"),
    [
        pytest.param("set_max_players", (5,), "5", id="str-for-int"),
        pytest.param("add_to_allowlist", ([PLAYER_NAME],), {}, id="dict-for-list"),
        pytest.param("save", (), None, id="none-for-bool"),
    ],
)
async def test_write_method_rejects_invalid_result(
    fake_ws_client: tuple[MsmpClient, FakeWs],
    client_method: str,
    args: tuple[Any, ...],
    result: Any,
) -> None:
    """Test a write result of the wrong type is a request error."""
    client, fake_ws = fake_ws_client
    call = asyncio.create_task(getattr(client, client_method)(*args))
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], result)

    with pytest.raises(MsmpRequestError, match=f"Unexpected {request['method']}"):
        await asyncio.wait_for(call, timeout=1)
