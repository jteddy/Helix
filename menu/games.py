# Built-in "Recorded at" per game folder (saved_scripts/<folder>): the in-game
# sensitivity every script in that folder was recorded at ("CS2" also covers
# the built-in patterns). Users set or change it under saved_scripts/<game>/
# in the Scripts panel; that is stored in config.json (settings.recorded_defaults).
DEFAULT_RECORDED_SENSITIVITY = {
    "CS2":     1.25,  # the built-in CS2 patterns were made at 1.25
    "Rob-Run": 0.45,  # the Lua script's AIM_SENSITIVITY; the generated profiles use it
}
