<p align="center">
  <img src="custom_components/inels_rpc/brand/icon@2x.png" alt="InelsForHass" width="128">
</p>

<h1 align="center">InelsForHass</h1>

<p align="center">
  Home Assistant integration for the <b>iNELS BUS</b> smart home system by ELKO EP,<br>
  connected through the iNELS <b>Connection Server</b> over XML-RPC.
</p>

<p align="center">
  <a href="https://github.com/JH-Soft-Technology/InelsForHass/releases"><img src="https://img.shields.io/github/v/release/JH-Soft-Technology/InelsForHass?color=41BDF5" alt="Release"></a>
  <a href="https://hacs.xyz"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5" alt="HACS"></a>
  <img src="https://img.shields.io/badge/Home%20Assistant-2025.3%2B-41BDF5" alt="Home Assistant">
  <a href="https://github.com/JH-Soft-Technology/InelsForHass/actions/workflows/validate.yml"><img src="https://github.com/JH-Soft-Technology/InelsForHass/actions/workflows/validate.yml/badge.svg" alt="Validate"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/JH-Soft-Technology/InelsForHass" alt="License"></a>
</p>

<p align="center">🌐 <a href="README.cs.md">Česká verze</a></p>

---

## ✨ Features

| Platform | iNELS devices | What you get |
|---|---|---|
| 💡 `light` | on/off and dimmable lights | switching, brightness for dimmers |
| 🔌 `switch` | relays, sockets, gates and garage doors | on/off |
| 🪟 `cover` | shutters and blinds | open, close, stop, tilt steps (`shutters_v2`) |
| 🔘 `button` | `shutters_v2` with a dedicated `Scene` trigger | Activate shutter scene |
| 🌡️ `climate` | room heating regulators (`heat-control`) | current and target temperature, heating level as preset |
| 📈 `sensor` | room heating regulators | room temperature with history and statistics |
| 📟 `sensor` | variables from `export.pub` outside rooms (e.g. WSB3 wall controllers) | temperature, humidity or any other value, see [Sensors from export.pub](#-sensors-from-exportpub) |

- Set up from the UI (config flow), no YAML.
- Local polling every 5 s, no cloud.
- Uses the [`pyinels`](https://github.com/JH-Soft-Technology/pyinels) library.

**Planned:** weather stations, Lara radio.

---

## 🧭 How it works

```
Home Assistant ──XML-RPC──▶ iNELS Connection Server ──▶ central unit (CU3) ──▶ BUS devices
                 :8001
```

The integration talks to the **iNELS Connection Server**, not to the central unit directly. It sees every device and variable that the Connection Server publishes from the iNELS IDM project (`export.pub`). Nothing has to be changed in the PLC.

---

## 🚀 Installation

### 1. Install via HACS

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=JH-Soft-Technology&repository=InelsForHass&category=integration)

Or manually: **HACS → ⋮ → Custom repositories** → `https://github.com/JH-Soft-Technology/InelsForHass`, type **Integration** → download **Inels over XMLRPC** → restart Home Assistant.

<details><summary>Manual installation without HACS</summary>

Copy `custom_components/inels_rpc` to `/config/custom_components/` and restart Home Assistant.
</details>

### 2. Add the integration

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=inels_rpc)

**Settings → Devices & services → Add integration → Inels over XMLRPC** and fill in:

| Field | Example | Note |
|---|---|---|
| Host | `192.168.1.10` | IP address or host name of the Connection Server; `http://` is added automatically (a value with `http://` is accepted too) |
| Port | `8001` | XML-RPC port of the Connection Server (default `8001`) |
| Central unit | `CU3` | type of your central unit (default `CU3`) |

The same Connection Server (host and port) can be added only once.

### Changing the address

When the Connection Server gets a new IP address or port, open **Settings → Devices & services → Inels over XMLRPC → ⋮ → Reconfigure**. The connection is checked before the change is saved; entities, entity IDs and history stay as they are.

### Upgrading from 0.4.x

- The existing entry is migrated automatically, nothing has to be set up again.
- **Entity IDs do not change**, so automations, scripts and dashboards keep working.
- The **displayed names** follow the Home Assistant naming rules now: the main entity of a device has the device name, the room temperature sensor is shown as `<regulator> Room temperature` (previously `<regulator> temperature`). Names you changed yourself are kept.
- In the device registry the model shows the iNELS device type (`light`, `switch`, `door`, `shutters`, `shutters_v2`, `heat-control`) and the manufacturer is ELKO EP.
- The shutter model and `inels_source_type` show the Connection Server format. If both formats share a movement pair, one cover keeps its original ID and shows `shutters_v2`, even without tilt or scene triggers.
- Shutters no longer report a made-up position (the central unit does not know it), so the close button is not disabled after a restart.

---

## 🌡️ Heating

Every iNELS room regulator becomes a `climate` entity (HVAC mode `heat`) plus a room temperature `sensor`.

| iNELS variable | Used for |
|---|---|
| `<room>_Temperature` | current temperature |
| `<room>_StateTH` | target temperature (read-only) |
| `<room>_StateM/U/N/K` | active heating level |
| `<room>_VM/VU/VN/VK` | switching the heating level |

**Presets = iNELS heating levels:**

| Preset | iNELS level |
|---|---|
| `minimum` | Minimum |
| `attenuation` | Attenuation (Útlum) |
| `normal` | Normal |
| `comfort` | Comfort |

- The **target temperature is shown but cannot be set directly**. The central unit derives it from the active level, and the level temperatures are configured in iNELS IDM. Changing it in Home Assistant returns an error that asks for a preset instead. Selecting a preset writes `<room>_V<level>=1`, and the change shows up within about 10 seconds.
- **iNELS time programs keep running.** A preset selected from Home Assistant stays active only until the next program change.
- Valves and heat demand are not published by the Connection Server, so they are not available.

> [!TIP]
> Every preset change is a write into the central unit. When you switch levels from automations, only write on an actual change and add hysteresis and a minimum interval.

> [!NOTE]
> If the regulator's level variables are not exported, the integration only reads temperatures.

---

## 📟 Sensors from export.pub

The integration finds devices through the rooms of the IDM project. Values which are not in any room, for example the **temperatures and humidities of the WSB3 wall controllers**, are still published by the Connection Server in `export.pub` and can be added as sensors by their variable names.

1. **Find the names.** Open the Connection Server administration (`http://<server>:8080`) → **Configuration → CU config** and look at `export.pub`. Every line starts with the variable name:

   ```
   Temperature_obyvacka Y B 17104901 REAL PUB_INOUT
   Humidity_kupelna1 Y B 17104905 REAL PUB_INOUT
   ```

2. **Add them.** **Settings → Devices & services → Inels over XMLRPC → Configure** and enter one name per line, exactly as in `export.pub` (e.g. `Temperature_obyvacka`). Empty lines and duplicates are ignored. Every name is checked against the Connection Server; names it does not publish are listed and nothing is saved until they are fixed.
3. The integration reloads and creates the sensors in the device **iNELS variables**.

The type of the sensor comes from the name (case is ignored, the word can be at the start or at the end of the name):

| Name | Sensor | Unit |
|---|---|---|
| `Temperature_*`, `Teplota_*`, `*_Temperature`, `*_Teplota` | temperature | °C |
| `Humidity_*`, `Vlhkost_*`, `*_Humidity`, `*_Vlhkost` | humidity | % |
| anything else | the value as it is (numbers with history and statistics) | none |

`Temperature_obyvacka` becomes **Temperature obyvacka**, `Pocet_pruchodu` becomes **Pocet pruchodu**.

- The variables are read in the same request as the devices, every 5 seconds.
- A variable which the Connection Server stops publishing becomes **unavailable** (a warning is logged once). Once it is published again, it comes back within 10 minutes, or right away after reloading the integration.
- Removing a name in **Configure** removes its sensor; removing all of them removes the device **iNELS variables**.
- The sensors are read-only, nothing is written to the variables.

---

## 🔄 Data updates and availability

- The list of devices is loaded once when the integration starts. The values of all devices are then read every **5 seconds** in a single request.
- Commands are sent one at a time. The commanded state is shown right away and kept until a poll confirms it (at most 6 s, 20 s for heating presets), so the entity does not flicker while the central unit applies the change.
- Every call to the Connection Server times out after 10 seconds, so a hanging server cannot block Home Assistant.
- A device whose variable the Connection Server does not publish is skipped (a warning is logged) instead of breaking the whole platform.
- If the Connection Server is not reachable when Home Assistant starts, the integration retries the setup automatically. If it stops answering later, all its entities become **unavailable** and recover on the first successful read; the outage is logged once.
- A command that cannot be delivered shows an error in the UI (and fails the automation step) instead of being lost silently.

### New and removed devices

- **New devices** published by the Connection Server appear after reloading the integration (**⋮ → Reload**) or restarting Home Assistant.
- Devices that the Connection Server no longer publishes are removed automatically on the next start or reload. A device can also be deleted manually from its device page when it is no longer published.

---

## ⚠️ Known limitations

- **Stop shutters with the opposite command** is an opt-in setting under Configure for all shutters on the entry. Only enable it if both opposite commands stop travel and the direction bits stay active during movement. Stop reads the live bits and skips idle shutters. Delayed feedback or a change in direction between reading and writing can still cause movement.
- Shutters report neither position nor slat angle. For `shutters_v2`, each configured direction adds a tilt action (`cover.open_cover_tilt` for `Tilt_Up`, `cover.close_cover_tilt` for `Tilt_Down`). Each call sends one trigger. The controller must handle pulse timing and reset.
- If duplicate entries for the same pair of movement variables disagree on a tilt trigger, only that direction is disabled. Correct the mapping in Connection Server and reload the integration.
- **Activate shutter scene** sends a single `1` to `Scene` (labelled `tear` on some servers). The controller defines the action and must reset the trigger. Verify the scene before using it. The button is omitted if the trigger is missing, conflicting, shared by different shutters or also used for movement or tilt.
- The target temperature of the heating is read-only (see [Heating](#️-heating)).
- The integration polls; changes made elsewhere (wall switches, iNELS apps) show up within 5 seconds.
- Only devices of the types listed in [Features](#-features) are supported.

---

## 🛠️ Troubleshooting

- **Cannot connect:** check the host and port, and that the Connection Server's XML-RPC port is reachable from Home Assistant.
- **Diagnostics:** **Settings → Devices & services → Inels over XMLRPC → ⋮ → Download diagnostics** saves a file with the integration settings (without the server address), the list of devices (type, id, name, room) and their last values. Attach it to an issue.
- **A device is missing:** the integration only sees what the Connection Server publishes. Check the device in `export.pub` (Connection Server administration → Configuration → CU config).
- **Debug logging:**

  ```yaml
  logger:
    logs:
      custom_components.inels_rpc: debug
      pyinels: debug
  ```

---

## 🗑️ Removing the integration

1. **Settings → Devices & services → Inels over XMLRPC → ⋮ → Delete.** This removes the entry with all its devices and entities. Nothing is changed in iNELS.
2. If you installed it via HACS: **HACS → Inels over XMLRPC → ⋮ → Remove**. For a manual installation delete `/config/custom_components/inels_rpc`.
3. Restart Home Assistant.

---

## 🐞 Issues

Found a bug or missing a device? [Open an issue](https://github.com/JH-Soft-Technology/InelsForHass/issues) and include the Home Assistant version, the integration version and the debug log.

## 📄 License

[MIT](LICENSE). iNELS is a trademark of ELKO EP, s.r.o. This project is not affiliated with or endorsed by ELKO EP.

<p align="center">
  <a href="https://www.buymeacoffee.com/jhoralek"><img src="https://img.shields.io/badge/Buy%20me%20a%20coffee-FFDD00?logo=buymeacoffee&logoColor=black" alt="Buy me a coffee"></a>
</p>
