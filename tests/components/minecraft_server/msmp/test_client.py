"""Tests for the MSMP client."""

import asyncio
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock

import aiohttp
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
    MsmpEntityBroadcastRange,
    MsmpForceGameMode,
    MsmpGameMode,
    MsmpGameModeName,
    MsmpGameRule,
    MsmpGameRules,
    MsmpHideOnlinePlayers,
    MsmpOperatorUserPermissionLevel,
    MsmpPlayer,
    MsmpPlayerIdleTimeout,
    MsmpServerStatus,
    MsmpSimulationDistance,
    MsmpSpawnProtectionRadius,
    MsmpStatusHeartbeatInterval,
    MsmpStatusReplies,
    MsmpViewDistance,
)

from .test_ws_connection import FakeWs

HOST = "localhost"
PORT = 25585
SECRET = "super-secret-token"
STATUS_RESULT = {
    "started": True,
    "version": {"name": "1.21.9", "protocol": 773},
    "players": [{"id": "853c80ef-3c37-49fd-aa49-938b674adae6", "name": "jeb_"}],
}
GET_ALL_ENDPOINTS = {
    "get_server_status": ("server_status",),
    "get_game_rules": ("game_rules",),
    "get_player_idle_timeout": ("server_settings", "player_idle_timeout"),
    "get_allow_flight": ("server_settings", "allow_flight"),
    "get_spawn_protection_radius": ("server_settings", "spawn_protection_radius"),
    "get_force_game_mode": ("server_settings", "force_game_mode"),
    "get_game_mode": ("server_settings", "game_mode"),
    "get_view_distance": ("server_settings", "view_distance"),
    "get_simulation_distance": ("server_settings", "simulation_distance"),
    "get_accept_transfers": ("server_settings", "accept_transfers"),
    "get_status_heartbeat_interval": ("server_settings", "status_heartbeat_interval"),
    "get_operator_user_permission_level": (
        "server_settings",
        "operator_user_permission_level",
    ),
    "get_hide_online_players": ("server_settings", "hide_online_players"),
    "get_status_replies": ("server_settings", "status_replies"),
    "get_entity_broadcast_range": ("server_settings", "entity_broadcast_range"),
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

    with pytest.raises(MsmpRequestError, match="Unexpected server game mode response"):
        await asyncio.wait_for(game_mode_call, timeout=1)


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
                "players": [{"name": "jeb_"}],
            },
            id="player-without-id",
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

    with pytest.raises(MsmpRequestError, match="Unexpected server status response"):
        await asyncio.wait_for(status_call, timeout=1)


async def test_get_player_idle_timeout(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the player_idle_timeout endpoint returns a valid response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.get_player_idle_timeout())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], 60)

    assert await asyncio.wait_for(call, timeout=1) == MsmpPlayerIdleTimeout(60)


@pytest.mark.parametrize(
    ("getter_name", "malformed_result"),
    [
        pytest.param("get_player_idle_timeout", True, id="integer-response"),
        pytest.param("get_allow_flight", 1, id="boolean-response"),
    ],
)
async def test_getter_invalid_result_raises_request_error(
    getter_name: str,
    malformed_result: object,
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test malformed scalar responses are reported as MSMP request errors."""
    client, fake_ws = fake_ws_client
    call = asyncio.create_task(getattr(client, getter_name)())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], malformed_result)

    with pytest.raises(MsmpRequestError, match="Unexpected .* response"):
        await asyncio.wait_for(call, timeout=1)


async def test_get_allow_flight(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the allow_flight endpoint returns a valid response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.get_allow_flight())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], True)

    assert await asyncio.wait_for(call, timeout=1) == MsmpAllowFlight(True)


async def test_get_spawn_protection_radius(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the spawn_protection_radius endpoint returns a valid response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.get_spawn_protection_radius())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], 16)

    assert await asyncio.wait_for(call, timeout=1) == MsmpSpawnProtectionRadius(16)


async def test_get_force_game_mode(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the force_game_mode endpoint returns a valid response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.get_force_game_mode())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], False)

    assert await asyncio.wait_for(call, timeout=1) == MsmpForceGameMode(False)


async def test_get_view_distance(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the view_distance endpoint returns a valid response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.get_view_distance())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], 12)

    assert await asyncio.wait_for(call, timeout=1) == MsmpViewDistance(12)


async def test_get_simulation_distance(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the simulation_distance endpoint returns a valid response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.get_simulation_distance())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], 32)

    assert await asyncio.wait_for(call, timeout=1) == MsmpSimulationDistance(32)


async def test_get_accept_transfers(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the accept_transfers endpoint returns a valid response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.get_accept_transfers())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], False)

    assert await asyncio.wait_for(call, timeout=1) == MsmpAcceptTransfers(False)


async def test_get_status_heartbeat_interval(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the status_heartbeat_interval endpoint returns a valid response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.get_status_heartbeat_interval())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], 60)

    assert request["method"] == "minecraft:serversettings/status_heartbeat_interval"
    assert await asyncio.wait_for(call, timeout=1) == MsmpStatusHeartbeatInterval(60)


async def test_get_operator_user_permission_level(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the operator_user_permission_level endpoint returns a valid response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.get_operator_user_permission_level())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], 4)

    assert (
        request["method"] == "minecraft:serversettings/operator_user_permission_level"
    )
    assert await asyncio.wait_for(call, timeout=1) == MsmpOperatorUserPermissionLevel(4)


async def test_get_hide_online_players(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the hide_online_players endpoint returns a valid response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.get_hide_online_players())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], True)

    assert request["method"] == "minecraft:serversettings/hide_online_players"
    assert await asyncio.wait_for(call, timeout=1) == MsmpHideOnlinePlayers(True)


async def test_get_status_replies(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the status_replies endpoint returns a valid response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.get_status_replies())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], True)

    assert request["method"] == "minecraft:serversettings/status_replies"
    assert await asyncio.wait_for(call, timeout=1) == MsmpStatusReplies(True)


async def test_get_entity_broadcast_range(
    fake_ws_client: tuple[MsmpClient, FakeWs],
) -> None:
    """Test the entity_broadcast_range endpoint returns a valid response."""
    client, fake_ws = fake_ws_client

    call = asyncio.create_task(client.get_entity_broadcast_range())
    request = await fake_ws.outgoing.get()

    await fake_ws.send_from_server(request["id"], 100)

    assert request["method"] == "minecraft:serversettings/entity_broadcast_range"
    assert await asyncio.wait_for(call, timeout=1) == MsmpEntityBroadcastRange(100)


@pytest.mark.parametrize(("getter_name", "response_path"), GET_ALL_ENDPOINTS.items())
async def test_get_all_returns_none_for_request_error(
    client: MsmpClient,
    monkeypatch: pytest.MonkeyPatch,
    getter_name: str,
    response_path: tuple[str, ...],
) -> None:
    """Test a request error only omits that endpoint from the batch."""
    endpoint_result = object()
    for endpoint in GET_ALL_ENDPOINTS:
        monkeypatch.setattr(client, endpoint, AsyncMock(return_value=endpoint_result))
    monkeypatch.setattr(
        client, getter_name, AsyncMock(side_effect=MsmpRequestError("unsupported"))
    )

    expected_results = dict.fromkeys(GET_ALL_ENDPOINTS.values(), endpoint_result)
    expected_results[response_path] = None

    result = await client.get_all()

    for path, expected in expected_results.items():
        actual = result
        for attribute in path:
            actual = getattr(actual, attribute)
        assert actual is expected


async def test_get_all_propagates_connection_errors(
    client: MsmpClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test connection errors still reach the coordinator for reconnect handling."""
    endpoint_result = object()
    for endpoint in GET_ALL_ENDPOINTS:
        monkeypatch.setattr(client, endpoint, AsyncMock(return_value=endpoint_result))
    monkeypatch.setattr(
        client,
        "get_server_status",
        AsyncMock(side_effect=MsmpConnectionError("connection closed")),
    )

    with pytest.raises(MsmpConnectionError, match="connection closed"):
        await client.get_all()
