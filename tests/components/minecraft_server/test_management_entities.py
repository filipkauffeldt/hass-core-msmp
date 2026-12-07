"""Tests for the entities that change server settings and run server commands."""

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from syrupy.assertion import SnapshotAssertion

from homeassistant.components.button import DOMAIN as BUTTON_DOMAIN, SERVICE_PRESS
from homeassistant.components.minecraft_server.msmp.models import (
    MsmpAllowFlight,
    MsmpAutosave,
    MsmpDifficulty,
    MsmpDifficultyName,
    MsmpGameMode,
    MsmpGameModeName,
    MsmpMaxPlayers,
    MsmpMotd,
    MsmpViewDistance,
)
from homeassistant.components.number import (
    ATTR_VALUE as NUMBER_ATTR_VALUE,
    DOMAIN as NUMBER_DOMAIN,
    SERVICE_SET_VALUE as NUMBER_SERVICE_SET_VALUE,
)
from homeassistant.components.select import (
    ATTR_OPTION,
    DOMAIN as SELECT_DOMAIN,
    SERVICE_SELECT_OPTION,
)
from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.components.text import (
    ATTR_VALUE as TEXT_ATTR_VALUE,
    DOMAIN as TEXT_DOMAIN,
    SERVICE_SET_VALUE as TEXT_SERVICE_SET_VALUE,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_ON,
    Platform,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from . import setup_integration

from tests.common import MockConfigEntry, snapshot_platform

ALLOW_FLIGHT_ENTITY = "switch.mc_dummyserver_com_25566_flight_allowed"
AUTOSAVE_ENTITY = "switch.mc_dummyserver_com_25566_autosave"
DIFFICULTY_ENTITY = "select.mc_dummyserver_com_25566_difficulty"
GAME_MODE_ENTITY = "select.mc_dummyserver_com_25566_game_mode"
MAX_PLAYERS_ENTITY = "number.mc_dummyserver_com_25566_maximum_players"
MOTD_ENTITY = "text.mc_dummyserver_com_25566_message_of_the_day"
SAVE_ENTITY = "button.mc_dummyserver_com_25566_save_world"
STOP_ENTITY = "button.mc_dummyserver_com_25566_stop_server"
VIEW_DISTANCE_ENTITY = "number.mc_dummyserver_com_25566_viewing_distance"


@pytest.mark.usefixtures(
    "mock_java_server", "mock_msmp_client", "entity_registry_enabled_by_default"
)
@pytest.mark.parametrize(
    "platform",
    [Platform.BUTTON, Platform.NUMBER, Platform.SELECT, Platform.SWITCH, Platform.TEXT],
)
async def test_entities(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    snapshot: SnapshotAssertion,
    msmp_mock_config_entry: MockConfigEntry,
    platform: Platform,
) -> None:
    """Test the entities of each platform that writes to the server."""
    with patch("homeassistant.components.minecraft_server.PLATFORMS", [platform]):
        await setup_integration(hass, msmp_mock_config_entry)

    await snapshot_platform(
        hass, entity_registry, snapshot, msmp_mock_config_entry.entry_id
    )


@pytest.mark.usefixtures("mock_java_server", "mock_msmp_client")
@pytest.mark.parametrize(
    "platform",
    [Platform.BUTTON, Platform.NUMBER, Platform.SELECT, Platform.SWITCH, Platform.TEXT],
)
async def test_no_entities_without_management(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    java_mock_config_entry: MockConfigEntry,
    platform: Platform,
) -> None:
    """Test entries without a management connection get no writing entities."""
    with patch("homeassistant.components.minecraft_server.PLATFORMS", [platform]):
        await setup_integration(hass, java_mock_config_entry)

    assert not er.async_entries_for_config_entry(
        entity_registry, java_mock_config_entry.entry_id
    )


@pytest.mark.usefixtures("mock_java_server")
@pytest.mark.parametrize(
    (
        "entity_id",
        "domain",
        "service",
        "service_data",
        "client_method",
        "expected_arg",
        "server_result",
        "expected_state",
    ),
    [
        pytest.param(
            AUTOSAVE_ENTITY,
            SWITCH_DOMAIN,
            SERVICE_TURN_OFF,
            {},
            "set_autosave",
            False,
            MsmpAutosave(enabled=False),
            STATE_OFF,
            id="switch_off",
        ),
        pytest.param(
            ALLOW_FLIGHT_ENTITY,
            SWITCH_DOMAIN,
            SERVICE_TURN_ON,
            {},
            "set_allow_flight",
            True,
            MsmpAllowFlight(allow_flight=True),
            STATE_ON,
            id="switch_on",
        ),
        pytest.param(
            MAX_PLAYERS_ENTITY,
            NUMBER_DOMAIN,
            NUMBER_SERVICE_SET_VALUE,
            {NUMBER_ATTR_VALUE: 50},
            "set_max_players",
            50,
            MsmpMaxPlayers(max_players=50),
            "50",
            id="number",
        ),
        pytest.param(
            VIEW_DISTANCE_ENTITY,
            NUMBER_DOMAIN,
            NUMBER_SERVICE_SET_VALUE,
            {NUMBER_ATTR_VALUE: 32},
            "set_view_distance",
            32,
            MsmpViewDistance(distance=16),
            "16",
            id="number_server_limits_value",
        ),
        pytest.param(
            DIFFICULTY_ENTITY,
            SELECT_DOMAIN,
            SERVICE_SELECT_OPTION,
            {ATTR_OPTION: "hard"},
            "set_difficulty",
            MsmpDifficultyName.HARD,
            MsmpDifficulty(difficulty=MsmpDifficultyName.HARD),
            "hard",
            id="select_difficulty",
        ),
        pytest.param(
            GAME_MODE_ENTITY,
            SELECT_DOMAIN,
            SERVICE_SELECT_OPTION,
            {ATTR_OPTION: "creative"},
            "set_game_mode",
            MsmpGameModeName.CREATIVE,
            MsmpGameMode(game_mode=MsmpGameModeName.CREATIVE),
            "creative",
            id="select_game_mode",
        ),
        pytest.param(
            MOTD_ENTITY,
            TEXT_DOMAIN,
            TEXT_SERVICE_SET_VALUE,
            {TEXT_ATTR_VALUE: "Welcome"},
            "set_motd",
            "Welcome",
            MsmpMotd(message="Welcome"),
            "Welcome",
            id="text",
        ),
    ],
)
async def test_change_setting(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    entity_id: str,
    domain: str,
    service: str,
    service_data: dict[str, Any],
    client_method: str,
    expected_arg: Any,
    server_result: Any,
    expected_state: str,
) -> None:
    """Test changing a setting shows the value the server confirms, without a poll."""
    await setup_integration(hass, msmp_mock_config_entry)
    client = mock_msmp_client.return_value
    setter = getattr(client, client_method)
    setter.return_value = server_result
    polls_before = client.get_all.await_count

    await hass.services.async_call(
        domain,
        service,
        {ATTR_ENTITY_ID: entity_id, **service_data},
        blocking=True,
    )

    setter.assert_awaited_once_with(expected_arg)
    assert hass.states.get(entity_id).state == expected_state
    assert client.get_all.await_count == polls_before


@pytest.mark.usefixtures("mock_java_server")
@pytest.mark.parametrize(
    ("entity_id", "client_method"),
    [
        pytest.param(SAVE_ENTITY, "save", id="save"),
        pytest.param(STOP_ENTITY, "stop", id="stop"),
    ],
)
async def test_press_button(
    hass: HomeAssistant,
    msmp_mock_config_entry: MockConfigEntry,
    mock_msmp_client: MagicMock,
    entity_id: str,
    client_method: str,
) -> None:
    """Test pressing a button sends its command to the server."""
    await setup_integration(hass, msmp_mock_config_entry)

    await hass.services.async_call(
        BUTTON_DOMAIN, SERVICE_PRESS, {ATTR_ENTITY_ID: entity_id}, blocking=True
    )

    getattr(mock_msmp_client.return_value, client_method).assert_awaited_once_with()
