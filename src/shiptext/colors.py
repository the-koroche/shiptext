from __future__ import annotations

import random
import re


COLORS = {
    "white": (255, 255, 255),
    "red": (255, 70, 70),
    "green": (80, 230, 110),
    "yellow": (255, 220, 70),
    "blue": (90, 140, 255),
    "magenta": (230, 100, 230),
    "cyan": (70, 220, 230),
    "black": (0, 0, 0),
    "brightblack": (128, 128, 128),
    "brightred": (255, 85, 85),
    "brightgreen": (85, 255, 85),
    "brightyellow": (255, 255, 85),
    "brightblue": (85, 85, 255),
    "brightmagenta": (255, 85, 255),
    "brightcyan": (85, 255, 255),
    "brightwhite": (255, 255, 255),
}
COLORS["gray"] = COLORS["brightblack"]
COLORS["grey"] = COLORS["brightblack"]
BRIGHT_COLORS = tuple(
    COLORS[name]
    for name in (
        "brightblack", "brightred", "brightgreen", "brightyellow",
        "brightblue", "brightmagenta", "brightcyan", "brightwhite",
    )
)


def _ansi256_rgb(index: int) -> tuple[int, int, int]:
    if not 0 <= index <= 255:
        raise ValueError("ANSI 256 color index must be between 0 and 255")
    if index < 16:
        base = (
            (0, 0, 0), (205, 0, 0), (0, 205, 0), (205, 205, 0),
            (0, 0, 238), (205, 0, 205), (0, 205, 205), (229, 229, 229),
            (127, 127, 127), (255, 0, 0), (0, 255, 0), (255, 255, 0),
            (92, 92, 255), (255, 0, 255), (0, 255, 255), (255, 255, 255),
        )
        return base[index]
    if index < 232:
        value = index - 16
        levels = (0, 95, 135, 175, 215, 255)
        return (
            levels[value // 36],
            levels[(value // 6) % 6],
            levels[value % 6],
        )
    gray = 8 + (index - 232) * 10
    return (gray, gray, gray)


def parse_color(value) -> tuple[int, int, int]:
    if isinstance(value, str):
        name = value.lower()
        if name == "random":
            return tuple(random.randint(0, 255) for _ in range(3))
        if name == "randombright":
            return random.choice(BRIGHT_COLORS)
        if name in COLORS:
            return COLORS[name]
        if re.fullmatch(r"#[0-9a-f]{6}", name):
            return tuple(int(name[index:index + 2], 16) for index in (1, 3, 5))
        if re.fullmatch(r"#[0-9a-f]{3}", name):
            return tuple(int(channel * 2, 16) for channel in name[1:])
        rgb_match = re.fullmatch(r"rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)", name)
        if rgb_match:
            channels = tuple(int(channel) for channel in rgb_match.groups())
            if all(0 <= channel <= 255 for channel in channels):
                return channels
            raise ValueError("RGB color channels must be integers from 0 to 255")
        ansi_match = re.fullmatch(r"(?:ansi256|color256)\(\s*(\d{1,3})\s*\)", name)
        if ansi_match:
            return _ansi256_rgb(int(ansi_match.group(1)))
        raise ValueError(f"unsupported color: {value}")
    if isinstance(value, (list, tuple)) and len(value) == 3:
        channels = []
        for channel in value:
            if isinstance(channel, bool) or not isinstance(channel, int) or not 0 <= channel <= 255:
                raise ValueError("RGB color channels must be integers from 0 to 255")
            channels.append(channel)
        return tuple(channels)
    raise ValueError("color must be a color name, hex/RGB string, ANSI 256 value, or RGB array")
