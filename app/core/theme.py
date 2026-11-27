import re

DEFAULT_THEME_HUE = 221


def parse_theme_hue(value: object) -> int:
    if not isinstance(value, str) or re.fullmatch(r"(?:0|[1-9][0-9]{0,2})", value) is None:
        raise ValueError("Invalid theme hue")
    hue = int(value)
    if hue > 360:
        raise ValueError("Invalid theme hue")
    return hue % 360


def stored_theme_hue(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value % 360 if 0 <= value <= 360 else None
    if isinstance(value, str) and re.fullmatch(r"(?:0|[1-9][0-9]{0,2})", value):
        hue = int(value)
        return hue % 360 if hue <= 360 else None
    return None
