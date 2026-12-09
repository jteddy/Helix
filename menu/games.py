MANUAL = "Manual"

GAME_BASE_SENSITIVITIES = {
    "Arena Breakout Infinite": 1.0,
    "CS2":                     1.25,
    "Gray Zone Warfare":       1.0,
    "Hunt: Showdown":          1.0,
    "Marathon":                1.0,
    "Marvel Rivals":           1.0,
    "PUBG: Battlegrounds":     1.0,
    "Rob-Run":                 0.37,  # game default; saved_scripts/Rob-Run is generated at this
    "Valorant":                1.0,
}

ALL_GAMES = sorted(GAME_BASE_SENSITIVITIES.keys()) + [MANUAL]
