# HELIX

**Fork of [dev-boog/Cearum-Recoil](https://github.com/dev-boog/Cearum-Recoil/)** — reworked with a web UI front-end so the controls are accessible from any browser on your network.

Recoil control system with a web UI. Runs as a FastAPI server on **Linux or Windows** connected to a MAKCU via USB.

---

## Android App

A native Android companion app is available — full functionality except the vector editor.

- Download / auto-update via [Obtainium](https://github.com/ImranR98/Obtainium) from the [releases page](https://github.com/jteddy/Helix/releases)
- Requires Android 8.0+ and the Helix server on the same Wi-Fi network
- Maintains a persistent WebSocket connection for live status updates; all changes sent instantly via REST
- Status bar shows two indicator dots: **MAKCU** (device connected) and **WS** (WebSocket live)

---

## Architecture

### Server

```
Any browser (phone, tablet, monitor)
└── http://<server-ip>:8000
        │
        ▼
Helix Server  (Linux or Windows, any hardware)
├── Python / FastAPI  ← HTTP + WebSocket API
├── MAKCU connected via USB HID
└── Recoil + Flashlight loops running continuously
```

The server is a Python [FastAPI](https://fastapi.tiangolo.com/) application that runs on Linux or Windows. It exposes an HTTP API and a WebSocket endpoint that the browser UI connects to. The server checks state every 200 ms and pushes it to all connected clients over WebSocket whenever it has changed, so every open browser tab stays in sync automatically.

### How It Fits Into Your Setup

```
Gaming PC (Windows)
├── Game running
├── Mouse ──→ MAKCU (USB passthrough) ──→ Game input
└── Stream Deck ──→ HTTP ──→ Helix server

Helix Server (Linux, any hardware)
└── http://<server-ip>:8000

Any browser (phone, tablet, monitor)
└── http://<server-ip>:8000
    ├── Header + status cards — MAKCU dot, Recoil / Flashlight / Script at a glance
    ├── Recoil tab     — enable, mouse-button binds, sliders, scripts
    ├── Flashlight tab — timing controls
    ├── Tools tab      — burst history, RPM calculator, Pattern Recorder, Pattern Visualiser
    └── Settings tab   — theme, default recorded sensitivity per game, connection, Stream Deck endpoints
```

---

## Quick Start

### Linux

```bash
git clone https://github.com/jteddy/Helix.git
cd Helix
python install.py   # first-time setup — installs deps, USB groups, udev rule
./start.sh          # run manually (Ctrl+C to stop)
```

`install.py` will ask which MAKCU firmware version you are running and install the correct makcu library automatically. Helix is tested on firmware **v3.7** — see [Troubleshooting → Firmware](#firmware).

Open `http://<server-ip>:8000` from any browser. Find your server's IP with:
```bash
hostname -I
```

### Windows

1. Install [Python 3.10+](https://www.python.org/downloads/) — check **"Add python.exe to PATH"** during setup
2. Open **Command Prompt** or **PowerShell** in the Helix folder:
```cmd
git clone https://github.com/jteddy/Helix.git
cd Helix
python install.py
```
3. Select your MAKCU firmware version when prompted. No USB group or udev steps are needed on Windows — the installer skips them automatically.
4. Start the server:
```cmd
python main.py
```
5. Open `http://localhost:8000` in any browser.

> **Note:** `start.sh` and the systemd autostart are Linux-only. On Windows just run `python main.py` directly. To find your machine's IP for accessing from another device (phone etc.), run `ipconfig` and look for your LAN address.

---

## Auto-start on Boot

Run once — installs `requirements.txt`, adds your user to the `plugdev` / `dialout` groups, writes the udev rule and a systemd service, then enables and starts it. Log out and back in (or reboot) afterwards so the group change applies:

```bash
./setup-autostart.sh
```

`requirements.txt` pulls the stock `makcu` library from PyPI. If you are on firmware v3.7, run `python install.py` first and pick the matching build (see [Firmware](#firmware)).

Useful commands after setup:
```bash
sudo systemctl status helix
sudo systemctl restart helix
sudo journalctl -u helix -f    # live logs
```

You can also restart from any browser: **Settings → Server → Restart**. The server exits and systemd relaunches it (about 5–10 s), with no sudo or password. This relies on the unit's `Restart=always` line, which `setup-autostart.sh` writes; if you edit the unit, keep `Restart=always` (or `on-failure`).

---

## Desktop Launcher

If you run Helix on the same machine you game on, the launcher gives you a GUI popup to Start / Stop / Restart the server with a live log terminal and a system tray icon.

### Linux

**Install once:**
```bash
./install-launcher.sh
```

This installs PyQt6, copies the Helix icon into your icon theme, and adds a **Helix Launcher** entry to your applications menu with a desktop shortcut.

**Or run directly any time:**
```bash
python3 launcher.py
```

### Windows

Install PyQt6, then run the launcher directly — no shell script needed:
```cmd
pip install PyQt6
python launcher.py
```

On Windows the launcher runs in **manual mode** automatically (systemd is not available). Start / Stop / Restart control `main.py` as a subprocess and the log terminal streams its output live. The system tray icon works natively.

### Launcher features

| Feature | Detail |
|---------|--------|
| **Status indicator** | Green dot = running, grey = stopped, red = failed. Refreshes every 10 s. |
| **Start / Stop / Restart** | Calls `systemctl --user` (no sudo) or `pkexec systemctl` for system-level services. Manual mode spawns `python main.py` directly. |
| **Live log terminal** | Streams `journalctl -f` output continuously — no polling. Errors highlighted red, warnings yellow, key events green. |
| **Open in Browser** | One click to open `http://localhost:8000`. |
| **System tray** | Closing the window hides to tray. Left-click to show/hide; right-click for quick actions. |

### Systemd mode notes

`setup-autostart.sh` installs a **system-level** service (`/etc/systemd/system/helix.service`). Start/Stop/Restart from the launcher will trigger a polkit password dialog (like any other graphical privilege escalation on Xubuntu).

To avoid the password prompt entirely, convert to a **user-level** service (runs as your user, no sudo ever needed):

```bash
# One-time migration — run in a terminal:
sudo systemctl stop helix
sudo systemctl disable helix
mkdir -p ~/.config/systemd/user
sudo cp /etc/systemd/system/helix.service ~/.config/systemd/user/helix.service
# Remove the User= line (service is already running as you)
sed -i '/^User=/d' ~/.config/systemd/user/helix.service
systemctl --user daemon-reload
systemctl --user enable helix
systemctl --user start helix
```

After this the launcher will detect `systemd-user` mode and all controls work without any password prompt.

---

## Status Panel

The header shows the app version and a **MAKCU** dot — green = connected, red = not connected (or the WebSocket to the server is down). Below it are four live cards — readable at a glance on a phone:

| Card | Meaning |
|------|---------|
| **Recoil** | `ON` green / `OFF` — tap to toggle from the browser |
| **Flashlight** | `ON` only when both flashlight and recoil are enabled — tap to toggle the flashlight master switch (shown as `Master: ON/OFF` on the card) |
| **Hold Breath** | `ON` only when both Hold Breath and Recoil are enabled — tap to toggle the Hold Breath master switch. The card also shows `Master: ON/OFF` and the ADS mode (`hold` or `toggle`) |
| **Script** | Name of the currently loaded recoil script (`CS2: <weapon>` while a CS2 built-in pattern is selected) |

Status is pushed over WebSocket (checked every 200 ms, sent when it changes), with a 7 s REST poll of `/api/streamdeck` as a fallback for the MAKCU dot and cards.

---

## UI — Feature Reference

### Recoil Tab

**Control**

| Setting | What it does |
|---------|-------------|
| Enable Recoil | Master switch for recoil compensation (same as tapping the Recoil status card). |
| Toggle Mouse Button | Which mouse button (M4, M5, MMB) physically toggles recoil on/off via the MAKCU hardware. |
| Cycle Script Mouse Button | Which mouse button (M4, M5, MMB) cycles to the next saved script — useful for swapping weapons without touching the UI. Cycling stays inside the loaded script's game folder (or the root folder if the script has no game). |
| Require Aim (RMB) | Recoil compensation only fires while right mouse button is held (i.e. while aiming down sights). |
| Loop Recoil | When the script reaches the last shot vector, it loops back to the beginning instead of stopping. Useful for sustained automatic fire. |
| Randomisation | Adds small random offsets to each movement (and ±10% jitter to each shot's delay) so the pattern is less deterministic. The offset size is controlled by **Random Strength** in the Scaling card. |
| Return Crosshair | When you release the fire button, the MAKCU moves the mouse back by the vertical (Y) movement it applied during that burst. Horizontal movement is not undone. |

**Scaling**

The top three rows scale the loaded script for sensitivity, automatically:

| Setting | What it does |
|---------|-------------|
| Recorded at | The in-game sensitivity the loaded script was recorded at. It is stored in the script file, so editing it here saves it into the script. The label says where the value came from: *script*, *game default* (Settings → Default Recorded Sensitivity, for scripts that state none) or *CS2 built-in*. |
| Your sensitivity | Your current in-game sensitivity for this game, remembered per game folder. Enter the sensitivity that applies while the script runs: the ADS sensitivity if you use Require Aim. |
| Sensitivity scaling | Recorded ÷ yours, applied to every step (e.g. 0.40 ÷ 0.60 = ×0.67). If either value is missing the script plays unscaled (×1) and a note says what to enter. |

Every move is sent as whole counts and the leftover fraction is carried to the next step, so any multiplier stays accurate over a long spray. The sliders run 0–100 in the UI; the API takes the underlying value (UI ÷ 100 for X/Y Control, ÷ 20 for Random Strength, ÷ 50 for Return Speed).

| Setting | What it does |
|---------|-------------|
| X Control | Scales only the horizontal (X) component of each vector — 0 disables all horizontal correction. |
| Y Control | Scales only the vertical (Y) component — 0 disables all vertical correction. |
| Random Strength | How large the random offsets can be when Randomisation is enabled. Higher values feel more human; too high and accuracy degrades. |
| Return Speed | Duration of the crosshair return move (slider 50 = 1 s), so higher values return more slowly. Only relevant when Return Crosshair is on. |

**CS2 Built-in Patterns**

Shown on the Recoil tab while a script from the `CS2` folder is loaded (or a built-in weapon is selected). Selecting a weapon (AK-47, M4A1-S) overrides the loaded script with a built-in pattern; choose *None* to go back to the loaded script.

**Scripts**

The scripts panel lets you manage your recoil scripts directly in the browser without needing a file manager or SSH. You can organise scripts into game folders (e.g. `ABI/`, `PubG/`) with **+ Game**, load a script to make it active, edit the raw vector text in the editor (steps are numbered in the gutter), and save or delete scripts — all stored on the web server. The `rec. sens` field is the in-game sensitivity the script in the editor was recorded at; it is saved with the script (blank = not set) and drives the scaling above. A new script starts with your current sensitivity for its game.

---

### Flashlight Tab

The Flashlight feature automates your in-game torch/flashlight key to fire automatically when you fire your weapon.

| Setting | What it does |
|---------|-------------|
| Enable Flashlight | Master switch for the flashlight feature (same as tapping the Flashlight status card). |
| Flashlight Mouse Button | Which mouse button (LMB, RMB, MMB, M4, M5) the MAKCU clicks to trigger your in-game flashlight key. |
| Flashlight Key | A keyboard key the MAKCU presses (30 ms) to trigger your in-game flashlight. Click the box and press the key; on a phone, type its name (`f`, `f1`, `space`, `shift`) and press Enter. Esc cancels, **Clear** sets NONE. If a mouse button is also selected, both fire. Uses the MAKCU's keyboard command `km.press` (V4 firmware). |
| Hold Threshold (ms) | How long you must hold the fire button before the flashlight triggers. Short tap shots (burst fire) won't activate it — only sustained fire will. |
| Cooldown (ms) | Minimum time between flashlight activations to avoid rapid re-triggering. |
| Pre-Fire Delay (ms) | A randomised delay (min → max) added after the hold threshold is met before the flashlight actually turns on. |

> Flashlight only fires when **Recoil is ON** and a mouse button or key is selected — prevents it from triggering in menus.

---

### Hold Breath Tab

When you aim, the MAKCU presses your game's hold-breath key for you, so the scope steadies.

| Setting | What it does |
|---------|-------------|
| Enable Hold Breath | Master switch (same as tapping the Hold Breath status card). |
| Aim Mouse Button | The button you aim with: RMB (default), MMB, M4 or M5. |
| ADS | **Hold**: you aim while the button is held. **Toggle**: each click starts or stops aiming. Match your game's setting. |
| Breath Key | **Hold**: the key is held down while breathing. **Toggle**: one tap starts hold breath, another stops it. Match your game. |
| Tap Again When Aiming Ends | Toggle breath only: tap the key again when you stop aiming. Turn it on if your game keeps holding breath after you stop aiming. |
| Hold Breath Key | The game's hold-breath key. Click the box and press the key; on a phone, type its name (`shift`, `f`, `space`) and press Enter. Esc cancels, **Clear** sets NONE. |
| Delay After Aiming (ms) | Wait this long after you start aiming before holding breath (0–2000), so the scope-in animation can finish. |
| Max Hold (ms) | Stop holding breath after this long while still aiming (0–30000; 0 = no limit), so you don't run out of breath. |

> Hold Breath only works when **Recoil is ON** and a key is bound. With ADS set to Toggle, Helix counts your clicks; if the game leaves aim without a click (sprint, reload, inventory), right-click twice to get back in step. Any key Helix is holding is released when you stop aiming, when Hold Breath, Recoil or the key changes, when the MAKCU reconnects, and when the server stops.

---

### Tools Tab

**Burst History**

The duration (ms) of your last five fire bursts, newest first. Click an entry to copy it into the RPM Calculator's *Measured* field. Not persisted across server restarts.

**RPM Calculator**

| Section | What it does |
|---------|-------------|
| Theoretical | Enter a weapon's RPM and magazine size to get ms per shot and total magazine duration. |
| Measured | Enter a measured burst time (ms) and shot count to get the effective RPM and ms per shot. |

**Pattern Recorder**

Records your own hand compensation while you spray and turns it into recoil steps. Turn **Recoil OFF**, press **Arm**, then hold left-click and spray (compensating by hand) — recording starts when you press and ends when you release (or choose *Start now* and press **Stop**). Set the shot interval (ms/shot — prefilled from the RPM Calculator), or enter how many bullets you fired to work it out from how long you held left-click, then either **Save as script** (type a name and pick a folder, default the one open in the Recoil tab's scripts panel; it asks before replacing an existing script, and the new script becomes the active recoil script) or **Copy to script editor**, which opens the steps on the Recoil tab as a new, unsaved script so you can edit them first. Nothing is saved until you press Save there; a banner above the editor says so and names the folder Save will use. The header's Script card always shows the script recoil is actually using, so it does not change until you save.

| Field | What it does |
|-------|-------------|
| Shot interval | Milliseconds per shot. Each recoil step is the mouse movement you made during one shot interval. |
| Bullets | Bullets you fired. Entering it sets Shot interval to your hold time ÷ bullets (the working is shown under the fields), so the steps cover the whole hold. Let go as soon as the magazine runs dry, or the interval comes out too long. Typing your own Shot interval (or *use measured*) afterwards overrides it. Blank = recording length ÷ interval. |
| Reaction lead | Shifts the recorded movement earlier by this many ms, to offset your reaction delay (you pull down *after* the recoil kick). 0 replays your movement exactly as recorded. |

The recorder reads the firmware's tracked pointer position (`km.getpos`) 100 times a second (polling much faster makes the firmware drop its button-event stream, after which left-click is never seen), so it works on V3.x and V4.026+ firmware but needs Recoil OFF: the position includes everything sent to the PC, including Helix's own compensation. The live `position` readout lets you check that your movement is detected before you spray. A warning appears if the path reached the edge of the firmware's virtual screen (the data is then invalid). The default virtual screen allows about ±540 counts of vertical travel; tick **wide range** before arming for very long pulls (it enlarges the virtual screen for the recording and restores it afterwards).

**Button Monitor**

Shows what Helix receives from the MAKCU, so you can check each mouse button against your firmware: five lit pills (LMB, RMB, MMB, M4, M5) with event counts, the stream format Helix detected (`0x53 frames`, `km.+mask text`, or other text), non-text byte and overflow counters, and the latest raw frames in hex. **Start monitor** also asks the firmware directly for the stream switch and each button's state (`km.buttons()`, `km.left()` …) so you can compare what the firmware says with what Helix received. Other buttons: re-enable the stream by text command or by the vendor's binary command, reset counters, and two **Test move** buttons that nudge the mouse 100 counts right or down to prove movement injection works independently of buttons and recoil. **Generate report** collects settings, the loaded script, button state and device information into one block of text to send when reporting a problem (it leaves out your folder paths). The monitor polls only while it is switched on and the Tools tab is open.

**Pattern Visualiser**

A canvas preview of the cumulative mouse path the script in the editor produces (the line under its title says whether that is the active script, another script, or an unsaved draft), with step count, total X / total Y and duration. It reads from and writes to the script editor on the Recoil tab — changes made here appear in that editor but are only stored when you press **Save** there. The **Advanced** button switches from the plain preview to the full editor:

| Feature | What it does |
|---------|-------------|
| Canvas | Drag points to adjust them; double-click to add a step; right-click for add / insert / inspect / delete. |
| Step list + inspector | Numeric x, y and delay (ms) editing per step, to one decimal place (every edit, bulk operation and nudge keeps one decimal, and whole numbers are written without `.0`); arrow keys nudge a selected point (Shift = ×5), Delete removes it. |
| Undo / Redo | Ctrl+Z / Ctrl+Y. |
| Play | Animates the path using each step's delay. |
| Bulk menu | Reverse, Mirror X / Y, Smooth, Scale X / Y / delays, Set all delays. |
| Snap, grid, numbers | Snap dragged points to a coordinate step (1, 5, 10 or 25), show the grid, show step numbers. |

---

### Settings Tab

**Appearance**

Theme selector (Default, Midnight, Ember, Cearum). The theme is stored on the server, so every connected client uses it.

**Default Recorded Sensitivity**

One value per game folder, used for scripts in that folder that don't state the sensitivity they were recorded at, and for the CS2 built-in patterns. Built-in defaults: CS2 1.25, Rob-Run 0.37. Blank means none: such scripts play unscaled until they get a recorded sensitivity. Your own sensitivity is entered next to the loaded script (Recoil → Scaling), not here.

**Connection**

Shows live status of the MAKCU device, its firmware, the serial baud rate, the web server, and the WebSocket connection so you can diagnose connectivity issues at a glance. After every connect Helix confirms the device really runs at 4,000,000 baud by asking it (`km.version()`, plus `km.baud()` on V4.073+); *confirmed by device* means the device answered at that rate. If the device does not answer, the baud row says so rather than showing a healthy connection.

**Server**

Shows how long the server has been up and has a **Restart** button (it asks for confirmation, then the page reconnects and reloads by itself). Under the systemd service the server exits and systemd relaunches it; started by hand (`python main.py` / `./start.sh`) it restarts itself in place. Settings are saved first, and the MAKCU reconnects on startup. Restart is not available on Windows (use the launcher) or when the server was started some other way, such as `uvicorn main:app`; the button is then disabled. Requests from other websites are rejected, but like the rest of the API there is no password, so anyone on your network can restart the server.

**Stream Deck**

Displays the API endpoints needed to configure the Web Requests plugin. See the [Stream Deck setup guide](https://github.com/jteddy/Helix/blob/main/streamdeck/SETUP.md) for full button-by-button instructions.

---

## Saved Scripts

Scripts are files stored in the `saved_scripts/` directory on the web server. They can be organised into game subfolders:

```
saved_scripts/
├── ABI/
│   ├── General.json
│   └── MP5.json
├── PubG/
│   └── M416.txt         ← legacy .txt scripts are still read
└── legacy_script.txt    ← flat root scripts still supported
```

### Script File Format

Scripts saved from the web UI or the API are written as `.json`:

```json
{
  "version": 1,
  "game": "ABI",
  "author": "",
  "sensitivity": 0.4,
  "steps": [
    [0, 5, 85],
    [-1, 6, 85]
  ]
}
```

Each step is `[x_offset, y_offset, delay_ms]`, written one per line with whole numbers kept whole. `sensitivity` is the in-game sensitivity the script was recorded at, or `null` if unknown; Helix scales the script by it (see Scaling above). Older files (`"version": 1`) are read the same way, so a `1.0` in them is taken as recorded at 1.0. `author` is currently always written empty.

Plain `.txt` scripts are still supported for loading — one vector per line, `x_offset, y_offset, delay_ms`; lines starting with `#` are comments and are ignored, except a `# sensitivity: <number>` line among the opening comments, which sets the recorded sensitivity:

```
# sensitivity: 0.40
# x_offset, y_offset, delay_ms
0, 5, 85
-1, 6, 85
1, 7, 90
```

If a `.json` and a `.txt` share a name, the `.json` is used. Saving a script always writes `.json` (comment lines are not carried over), and deleting a script removes both formats.

### Rob-Run profiles (from a G HUB Lua script)

`saved_scripts/Rob-Run/` holds 46 profiles converted from a Logitech G HUB Lua recoil script by `tools/ghub_rob_run/convert.py`, which ports the script's recoil model and writes one row per shot, in mouse counts. The script stores recoil as camera angles, so counts depend only on sensitivity; the profiles are computed at the game's default, 0.37, and say so in their `sensitivity` field. Enter your ADS sensitivity as *Your sensitivity* (the script only runs while aiming) and turn on Require Aim; Helix scales by 0.37 ÷ yours. Mouse DPI does not matter: the MAKCU sends counts directly.

To regenerate (it overwrites the files in that folder):

```
python tools/ghub_rob_run/convert.py saved_scripts/Rob-Run
```

Semi-auto profiles include extra rows for the game's between-shot recovery, which only play while left-click stays held.

---

## Stream Deck

A custom Stream Deck plugin is included with live state-aware icons — buttons update automatically when state changes from any source (web UI, MAKCU side button, API). It provides five actions: **Toggle Recoil**, **Toggle Flashlight**, **Toggle Hold Breath**, **Cycle Script** and a display-only **MAKCU Status**, and polls `GET /api/streamdeck` once per second. After updating Helix, copy the plugin folder to the Stream Deck PC again (plugin version 1.1.0 adds Toggle Hold Breath).

**Quick install:** copy `streamdeck/com.helix.sdPlugin` into your Stream Deck plugins folder, restart the software, and set your server URL:

```
%APPDATA%\Elgato\StreamDeck\Plugins\
```

See the [full setup guide](https://github.com/jteddy/Helix/blob/main/streamdeck/SETUP.md) for details and alternative setup options.

---

## Directory Structure

```
helix/
├── main.py                       ← FastAPI app, WebSocket, lifespan, health
├── shared.py                     ← Shared singletons (state, makcu_controller, save_async)
├── state.py                      ← Shared app state (thread-safe)
├── config_manager.py             ← JSON save/load (atomic write)
├── install.py                    ← First-time setup (deps, USB groups, udev)
├── start.sh                      ← Run the server manually
├── setup-autostart.sh            ← One-shot systemd installer
├── requirements.txt
├── routers/
│   ├── recoil.py                 ← POST /api/recoil, /api/recoil/toggle
│   ├── scripts.py                ← /api/scripts/*, /api/patterns/*
│   ├── flashlight.py             ← /api/flashlight, /api/flashlight/toggle
│   ├── holdbreath.py             ← POST /api/hold_breath, /api/hold_breath/toggle
│   ├── settings.py               ← POST /api/settings
│   ├── cs2.py                    ← GET /api/cs2/weapons, POST /api/cs2/weapon
│   ├── device.py                 ← GET /api/device
│   ├── server.py                 ← GET /api/server, POST /api/server/restart
│   ├── diagnostics.py            ← /api/buttons*, /api/device/test-move, /api/diagnostics
│   ├── recorder.py               ← /api/recorder/*
│   └── streamdeck.py             ← /api/streamdeck, /streamdeck/setup
├── mouse/makcu.py                ← MAKCU USB HID controller
├── mouse/keyboard.py             ← Keyboard command queue (one key command at a time)
├── mouse/keys.py                 ← Key names → HID usages (vendor key table)
├── menu/games.py                 ← Default recorded sensitivity per game folder
├── features/
│   ├── recoil/recoil.py          ← Recoil loop
│   ├── flashlight/               ← Flashlight loop
│   ├── holdbreath/               ← Hold Breath state machine and loop
│   ├── recorder/recorder.py      ← Pattern recorder (getpos sampling, steps conversion)
│   └── cs2/weapon_data.py        ← Built-in CS2 recoil patterns (AK-47, M4A1-S)
├── static/index.html             ← Entire frontend (Recoil, Flashlight, Hold Breath, Tools, Settings tabs; self-contained)
├── launcher.py                   ← PyQt6 desktop launcher (optional, desktop Linux only)
├── install-launcher.sh           ← Installs launcher to app menu + desktop shortcut
├── icons/helix.svg               ← App icon (used by launcher + .desktop file)
├── tools/ghub_rob_run/           ← Converter: Rob-Run G HUB Lua script → saved_scripts/Rob-Run
├── saved_scripts/                ← Recoil scripts (.json, legacy .txt)
│   └── <game>/
│       └── <weapon>.json
├── config.json                   ← Saved on every change and every 30s (gitignored)
├── config.json.bak               ← Copy of config.json made at startup (gitignored)
├── streamdeck/SETUP.md           ← Stream Deck configuration guide
└── streamdeck/com.helix.sdPlugin ← Stream Deck plugin (copy to Plugins folder)
```

---

## API Reference

### Core

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/state` | Full state snapshot (recoil, flashlight, settings, scripts, games, `makcu_connected`) |
| GET | `/api/health` | Server + MAKCU health check |
| GET | `/api/device` | `{connected, firmware, baud, baud_ok}` — display strings from the post-connect link check; `baud_ok` is `true` (device answered at 4,000,000), `false` (device reported another rate) or `null` (not confirmed) |
| GET | `/api/server` | `{restart_supported, mode, started_at, pid}` — `mode` is `systemd` (supervisor relaunches), `exec` (re-executes itself) or `null` (restart unavailable) |
| POST | `/api/server/restart` | Save settings, then exit and relaunch. Returns `{ok, mode}` just before the server goes down. 403 if the request has a cross-site `Origin`, 501 if restart is unavailable |
| WS | `/ws` | Live status stream (state checked every 200 ms, pushed when it changes) |

### Recoil

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/recoil` | Update recoil settings (partial update supported). Fields: `enabled`, `toggle_keybind`, `cycle_keybind`, `require_aim`, `loop_recoil`, `randomisation`, `return_crosshair`, `randomisation_strength`, `x_control`, `y_control`, `return_speed` (`recoil_scalar` is still accepted but ignored; it is always 1.0) |
| POST | `/api/recoil/toggle` | Toggle recoil on/off |

Slider-type fields take the underlying value, not the 0–100 UI value (see [Scaling](#recoil-tab)).

### Scripts

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/scripts` | List scripts (root, or a game folder via `?game=`) + loaded script + all games |
| GET | `/api/scripts/games` | List game subfolders |
| GET | `/api/scripts/content/{name}` | Get script content — looks in the root folder first, then each game folder |
| GET | `/api/scripts/content/{game}/{name}` | Get game-scoped script content |
| POST | `/api/scripts/load/{name}` | Load a flat script |
| POST | `/api/scripts/load/{game}/{name}` | Load a game-scoped script |
| POST | `/api/scripts/save` | Save a script as `.json` (`name`, `content`, optional `game`, optional `sensitivity` = recorded sensitivity, `null`/omitted = not set) |
| POST | `/api/scripts/sensitivity` | Set or clear the recorded sensitivity stored in a script without touching its steps (`name`, optional `game`, `sensitivity` or `null`). Returns `{ok, sensitivity, scaling}` |
| POST | `/api/scripts/cycle` | Cycle to the next script within the loaded script's game folder (root folder if it has no game) |
| DELETE | `/api/scripts/{name}` | Delete a flat script |
| DELETE | `/api/scripts/{game}/{name}` | Delete a game-scoped script |

Content endpoints return `{"content": "x,y,delay_ms\n...", "sensitivity": 0.4, "game": "", "author": ""}` regardless of whether the file on disk is `.json` or `.txt`. `sensitivity` is `null` when the script states none; a `.txt` file's `# sensitivity:` line is returned here, not in `content`.

### Patterns

Same storage as scripts (`saved_scripts/<game>/<weapon>.json`). The bundled web UI no longer calls these endpoints (it uses `/api/scripts/*`); they remain for external clients.

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/patterns` | List all game/weapon groups (games with at least one script) |
| GET | `/api/patterns/{game}/{weapon}` | Get pattern content (same response as the script content endpoints) |
| POST | `/api/patterns/{game}/{weapon}` | Save pattern content — body is raw vector text (a `# sensitivity:` line sets the recorded sensitivity), or JSON `{"content": ..., "sensitivity": ...}` |
| DELETE | `/api/patterns/{game}/{weapon}` | Delete a pattern |

### Flashlight

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/flashlight` | Update flashlight settings (partial update). Fields: `enabled`, `keybind`, `key` (keyboard key name such as `f`, `f1`, `space`, or `NONE`; unknown names return 400), `hold_threshold_ms`, `cooldown_ms`, `pre_fire_min_ms`, `pre_fire_max_ms` |
| POST | `/api/flashlight/toggle` | Toggle flashlight on/off |

### Hold Breath

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/hold_breath` | Update Hold Breath settings (partial update). Fields: `enabled`, `trigger` (`RMB`, `MMB`, `M4`, `M5`), `ads_mode` and `breath_mode` (`hold` or `toggle`), `key` (key name such as `shift`, `f`, `space`, or `NONE`), `tap_on_release`, `delay_ms` (0–2000), `max_hold_ms` (0–30000, 0 = no limit). Any invalid field returns 400 and nothing changes |
| POST | `/api/hold_breath/toggle` | Toggle Hold Breath on/off; returns `{"enabled": bool}` |

`GET /api/state` includes the same fields under `hold_breath`. The `/ws` message adds `hold_breath_enabled`, `hold_breath_active` (enabled and Recoil ON) and `hold_breath_ads_mode`.

### Settings

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/settings` | Partial update: `theme`; `game_sensitivities` (your in-game sensitivity) and `recorded_defaults` (default recorded sensitivity), each a `{game folder: value}` object merged into the stored one, where `null` or a value ≤ 0 removes that game. `game_scalar` and `game_sensitivity` are still accepted and stored but no longer used. Returns `{ok, sensitivity}` |

`GET /api/state` returns both tables under `settings`, and adds `sensitivity`: `{game, recorded, recorded_source, current, multiplier}` for the active pattern (`game` is the loaded script's folder, `""` for the root, `null` with nothing loaded; `recorded_source` is `script`, `game default`, `built-in` or `null`; `multiplier` is recorded ÷ current, or 1.0 when either is missing). The `/ws` message carries the same `sensitivity` object. `recoil.recoil_scalar` is always 1.0, and `script_sensitivity` is the script's own value or 1.0 when it has none (for older clients).

### Pattern Recorder

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/recorder` | Status: `state` (`idle`, `armed`, `recording`, `done`, `error`), `message` (while armed it shows the live getpos rate and whether left-click is being seen), `samples`, `duration_ms`, live `pos`, `rate_hz`, `clamped`, `lmb` |
| POST | `/api/recorder/arm` | Start (`{"trigger": "lmb" \| "now", "max_s": 20}`). `lmb` waits for left-click, records while held. 409 if Recoil is ON or a recording is running, 503 if MAKCU is not connected |
| POST | `/api/recorder/stop` | Finish now and keep the data |
| POST | `/api/recorder/cancel` | Discard |
| GET | `/api/recorder/result` | Convert the last recording: `?interval_ms=85&shots=30&lead_ms=0` (`shots`, `lead_ms` optional) → `{steps: [[x, y, delay_ms], …], total, path, duration_ms, clamped}` |

### Diagnostics

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/buttons` | Button states, event counts, stream format, overflow counters and recent raw frames. `?probe=1` also queries the firmware (`stream_enabled`, `probe`) |
| POST | `/api/buttons/enable` | `{"mode": "text" \| "binary"}` — re-enable the button stream; returns what was sent and the firmware's reply |
| POST | `/api/buttons/reset` | Zero the event and overflow counters |
| POST | `/api/device/test-move` | `{"dx", "dy"}` (each within ±300) — one mouse move, to test injection |
| GET | `/api/diagnostics` | Settings, loaded-script summary, button and device state in one JSON object (no folder paths) |

### CS2 Built-in Patterns

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/cs2/weapons` | List available built-in CS2 weapon patterns |
| POST | `/api/cs2/weapon` | Select a weapon (`{"weapon": "ak47"}`) or clear (`{"weapon": "none"}`) |

When a CS2 weapon is selected it overrides the loaded script for the recoil loop. It is scaled by the CS2 default recorded sensitivity (1.25, Settings) ÷ your CS2 sensitivity.

### Stream Deck

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/streamdeck` | Lightweight JSON status for polling |
| GET | `/streamdeck/setup` | `streamdeck/SETUP.md` rendered as an HTML page (loads `marked` and `DOMPurify` from cdn.jsdelivr.net) |

**Response:**
```json
{
  "recoil":     true,
  "flashlight": false,
  "makcu":      true,
  "script":     "ABI/ak47",
  "hold_breath": false,
  "hold_breath_ads": "hold"
}
```

`hold_breath` is true only when Hold Breath and Recoil are both enabled.


---

## Troubleshooting

### Firmware

Helix is tested on MAKCU firmware **v3.7**, flashed on **both** the left (device) and right (host) sides.

`install.py` asks which firmware you are running and installs the matching `makcu` library build:

| Choice | Library build | Difference |
|--------|---------------|------------|
| 3.4 (stable) | `makcu==2.3.1` from PyPI | Side buttons are addressed as `ms1` / `ms2` |
| 3.7 | [`jteddy/makcu-py-lib`](https://github.com/jteddy/makcu-py-lib) branch `firmware-v3.7` | Identical, except the side buttons are addressed as `side1` / `side2` (renamed in firmware 3.7) |

The library build has to match the firmware. With a mismatched build, programmatic M4/M5 clicks fail — this affects the Flashlight when its mouse button is set to M4 or M5. Everything else Helix does goes through the same library calls on both builds.

**Firmware V4.x is not yet confirmed on hardware.** Everything Helix sends through the library (`km.move`, `km.left/right/middle/side1/side2`, `km.buttons`, and the binary baud-change frame at connect) is listed as available on the [MAKCU V4 API page](https://makcu.com/en/api/). Per that page, use **V4.039 or later** with the 3.7 library build: earlier V4 builds reject the baud-change frame. From V4.041 the firmware's default mouse interpolation is AUTO (it adapts 1–64 ms to the interval between injected moves) instead of V3-style immediate sends, which can change recoil timing; it is only adjustable through the binary MAK_API (opcode `0x1F`), not a text command. Test on your hardware after any firmware change.

### Updating Firmware

- MAKCU requires the CH343 USB-to-serial driver on the computer you use for flashing. See the setup page under Documentation below for the download link.
- **Correct COM port:** the COM port for USB 2 should be numbered below 10. A port number of 10 or higher can cause connection issues.
- **Baud rate:** the baud rate is matched to the software you use — see the baud rate section on the MAKCU information page.
- **Both sides flashed:** make sure both the left (device) and right (host) sides are set up and flashed.

#### Documentation
- https://www.makcu.com/en/setup
- https://makcu.com/en/api/ — serial command reference, including the V4 differences
- https://makcu.com/mcp/documentation — MAKCU's MCP server: a read-only, hosted docs lookup (command reference, search, LED troubleshooting; no key needed). The repo's `.mcp.json` registers it as `makcu-docs` for Claude Code; approve it once when prompted.

#### Tools
- https://terminal.spacehuhn.com/
- https://makxd.com/

### Left-click not detected

If the Pattern Recorder stays on *armed* (or recoil never fires), Helix is not receiving button events from the MAKCU. While armed, the card reports the live `getpos` rate, whether the firmware says its button stream is on, and how many non-text bytes (button-stream frames) the device has sent since you armed, with the latest one in hex. Press and release left-click and watch those: a non-zero count means the device is sending something; `button stream OFF` means the firmware refused to enable it. The recorder also asks the firmware for the physical button state (`km.left()`, shown in the card) and uses it as a fallback trigger when the button stream is silent.

The **Button Monitor** card (Tools tab) shows what Helix receives live: each button's state and event count, the stream format, overflows and the latest raw frames in hex. **Generate report** collects everything needed to diagnose a problem into one block of text to send along with your firmware version.

### Script does not play to the end / left-click or right-click misread

Newer MAKCU firmware reports mouse buttons as binary frames (`de ad 03 00 53 …`), which the `makcu` library misreads: a right-click can appear as a left-click and any button press while you hold left-click makes it flicker, restarting the recoil script from step 1. Helix decodes these frames itself (the Button Monitor and the Pattern Recorder card name the format they see). It also re-enables the stream by itself if the firmware reports an overflow.

Every recoil burst logs how far the script got, for example `[Recoil] BURST: 2400ms, 30/30 steps (LMB released)` (`sudo journalctl -u helix -f` under systemd). If the last step never seems to apply, check that line first, then that **X Control** is not 0 (it zeroes all horizontal movement) and that the sensitivity scaling (Recoil → Scaling) is not tiny.

### Button frames arrive but nothing registers

If the Button Monitor shows raw frames (e.g. `6b 6d 2e 10 0d 0a`) yet every event count stays 0, the `makcu` library is dropping them. There are two known causes.

V4 firmware sends each button change as `km.` + one mask byte + CR LF. Some `makcu` builds throw that mask byte away (the patched v3.7 build sees it in the middle of a text line), and stock 2.3.1 loses masks that happen to equal CR or LF. With such a build no click registers at all, so recoil never fires and the toggle button does nothing. Helix now decodes these lines itself, whichever library build is installed; the Button Monitor then reports the stream as `km.+mask text`.

The other cause: the library's button handler prints a line before it fires its callback, and if the terminal Helix was started from has gone away (hung-up SSH session, closed pipe) that print raises, the library swallows the error, and no button event is ever delivered. Helix now handles button bytes itself and makes stdout/stderr unable to raise, so this no longer happens. The report's `lib_mask_calls` shows how many button bytes the library handed over and `lib_error` any error from handling them. For a server you leave running, use the systemd service (`setup-autostart.sh`) rather than a terminal session.

### MAKCU Setup on Arch Linux (CachyOS)

The MAKCU uses an ESP32-S3 with native CDC ACM, so no CH343 driver is needed.

1. Put the MAKCU in flash/normal mode per the docs.
2. Plug it into USB.
3. Check the port:
   ```bash
   ls /dev/ttyACM*
   ```
4. Connect over serial (the baud rate defaults to 115200 unless changed):
   ```bash
   screen /dev/ttyACM0 115200
   ```
   Exit `screen` with `Ctrl+A` then `\`.

Notes:
- The device appears as `ttyACM0` via the built-in `cdc-acm` kernel driver.
- No additional drivers are required on modern Linux kernels.
