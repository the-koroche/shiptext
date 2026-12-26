from __future__ import annotations

from dataclasses import dataclass, replace
import math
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
        if isinstance(self.fps, bool) or not isinstance(self.fps, int):
            raise ValueError("fps must be an integer")
        numeric_fields = {
            "spawnrate": self.spawnrate, "lifetime": self.lifetime,
            "lifetime_random": self.lifetime_random, "fade_in": self.fade_in,
            "fade_out": self.fade_out, "brightness_min": self.brightness_min,
            "brightness_max": self.brightness_max,
        }
        for name, value in numeric_fields.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} must be a finite number")
            try:
                finite = math.isfinite(float(value))
            except (OverflowError, ValueError):
                finite = False
            if not finite:
                raise ValueError(f"{name} must be a finite number")
        if not isinstance(self.info, bool):
            raise ValueError("info must be a boolean")
        if not isinstance(self.socket, str):
            raise ValueError("socket must be a path string")
        for name in ("direction", "color", "easing", "easing_type", "brightness_type"):
            if not isinstance(getattr(self, name), str):
                raise ValueError(f"{name} must be a string")

        self.easing = {"exp": "exponential", "sin": "sine"}.get(self.easing.lower(), self.easing.lower())
        self.easing_type = self.easing_type.lower().replace("-", "")
        self.brightness_type = self.brightness_type.lower()
        self.direction = self.direction.lower()
        self.color = self.color.lower()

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
        if not 0.0 <= self.fade_in <= 1.0 or not 0.0 <= self.fade_out <= 1.0:
            raise ValueError("fade values must be between 0 and 1")
        if self.brightness_type not in {"distance", "random"}:
            raise ValueError("brightness_type must be distance or random")
        if not 0.0 <= self.brightness_min <= 1.0 or not 0.0 <= self.brightness_max <= 1.0:
            raise ValueError("brightness values must be between 0 and 1")
        if self.brightness_min > self.brightness_max:
            raise ValueError("brightness_min cannot exceed brightness_max")

    def with_settings(self, settings: dict) -> Config:
        if not isinstance(settings, dict) or not settings:
            raise ValueError("settings must be a non-empty object")
        aliases = {
            "r": "spawnrate", "l": "lifetime", "lr": "lifetime_random",
            "d": "direction", "e": "easing", "et": "easing_type",
            "fi": "fade_in", "fo": "fade_out", "bt": "brightness_type",
            "bm": "brightness_min", "bx": "brightness_max", "c": "color",
            "i": "info",
        }
        normalized = {}
        allowed = set(self.__dataclass_fields__) - {"socket"}
        for raw_key, value in settings.items():
            if not isinstance(raw_key, str):
                raise ValueError("setting names must be strings")
            key = raw_key.lower().replace("-", "_")
            key = aliases.get(key, key)
            if key == "socket":
                raise ValueError("socket cannot be changed at runtime")
            if key not in allowed:
                raise ValueError(f"unknown setting: {raw_key}")
            normalized[key] = value
        candidate = replace(self, **normalized)
        candidate.validate()
        return candidate

    def apply_setting(self, key: str, value: str) -> bool:
        try:
            normalized = key.lower().replace("-", "_")
            aliases = {
                "r": "spawnrate", "l": "lifetime", "lr": "lifetime_random",
                "d": "direction", "e": "easing", "et": "easing_type",
                "fi": "fade_in", "fo": "fade_out", "bt": "brightness_type",
                "bm": "brightness_min", "bx": "brightness_max", "c": "color",
                "i": "info",
            }
            normalized = aliases.get(normalized, normalized)
            current = getattr(self, normalized, None)
            if isinstance(current, bool):
                if value.lower() not in {"1", "0", "true", "false", "yes", "no"}:
                    return False
                parsed = value.lower() in {"1", "true", "yes"}
            elif isinstance(current, int):
                parsed = int(value)
            elif isinstance(current, float):
                parsed = float(value)
            else:
                parsed = value
            self.__dict__.update(self.with_settings({key: parsed}).__dict__)
            return True
        except (AttributeError, TypeError, ValueError):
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
