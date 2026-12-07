"""Tests for the MSMP part of the Minecraft Server integration.

The MSMP server is mocked: MsmpClient is patched where the coordinator creates
it, next to the usual JavaServer patches. The tests assert on Home Assistant
entity and config entry states, not on calls to the mock.
"""

from dataclasses import replace
from typing import Any
from unittest.mock import MagicMock, patch

from freezegun.api import FrozenDateTimeFactory
from mcstatus import BedrockServer
import pytest

from homeassistant.components.minecraft_server.api import MinecraftServerType
from homeassistant.components.minecraft_server.coordinator import (
    MANAGEMENT_SCAN_INTERVAL,
    SCAN_INTERVAL,
)
from homeassistant.components.minecraft_server.msmp.exceptions import (
    MsmpAuthError,
    MsmpConnectionError,
    MsmpRequestError,
)
from homeassistant.components.minecraft_server.msmp.models import MsmpClientResponse
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import CONF_TYPE, STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .const import (
    TEST_BEDROCK_STATUS_RESPONSE,
    TEST_HOST,
    TEST_MSMP_RESPONSE,
    TEST_PORT,
)

from tests.common import MockConfigEntry, async_fire_time_changed

ALLOWLIST_ENTITY = "sensor.mc_dummyserver_com_25566_allowlist"
AUTOSAVE_ENTITY = "binary_sensor.mc_dummyserver_com_25566_autosave"
BANS_ENTITY = "sensor.mc_dummyserver_com_25566_bans"
DIFFICULTY_ENTITY = "sensor.mc_dummyserver_com_25566_difficulty"
ENFORCE_ALLOWLIST_ENTITY = "binary_sensor.mc_dummyserver_com_25566_enforce_allowlist"
GAME_MODE_ENTITY = "sensor.mc_dummyserver_com_25566_msmp_game_mode"
IP_BANS_ENTITY = "sensor.mc_dummyserver_com_25566_ip_bans"
LATENCY_ENTITY = "sensor.mc_dummyserver_com_25566_latency"
MANAGEMENT_CONNECTION_ENTITY = (
    "binary_sensor.mc_dummyserver_com_25566_management_connection"
)
MAX_PLAYERS_ENTITY = "sensor.mc_dummyserver_com_25566_maximum_players"
MOTD_ENTITY = "sensor.mc_dummyserver_com_25566_msmp_world_message"
OPERATORS_ENTITY = "sensor.mc_dummyserver_com_25566_operators"
PAUSE_WHEN_EMPTY_ENTITY = "sensor.mc_dummyserver_com_25566_pause_when_empty"
PLAYERS_ENTITY = "sensor.mc_dummyserver_com_25566_connected_players"
USE_ALLOWLIST_ENTITY = "binary_sensor.mc_dummyserver_com_25566_use_allowlist"


async def _async_set_up(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """Add the config entry and set it up."""
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()


async def _async_poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Let both coordinators poll once."""
    freezer.tick(max(SCAN_INTERVAL, MANAGEMENT_SCAN_INTERVAL))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


@pytest.mark.usefixtures("mock_java_server", "mock_msmp_client")
async def test_msmp_entities(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    msmp_mock_config_entry: MockConfigEntry,
) -> None:
    """With MSMP configured, the MSMP entities show the values from MSMP."""
    await _async_set_up(hass, msmp_mock_config_entry)

    assert msmp_mock_config_entry.state is ConfigEntryState.LOADED
    assert entity_registry.async_get(GAME_MODE_ENTITY).disabled_by is None
    assert hass.states.get(GAME_MODE_ENTITY).state == "survival"
    assert hass.states.get(MANAGEMENT_CONNECTION_ENTITY).state == STATE_ON


@pytest.mark.usefixtures(
    "mock_java_server", "mock_msmp_client", "entity_registry_enabled_by_default"
)
@pytest.mark.parametrize(
    ("entity_id", "state", "attributes"),
    [
        pytest.param(
            ALLOWLIST_ENTITY,
            "1",
            {
                "allowlist": [
                    {
                        "id": "11111111-1111-1111-1111-111111111111",
                        "name": "Player 1",
                    }
                ]
            },
            id="allowlist",
        ),
        pytest.param(
            BANS_ENTITY,
            "1",
            {
                "bans": [
                    {
                        "player": {
                            "id": "22222222-2222-2222-2222-222222222222",
                            "name": "Player 2",
                        },
                        "reason": "Banned by an operator.",
                        "source": "Server",
                        "expires": "",
                    }
                ]
            },
            id="bans",
        ),
        pytest.param(
            IP_BANS_ENTITY,
            "1",
            {
                "ip_bans": [
                    {
                        "ip": "192.168.0.1",
                        "reason": "Banned by an operator.",
                        "source": "Server",
                        "expires": "",
                    }
                ]
            },
            id="ip_bans",
        ),
        pytest.param(
            PLAYERS_ENTITY,
            "1",
            {
                "players": [
                    {
                        "id": "853c80ef-3c37-49fd-aa49-938b674adae6",
                        "name": "jeb_",
                    }
                ]
            },
            id="players",
        ),
        pytest.param(
            OPERATORS_ENTITY,
            "1",
            {
                "operators": [
                    {
                        "player": {
                            "id": "853c80ef-3c37-49fd-aa49-938b674adae6",
                            "name": "jeb_",
                        },
                        "permission_level": 4,
                        "bypasses_player_limit": True,
                    }
                ]
            },
            id="operators",
        ),
        pytest.param(AUTOSAVE_ENTITY, STATE_ON, {}, id="autosave"),
        pytest.param(DIFFICULTY_ENTITY, "normal", {}, id="difficulty"),
        pytest.param(ENFORCE_ALLOWLIST_ENTITY, STATE_OFF, {}, id="enforce_allowlist"),
        pytest.param(USE_ALLOWLIST_ENTITY, STATE_ON, {}, id="use_allowlist"),
        pytest.param(MAX_PLAYERS_ENTITY, "20", {}, id="max_players"),
        pytest.param(PAUSE_WHEN_EMPTY_ENTITY, "60", {}, id="pause_when_empty_seconds"),
        pytest.param(MOTD_ENTITY, "A Minecraft Server", {}, id="motd"),
    ],
)
async def test_msmp_endpoint_sensors(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    entity_id: str,
    state: str,
    attributes: dict[str, Any],
) -> None:
    """Test each GET endpoint is exposed as a sensor with its attributes."""
    await _async_set_up(hass, msmp_mock_config_entry)

    entity_state = hass.states.get(entity_id)

    assert entity_state is not None
    assert entity_state.state == state
    for name, value in attributes.items():
        assert entity_state.attributes[name] == value


@pytest.mark.usefixtures("mock_java_server", "mock_msmp_client")
async def test_partial_response_keeps_other_sensors(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Endpoints the server does not answer only make their own sensors unavailable."""
    await _async_set_up(hass, msmp_mock_config_entry)
    assert hass.states.get(DIFFICULTY_ENTITY).state == "normal"

    server_settings = TEST_MSMP_RESPONSE.server_settings
    assert server_settings is not None
    partial_response = replace(
        TEST_MSMP_RESPONSE,
        server_settings=replace(server_settings, difficulty=None, max_players=None),
        allowlist=None,
    )

    async def get_all() -> MsmpClientResponse:
        return partial_response

    mock_msmp_client.return_value.get_all.side_effect = get_all
    await _async_poll(hass, freezer)

    assert hass.states.get(DIFFICULTY_ENTITY).state == STATE_UNAVAILABLE
    assert hass.states.get(MAX_PLAYERS_ENTITY).state == STATE_UNAVAILABLE
    assert hass.states.get(ALLOWLIST_ENTITY).state == STATE_UNAVAILABLE
    allowlist_state = hass.states.get(ALLOWLIST_ENTITY)
    assert allowlist_state is not None
    assert "allowlist" not in allowlist_state.attributes
    assert hass.states.get(USE_ALLOWLIST_ENTITY).state == STATE_ON
    assert hass.states.get(MANAGEMENT_CONNECTION_ENTITY).state == STATE_ON


@pytest.mark.usefixtures("mock_java_server")
async def test_no_msmp_configured(
    hass: HomeAssistant,
    java_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
) -> None:
    """Without MSMP settings, no client is created and mcstatus sensors still work.

    The MSMP entities are not created at all.
    """
    await _async_set_up(hass, java_mock_config_entry)

    assert java_mock_config_entry.state is ConfigEntryState.LOADED
    mock_msmp_client.assert_not_called()
    assert hass.states.get(LATENCY_ENTITY).state == "5"
    assert hass.states.get(GAME_MODE_ENTITY) is None
    assert hass.states.get(MANAGEMENT_CONNECTION_ENTITY) is None


@pytest.mark.usefixtures("mock_java_server")
@pytest.mark.parametrize(
    ("error", "expected_log"),
    [
        pytest.param(MsmpAuthError, "Authentication failed", id="secret_rejected"),
        pytest.param(
            MsmpConnectionError, "Management connection failed", id="unreachable"
        ),
    ],
)
async def test_msmp_unavailable_at_setup(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    caplog: pytest.LogCaptureFixture,
    error: type[Exception],
    expected_log: str,
) -> None:
    """A failing MSMP connection at setup still loads the mcstatus side.

    Only the MSMP entities are unavailable, and the reason is logged.
    """
    mock_msmp_client.return_value.connect.side_effect = error

    await _async_set_up(hass, msmp_mock_config_entry)

    assert msmp_mock_config_entry.state is ConfigEntryState.LOADED
    assert hass.states.get(LATENCY_ENTITY).state == "5"
    assert hass.states.get(GAME_MODE_ENTITY).state == STATE_UNAVAILABLE
    assert hass.states.get(MANAGEMENT_CONNECTION_ENTITY).state == STATE_OFF
    assert expected_log in caplog.text


async def test_no_msmp_for_bedrock(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
) -> None:
    """MSMP is Java-only, so a Bedrock entry never gets a management client."""
    bedrock_entry = MockConfigEntry(
        domain=msmp_mock_config_entry.domain,
        entry_id=msmp_mock_config_entry.entry_id,
        title=msmp_mock_config_entry.title,
        data={
            **msmp_mock_config_entry.data,
            CONF_TYPE: MinecraftServerType.BEDROCK_EDITION,
        },
        version=msmp_mock_config_entry.version,
    )

    with (
        patch(
            "homeassistant.components.minecraft_server.api.BedrockServer.lookup",
            return_value=BedrockServer(host=TEST_HOST, port=TEST_PORT),
        ),
        patch(
            "homeassistant.components.minecraft_server.api.BedrockServer.async_status",
            return_value=TEST_BEDROCK_STATUS_RESPONSE,
        ),
    ):
        await _async_set_up(hass, bedrock_entry)

    assert bedrock_entry.state is ConfigEntryState.LOADED
    mock_msmp_client.assert_not_called()
    assert hass.states.get(GAME_MODE_ENTITY) is None
    assert hass.states.get(MANAGEMENT_CONNECTION_ENTITY) is None


@pytest.mark.usefixtures("mock_java_server")
async def test_msmp_recovers_after_unavailable_at_setup(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """The MSMP entities come back once the server can be reached."""
    client = mock_msmp_client.return_value
    working_connect = client.connect.side_effect
    client.connect.side_effect = MsmpConnectionError
    await _async_set_up(hass, msmp_mock_config_entry)
    assert hass.states.get(GAME_MODE_ENTITY).state == STATE_UNAVAILABLE

    client.connect.side_effect = working_connect
    await _async_poll(hass, freezer)

    assert hass.states.get(GAME_MODE_ENTITY).state == "survival"
    assert hass.states.get(MANAGEMENT_CONNECTION_ENTITY).state == STATE_ON


@pytest.mark.usefixtures("mock_java_server")
async def test_msmp_reconnects_after_connection_drop(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """When the server drops the socket, the next poll opens a new one."""
    await _async_set_up(hass, msmp_mock_config_entry)

    mock_msmp_client.return_value.connected = False
    await _async_poll(hass, freezer)

    assert hass.states.get(GAME_MODE_ENTITY).state == "survival"
    assert hass.states.get(MANAGEMENT_CONNECTION_ENTITY).state == STATE_ON


@pytest.mark.usefixtures("mock_java_server")
async def test_msmp_replaces_unresponsive_socket_within_one_poll(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A socket that died between polls is replaced without an unavailable poll."""
    await _async_set_up(hass, msmp_mock_config_entry)
    client = mock_msmp_client.return_value
    working_get_all = client.get_all.side_effect
    working_connect = client.connect.side_effect

    async def reconnect() -> None:
        client.get_all.side_effect = working_get_all
        await working_connect()

    client.get_all.side_effect = MsmpConnectionError("Request timed out")
    client.connect.side_effect = reconnect
    await _async_poll(hass, freezer)

    assert hass.states.get(GAME_MODE_ENTITY).state == "survival"
    assert hass.states.get(MANAGEMENT_CONNECTION_ENTITY).state == STATE_ON


@pytest.mark.usefixtures("mock_java_server")
async def test_msmp_unreachable_server_connects_once_per_poll(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A server that is down gets one connect attempt per poll, not a retry."""
    await _async_set_up(hass, msmp_mock_config_entry)
    client = mock_msmp_client.return_value
    client.connected = False
    client.connect.side_effect = MsmpConnectionError("Connection refused")
    client.connect.reset_mock()

    await _async_poll(hass, freezer)

    assert client.connect.await_count == 1
    assert hass.states.get(GAME_MODE_ENTITY).state == STATE_UNAVAILABLE


@pytest.mark.usefixtures("mock_java_server")
async def test_msmp_secret_rejected_after_setup(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A secret rejected on reconnect makes only the MSMP entities unavailable."""
    await _async_set_up(hass, msmp_mock_config_entry)
    client = mock_msmp_client.return_value

    # The server restarted with a new secret
    client.connected = False
    client.connect.side_effect = MsmpAuthError
    await _async_poll(hass, freezer)

    assert hass.states.get(GAME_MODE_ENTITY).state == STATE_UNAVAILABLE
    assert hass.states.get(MANAGEMENT_CONNECTION_ENTITY).state == STATE_OFF
    assert hass.states.get(LATENCY_ENTITY).state == "5"
    assert any(msmp_mock_config_entry.async_get_active_flows(hass, {SOURCE_REAUTH}))


@pytest.mark.usefixtures("mock_java_server")
async def test_msmp_update_failure(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """An MSMP error during an update only makes the MSMP entities unavailable.

    The mcstatus sensors keep their values, since their data did not fail.
    """
    await _async_set_up(hass, msmp_mock_config_entry)
    assert hass.states.get(GAME_MODE_ENTITY).state == "survival"

    mock_msmp_client.return_value.get_all.side_effect = MsmpRequestError
    await _async_poll(hass, freezer)

    assert hass.states.get(GAME_MODE_ENTITY).state == STATE_UNAVAILABLE
    assert hass.states.get(MANAGEMENT_CONNECTION_ENTITY).state == STATE_OFF
    assert hass.states.get(LATENCY_ENTITY).state == "5"


@pytest.mark.usefixtures("mock_java_server")
async def test_msmp_async_call_refreshes_after_success(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
) -> None:
    """A successful call returns the reply and refreshes the coordinator."""
    await _async_set_up(hass, msmp_mock_config_entry)
    management = msmp_mock_config_entry.runtime_data.management
    assert management is not None
    client = mock_msmp_client.return_value
    client.call.return_value = {"updated": True}
    polls_before = client.get_all.await_count

    result = await management.async_call(
        "minecraft:serversettings/motd", {"message": "A Minecraft Server"}
    )
    await hass.async_block_till_done()

    client.call.assert_awaited_once_with(
        "minecraft:serversettings/motd", {"message": "A Minecraft Server"}
    )
    assert result == {"updated": True}
    assert client.get_all.await_count == polls_before + 1


@pytest.mark.usefixtures("mock_java_server")
@pytest.mark.parametrize(
    ("error", "expected_error", "match", "close_calls"),
    [
        pytest.param(
            MsmpAuthError("secret rejected"),
            ConfigEntryAuthFailed,
            None,
            0,
            id="secret_rejected",
        ),
        pytest.param(
            MsmpConnectionError("Request timed out"),
            HomeAssistantError,
            "Management connection failed",
            1,
            id="connection_lost",
        ),
        pytest.param(
            MsmpRequestError("Unknown method"),
            HomeAssistantError,
            "Management request failed",
            0,
            id="request_error",
        ),
    ],
)
async def test_msmp_async_call_maps_client_errors(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    error: Exception,
    expected_error: type[Exception],
    match: str | None,
    close_calls: int,
) -> None:
    """Client errors surface as the exception the action caller should see."""
    await _async_set_up(hass, msmp_mock_config_entry)
    management = msmp_mock_config_entry.runtime_data.management
    assert management is not None
    client = mock_msmp_client.return_value
    client.call.side_effect = error
    polls_before = client.get_all.await_count

    with pytest.raises(expected_error, match=match):
        await management.async_call("minecraft:test_method")

    client.call.assert_awaited_once_with("minecraft:test_method", None)
    assert client.close.await_count == close_calls
    await hass.async_block_till_done()
    assert client.get_all.await_count == polls_before


@pytest.mark.usefixtures("mock_java_server")
async def test_msmp_endpoint_failure_only_affects_its_entity(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A failing optional endpoint makes only its entity unavailable."""
    await _async_set_up(hass, msmp_mock_config_entry)
    client = mock_msmp_client.return_value
    client.get_all.side_effect = None
    client.get_all.return_value = replace(
        TEST_MSMP_RESPONSE,
        server_settings=replace(TEST_MSMP_RESPONSE.server_settings, difficulty=None),
    )

    await _async_poll(hass, freezer)

    assert hass.states.get(DIFFICULTY_ENTITY).state == STATE_UNAVAILABLE
    assert hass.states.get(GAME_MODE_ENTITY).state == "survival"
    assert hass.states.get(MAX_PLAYERS_ENTITY).state == "20"
    assert hass.states.get(MANAGEMENT_CONNECTION_ENTITY).state == STATE_ON


@pytest.mark.usefixtures("mock_java_server", "mock_msmp_client")
async def test_mcstatus_failure_keeps_msmp_entities(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    """A failing mcstatus update leaves the MSMP entities untouched."""
    await _async_set_up(hass, msmp_mock_config_entry)

    with patch(
        "homeassistant.components.minecraft_server.api.JavaServer.async_status",
        side_effect=OSError,
    ):
        await _async_poll(hass, freezer)

    assert hass.states.get(LATENCY_ENTITY).state == STATE_UNAVAILABLE
    assert hass.states.get(GAME_MODE_ENTITY).state == "survival"
    assert hass.states.get(MANAGEMENT_CONNECTION_ENTITY).state == STATE_ON


@pytest.mark.usefixtures("mock_java_server")
async def test_unload_closes_msmp_client(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
) -> None:
    """Unloading the entry closes the MSMP socket."""
    await _async_set_up(hass, msmp_mock_config_entry)

    assert await hass.config_entries.async_unload(msmp_mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert msmp_mock_config_entry.state is ConfigEntryState.NOT_LOADED
    mock_msmp_client.return_value.close.assert_awaited_once()
