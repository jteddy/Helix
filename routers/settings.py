from typing import Dict, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from shared import state, save_async

router = APIRouter(prefix="/api/settings", tags=["settings"])


class SettingsUpdate(BaseModel):
    game_scalar:        Optional[str]   = None  # legacy: stored, not used for scaling
    game_sensitivity:   Optional[float] = None  # legacy: stored, not used for scaling
    theme:              Optional[str]   = None
    # {game folder: value}; merged in, null or <= 0 removes the entry.
    game_sensitivities: Optional[Dict[str, Optional[float]]] = None  # your in-game sensitivity
    recorded_defaults:  Optional[Dict[str, Optional[float]]] = None  # for scripts without one


@router.post("")
async def update_settings(u: SettingsUpdate):
    with state._lock:
        if u.game_scalar      is not None: state.game_scalar      = u.game_scalar
        if u.game_sensitivity is not None: state.game_sensitivity = u.game_sensitivity
        if u.theme            is not None: state.theme            = u.theme
    if u.game_sensitivities is not None: state.set_game_sensitivities("current", u.game_sensitivities)
    if u.recorded_defaults  is not None: state.set_game_sensitivities("recorded", u.recorded_defaults)
    await save_async()
    return {"ok": True, "sensitivity": state.get_sensitivity_info()}
