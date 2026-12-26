from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib


@dataclass
class Config:
    fps: int = 60
    spawnrate: float = 10.0
    lifetime: float = 2.5
    lifetime_random: float = 0.5
    direction: str = "right"
    color: str = "white"
    easing: str = "cubic"
    easing_type: str = "inout"
    fade_in: float = 0.15
    fade_out: float = 0.15
    brightness_type: str = "distance"
    brightness_min: float = 0.2
    brightness_max: float = 1.0
    info: bool = False
    socket: str = ""

    def validate(self) -> None:
        if not isinstance(self.easing, str) or not isinstance(self.easing_type, str):
            raise ValueError("easing and easing_type must be strings")
        if not isinstance(self.brightness_type, str):
            raise ValueError("brightness_type must be a string")
        self.easing = {"exp": "exponential", "sin": "sine"}.get(self.easing.lower(), self.easing.lower())
        self.easing_type = self.easing_type.lower().replace("-", "")
        self.brightness_type = self.brightness_type.lower()

        if not 1 <= self.fps <= 240:
            raise ValueError("fps must be between 1 and 240")
        if self.spawnrate < 0:
            raise ValueError("spawnrate cannot be negative")
        if self.lifetime <= 0:
            raise ValueError("lifetime must be greater than zero")
        if self.lifetime_random < 0:
            raise ValueError("lifetime_random cannot be negative")
        if self.direction not in {"left", "right", "both"}:
            raise ValueError("direction must be left, right, or both")
        if self.color not in {
            "white", "red", "green", "yellow", "blue", "magenta", "cyan",
            "random", "randombright",
        }:
            raise ValueError("unsupported color")
        if self.easing not in {"linear", "quad", "cubic", "exponential", "sine"}:
            raise ValueError("easing must be linear, quad, cubic, exponential, or sine")
        if self.easing_type not in {"in", "out", "inout"}:
            raise ValueError("easing_type must be in, out, or inout")
        if not 0.0 <= self.fade_in <= 1.0:
            raise ValueError("fade_in must be between 0 and 1")
        if not 0.0 <= self.fade_out <= 1.0:
            raise ValueError("fade_out must be between 0 and 1")
        if self.brightness_type not in {"distance", "random"}:
            raise ValueError("brightness_type must be distance or random")
        if not 0.0 <= self.brightness_min <= 1.0:
            raise ValueError("brightness_min must be between 0 and 1")
        if not 0.0 <= self.brightness_max <= 1.0:
            raise ValueError("brightness_max must be between 0 and 1")
        if self.brightness_min > self.brightness_max:
            raise ValueError("brightness_min cannot exceed brightness_max")
        if not isinstance(self.socket, str):
            raise ValueError("socket must be a path string")

    def apply_setting(self, key: str, value: str) -> bool:
        key = key.lower().replace("-", "_")
        aliases = {
            "r": "spawnrate", "l": "lifetime", "lr": "lifetime_random",
            "d": "direction", "e": "easing", "et": "easing_type",
            "fi": "fade_in", "fo": "fade_out", "bt": "brightness_type",
            "bm": "brightness_min", "bx": "brightness_max", "c": "color",
            "i": "info", "s": "socket",
        }
        key = aliases.get(key, key)
        if key not in self.__dataclass_fields__:
            return False
        current = getattr(self, key)
        try:
            if isinstance(current, bool):
                if value.lower() not in {"1", "0", "true", "false", "yes", "no"}:
                    return False
                parsed = value.lower() in {"1", "true", "yes"}
            elif isinstance(current, int):
                parsed = int(value)
            elif isinstance(current, float):
                parsed = float(value)
            else:
                parsed = value.lower() if key != "socket" else value
            old = current
            setattr(self, key, parsed)
            try:
                self.validate()
            except (TypeError, ValueError):
                setattr(self, key, old)
                return False
            return True
        except (TypeError, ValueError):
            return False


def load_config(path: str | Path) -> Config:
    with Path(path).open("rb") as stream:
        data = tomllib.load(stream)
    options = data.get("shiptext", data)
    if not isinstance(options, dict):
        raise ValueError("TOML configuration must contain a [shiptext] table")
    allowed = set(Config.__dataclass_fields__)
    unknown = set(options) - allowed
    if unknown:
        raise ValueError(f"unknown configuration option(s): {', '.join(sorted(unknown))}")
    config = Config(**options)
    config.validate()
    return config
