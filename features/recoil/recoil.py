from mouse.makcu import makcu_controller
from state import AppState
from menu.games import GAME_BASE_SENSITIVITIES
import time
import random


class recoil:

    @staticmethod
    def jitter(value, max_offset):
        return value + random.uniform(-max_offset, max_offset)

    @staticmethod
    def sens_scalar(state: AppState) -> float:
        scalar_mode = state.get_game_scalar()
        if scalar_mode in GAME_BASE_SENSITIVITIES:
            base = GAME_BASE_SENSITIVITIES[scalar_mode]
            user_sens = state.get_game_sensitivity()
            return base / user_sens if user_sens > 0 else 1.0
        return state.get_recoil_scalar()

    @staticmethod
    def run_recoil(state: AppState):
        shot_count        = 0
        total_y_movement  = 0
        lmb_was_pressed   = False
        last_toggle_state = False
        last_cycle_state  = False
        last_toggle_time  = 0.0
        last_cycle_time   = 0.0
        rand_drift_x      = 0.0
        rand_drift_y      = 0.0
        carry_x           = 0.0
        carry_y           = 0.0
        burst_start       = 0.0
        shot_deadline     = 0.0
        DEBOUNCE = 0.3

        def _log_burst(start: float, why: str, steps: int, total: int) -> None:
            ms = (time.monotonic() - start) * 1000
            if ms > 0:
                print(f"[Recoil] BURST: {ms:.0f}ms, {steps}/{total} steps ({why})")
                state.add_burst(ms)

        def _reset_burst(y_movement: float) -> None:
            if y_movement != 0 and state.get_return_crosshair_enabled():
                makcu_controller.move_mouse_smoothly(
                    0, -y_movement, 20, state.get_return_speed()
                )

        while True:
            try:
                now = time.monotonic()

                # ── Toggle keybind (MAKCU button) ─────────────────────────────────
                toggle_key = state.get_toggle_keybind()
                if toggle_key != "NONE":
                    toggle_pressed = makcu_controller.get_button_state(toggle_key)
                    if toggle_pressed and not last_toggle_state and (now - last_toggle_time) >= DEBOUNCE:
                        state.toggle_recoil()
                        last_toggle_time = now
                    last_toggle_state = toggle_pressed

                # ── Cycle keybind (MAKCU button) ──────────────────────────────────
                cycle_key = state.get_cycle_bind()
                if cycle_key != "NONE":
                    cycle_pressed = makcu_controller.get_button_state(cycle_key)
                    if cycle_pressed and not last_cycle_state and (now - last_cycle_time) >= DEBOUNCE:
                        state.cycle_script()
                        last_cycle_time = now
                    last_cycle_state = cycle_pressed

                # ── Recoil disabled ───────────────────────────────────────────────
                if not state.get_is_enabled():
                    shot_count       = 0
                    total_y_movement = 0
                    lmb_was_pressed  = False
                    time.sleep(0.05)
                    continue

                recoil_pattern = state.get_active_vectors()
                lmb_pressed    = makcu_controller.get_button_state("LMB")

                # ── LMB released — optionally return crosshair ────────────────────
                if not lmb_pressed and lmb_was_pressed and total_y_movement != 0:
                    _log_burst(burst_start, "LMB released", shot_count, len(recoil_pattern))
                    if state.get_return_crosshair_enabled():
                        makcu_controller.move_mouse_smoothly(0, -total_y_movement, 20, state.get_return_speed())
                    total_y_movement = 0
                    shot_count       = 0
                    lmb_was_pressed  = False
                    time.sleep(0.005)
                    continue

                if not lmb_pressed:
                    shot_count       = 0
                    total_y_movement = 0
                    lmb_was_pressed  = False
                    time.sleep(0.005)
                    continue

                # ── LMB just pressed ──────────────────────────────────────────────
                if not lmb_was_pressed:
                    shot_count       = 0
                    total_y_movement = 0
                    rand_drift_x     = 0.0
                    rand_drift_y     = 0.0
                    carry_x          = 0.0
                    carry_y          = 0.0
                    burst_start      = time.monotonic()
                    shot_deadline    = time.perf_counter()
                lmb_was_pressed = True

                # ── Fire recoil ───────────────────────────────────────────────────
                if recoil_pattern:
                    if state.requires_right_button() and not makcu_controller.get_button_state("RMB"):
                        time.sleep(0.02)
                        continue

                    if shot_count >= len(recoil_pattern):
                        if state.get_is_recoil_looped():
                            shot_count = 0
                        else:
                            time.sleep(0.02)
                            continue

                    x, y, delay = recoil_pattern[shot_count]

                    scalar   = recoil.sens_scalar(state)
                    actual_x = x * state.get_x_control() * scalar
                    actual_y = y * state.get_y_control() * scalar

                    if state.get_is_randomisation_enabled():
                        strength = state.get_randomisation_strength()
                        drift_clamp = strength * 2.0
                        # Drift random-walks each burst with decay to keep it bounded.
                        # Decay 0.7 gives faster wander; clamp at 2× strength lets the
                        # spray path deviate noticeably while still staying reasonable.
                        rand_drift_x = rand_drift_x * 0.7 + random.uniform(-strength, strength)
                        rand_drift_y = rand_drift_y * 0.7 + random.uniform(-strength, strength)
                        rand_drift_x = max(-drift_clamp, min(drift_clamp, rand_drift_x))
                        rand_drift_y = max(-drift_clamp, min(drift_clamp, rand_drift_y))
                        actual_x = recoil.jitter(actual_x, strength) + rand_drift_x
                        actual_y = recoil.jitter(actual_y, strength) + rand_drift_y
                        # Per-shot delay jitter: ±10% of the script delay
                        delay = delay * random.uniform(0.9, 1.1)

                    # Each move is sent as whole counts. Carry the fraction to
                    # the next step so a scaled pattern (sensitivity scalar,
                    # X/Y control) lands where it should instead of losing up
                    # to half a count per step.
                    want_x   = actual_x + carry_x
                    want_y   = actual_y + carry_y
                    actual_x = float(round(want_x))
                    actual_y = float(round(want_y))
                    carry_x  = want_x - actual_x
                    carry_y  = want_y - actual_y

                    move_completed = makcu_controller.move_mouse_smoothly(
                        actual_x, actual_y, interrupt_on_lmb_release=True
                    )

                    if move_completed:
                        total_y_movement += actual_y

                    # ── Case 1: move was interrupted — LMB released during move ───
                    if not move_completed:
                        _log_burst(burst_start, "LMB released during a move", shot_count, len(recoil_pattern))
                        _reset_burst(total_y_movement)
                        shot_count       = 0
                        total_y_movement = 0
                        lmb_was_pressed  = False
                        continue

                    # ── Case 2: move completed — wait until absolute shot deadline ─
                    # Advance the deadline by exactly one shot period. Any time the
                    # move consumed beyond its share is recovered in the next shot's
                    # wait — drift does not compound across shots.
                    shot_deadline += delay
                    lmb_released = not makcu_controller.get_button_state("LMB")

                    if not lmb_released:
                        while time.perf_counter() < shot_deadline:
                            if not makcu_controller.get_button_state("LMB"):
                                lmb_released = True
                                break
                            time.sleep(0.001)

                    if lmb_released:
                        _log_burst(burst_start, "LMB released", shot_count + 1, len(recoil_pattern))
                        _reset_burst(total_y_movement)
                        shot_count       = 0
                        total_y_movement = 0
                        lmb_was_pressed  = False
                        continue

                    shot_count += 1
                else:
                    time.sleep(0.02)

            except Exception as e:
                print(f"[Recoil] Unexpected error — thread continues: {e}")
                shot_count       = 0
                total_y_movement = 0
                lmb_was_pressed  = False
                time.sleep(0.1)
