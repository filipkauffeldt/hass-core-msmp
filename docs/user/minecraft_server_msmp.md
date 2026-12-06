# Minecraft Server: management connection (MSMP)

User documentation for the optional management connection of the Minecraft Server integration. It adds data that the normal status check cannot read, such as the allowlist, bans, operators and many server settings.

## Use cases

- See who is on the allowlist, who is banned (players and IP addresses) and who is an operator, without opening the server console.
- Check server settings from the dashboard, for example difficulty, maximum players, autosave and whether the allowlist is enforced.
- Get a notification when the management connection to the server is lost, or when the number of bans changes.
- Keep the normal monitoring (online status, latency, players online) working even if the management connection fails.

## Prerequisites

The management connection uses the Minecraft Server Management Protocol (MSMP).

- A **Java Edition** server, version **1.21.9 or newer**. The integration only offers the management connection for Java Edition.
- The management server must be enabled in the server's `server.properties`, and the server restarted:

  ```properties
  management-server-enabled=true
  management-server-host=0.0.0.0
  management-server-port=25585
  management-server-secret=<your secret>
  management-server-tls-enabled=false
  ```

  - `management-server-host` defaults to `localhost`. If Home Assistant runs on another machine, set it to an address that Home Assistant can reach.
  - `management-server-port` is the port you enter in Home Assistant. Set a fixed number, because newer Minecraft versions can pick a random port when it is not set.
  - `management-server-secret` is a token of exactly 40 letters and digits. If it is empty, Minecraft generates one and writes it to `server.properties`.
  - TLS is **on by default** in Minecraft, and the server does not start with TLS and no keystore. Either set `management-server-tls-enabled=false`, as above, or give the server a keystore (`management-server-tls-keystore`).
  - If TLS is on, turn on **Use TLS** in Home Assistant. Self-signed certificates are not supported yet, and a certificate made with `keytool` is self-signed unless a certificate authority signs it.

## Setup

1. Add the **Minecraft Server** integration and enter the server address, as before.
2. A second step, **Management connection**, follows for Java Edition servers. Enter:

   | Field | Description |
   |---|---|
   | Management host | Host name or IP address of the management server. Defaults to the host of the game server address. |
   | Management port | The port from `server.properties`. Defaults to 25585. |
   | Management secret | The secret from `server.properties`. **Leave it empty to skip the management connection.** |
   | Use TLS | Turn on if the management server uses TLS. |

3. Home Assistant checks the connection. If it fails, an error explains what to check (see Troubleshooting).

Servers added without a secret behave exactly as before. The management connection can only be chosen when the integration is added. There is no reconfigure flow yet. To change it, remove the integration and add it again.

## Supported functionality

Only entries with a management connection get the entities below. All of them are read-only. Entities in the **Diagnostic** category appear in the Diagnostic section of the device page. Entities marked "no" under *Enabled by default* must be enabled by hand in the entity settings.

### Sensors

| Entity | Shows | Enabled by default |
|---|---|---|
| Allowlist | Number of players on the allowlist (the players are in the attributes) | yes |
| Bans | Number of banned players (details in the attributes) | yes |
| IP bans | Number of banned IP addresses (details in the attributes) | yes |
| Connected players | Number of players online, from the management connection | yes |
| Operators | Number of operators (details in the attributes) | yes |
| Difficulty | Difficulty: peaceful, easy, normal or hard | yes |
| Maximum players | Maximum number of players | yes |
| MSMP Game mode | Default game mode | yes |
| Viewing distance | View distance of the server | yes |
| Simulation distance | Simulation distance of the server | yes |
| MSMP World message | Message of the day (MOTD) from the management connection | yes |
| Game rules | Number of game rules (the rules are in the attributes) | no |
| Player idle timeout | Seconds a player can be idle before being kicked | no |
| Spawn protection radius | Radius of the spawn protection | no |
| Status heartbeat interval | Interval of the status heartbeat | no |
| Operator user permission level | Permission level of operators | no |
| Entity broadcast range | Entity broadcast range, in percent | no |
| Pause when empty | Seconds before an empty server pauses | no |

### Binary sensors

| Entity | Shows | Enabled by default |
|---|---|---|
| Management connection | On while the last management poll succeeded | yes |
| Autosave | Whether automatic saving is on | yes |
| Flight allowed | Whether flying is allowed | yes |
| Enforce allowlist | Whether the allowlist is enforced | yes |
| Use allowlist | Whether the allowlist is used | yes |
| Accepts transfers | Whether the server accepts transfers | no |
| Force game mode | Whether the game mode is forced | no |
| Hide online players | Whether the online players are hidden | no |
| Status replies | Whether the server replies to status requests | no |

Some values are also available from the normal status check, for example players online, players max, game mode and the world message. The management versions are read through a separate connection and can differ for a moment.

## Data updates

Home Assistant polls the management connection every 60 seconds, separately from the normal status check. A change on the server can take up to a minute to show.

- If the connection is closed, Home Assistant opens a new one at the next poll.
- If one setting cannot be read, only its entity is unavailable.
- If the management server cannot be reached, the management entities become unavailable and **Management connection** turns off. The normal status entities keep working.

## Automation examples

Replace `my_server` with the name of your server.

### Management connection lost

```yaml
automation:
  - alias: "Minecraft management connection lost"
    triggers:
      - trigger: state
        entity_id: binary_sensor.my_server_management_connection
        to: "off"
        for: "00:05:00"
    actions:
      - action: notify.notify
        data:
          message: "The Minecraft management connection has been down for 5 minutes."
```

### A player was banned or unbanned

```yaml
automation:
  - alias: "Minecraft ban list changed"
    triggers:
      - trigger: state
        entity_id: sensor.my_server_bans
    conditions:
      - condition: template
        value_template: "{{ trigger.from_state.state not in ['unknown', 'unavailable'] }}"
    actions:
      - action: notify.notify
        data:
          message: "The number of bans changed to {{ trigger.to_state.state }}."
```

## Known limitations

- Management entities are **read-only**. There are no actions yet to change settings or to manage players.
- Only Java Edition 1.21.9 or newer is supported.
- The management connection is chosen when the integration is added, and there is no reconfigure flow.
- Self-signed TLS certificates are not supported.
- Values update every 60 seconds.
- The attributes of the list sensors show player names, ban reasons and IP addresses to anyone who can see the entity. They are not stored in the history, and they are hidden in the diagnostics download.
- Some management sensors repeat information from the normal status check.

## Troubleshooting

### The management connection cannot be set up

- Check that `management-server-enabled=true` is set and that the server has been restarted.
- Check that the port matches `management-server-port`.
- Check the host. With the default `management-server-host=localhost`, only programs on the server machine can connect.
- Check that **Use TLS** matches `management-server-tls-enabled`.
- Check that a firewall does not block the port.

### The secret is rejected

Copy the secret from `server.properties` again. It is exactly 40 characters.

### Management entities are unavailable

- The management server may be down or unreachable. The **Management connection** binary sensor shows this.
- After the server restarts, Home Assistant reconnects at the next poll.
- If only one entity is unavailable, the server did not answer for that setting.

### Diagnostics

Download the diagnostics from the integration page when you report a problem. The secret, host, address and the player lists are removed.

## Removing the integration

Go to **Settings > Devices & services**, open the Minecraft Server entry, select the three dots and choose **Delete**. The management connection is closed, and no data is left on the server.
