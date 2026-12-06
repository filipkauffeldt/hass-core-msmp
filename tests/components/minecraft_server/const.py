"""Constants for Minecraft Server integration tests."""

from mcstatus.motd import Motd
from mcstatus.responses import (
    BedrockStatusPlayers,
    BedrockStatusResponse,
    BedrockStatusVersion,
    JavaStatusPlayer,
    JavaStatusPlayers,
    JavaStatusResponse,
    JavaStatusVersion,
    LegacyStatusPlayers,
    LegacyStatusResponse,
    LegacyStatusVersion,
)

from homeassistant.components.minecraft_server.api import MinecraftServerData
from homeassistant.components.minecraft_server.msmp.models import (
    MsmpAcceptTransfers,
    MsmpAllowFlight,
    MsmpAutosave,
    MsmpClientResponse,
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
    MsmpServerSettings,
    MsmpServerStatus,
    MsmpSimulationDistance,
    MsmpSpawnProtectionRadius,
    MsmpStatusHeartbeatInterval,
    MsmpStatusReplies,
    MsmpUseAllowlist,
    MsmpUserBan,
    MsmpViewDistance,
)

TEST_CONFIG_ENTRY_ID: str = "01234567890123456789012345678901"
TEST_HOST = "mc.dummyserver.com"
TEST_PORT = 25566
TEST_ADDRESS = f"{TEST_HOST}:{TEST_PORT}"

TEST_JAVA_STATUS_RESPONSE = JavaStatusResponse(
    raw={"foo": "bar"},
    players=JavaStatusPlayers(
        online=3,
        max=10,
        sample=[
            JavaStatusPlayer(id="1", name="Player 1"),
            JavaStatusPlayer(id="2", name="Player 2"),
            JavaStatusPlayer(id="3", name="Player 3"),
        ],
    ),
    version=JavaStatusVersion(name="Dummy Version", protocol=123),
    motd=Motd.parse("Dummy MOTD", bedrock=False),
    icon=None,
    enforces_secure_chat=False,
    latency=5,
    forge_data=None,
)

TEST_JAVA_DATA = MinecraftServerData(
    latency=5,
    motd="Dummy MOTD",
    players_max=10,
    players_online=3,
    protocol_version=123,
    version="Dummy Version",
    players_list=["Player 1", "Player 2", "Player 3"],
    edition=None,
    game_mode=None,
    map_name=None,
)

TEST_BEDROCK_STATUS_RESPONSE = BedrockStatusResponse(
    players=BedrockStatusPlayers(online=3, max=10),
    version=BedrockStatusVersion(brand="MCPE", name="Dummy Version", protocol=123),
    motd=Motd.parse("Dummy MOTD", bedrock=True),
    latency=5,
    gamemode="Dummy Game Mode",
    map_name="Dummy Map Name",
)

TEST_BEDROCK_DATA = MinecraftServerData(
    latency=5,
    motd="Dummy MOTD",
    players_max=10,
    players_online=3,
    protocol_version=123,
    version="Dummy Version",
    players_list=None,
    edition="Dummy Edition",
    game_mode="Dummy Game Mode",
    map_name="Dummy Map Name",
)

TEST_LEGACY_JAVA_STATUS_RESPONSE = LegacyStatusResponse(
    players=LegacyStatusPlayers(online=3, max=10),
    version=LegacyStatusVersion(name="1.6.4", protocol=78),
    motd=Motd.parse("Dummy MOTD"),
    latency=5,
)

TEST_MSMP_PLAYER = MsmpPlayer(id="853c80ef-3c37-49fd-aa49-938b674adae6", name="jeb_")

TEST_MSMP_RESPONSE = MsmpClientResponse(
    server_status=MsmpServerStatus(
        started=True,
        version_name="Dummy Version",
        protocol_version=123,
        players=[TEST_MSMP_PLAYER],
    ),
    server_settings=MsmpServerSettings(
        player_idle_timeout=MsmpPlayerIdleTimeout(player_idle_timeout=60),
        allow_flight=MsmpAllowFlight(allow_flight=False),
        spawn_protection_radius=MsmpSpawnProtectionRadius(radius=16),
        force_game_mode=MsmpForceGameMode(force=True),
        game_mode=MsmpGameMode(game_mode=MsmpGameModeName.SURVIVAL),
        view_distance=MsmpViewDistance(distance=10),
        simulation_distance=MsmpSimulationDistance(distance=10),
        accept_transfers=MsmpAcceptTransfers(accept_transfers=False),
        status_heartbeat_interval=MsmpStatusHeartbeatInterval(interval=0),
        operator_user_permission_level=MsmpOperatorUserPermissionLevel(level=4),
        hide_online_players=MsmpHideOnlinePlayers(hide_online_players=False),
        status_replies=MsmpStatusReplies(status_replies=True),
        entity_broadcast_range=MsmpEntityBroadcastRange(percentage=100),
        autosave=MsmpAutosave(enabled=True),
        difficulty=MsmpDifficulty(difficulty=MsmpDifficultyName.NORMAL),
        enforce_allowlist=MsmpEnforceAllowlist(enforced=False),
        use_allowlist=MsmpUseAllowlist(used=True),
        max_players=MsmpMaxPlayers(max_players=20),
        pause_when_empty_seconds=MsmpPauseWhenEmptySeconds(seconds=60),
        motd=MsmpMotd(message="A Minecraft Server"),
    ),
    game_rules=MsmpGameRules(
        rules=[MsmpGameRule(type="bool", key="doDaylightCycle", value=True)]
    ),
    allowlist=[MsmpPlayer(id="11111111-1111-1111-1111-111111111111", name="Player 1")],
    bans=[
        MsmpUserBan(
            player=MsmpPlayer(
                id="22222222-2222-2222-2222-222222222222", name="Player 2"
            ),
            reason="Banned by an operator.",
            source="Server",
            expires="",
        )
    ],
    ip_bans=[
        MsmpIpBan(
            ip="192.168.0.1",
            reason="Banned by an operator.",
            source="Server",
            expires="",
        )
    ],
    players=[TEST_MSMP_PLAYER],
    operators=[
        MsmpOperator(
            player=TEST_MSMP_PLAYER,
            permission_level=4,
            bypasses_player_limit=True,
        )
    ],
)
