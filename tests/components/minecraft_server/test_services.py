"""Tests for the Minecraft Server actions."""

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any
from unittest.mock import MagicMock

from freezegun.api import FrozenDateTimeFactory
import probatio
import pytest
from syrupy.assertion import SnapshotAssertion

from homeassistant.components.minecraft_server.const import DOMAIN
from homeassistant.components.minecraft_server.coordinator import (
    MANAGEMENT_SCAN_INTERVAL,
)
from homeassistant.components.minecraft_server.msmp.exceptions import (
    MsmpAuthError,
    MsmpConnectionError,
    MsmpRequestError,
)
from homeassistant.components.minecraft_server.msmp.models import (
    MsmpGameRule,
    MsmpIpBan,
    MsmpOperator,
    MsmpPlayer,
    MsmpUserBan,
)
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.const import ATTR_CONFIG_ENTRY_ID, STATE_UNAVAILABLE
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
)

from . import setup_integration
from .const import TEST_CONFIG_ENTRY_ID, TEST_MSMP_PLAYER, TEST_MSMP_RESPONSE

from tests.common import MockConfigEntry, MockUser, async_fire_time_changed

ALLOWLIST_ENTITY = "sensor.mc_dummyserver_com_25566_allowlist"
BANS_ENTITY = "sensor.mc_dummyserver_com_25566_bans"
GAME_RULES_ENTITY = "sensor.mc_dummyserver_com_25566_game_rules"
IP_BANS_ENTITY = "sensor.mc_dummyserver_com_25566_ip_bans"
OPERATORS_ENTITY = "sensor.mc_dummyserver_com_25566_operators"
PLAYERS_ENTITY = "sensor.mc_dummyserver_com_25566_connected_players"

NEW_PLAYER = MsmpPlayer(id="33333333-3333-3333-3333-333333333333", name="alex")
NEW_BAN = MsmpUserBan(player=NEW_PLAYER, reason=None, source="Server", expires=None)
NEW_IP_BAN = MsmpIpBan(ip="10.0.0.1", reason=None, source="Server", expires=None)
NEW_OPERATOR = MsmpOperator(
    player=NEW_PLAYER, permission_level=2, bypasses_player_limit=False
)


@pytest.mark.usefixtures("mock_java_server")
@pytest.mark.parametrize(
    (
        "action",
        "data",
        "client_method",
        "expected_args",
        "expected_kwargs",
        "server_result",
        "entity_id",
        "expected_state",
    ),
    [
        pytest.param(
            "allowlist_add",
            {"players": ["alex"]},
            "add_to_allowlist",
            (["alex"],),
            {},
            [TEST_MSMP_PLAYER, NEW_PLAYER],
            ALLOWLIST_ENTITY,
            "2",
            id="allowlist_add",
        ),
        pytest.param(
            "allowlist_remove",
            {"players": "Player 1"},
            "remove_from_allowlist",
            (["Player 1"],),
            {},
            [],
            ALLOWLIST_ENTITY,
            "0",
            id="allowlist_remove",
        ),
        pytest.param(
            "ban_player",
            {
                "players": ["alex"],
                "reason": "Griefing",
                "expires": "2027-01-01 12:00:00",
            },
            "ban_players",
            (["alex"],),
            {
                "reason": "Griefing",
                # Test time zone is US/Pacific
                "expires": datetime(2027, 1, 1, 20, 0, tzinfo=UTC),
            },
            [NEW_BAN],
            BANS_ENTITY,
            "1",
            id="ban_player",
        ),
        pytest.param(
            "unban_player",
            {"players": ["Player 2"]},
            "unban_players",
            (["Player 2"],),
            {},
            [],
            BANS_ENTITY,
            "0",
            id="unban_player",
        ),
        pytest.param(
            "ban_ip",
            {"ips": ["10.0.0.1"]},
            "ban_ips",
            (),
            {"ips": ["10.0.0.1"], "player_names": (), "reason": None, "expires": None},
            [NEW_IP_BAN],
            IP_BANS_ENTITY,
            "1",
            id="ban_ip",
        ),
        pytest.param(
            "ban_ip",
            {"players": ["alex"]},
            "ban_ips",
            (),
            {"ips": (), "player_names": ["alex"], "reason": None, "expires": None},
            [NEW_IP_BAN],
            IP_BANS_ENTITY,
            "1",
            id="ban_ip_of_player",
        ),
        pytest.param(
            "unban_ip",
            {"ips": ["192.168.0.1"]},
            "unban_ips",
            (["192.168.0.1"],),
            {},
            [],
            IP_BANS_ENTITY,
            "0",
            id="unban_ip",
        ),
        pytest.param(
            "add_operator",
            {
                "players": ["alex"],
                "permission_level": 2,
                "bypasses_player_limit": False,
            },
            "add_operators",
            (["alex"],),
            {"permission_level": 2, "bypasses_player_limit": False},
            [NEW_OPERATOR],
            OPERATORS_ENTITY,
            "1",
            id="add_operator",
        ),
        pytest.param(
            "remove_operator",
            {"players": ["jeb_"]},
            "remove_operators",
            (["jeb_"],),
            {},
            [],
            OPERATORS_ENTITY,
            "0",
            id="remove_operator",
        ),
        pytest.param(
            "kick_player",
            {"players": ["jeb_"], "message": "Bye"},
            "kick_players",
            (["jeb_"],),
            {"message": "Bye"},
            [TEST_MSMP_PLAYER],
            PLAYERS_ENTITY,
            "0",
            id="kick_player",
        ),
    ],
)
async def test_list_action(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    snapshot: SnapshotAssertion,
    action: str,
    data: dict[str, Any],
    client_method: str,
    expected_args: tuple[Any, ...],
    expected_kwargs: dict[str, Any],
    server_result: list[Any],
    entity_id: str,
    expected_state: str,
) -> None:
    """Test an action that changes a list returns the list the server confirms.

    The matching sensor shows the new list without another poll.
    """
    await setup_integration(hass, msmp_mock_config_entry)
    client = mock_msmp_client.return_value
    method = getattr(client, client_method)
    method.return_value = server_result
    polls_before = client.get_all.await_count

    response = await hass.services.async_call(
        DOMAIN,
        action,
        {ATTR_CONFIG_ENTRY_ID: TEST_CONFIG_ENTRY_ID, **data},
        blocking=True,
        return_response=True,
    )

    method.assert_awaited_once_with(*expected_args, **expected_kwargs)
    assert response == snapshot
    assert hass.states.get(entity_id).state == expected_state
    assert client.get_all.await_count == polls_before


@pytest.mark.usefixtures("mock_java_server")
@pytest.mark.parametrize(
    ("kicked", "expected_state"),
    [
        pytest.param(MsmpPlayer(id=TEST_MSMP_PLAYER.id, name=None), "0", id="id_only"),
        pytest.param(
            MsmpPlayer(id=None, name=TEST_MSMP_PLAYER.name), "0", id="name_only"
        ),
        pytest.param(NEW_PLAYER, "1", id="other_player"),
    ],
)
async def test_kick_player_matches_partial_player(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    kicked: MsmpPlayer,
    expected_state: str,
) -> None:
    """Test a kicked player is removed when the server returns only an id or name."""
    await setup_integration(hass, msmp_mock_config_entry)
    mock_msmp_client.return_value.kick_players.return_value = [kicked]

    await hass.services.async_call(
        DOMAIN,
        "kick_player",
        {ATTR_CONFIG_ENTRY_ID: TEST_CONFIG_ENTRY_ID, "players": ["jeb_"]},
        blocking=True,
    )

    assert hass.states.get(PLAYERS_ENTITY).state == expected_state


@pytest.mark.usefixtures("mock_java_server")
@pytest.mark.parametrize(
    ("data", "expected_kwargs"),
    [
        pytest.param(
            {"message": "Hello"},
            {"overlay": False, "player_names": None},
            id="everyone",
        ),
        pytest.param(
            {"message": "Hello", "overlay": True, "players": ["jeb_"]},
            {"overlay": True, "player_names": ["jeb_"]},
            id="overlay_to_players",
        ),
    ],
)
async def test_send_message(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    data: dict[str, Any],
    expected_kwargs: dict[str, Any],
) -> None:
    """Test sending a system message."""
    await setup_integration(hass, msmp_mock_config_entry)

    await hass.services.async_call(
        DOMAIN,
        "send_message",
        {ATTR_CONFIG_ENTRY_ID: TEST_CONFIG_ENTRY_ID, **data},
        blocking=True,
    )

    mock_msmp_client.return_value.send_system_message.assert_awaited_once_with(
        "Hello", **expected_kwargs
    )


@pytest.mark.usefixtures("mock_java_server", "entity_registry_enabled_by_default")
@pytest.mark.parametrize(
    ("value", "expected_value"),
    [
        pytest.param("false", False, id="bool_from_text"),
        pytest.param(False, False, id="bool"),
        pytest.param(" 5 ", 5, id="int_from_text"),
        pytest.param(5, 5, id="int"),
    ],
)
async def test_set_game_rule(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    value: Any,
    expected_value: bool | int,
) -> None:
    """Test setting a game rule sends a bool or int and updates the game rules."""
    await setup_integration(hass, msmp_mock_config_entry)
    client = mock_msmp_client.return_value
    client.update_game_rule.return_value = MsmpGameRule(
        type="bool", key="doDaylightCycle", value=expected_value
    )

    await hass.services.async_call(
        DOMAIN,
        "set_game_rule",
        {
            ATTR_CONFIG_ENTRY_ID: TEST_CONFIG_ENTRY_ID,
            "key": "doDaylightCycle",
            "value": value,
        },
        blocking=True,
    )

    client.update_game_rule.assert_awaited_once_with("doDaylightCycle", expected_value)
    assert hass.states.get(GAME_RULES_ENTITY).attributes["game_rules"] == {
        "doDaylightCycle": expected_value
    }


@pytest.mark.usefixtures("mock_java_server", "mock_msmp_client")
@pytest.mark.parametrize(
    ("action", "data"),
    [
        pytest.param("ban_ip", {"reason": "Spam"}, id="ban_ip_without_target"),
        pytest.param(
            "set_game_rule",
            {"key": "doDaylightCycle", "value": "maybe"},
            id="game_rule_value",
        ),
        pytest.param("allowlist_add", {"players": []}, id="no_players"),
        pytest.param(
            "add_operator",
            {"players": ["alex"], "permission_level": 5},
            id="permission_level_out_of_range",
        ),
    ],
)
async def test_invalid_action_data(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    action: str,
    data: dict[str, Any],
) -> None:
    """Test invalid action data is rejected before reaching the server."""
    await setup_integration(hass, msmp_mock_config_entry)

    with pytest.raises(probatio.Invalid):
        await hass.services.async_call(
            DOMAIN,
            action,
            {ATTR_CONFIG_ENTRY_ID: TEST_CONFIG_ENTRY_ID, **data},
            blocking=True,
        )


@pytest.mark.usefixtures("mock_java_server", "mock_msmp_client")
async def test_action_without_management_connection(
    hass: HomeAssistant,
    java_mock_config_entry: MockConfigEntry,
) -> None:
    """Test an action on an entry without a management connection is rejected."""
    await setup_integration(hass, java_mock_config_entry)

    with pytest.raises(ServiceValidationError) as error:
        await hass.services.async_call(
            DOMAIN,
            "allowlist_add",
            {ATTR_CONFIG_ENTRY_ID: TEST_CONFIG_ENTRY_ID, "players": ["alex"]},
            blocking=True,
        )

    assert error.value.translation_key == "management_not_configured"


@pytest.mark.usefixtures("mock_java_server", "mock_msmp_client")
async def test_action_requires_admin(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    hass_read_only_user: MockUser,
) -> None:
    """Test a user who is not an admin cannot call the actions."""
    await setup_integration(hass, msmp_mock_config_entry)

    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN,
            "ban_player",
            {ATTR_CONFIG_ENTRY_ID: TEST_CONFIG_ENTRY_ID, "players": ["alex"]},
            blocking=True,
            context=Context(user_id=hass_read_only_user.id),
        )


@pytest.mark.usefixtures("mock_java_server")
@pytest.mark.parametrize(
    ("error", "translation_key", "close_calls"),
    [
        pytest.param(
            MsmpConnectionError("Request timed out"),
            "management_connection_failed",
            1,
            id="connection_lost",
        ),
        pytest.param(
            MsmpRequestError("Unknown player"),
            "management_request_failed",
            0,
            id="request_error",
        ),
    ],
)
async def test_action_client_error(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    error: Exception,
    translation_key: str,
    close_calls: int,
) -> None:
    """Test a failing write is reported, closes a lost socket and is not retried."""
    await setup_integration(hass, msmp_mock_config_entry)
    client = mock_msmp_client.return_value
    client.add_to_allowlist.side_effect = error

    with pytest.raises(HomeAssistantError) as raised:
        await hass.services.async_call(
            DOMAIN,
            "allowlist_add",
            {ATTR_CONFIG_ENTRY_ID: TEST_CONFIG_ENTRY_ID, "players": ["alex"]},
            blocking=True,
        )

    assert raised.value.translation_key == translation_key
    client.add_to_allowlist.assert_awaited_once()
    assert client.close.await_count == close_calls


@pytest.mark.usefixtures("mock_java_server")
async def test_action_secret_rejected_starts_reauth(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
) -> None:
    """Test a rejected secret on reconnect fails the action and starts reauth."""
    await setup_integration(hass, msmp_mock_config_entry)
    client = mock_msmp_client.return_value
    client.connected = False
    client.connect.side_effect = MsmpAuthError

    with pytest.raises(HomeAssistantError) as raised:
        await hass.services.async_call(
            DOMAIN,
            "allowlist_add",
            {ATTR_CONFIG_ENTRY_ID: TEST_CONFIG_ENTRY_ID, "players": ["alex"]},
            blocking=True,
        )

    assert raised.value.translation_key == "management_auth_failed"
    client.add_to_allowlist.assert_not_awaited()
    assert any(msmp_mock_config_entry.async_get_active_flows(hass, {SOURCE_REAUTH}))


@pytest.mark.usefixtures("mock_java_server")
async def test_action_reconnects_closed_socket(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
) -> None:
    """Test an action opens a new socket when the server dropped the old one."""
    await setup_integration(hass, msmp_mock_config_entry)
    client = mock_msmp_client.return_value
    client.connected = False
    client.connect.reset_mock()
    client.add_to_allowlist.return_value = [NEW_PLAYER]

    await hass.services.async_call(
        DOMAIN,
        "allowlist_add",
        {ATTR_CONFIG_ENTRY_ID: TEST_CONFIG_ENTRY_ID, "players": ["alex"]},
        blocking=True,
    )

    client.connect.assert_awaited_once()
    client.add_to_allowlist.assert_awaited_once_with(["alex"])


@pytest.mark.usefixtures("mock_java_server")
async def test_action_after_failed_poll_refreshes(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Test an action after a failed poll polls again instead of patching old data."""
    await setup_integration(hass, msmp_mock_config_entry)
    client = mock_msmp_client.return_value
    working_get_all = client.get_all.side_effect
    client.get_all.side_effect = MsmpRequestError
    freezer.tick(MANAGEMENT_SCAN_INTERVAL)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    client.get_all.side_effect = working_get_all
    client.add_to_allowlist.return_value = [TEST_MSMP_PLAYER, NEW_PLAYER]
    polls_before = client.get_all.await_count

    await hass.services.async_call(
        DOMAIN,
        "allowlist_add",
        {ATTR_CONFIG_ENTRY_ID: TEST_CONFIG_ENTRY_ID, "players": ["alex"]},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert client.get_all.await_count == polls_before + 1
    # The mocked poll still returns the old allowlist
    assert hass.states.get(ALLOWLIST_ENTITY).state == "1"


@pytest.mark.usefixtures("mock_java_server", "entity_registry_enabled_by_default")
@pytest.mark.parametrize(
    ("action", "data", "client_method", "server_result", "missing", "entity_id"),
    [
        pytest.param(
            "kick_player",
            {"players": ["jeb_"]},
            "kick_players",
            [TEST_MSMP_PLAYER],
            "players",
            PLAYERS_ENTITY,
            id="kick_player",
        ),
        pytest.param(
            "set_game_rule",
            {"key": "doDaylightCycle", "value": False},
            "update_game_rule",
            MsmpGameRule(type="bool", key="doDaylightCycle", value=False),
            "game_rules",
            GAME_RULES_ENTITY,
            id="set_game_rule",
        ),
    ],
)
async def test_action_when_endpoint_failed_in_poll(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    action: str,
    data: dict[str, Any],
    client_method: str,
    server_result: Any,
    missing: str,
    entity_id: str,
) -> None:
    """Test an action still works when the last poll could not read what it changes.

    The entity for that data stays unavailable until a poll reads it.
    """
    client = mock_msmp_client.return_value
    client.get_all.side_effect = None
    client.get_all.return_value = replace(TEST_MSMP_RESPONSE, **{missing: None})
    await setup_integration(hass, msmp_mock_config_entry)
    method = getattr(client, client_method)
    method.return_value = server_result

    await hass.services.async_call(
        DOMAIN,
        action,
        {ATTR_CONFIG_ENTRY_ID: TEST_CONFIG_ENTRY_ID, **data},
        blocking=True,
    )

    method.assert_awaited_once()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE
