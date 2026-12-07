"""Actions for the Minecraft Server integration."""

from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import asdict, replace
from typing import Any

import probatio

from homeassistant.const import ATTR_CONFIG_ENTRY_ID
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, service
from homeassistant.helpers.typing import VolSchemaType
from homeassistant.util import dt as dt_util
from homeassistant.util.json import JsonValueType

from .const import DOMAIN
from .coordinator import (
    MinecraftServerConfigEntry,
    MinecraftServerManagementCoordinator,
)
from .msmp.client import MsmpClient
from .msmp.models import MsmpClientResponse, MsmpGameRule, MsmpGameRules, MsmpPlayer

ATTR_BYPASSES_PLAYER_LIMIT = "bypasses_player_limit"
ATTR_EXPIRES = "expires"
ATTR_IPS = "ips"
ATTR_KEY = "key"
ATTR_MESSAGE = "message"
ATTR_OVERLAY = "overlay"
ATTR_PERMISSION_LEVEL = "permission_level"
ATTR_PLAYERS = "players"
ATTR_REASON = "reason"
ATTR_VALUE = "value"

RESPONSE_ALLOWLIST = "allowlist"
RESPONSE_BANS = "bans"
RESPONSE_IP_BANS = "ip_bans"
RESPONSE_KICKED = "kicked"
RESPONSE_OPERATORS = "operators"

SERVICE_ADD_OPERATOR = "add_operator"
SERVICE_ALLOWLIST_ADD = "allowlist_add"
SERVICE_ALLOWLIST_REMOVE = "allowlist_remove"
SERVICE_BAN_IP = "ban_ip"
SERVICE_BAN_PLAYER = "ban_player"
SERVICE_KICK_PLAYER = "kick_player"
SERVICE_REMOVE_OPERATOR = "remove_operator"
SERVICE_SEND_MESSAGE = "send_message"
SERVICE_SET_GAME_RULE = "set_game_rule"
SERVICE_UNBAN_IP = "unban_ip"
SERVICE_UNBAN_PLAYER = "unban_player"

PLAYERS = probatio.All(cv.ensure_list, [cv.string], probatio.Length(min=1))
IPS = probatio.All(cv.ensure_list, [cv.string], probatio.Length(min=1))


def _game_rule_value(value: Any) -> bool | int:
    """Return a game rule value as the bool or int the server expects.

    The server parses integers from strings, but not booleans.
    """
    if isinstance(value, bool | int):
        return value
    text = cv.string(value).strip().lower()
    if text in ("true", "false"):
        return text == "true"
    try:
        return int(text)
    except ValueError as error:
        raise probatio.Invalid("Expected true, false or an integer") from error


def _schema(fields: dict[Any, Any]) -> probatio.Schema:
    return probatio.Schema(
        {probatio.Required(ATTR_CONFIG_ENTRY_ID): cv.string, **fields}
    )


PLAYERS_SCHEMA = _schema({probatio.Required(ATTR_PLAYERS): PLAYERS})
BAN_PLAYER_SCHEMA = _schema(
    {
        probatio.Required(ATTR_PLAYERS): PLAYERS,
        probatio.Optional(ATTR_REASON): cv.string,
        probatio.Optional(ATTR_EXPIRES): cv.datetime,
    }
)
BAN_IP_SCHEMA = probatio.All(
    _schema(
        {
            probatio.Optional(ATTR_IPS): IPS,
            probatio.Optional(ATTR_PLAYERS): PLAYERS,
            probatio.Optional(ATTR_REASON): cv.string,
            probatio.Optional(ATTR_EXPIRES): cv.datetime,
        }
    ),
    cv.has_at_least_one_key(ATTR_IPS, ATTR_PLAYERS),
)
UNBAN_IP_SCHEMA = _schema({probatio.Required(ATTR_IPS): IPS})
ADD_OPERATOR_SCHEMA = _schema(
    {
        probatio.Required(ATTR_PLAYERS): PLAYERS,
        probatio.Optional(ATTR_PERMISSION_LEVEL): probatio.All(
            probatio.Coerce(int), probatio.Range(min=1, max=4)
        ),
        probatio.Optional(ATTR_BYPASSES_PLAYER_LIMIT): cv.boolean,
    }
)
KICK_PLAYER_SCHEMA = _schema(
    {
        probatio.Required(ATTR_PLAYERS): PLAYERS,
        probatio.Optional(ATTR_MESSAGE): cv.string,
    }
)
SEND_MESSAGE_SCHEMA = _schema(
    {
        probatio.Required(ATTR_MESSAGE): cv.string,
        probatio.Optional(ATTR_OVERLAY, default=False): cv.boolean,
        probatio.Optional(ATTR_PLAYERS): PLAYERS,
    }
)
SET_GAME_RULE_SCHEMA = _schema(
    {
        probatio.Required(ATTR_KEY): cv.string,
        probatio.Required(ATTR_VALUE): _game_rule_value,
    }
)


def _get_management(call: ServiceCall) -> MinecraftServerManagementCoordinator:
    """Return the MSMP coordinator of the config entry the action targets."""
    entry: MinecraftServerConfigEntry = service.async_get_config_entry(
        call.hass, DOMAIN, call.data[ATTR_CONFIG_ENTRY_ID]
    )
    if (management := entry.runtime_data.management) is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="management_not_configured",
            translation_placeholders={"title": entry.title},
        )
    return management


def _as_dicts(entries: list[Any]) -> list[JsonValueType]:
    return [asdict(entry) for entry in entries]


def _list_action[T](
    action: Callable[[MsmpClient, ServiceCall], Awaitable[list[T]]],
    field: str,
) -> Callable[[ServiceCall], Coroutine[Any, Any, ServiceResponse]]:
    """Return a handler for an action that replaces one of the server's lists.

    The list the server sends back is both stored and returned to the caller.
    """

    def store(data: MsmpClientResponse, entries: list[T]) -> MsmpClientResponse:
        changes: dict[str, Any] = {field: entries}
        return replace(data, **changes)

    async def handle(call: ServiceCall) -> ServiceResponse:
        entries = await _get_management(call).async_execute(
            lambda client: action(client, call), store
        )
        return {field: _as_dicts(entries)}

    return handle


def _same_player(a: MsmpPlayer, b: MsmpPlayer) -> bool:
    """Return whether two players match on id, or on name if an id is missing."""
    if a.id is not None and b.id is not None:
        return a.id == b.id
    return a.name is not None and a.name == b.name


async def _async_kick_player(call: ServiceCall) -> ServiceResponse:
    """Kick players and return the players that were kicked."""

    def remove_kicked(
        data: MsmpClientResponse, kicked: list[MsmpPlayer]
    ) -> MsmpClientResponse:
        if data.players is None:
            return data
        return replace(
            data,
            players=[
                player
                for player in data.players
                if not any(_same_player(player, other) for other in kicked)
            ],
        )

    kicked = await _get_management(call).async_execute(
        lambda client: client.kick_players(
            call.data[ATTR_PLAYERS], message=call.data.get(ATTR_MESSAGE)
        ),
        remove_kicked,
    )
    return {RESPONSE_KICKED: _as_dicts(kicked)}


async def _async_send_message(call: ServiceCall) -> None:
    """Send a message to the players on the server."""
    await _get_management(call).async_execute(
        lambda client: client.send_system_message(
            call.data[ATTR_MESSAGE],
            overlay=call.data[ATTR_OVERLAY],
            player_names=call.data.get(ATTR_PLAYERS),
        )
    )


async def _async_set_game_rule(call: ServiceCall) -> None:
    """Set a game rule."""

    def replace_rule(
        data: MsmpClientResponse, updated: MsmpGameRule
    ) -> MsmpClientResponse:
        if data.game_rules is None:
            return data
        rules = [
            updated if rule.key == updated.key else rule
            for rule in data.game_rules.rules
        ]
        return replace(data, game_rules=MsmpGameRules(rules=rules))

    await _get_management(call).async_execute(
        lambda client: client.update_game_rule(
            call.data[ATTR_KEY], call.data[ATTR_VALUE]
        ),
        replace_rule,
    )


def _expires(call: ServiceCall) -> Any:
    if (expires := call.data.get(ATTR_EXPIRES)) is None:
        return None
    return dt_util.as_utc(expires)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the Minecraft Server actions.

    They change who can join and control the server, so only admins can call them.
    """
    list_actions: list[tuple[str, VolSchemaType, Callable[..., Any], str]] = [
        (
            SERVICE_ALLOWLIST_ADD,
            PLAYERS_SCHEMA,
            lambda client, call: client.add_to_allowlist(call.data[ATTR_PLAYERS]),
            RESPONSE_ALLOWLIST,
        ),
        (
            SERVICE_ALLOWLIST_REMOVE,
            PLAYERS_SCHEMA,
            lambda client, call: client.remove_from_allowlist(call.data[ATTR_PLAYERS]),
            RESPONSE_ALLOWLIST,
        ),
        (
            SERVICE_BAN_PLAYER,
            BAN_PLAYER_SCHEMA,
            lambda client, call: client.ban_players(
                call.data[ATTR_PLAYERS],
                reason=call.data.get(ATTR_REASON),
                expires=_expires(call),
            ),
            RESPONSE_BANS,
        ),
        (
            SERVICE_UNBAN_PLAYER,
            PLAYERS_SCHEMA,
            lambda client, call: client.unban_players(call.data[ATTR_PLAYERS]),
            RESPONSE_BANS,
        ),
        (
            SERVICE_BAN_IP,
            BAN_IP_SCHEMA,
            lambda client, call: client.ban_ips(
                ips=call.data.get(ATTR_IPS, ()),
                player_names=call.data.get(ATTR_PLAYERS, ()),
                reason=call.data.get(ATTR_REASON),
                expires=_expires(call),
            ),
            RESPONSE_IP_BANS,
        ),
        (
            SERVICE_UNBAN_IP,
            UNBAN_IP_SCHEMA,
            lambda client, call: client.unban_ips(call.data[ATTR_IPS]),
            RESPONSE_IP_BANS,
        ),
        (
            SERVICE_ADD_OPERATOR,
            ADD_OPERATOR_SCHEMA,
            lambda client, call: client.add_operators(
                call.data[ATTR_PLAYERS],
                permission_level=call.data.get(ATTR_PERMISSION_LEVEL),
                bypasses_player_limit=call.data.get(ATTR_BYPASSES_PLAYER_LIMIT),
            ),
            RESPONSE_OPERATORS,
        ),
        (
            SERVICE_REMOVE_OPERATOR,
            PLAYERS_SCHEMA,
            lambda client, call: client.remove_operators(call.data[ATTR_PLAYERS]),
            RESPONSE_OPERATORS,
        ),
    ]
    for name, schema, action, field in list_actions:
        service.async_register_admin_service(
            hass,
            DOMAIN,
            name,
            _list_action(action, field),
            schema,
            SupportsResponse.OPTIONAL,
        )

    service.async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_KICK_PLAYER,
        _async_kick_player,
        KICK_PLAYER_SCHEMA,
        SupportsResponse.OPTIONAL,
    )
    service.async_register_admin_service(
        hass, DOMAIN, SERVICE_SEND_MESSAGE, _async_send_message, SEND_MESSAGE_SCHEMA
    )
    service.async_register_admin_service(
        hass, DOMAIN, SERVICE_SET_GAME_RULE, _async_set_game_rule, SET_GAME_RULE_SCHEMA
    )
