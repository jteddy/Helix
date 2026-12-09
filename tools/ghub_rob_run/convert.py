"""Convert the Rob-Run G HUB Lua recoil script into Helix profiles.

Usage (from the repo root):
    python tools/ghub_rob_run/convert.py saved_scripts/Rob-Run [--sens 0.45]

Writes one <weapon>.json per preset in presets.py into the given folder,
overwriting files of the same name. The folder name becomes the "game" field.
--sens is the in-game sensitivity the counts are computed for. Keep the
default (0.45, the sensitivity configured in the Lua script, so the numbers
match it): each profile records it as its
"sensitivity", and Helix scales every row by recorded / your sensitivity
(entered next to the loaded script), the same 1/sensitivity relation the Lua
uses. Use your ADS sensitivity: the script only runs while aiming.
The Lua's offsets are camera angles, so no other sensitivity is baked in.

Port of the Lua's recoil model (stepModel + runPlayback) to Helix rows.

Runs the Lua's own simulation (5 ms ticks, f32 arithmetic, SHOT_COUNT="magazine",
SHOW_RECOVERY=false, OUTPUT_DIRECTION=-1, --sens) and records the
cumulative rounded mouse output. Rows are cut at every shot; when the game's
between-shot decay starts before the next shot (semi-autos), the decay phase is
cut into ~50 ms rows so Helix's 50 ms smoothed move tracks it.
"""
import json, math, os, struct, sys
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from presets import PRESETS, EXPECTED_OFFSETS, A as ATTACK
from state import format_script_json  # Helix's script file layout

POINTER_SCALE = 0.0017999999690800905
EPS = 1.401298464324817e-45
SENS = 0.45   # the Lua script's own AIM_SENSITIVITY; the Rob-Run folder's Recorded at
PLACES = 3    # rows keep fractions; Helix carries the remainder between steps
STEP = 5


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]

def clamp01(x):
    return max(0.0, min(1.0, x))

def lerp32(a, b, t):
    return f32(a + f32(f32(b - a) * clamp01(t)))

def smooth32(u):
    u = clamp01(u)
    neg = f32(f32(f32(u * -2.0) * u) * u)
    pos = f32(f32(u * 3.0) * u)
    s = f32(neg + pos)
    return clamp01(f32(f32(f32(1.0 - s) * 0.0) + s))


def step_model(s, p, t_ms, d_ms, has_shot):
    now, dt = f32(t_ms / 1000.0), f32(d_ms / 1000.0)
    ox, oy = s["cx"], s["cy"]
    if has_shot:
        if s["attacking"] and f32(now - s["as"]) >= p["attack"]:
            s["cx"], s["cy"] = s["tx"], s["ty"]
        off = p["offsets"][s["shots"] % len(p["offsets"])]
        s["dd"] = f32(now + p["decay_delay"])
        if s["shots"] == 0:
            s["tx"], s["ty"] = s["cx"], s["cy"]
        s["ax"], s["ay"] = s["cx"], s["cy"]
        s["as"] = now
        s["tx"], s["ty"] = f32(s["tx"] + off[0]), f32(s["ty"] + off[1])
        s["attacking"] = True
        s["shots"] += 1
    decay_started = False
    if not s["attacking"] and now >= s["dd"]:
        if (s["tx"], s["ty"]) != (0.0, 0.0):
            decay_started = True
        s["tx"] = s["ty"] = s["ax"] = s["ay"] = s["as"] = 0.0
    if s["attacking"]:
        u = 1.0 if p["attack"] <= 0 else clamp01(f32(f32(now - s["as"]) / p["attack"]))
        if u >= 1.0:
            s["cx"], s["cy"], s["attacking"] = s["tx"], s["ty"], False
        else:
            t = smooth32(u)
            s["cx"], s["cy"] = lerp32(s["ax"], s["tx"], t), lerp32(s["ay"], s["ty"], t)
    else:
        t = clamp01(f32(dt * p["decay_speed"]))
        s["cx"], s["cy"] = lerp32(s["cx"], s["tx"], t), lerp32(s["cy"], s["ty"], t)
    dx, dy = f32(s["cx"] - ox), f32(s["cy"] - oy)
    if f32(f32(dx * dx) + f32(dy * dy)) <= EPS:
        return 0.0, 0.0, decay_started
    return dx, dy, decay_started


def rnd(x):
    return math.floor(x + 0.5) if x >= 0 else math.ceil(x - 0.5)


def simulate(p):
    s = dict(cx=0.0, cy=0.0, tx=0.0, ty=0.0, ax=0.0, ay=0.0, **{"as": 0.0}, dd=0.0,
             attacking=False, shots=0)
    count = p["magazine"]
    upr = -1.0 / (POINTER_SCALE * lerp32(f32(SENS), f32(SENS), f32(1.0)))
    wx = wy = 0.0
    cum = {}          # tick -> rounded cumulative output after that tick
    cuts = []         # (tick, kind)
    tick = 0
    while True:
        has_shot = s["shots"] < count and tick == s["shots"] * p["cooldown"]
        dx, dy, decay = step_model(s, p, tick, STEP, has_shot)
        if has_shot:
            cuts.append((tick, "shot"))
        if decay:
            cuts.append((tick, "decay"))
        wx += dx * upr
        wy += dy * upr
        cum[tick] = (round(wx, PLACES), round(wy, PLACES))
        if s["shots"] == count and not s["attacking"]:
            return cum, cuts, tick
        tick += STEP


def to_rows(p):
    cum, cuts, end = simulate(p)
    bounds = []
    for i, (t, kind) in enumerate(cuts):
        nxt = cuts[i + 1][0] if i + 1 < len(cuts) else end + STEP
        if kind == "decay":
            # split decay into ~50 ms pieces
            b = t
            while nxt - b >= 100:
                bounds.append(b); b += 50
            bounds.append(b)
        else:
            bounds.append(t)
    bounds.append(end + STEP)
    rows = []
    prev = (0, 0)
    for i in range(len(bounds) - 1):
        a, b = bounds[i], bounds[i + 1]
        last_tick = b - STEP
        cur = cum[last_tick]
        delay = b - a
        if i == len(bounds) - 2:
            delay = p["cooldown"]
        rows.append([round(cur[0] - prev[0], PLACES), round(cur[1] - prev[1], PLACES), delay])
        prev = cur
    return rows, cum[end]


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    summary = []
    for lid, name, cd, mag, auto, dd, ds, offs in PRESETS:
        assert len(offs) == EXPECTED_OFFSETS[lid], (lid, len(offs))
        p = dict(cooldown=cd, magazine=mag, attack=ATTACK, decay_delay=dd,
                 decay_speed=ds, offsets=offs)
        rows, total = to_rows(p)
        sx = sum(r[0] for r in rows); sy = sum(r[1] for r in rows)
        assert abs(sx - total[0]) < 1e-6 and abs(sy - total[1]) < 1e-6, (lid, sx, sy, total)
        payload = {"version": 2, "game": os.path.basename(os.path.normpath(out_dir)),
                   "author": f"G HUB Lua {lid}", "sensitivity": SENS,
                   "steps": [[x, y, d] for x, y, d in rows]}
        with open(os.path.join(out_dir, f"{name}.json"), "w") as f:
            f.write(format_script_json(payload))
        summary.append((name, cd, mag, auto, len(rows), total, rows[:3]))
    for s in summary:
        print(f"{s[0]:15} {s[1]:4}ms mag={s[2]:3} auto={str(s[3]):5} rows={s[4]:3} total={s[5]} first={s[6]}")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="G HUB Lua (Rob-Run) -> Helix profiles")
    ap.add_argument("out_dir", help="output folder, e.g. saved_scripts/Rob-Run")
    ap.add_argument("--sens", type=float, default=SENS,
                    help="in-game sensitivity to compute counts for (default 0.45)")
    a = ap.parse_args()
    if a.sens <= 0:
        ap.error("--sens must be > 0")
    SENS = a.sens
    main(a.out_dir)
