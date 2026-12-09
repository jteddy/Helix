"""
AppState — single source of truth for all runtime settings.
Replaces the tkinter RecoilMenu / FlashlightMenu / SettingsMenu classes.
Thread-safe: all loops and the HTTP layer share this one object.
"""
import json
import math
import os
import pathlib
import random
import re
import threading
from typing import Dict, List, Optional, Tuple

from menu.games import DEFAULT_RECORDED_SENSITIVITY

# "# sensitivity: 0.40" among a .txt script's opening comment lines.
_TXT_SENS_RE = re.compile(r"^#\s*sensitivity\s*:\s*(\S+)\s*$", re.IGNORECASE)


def valid_sensitivity(v) -> Optional[float]:
    """A usable sensitivity (finite, > 0) as float, else None ("not set")."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) and f > 0 else None


def fmt_num(v) -> str:
    """Whole numbers without a trailing .0 (4.0 -> "4", -0.0 -> "0"); others as-is."""
    v = float(v)
    return str(int(v)) if v.is_integer() else repr(v)


def format_script_json(payload: dict) -> str:
    """Script JSON with one step per line and no needless decimals:

        {
          "version": 2,
          ...
          "steps": [
            [0, 20, 90],
            [-1.5, 19.7, 90]
          ]
        }
    """
    head = [f"  {json.dumps(k)}: {json.dumps(v)}," for k, v in payload.items() if k != "steps"]
    rows = []
    for step in payload.get("steps", []):
        try:
            vals = [float(x) for x in step[:3]]
        except (TypeError, ValueError, IndexError):
            continue
        if len(vals) == 3 and all(math.isfinite(x) for x in vals):
            rows.append("    [" + ", ".join(fmt_num(x) for x in vals) + "]")
    body = ",\n".join(rows)
    return "{\n" + "\n".join(head) + '\n  "steps": [\n' + body + ("\n" if rows else "") + "  ]\n}\n"


def txt_sensitivity(text: str) -> Optional[float]:
    """The "# sensitivity: X" value from a .txt script's opening comments."""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if not line.startswith("#"):
            break
        m = _TXT_SENS_RE.match(line)
        if m:
            return valid_sensitivity(m.group(1))
    return None


def strip_txt_sensitivity(text: str) -> str:
    """Remove "# sensitivity:" lines from a .txt script's opening comments."""
    out, in_head = [], True
    for line in text.splitlines():
        st = line.strip()
        if in_head and st and not st.startswith("#"):
            in_head = False
        if in_head and _TXT_SENS_RE.match(st):
            continue
        out.append(line)
    return "\n".join(out)


class AppState:
    def __init__(self):
        self._lock = threading.RLock()

        # ── Recoil ────────────────────────────────────────────────────────────
        self.recoil_enabled = False
        self.toggle_keybind = "NONE"
        self.cycle_keybind = "NONE"
        self.require_aim = False
        self.loop_recoil = False
        self.randomisation = False
        self.return_crosshair = False
        self.randomisation_strength: float = 0.5
        # Fixed at 1.0. Scaling now comes from sensitivities (recorded ÷ yours);
        # the field stays in the API and config for older clients only.
        self.recoil_scalar: float = 1.0
        self.x_control: float = 1.0
        self.y_control: float = 1.0
        self.return_speed: float = 0.5
        self.scripts_dir: str = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "saved_scripts"
        )
        self.loaded_script: str = "NONE"
        self.script_sensitivity: Optional[float] = None  # from the loaded script; None = not set
        self.vectors: List[Tuple[float, float, float]] = []
        self.burst_history: List[float] = []

        # ── Flashlight ────────────────────────────────────────────────────────
        self.flashlight_enabled = False
        self.flashlight_keybind = "NONE"
        self.flashlight_key = "NONE"      # keyboard key name (mouse/keys.py), pressed too
        self.hold_threshold_ms: float = 50.0
        self.cooldown_ms: float = 800.0
        self.pre_fire_min_ms: float = 50.0
        self.pre_fire_max_ms: float = 180.0

        # ── Hold Breath ───────────────────────────────────────────────────────
        self.hb_enabled = False
        self.hb_trigger = "RMB"             # aim button: RMB | MMB | M4 | M5
        self.hb_ads_mode = "hold"           # hold | toggle (how the game aims)
        self.hb_breath_mode = "hold"        # hold | toggle (how the game's hold breath works)
        self.hb_key = "NONE"                # key name from mouse/keys.py, or NONE
        self.hb_tap_on_release = False      # toggle breath: tap again when aiming ends
        self.hb_delay_ms: float = 0.0       # wait after aiming starts (scope-in)
        self.hb_max_hold_ms: float = 0.0    # stop after this long; 0 = no limit

        # ── Settings ──────────────────────────────────────────────────────────
        # Legacy (game preset scaling, replaced by the sensitivities below).
        # Still stored and accepted, never used for scaling.
        self.game_scalar: str = "Manual"
        self.game_sensitivity: float = 1.0
        # Your current in-game sensitivity, per script game folder ("" = root).
        self.game_sensitivities: Dict[str, float] = {}
        # Recorded sensitivity per game folder: every script in the folder is
        # taken as recorded at it (also the CS2 built-ins, under "CS2").
        # Named recorded_defaults for the API; a script's own value is ignored.
        self.recorded_defaults: Dict[str, float] = dict(DEFAULT_RECORDED_SENSITIVITY)
        self.theme: str = "Default"

        # ── CS2 built-in weapon override ──────────────────────────────────────
        # "none" means use the loaded script; any other value is a key from
        # features.cs2.weapon_data.CS2_WEAPONS (e.g. "ak47", "m4a1s").
        self.cs2_weapon: str = "none"

    # ── Recoil interface (matches original RecoilMenu method names) ───────────

    def get_is_enabled(self) -> bool:
        with self._lock:
            return self.recoil_enabled

    def toggle_recoil(self):
        with self._lock:
            self.recoil_enabled = not self.recoil_enabled

    def toggle_flashlight(self):
        with self._lock:
            self.flashlight_enabled = not self.flashlight_enabled

    def get_toggle_keybind(self) -> str:
        with self._lock:
            return self.toggle_keybind

    def get_cycle_bind(self) -> str:
        with self._lock:
            return self.cycle_keybind

    def requires_right_button(self) -> bool:
        with self._lock:
            return self.require_aim

    def get_is_recoil_looped(self) -> bool:
        with self._lock:
            return self.loop_recoil

    def get_is_randomisation_enabled(self) -> bool:
        with self._lock:
            return self.randomisation

    def get_randomisation_strength(self) -> float:
        with self._lock:
            return self.randomisation_strength

    def get_recoil_scalar(self) -> float:
        # Legacy; always 1.0. Use get_sensitivity_multiplier().
        return 1.0

    def get_sensitivity_info(self) -> dict:
        """How the active pattern is scaled for sensitivity.

        game: script folder the values belong to ("" = root, None = nothing loaded)
        recorded / recorded_source: the folder's recorded sensitivity and where
            it came from ("game", or "built-in" for the CS2 built-ins), or None
            if the folder has none. A sensitivity stored in the script file is
            not used (one recorded sensitivity per game, the user's decision).
        current: your in-game sensitivity for that game, or None if not set
        multiplier: recorded / current, or 1.0 when either is missing
        """
        with self._lock:
            weapon = self.cs2_weapon
            builtin = False
            if weapon and weapon != "none":
                from features.cs2.weapon_data import CS2_WEAPONS
                builtin = weapon in CS2_WEAPONS
            if builtin:
                game = "CS2"
            else:
                loaded = self.loaded_script
                if not loaded or loaded == "NONE":
                    game = None
                else:
                    game = loaded.rsplit("/", 1)[0] if "/" in loaded else ""
            recorded = self.recorded_defaults.get(game) if game is not None else None
            source = None if recorded is None else ("built-in" if builtin else "game")
            current = self.game_sensitivities.get(game) if game is not None else None
            mult = recorded / current if recorded and current else 1.0
            return {"game": game, "recorded": recorded, "recorded_source": source,
                    "current": current, "multiplier": mult}

    def get_sensitivity_multiplier(self) -> float:
        return self.get_sensitivity_info()["multiplier"]

    def set_game_sensitivities(self, field: str, updates: Dict[str, Optional[float]]):
        """Merge {game: value} into game_sensitivities or recorded_defaults;
        a missing/invalid value removes the entry."""
        with self._lock:
            target = self.game_sensitivities if field == "current" else self.recorded_defaults
            for game, v in updates.items():
                f = valid_sensitivity(v)
                if f is None:
                    target.pop(game, None)
                else:
                    target[game] = f

    def get_x_control(self) -> float:
        with self._lock:
            return self.x_control

    def get_y_control(self) -> float:
        with self._lock:
            return self.y_control

    def get_return_crosshair_enabled(self) -> bool:
        with self._lock:
            return self.return_crosshair

    def get_return_speed(self) -> float:
        with self._lock:
            return self.return_speed

    def get_vectors(self) -> List[Tuple[float, float, float]]:
        """Return a thread-safe snapshot of the current recoil vector list.
        The recoil loop should call this instead of reading self.vectors directly,
        so a concurrent script load can never mutate the list mid-spray."""
        with self._lock:
            return list(self.vectors)

    def get_active_vectors(self) -> List[Tuple[float, float, float]]:
        """Return the active recoil pattern.
        If a CS2 built-in weapon is selected it takes priority over the loaded
        script; otherwise falls back to the parsed script vectors."""
        with self._lock:
            weapon = self.cs2_weapon
        if weapon and weapon != "none":
            from features.cs2.weapon_data import CS2_WEAPONS
            pattern = CS2_WEAPONS.get(weapon)
            if pattern:
                return list(pattern)
        with self._lock:
            return list(self.vectors)

    # ── CS2 weapon ────────────────────────────────────────────────────────────

    def get_cs2_weapon(self) -> str:
        with self._lock:
            return self.cs2_weapon

    def set_cs2_weapon(self, weapon: str):
        from features.cs2.weapon_data import CS2_WEAPONS
        if weapon != "none" and weapon not in CS2_WEAPONS:
            raise ValueError(f"Unknown CS2 weapon: {weapon!r}")
        with self._lock:
            self.cs2_weapon = weapon

    # ── Burst history (runtime-only, not persisted) ─────────────────────────

    def add_burst(self, duration_ms: float):
        with self._lock:
            self.burst_history.append(round(duration_ms))
            if len(self.burst_history) > 5:
                self.burst_history = self.burst_history[-5:]

    def get_burst_history(self) -> List[float]:
        with self._lock:
            return list(self.burst_history)

    # ── Settings interface ────────────────────────────────────────────────────

    def get_game_scalar(self) -> str:
        with self._lock:
            return self.game_scalar

    def get_game_sensitivity(self) -> float:
        with self._lock:
            return self.game_sensitivity

    # ── Flashlight interface ──────────────────────────────────────────────────

    def get_is_flashlight_enabled(self) -> bool:
        with self._lock:
            return self.flashlight_enabled

    def get_flashlight_keybind(self) -> str:
        with self._lock:
            return self.flashlight_keybind

    def get_flashlight_key(self) -> str:
        with self._lock:
            return self.flashlight_key

    def get_hold_threshold(self) -> float:
        with self._lock:
            return max(0.0, self.hold_threshold_ms) / 1000.0

    def get_cooldown_seconds(self) -> float:
        with self._lock:
            return max(0.0, self.cooldown_ms) / 1000.0

    def get_pre_fire_delay(self) -> float:
        with self._lock:
            lo = max(0.0, self.pre_fire_min_ms)
            hi = max(0.0, self.pre_fire_max_ms)
            if lo > hi:
                lo, hi = hi, lo
            return random.uniform(lo, hi) / 1000.0

    # ── Hold Breath interface ─────────────────────────────────────────────────

    def toggle_hold_breath(self):
        with self._lock:
            self.hb_enabled = not self.hb_enabled

    def get_hold_breath(self) -> dict:
        with self._lock:
            return self._hold_breath_dict()

    def _hold_breath_dict(self) -> dict:
        # Caller holds self._lock.
        return {
            "enabled": self.hb_enabled,
            "trigger": self.hb_trigger,
            "ads_mode": self.hb_ads_mode,
            "breath_mode": self.hb_breath_mode,
            "key": self.hb_key,
            "tap_on_release": self.hb_tap_on_release,
            "delay_ms": self.hb_delay_ms,
            "max_hold_ms": self.hb_max_hold_ms,
        }

    # ── Script management ─────────────────────────────────────────────────────

    def list_games(self) -> List[str]:
        with self._lock:
            if not os.path.isdir(self.scripts_dir):
                return []
            return sorted(d for d in os.listdir(self.scripts_dir)
                          if os.path.isdir(os.path.join(self.scripts_dir, d)))

    def list_scripts(self, game: Optional[str] = None) -> List[str]:
        with self._lock:
            base = pathlib.Path(self.scripts_dir).resolve()
            if game:
                folder = (base / game).resolve()
                if not str(folder).startswith(str(base) + os.sep):
                    return []
            else:
                folder = base
            if not folder.is_dir():
                return []
            json_names = {f[:-5] for f in os.listdir(str(folder)) if f.endswith(".json")}
            txt_names = {f[:-4] for f in os.listdir(str(folder)) if f.endswith(".txt")}
            return sorted(json_names | txt_names)

    def _resolve_path(self, name: str, game: Optional[str] = None, ext: str = ".json") -> str:
        """Return the absolute path for a script file.

        Validates that the resolved path stays within scripts_dir to
        prevent path traversal attacks via crafted game/name URL parameters.
        """
        base = pathlib.Path(self.scripts_dir).resolve()
        if game:
            target = (base / game / f"{name}{ext}").resolve()
        else:
            target = (base / f"{name}{ext}").resolve()

        if not str(target).startswith(str(base) + os.sep) and str(target) != str(base):
            raise ValueError(f"Path traversal attempt blocked: {target}")

        return str(target)

    def load_script(self, name: str, game: Optional[str] = None) -> bool:
        try:
            json_path = self._resolve_path(name, game, ext=".json")
            txt_path = self._resolve_path(name, game, ext=".txt")
        except ValueError:
            return False

        if os.path.exists(json_path):
            with open(json_path, "r") as f:
                data = json.load(f)
            sensitivity = valid_sensitivity(data.get("sensitivity"))
            vectors = self._parse_vectors_json(data.get("steps", []))
        elif os.path.exists(txt_path):
            with open(txt_path, "r") as f:
                text = f.read()
            sensitivity = txt_sensitivity(text)
            vectors = self._parse_vectors(text)
        else:
            return False

        with self._lock:
            self.loaded_script = f"{game}/{name}" if game else name
            self.script_sensitivity = sensitivity
            self.vectors = vectors
        return True

    def save_script(self, name: str, content: str, game: Optional[str] = None,
                    sensitivity: Optional[float] = None) -> bool:
        try:
            path = self._resolve_path(name, game, ext=".json")
        except ValueError:
            return False
        steps = []
        for line in content.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                x, y, d = map(str.strip, line.split(","))
                steps.append([float(x), float(y), float(d)])
            except Exception:
                pass
        author = ""
        if os.path.exists(path):  # re-saving keeps the file's author
            try:
                with open(path) as f:
                    author = str(json.load(f).get("author") or "")
            except Exception:
                pass
        payload = {
            "version": 2,
            "game": game or "",
            "author": author,
            "sensitivity": valid_sensitivity(sensitivity),
            "steps": steps,
        }
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(format_script_json(payload))
        return True

    def set_script_sensitivity(self, name: str, game: Optional[str],
                               sensitivity: Optional[float]) -> bool:
        """Set (or clear, with None) the recorded sensitivity stored in a script
        file without touching its steps. .json becomes version 2; .txt gets a
        "# sensitivity: X" first line."""
        try:
            json_path = self._resolve_path(name, game, ext=".json")
            txt_path = self._resolve_path(name, game, ext=".txt")
        except ValueError:
            return False
        value = valid_sensitivity(sensitivity)
        if os.path.exists(json_path):
            with open(json_path) as f:
                data = json.load(f)
            data["version"] = 2
            data["sensitivity"] = value
            data.setdefault("game", game or "")
            data.setdefault("author", "")
            order = ["version", "game", "author", "sensitivity"]
            payload = {k: data[k] for k in order}
            payload.update({k: v for k, v in data.items() if k not in order and k != "steps"})
            payload["steps"] = data.get("steps", [])
            with open(json_path, "w") as f:
                f.write(format_script_json(payload))
        elif os.path.exists(txt_path):
            with open(txt_path) as f:
                text = strip_txt_sensitivity(f.read())
            if value is not None:
                text = f"# sensitivity: {fmt_num(value)}\n" + text
            with open(txt_path, "w") as f:
                f.write(text if text.endswith("\n") else text + "\n")
        else:
            return False
        full = f"{game}/{name}" if game else name
        with self._lock:
            if self.loaded_script == full:
                self.script_sensitivity = value
        return True

    def delete_script(self, name: str, game: Optional[str] = None) -> bool:
        try:
            json_path = self._resolve_path(name, game, ext=".json")
            txt_path = self._resolve_path(name, game, ext=".txt")
        except ValueError:
            return False
        deleted = False
        for path in (json_path, txt_path):
            if os.path.exists(path):
                os.remove(path)
                deleted = True
        if deleted and game:
            folder = os.path.join(self.scripts_dir, game)
            try:
                if not os.listdir(folder):
                    os.rmdir(folder)
            except Exception:
                pass
        return deleted

    def cycle_script(self):
        with self._lock:
            # Determine which game folder the current script belongs to
            current_game = None
            if self.loaded_script and "/" in self.loaded_script:
                current_game = self.loaded_script.rsplit("/", 1)[0]

            # Only cycle within that game's scripts (or root if no game)
            scripts = self.list_scripts(current_game)
            if not scripts:
                return

            # Strip game prefix to get just the script name for comparison
            current_name = self.loaded_script
            if current_game and current_name.startswith(current_game + "/"):
                current_name = current_name[len(current_game) + 1:]

            # Find current script and advance to next
            try:
                current_idx = scripts.index(current_name)
                idx = (current_idx + 1) % len(scripts)
            except ValueError:
                idx = 0
            name = scripts[idx]
        self.load_script(name, current_game)

    @staticmethod
    def _parse_vectors_json(steps: list) -> List[Tuple[float, float, float]]:
        out = []
        for item in steps:
            try:
                x, y, d = float(item[0]), float(item[1]), float(item[2])
                out.append((x, y, d / 1000))
            except Exception:
                pass
        return out

    @staticmethod
    def _parse_vectors(text: str) -> List[Tuple[float, float, float]]:
        out = []
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                x, y, d = map(str.strip, line.split(","))
                out.append((float(x), float(y), float(d) / 1000))
            except Exception:
                pass
        return out

    # ── Serialisation ─────────────────────────────────────────────────────────

    def to_dict(self) -> dict:
        with self._lock:
            return {
                "recoil": {
                    "enabled": self.recoil_enabled,
                    "toggle_keybind": self.toggle_keybind,
                    "cycle_keybind": self.cycle_keybind,
                    "require_aim": self.require_aim,
                    "loop_recoil": self.loop_recoil,
                    "randomisation": self.randomisation,
                    "return_crosshair": self.return_crosshair,
                    "randomisation_strength": self.randomisation_strength,
                    "recoil_scalar": 1.0,
                    "x_control": self.x_control,
                    "y_control": self.y_control,
                    "return_speed": self.return_speed,
                    "scripts_dir": self.scripts_dir,
                    "loaded_script": self.loaded_script,
                    # Legacy number for older clients (1.0 when the script has none);
                    # see get_sensitivity_info() for the real values.
                    "script_sensitivity": self.script_sensitivity if self.script_sensitivity is not None else 1.0,
                },
                "flashlight": {
                    "enabled": self.flashlight_enabled,
                    "keybind": self.flashlight_keybind,
                    "key": self.flashlight_key,
                    "hold_threshold_ms": self.hold_threshold_ms,
                    "cooldown_ms": self.cooldown_ms,
                    "pre_fire_min_ms": self.pre_fire_min_ms,
                    "pre_fire_max_ms": self.pre_fire_max_ms,
                },
                "hold_breath": self._hold_breath_dict(),
                "settings": {
                    "game_scalar": self.game_scalar,
                    "game_sensitivity": self.game_sensitivity,
                    "game_sensitivities": dict(self.game_sensitivities),
                    "recorded_defaults": dict(self.recorded_defaults),
                    "theme": self.theme,
                    "cs2_weapon": self.cs2_weapon,
                },
            }

    def from_dict(self, data: dict):
        r = data.get("recoil", {})
        with self._lock:
            self.recoil_enabled         = r.get("enabled", False)
            self.toggle_keybind         = r.get("toggle_keybind", "NONE")
            self.cycle_keybind          = r.get("cycle_keybind", "NONE")
            self.require_aim            = r.get("require_aim", False)
            self.loop_recoil            = r.get("loop_recoil", False)
            self.randomisation          = r.get("randomisation", False)
            self.return_crosshair       = r.get("return_crosshair", False)
            self.randomisation_strength = float(r.get("randomisation_strength", 0.5))
            self.recoil_scalar          = 1.0  # legacy; old configs' values are dropped
            self.x_control              = float(r.get("x_control", 1.0))
            self.y_control              = float(r.get("y_control", 1.0))
            self.return_speed           = float(r.get("return_speed", 0.5))
            if "scripts_dir" in r and os.path.isdir(r["scripts_dir"]):
                self.scripts_dir = r["scripts_dir"]

        # Correctly split "game/name" before calling load_script
        loaded = r.get("loaded_script", "NONE")
        # Never auto-reload the workshop spread script on startup —
        # it is a temporary tool script and should not run as recoil compensation
        if loaded != "NONE" and loaded != "workshop_spread" and not loaded.endswith("/workshop_spread"):
            if "/" in loaded:
                game, name = loaded.split("/", 1)
                self.load_script(name, game)
            else:
                self.load_script(loaded)

        with self._lock:
            fl = data.get("flashlight", {})
            self.flashlight_enabled = fl.get("enabled", False)
            self.flashlight_keybind = fl.get("keybind", "NONE")
            self.flashlight_key     = fl.get("key", "NONE")
            self.hold_threshold_ms  = float(fl.get("hold_threshold_ms", 50.0))
            self.cooldown_ms        = float(fl.get("cooldown_ms", 500.0))
            self.pre_fire_min_ms    = float(fl.get("pre_fire_min_ms", 15.0))
            self.pre_fire_max_ms    = float(fl.get("pre_fire_max_ms", 15.0))

            hb = data.get("hold_breath", {})
            self.hb_enabled        = bool(hb.get("enabled", False))
            self.hb_trigger        = hb.get("trigger", "RMB")
            self.hb_ads_mode       = hb.get("ads_mode", "hold")
            self.hb_breath_mode    = hb.get("breath_mode", "hold")
            self.hb_key            = hb.get("key", "NONE")
            self.hb_tap_on_release = bool(hb.get("tap_on_release", False))
            self.hb_delay_ms       = float(hb.get("delay_ms", 0.0))
            self.hb_max_hold_ms    = float(hb.get("max_hold_ms", 0.0))

            s = data.get("settings", {})
            self.game_scalar      = s.get("game_scalar", "Manual")
            self.game_sensitivity = float(s.get("game_sensitivity", 1.0))
            self.game_sensitivities = {}
            for g, v in (s.get("game_sensitivities") or {}).items():
                f = valid_sensitivity(v)
                if f is not None:
                    self.game_sensitivities[str(g)] = f
            self.recorded_defaults = dict(DEFAULT_RECORDED_SENSITIVITY)
            if "recorded_defaults" in s:
                # The saved table is the whole table (user removals stick).
                self.recorded_defaults = {}
                for g, v in (s.get("recorded_defaults") or {}).items():
                    f = valid_sensitivity(v)
                    if f is not None:
                        self.recorded_defaults[str(g)] = f
            self.theme            = s.get("theme", "Default")
            self.cs2_weapon       = s.get("cs2_weapon", "none")
