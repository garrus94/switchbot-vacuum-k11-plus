# SwitchBot K11+ / K11+ Pro — Home Assistant Integration

Full Home Assistant support for the **SwitchBot Mini Robot Vacuum K11+ and K11+ Pro**, including the **live map with a real-time, growing cleaning path** — something no other integration currently provides for this model.

This is a fork of [`cgfm/switchbot-vacuum`](https://github.com/cgfm/switchbot-vacuum) that adds the K11+ (`device_type` `W1113000`), the K11+ Pro (`device_type` `W1126000`)  and a set of features built specifically for them.

> **Why a separate fork?** The K11+ and K11+ Pro report a device type and status codes that the upstream integration doesn't recognize. This fork handles those correctly, and adds live-map rendering, maintenance data and controls that the standard integrations don't expose.

![SwitchBot K11+ device page in Home Assistant, showing controls, sensors and maintenance diagnostics](images/device-overview.png)

---

## Why this exists
The official SwitchBot Cloud integration for the K11+ and K11+ pro provides only basic vacuum controls. This custom integration uses internal cloud APIs, reverse-engineered from the mobile app, to add many features from the app (see Features). 
> ⚠️ These APIs are unofficial and undocumented. A SwitchBot app or cloud update can break the integration without notice.

## Features

- 🗺️ **Live map with a real-time cleaning path** — watch the robot's position **and** the path it has driven, updating every few seconds while it cleans. The path grows live as the robot moves, survives pauses, and is replaced by the colour-coded final route once the run ends.
- 🔁 **Cleaning passes (1× / 2×)** — switch between one and two passes directly from Home Assistant, for *clean all* **and** individual rooms.
- 🧭 **Room cleaning** — start a clean for specific rooms by name or ID, mapped to Home Assistant areas. Also choose your own order of cleaning the rooms. 
- ▶️ **Proper pause / resume** — pausing and resuming continues the exact task that was running (a room clean stays a room clean) instead of restarting a whole-house clean.
- 💨 **Fan speed & cleaning mode** — change suction and mode with instant (optimistic) UI feedback.
- 🧹 **Maintenance sensors** — remaining life (%) for the **dustbin filter**, the **anti-tangle rubber (main) brush** and the **side brush**, derived from the robot's working-time counters.
- 🗑️ **Dust collection counter** — how many times the station has emptied the robot.
- ⚡ **Dynamic polling** — fast updates while cleaning for a smooth map, relaxed updates while docked to keep cloud load and CPU low, with an immediate "start boost" so fast polling kicks in the moment a clean starts.
- 🔋 Battery, charging state, error reporting and cleaning statistics.

---

## Supported devices

| Model | Device type | Status |
|-------|-------------|--------|
| **K11+** | `W1113000` | ✅ Built & tested in this fork |
| **K11+ Pro** | `W1126000` | ✅ Tested by the community |
| S10 | `WoSweeperOrigin` | ⚠️ Inherited from upstream, not tested here |
| K10+ | `WoSweeperMini` | ⚠️ Inherited from upstream, not tested here |
| K10+ Pro | `WoSweeperMiniPro` | ⚠️ Inherited from upstream, not tested here |

---

## Requirements

- Home Assistant (recent version)
- [HACS](https://hacs.xyz/) installed
- A SwitchBot account with your K11+/K11+ Pro already set up in the SwitchBot app

---

## Installation (via HACS)

1. In Home Assistant, open **HACS** (or Marketplace).
2. Click the three-dot menu (top right) → **Custom repositories**.
3. Paste this repository's URL and choose category **Integration**:
   ```
   https://github.com/garrus94/switchbot-vacuum-k11-plus
   ```
4. Click **Add**, then find **SwitchBot Vacuum** in the list and install it.
5. **Restart Home Assistant.**

---

## Setup

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **SwitchBot Vacuum**.
3. Enter the **email and password** of your SwitchBot account.
4. If you have more than one vacuum on the account, pick the K11+/K11+ Pro from the list.

Your vacuum, its entities and the live map will appear as a new device.

---

## Showing the map

Add a **Picture Entity** card (or any card that shows an image entity) and point it at the map image entity created by the integration (e.g. `image.switchbot_vacuum_map`).

While the robot is cleaning you'll see its position and the path it has driven so far, updating live. When the run finishes, the colour-coded final route (green for cleaning, grey for travel) takes over.

![Live map showing the robot's position and the cleaning path it has driven, over a room-coloured floor plan](images/live-map.png)

---

## Maintenance sensors

Three diagnostic sensors show how much life each consumable has left:

- **Dustbin Filter Life** (%)
- **Anti-Tangle Rubber Brush Life** (%) — the main roller brush
- **Side Brush Life** (%)
- **Dust Collection Count** — How many times the station collected dust from the vacuum

These let you build automations such as *"notify me when the filter drops below 10 %"*. The percentages are derived from the robot's working-time counters and assume standard part lifespans; they track the SwitchBot app's values closely but may differ slightly.

The dust bag in the station can't be tracked: the robot doesn't report a usage value for it.

---

## Notes & known quirks

- **Error code 6 and 11 are normal (depending on the robot type).** On the K11+, the raw error property sits at a constant `6` (K11+ Pro -> `11`) even when everything is fine. The integration treats this as *OK*, so you will **not** see a false "Problem" state.
- **Room sensors** were removed (they caused "Error adding entity" errors at every startup). Rooms are still available as vacuum segments for area cleaning, in the vacuum's rooms attribute and on the map. Leftover room entities from older versions can be deleted under **Settings → Devices & Services → Entities**.
- **Rooms assigned in another integration** (e.g. the official SwitchBot Cloud) don't conflict — this integration reads the room layout from the same cloud map.
- **Auto-empty / dust collection** can't be started from Home Assistant yet: the command the app uses hasn't been identified so far. It's on the roadmap.
- **The map must be set as active** ("in use") in the SwitchBot app.
  If no map is active, the integration can't load rooms, and
  area/room cleaning won't work (you'll see "No map resource
  path found" in the log). Whole-house cleaning still works.

---

## Cloud polling intervals

By default the integration polls every **5 seconds while cleaning** and every **60 seconds while docked**. This keeps the map smooth during a run without hammering the cloud the rest of the time, and has worked reliably in daily use. SwitchBot doesn't document request limits for these APIs, so faster polling is at your own risk.

*(User-configurable intervals via an options flow are planned.)*

---

## Troubleshooting & reporting issues
To get detailed logs, add this to your configuration.yaml and restart Home Assistant:

```yaml
logger:
  logs:
    custom_components.switchbot_vacuum: debug
```
Then open an issue with the relevant log lines, your vacuum model and your Home Assistant version.


>⚠️ Please don't post full raw property dumps from the cloud: some properties contain sensitive data such as your Wi-Fi password.

## Roadmap

- Auto-empty (dust collection) as a button entity
- Configurable polling intervals (options flow)
- More features

---

## Credits & License
- MIT — see [LICENSE](LICENSE). Based on [cgfm/switchbot-vacuum](https://github.com/cgfm/switchbot-vacuum) (MIT) — thanks to the original author.
- Added in this fork: K11+ support (`W1113000`), K11+ Pro support (`W1126000`, in testing), live cleaning-path rendering, maintenance, cleaning mode and dust collection sensors, pause/resume fix, cleaning-pass selector, device filtering and dynamic polling.
- Thanks to [ultrathew](https://community.home-assistant.io/u/ultrathew) for testing and reporting the K11+ Pro, which made K11+ Pro prototype support possible.
  
## Disclaimer

This is an unofficial, community-built integration and is not affiliated with or endorsed by SwitchBot. Use at your own risk. Developed through hands-on testing and reverse-engineering on a real K11+ and community support from K11+ Pro users, with AI assistance for coding.
