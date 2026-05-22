CATPPUCCIN_MOCHA = {
    "base": "#1e1e2e",
    "mantle": "#181825",
    "crust": "#11111b",
    "text": "#cdd6f4",
    "subtext1": "#bac2de",
    "mauve": "#cba6f7",
    "lavender": "#b4befe",
    "green": "#a6e3a1",
    "teal": "#94e2d5",
    "blue": "#89b4fa",
    "yellow": "#f9e2af",
    "peach": "#fab387",
    "red": "#f38ba8",
    "maroon": "#eba0ac",
}


def live_level_style(level: str) -> str:
    return {
        "ok": CATPPUCCIN_MOCHA["green"],
        "warn": CATPPUCCIN_MOCHA["yellow"],
        "crit": CATPPUCCIN_MOCHA["red"],
        "error": CATPPUCCIN_MOCHA["maroon"],
    }[level]
