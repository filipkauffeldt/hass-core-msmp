# Minecraft Server: controlling the server over MSMP

The management connection (MSMP) can change the server, not only read it. This page covers the entities that change settings and the actions that manage players. They are only available for entries with a management connection.

## Settings entities

Each server setting is an entity you can change from the dashboard or an automation. The server applies the change immediately and sends back the value it stored, which the entity then shows. If the server limits a value, for example a view distance above its maximum, the entity shows the limited value.

| Entity | Type | Setting | Enabled by default |
|---|---|---|---|
| Difficulty | Select | peaceful, easy, normal or hard | yes |
| Game mode | Select | survival, creative, adventure or spectator | yes |
| Message of the day | Text | The message shown in the server list | yes |
| Maximum players | Number | Maximum number of players | yes |
| Viewing distance | Number | View distance, 3 to 32 chunks | yes |
| Simulation distance | Number | Simulation distance, 3 to 32 chunks | yes |
| Autosave | Switch | Save the world automatically | yes |
| Flight allowed | Switch | Allow flight in survival | yes |
| Enforce allowlist | Switch | Kick players who are not on the allowlist when it is reloaded | yes |
| Use allowlist | Switch | Only let players on the allowlist join | yes |
| Accepts transfers | Switch | Accept players transferred from other servers | no |
| Force game mode | Switch | Put players in the default game mode when they join | no |
| Hide online players | Switch | Hide the player list in the server status | no |
| Status replies | Switch | Answer status requests from the server list | no |
| Player idle timeout | Number | Minutes before an idle player is kicked, 0 to turn off | no |
| Spawn protection radius | Number | Radius of the spawn protection, in blocks | no |
| Status heartbeat interval | Number | Seconds between status heartbeats | no |
| Operator user permission level | Number | Default permission level of operators, 0 to 4 | no |
| Entity broadcast range | Number | Entity broadcast range, 10 to 1000 percent | no |
| Pause when empty | Number | Seconds before an empty server pauses | no |

All settings entities are in the **Configuration** category of the device page.

## Buttons

| Entity | What it does |
|---|---|
| Save world | Saves the world to disk. |
| Stop server | Stops the Minecraft server. Home Assistant cannot start it again. |

## Actions

The actions below manage the server and its players, so only **Home Assistant administrators** can run them. Every action has a **Server** field (`config_entry_id`) that selects the Minecraft Server entry. Players are given by name.

| Action | Fields | Response |
|---|---|---|
| `minecraft_server.allowlist_add` | `players` | The new allowlist |
| `minecraft_server.allowlist_remove` | `players` | The new allowlist |
| `minecraft_server.ban_player` | `players`, optional `reason`, `expires` | The new ban list |
| `minecraft_server.unban_player` | `players` | The new ban list |
| `minecraft_server.ban_ip` | `ips` and/or `players`, optional `reason`, `expires` | The new IP ban list |
| `minecraft_server.unban_ip` | `ips` | The new IP ban list |
| `minecraft_server.add_operator` | `players`, optional `permission_level` (1 to 4), `bypasses_player_limit` | The new operator list |
| `minecraft_server.remove_operator` | `players` | The new operator list |
| `minecraft_server.kick_player` | `players`, optional `message` | The players that were kicked |
| `minecraft_server.send_message` | `message`, optional `overlay`, `players` | None |
| `minecraft_server.set_game_rule` | `key`, `value` | None |

- `ban_ip` with `players` bans the IP address those players are connected from, so they must be online.
- `expires` is a date and time. Leave it out for a permanent ban.
- `send_message` sends to everyone unless `players` is set. With `overlay`, the message is shown above the hotbar instead of in the chat.
- `set_game_rule` takes `true`, `false` or a whole number as the value. The game rule keys are in the attributes of the **Game rules** sensor.
- The list actions return the list as the server stored it. Use `response_variable` in a script to read it.

### Examples

Add a player to the allowlist and notify about the new size of the list:

```yaml
sequence:
  - action: minecraft_server.allowlist_add
    data:
      config_entry_id: 0123456789abcdef0123456789abcdef
      players:
        - alex
    response_variable: result
  - action: notify.notify
    data:
      message: "The allowlist now has {{ result.allowlist | count }} players."
```

Warn players five minutes before a planned stop:

```yaml
triggers:
  - trigger: time
    at: "02:55:00"
actions:
  - action: minecraft_server.send_message
    data:
      config_entry_id: 0123456789abcdef0123456789abcdef
      message: "The server stops for maintenance in 5 minutes."
  - delay: "00:05:00"
  - action: button.press
    target:
      entity_id: button.my_server_stop_server
```

## Errors

- If the management connection is down, an action or entity change fails with an error and nothing is changed. The integration reconnects on the next poll or action.
- A write that fails because the connection drops is not repeated, since the server may already have applied it. Check the state and try again.
- If the server rejects the secret, the action fails and Home Assistant asks you to reauthenticate the integration.
- Actions on an entry without a management connection fail with an error that says so.
