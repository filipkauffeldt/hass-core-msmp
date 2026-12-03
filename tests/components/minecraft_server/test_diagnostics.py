"""Tests for Minecraft Server diagnostics."""

from unittest.mock import patch

from mcstatus import BedrockServer, JavaServer, LegacyServer
from mcstatus.responses import (
    BedrockStatusResponse,
    JavaStatusResponse,
    LegacyStatusResponse,
)
import pytest
from syrupy.assertion import SnapshotAssertion

from homeassistant.components.diagnostics import REDACTED
from homeassistant.components.minecraft_server.const import (
    CONF_MANAGEMENT_HOST,
    CONF_MANAGEMENT_SECRET,
)
from homeassistant.core import HomeAssistant

from .const import (
    TEST_BEDROCK_STATUS_RESPONSE,
    TEST_HOST,
    TEST_JAVA_STATUS_RESPONSE,
    TEST_LEGACY_JAVA_STATUS_RESPONSE,
    TEST_PORT,
)

from tests.common import MockConfigEntry
from tests.components.diagnostics import get_diagnostics_for_config_entry
from tests.typing import ClientSessionGenerator


@pytest.mark.parametrize(
    ("mock_config_entry", "server", "status_response"),
    [
        ("java_mock_config_entry", JavaServer, TEST_JAVA_STATUS_RESPONSE),
        ("bedrock_mock_config_entry", BedrockServer, TEST_BEDROCK_STATUS_RESPONSE),
        (
            "legacy_java_mock_config_entry",
            LegacyServer,
            TEST_LEGACY_JAVA_STATUS_RESPONSE,
        ),
    ],
)
async def test_config_entry_diagnostics(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    mock_config_entry: MockConfigEntry,
    server: JavaServer | BedrockServer | LegacyServer,
    status_response: JavaStatusResponse | BedrockStatusResponse | LegacyStatusResponse,
    request: pytest.FixtureRequest,
    snapshot: SnapshotAssertion,
) -> None:
    """Test fetching of the config entry diagnostics."""

    # Use 'request' fixture to access 'mock_config_entry' fixture,
    # as it cannot be used directly in 'parametrize'.
    mock_config_entry = request.getfixturevalue(mock_config_entry)
    mock_config_entry.add_to_hass(hass)

    if server.__name__ == "BedrockServer":
        lookup_function_name = "lookup"
    else:
        lookup_function_name = "async_lookup"

    # Setup mock entry.
    with (
        patch(
            f"mcstatus.server.{server.__name__}.{lookup_function_name}",
            return_value=server(host=TEST_HOST, port=TEST_PORT),
        ),
        patch(
            f"mcstatus.server.{server.__name__}.async_status",
            return_value=status_response,
        ),
    ):
        assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
        await hass.async_block_till_done()

    # Test diagnostics.
    assert (
        await get_diagnostics_for_config_entry(hass, hass_client, mock_config_entry)
        == snapshot
    )


@pytest.mark.usefixtures("mock_java_server", "mock_msmp_client")
async def test_config_entry_diagnostics_redacts_management_settings(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    msmp_mock_config_entry: MockConfigEntry,
    snapshot: SnapshotAssertion,
) -> None:
    """Test the MSMP diagnostics, with the management secret and host redacted."""
    msmp_mock_config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(msmp_mock_config_entry.entry_id)
    await hass.async_block_till_done()

    diagnostics = await get_diagnostics_for_config_entry(
        hass, hass_client, msmp_mock_config_entry
    )

    assert diagnostics["config_entry_data"][CONF_MANAGEMENT_SECRET] == REDACTED
    assert diagnostics["config_entry_data"][CONF_MANAGEMENT_HOST] == REDACTED
    assert "test-secret" not in str(diagnostics)
    assert diagnostics == snapshot
