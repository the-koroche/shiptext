from __future__ import annotations

from dataclasses import dataclass, replace
import math
from pathlib import Path
import tomllib

from shiptext.colors import parse_color
from shiptext.expressions import validate_expression


@dataclass
class Config:
    fps: int = 60
    spawnrate: float = 10.0
    lifetime_min: float = 2.0
    lifetime_max: float = 5.0
    direction: float | str = 1.0
    color: str = "white"
    background_color: str = "default"
    easing: str = "cubic"
    easing_type: str = "inout"
    fade_in: float = 0.15
    fade_out: float = 0.15
    fade_type: str = "default"
    alpha_type: str = "distance"
    alpha_min: float = 0.2
    alpha_max: float = 1.0
    info: bool = False
    clear_on_resize: bool = False
    socket: str = ""
    x: int | float | str = 0
    y: int | float | str = 0
    width: int | float | str = "width"
    height: int | float | str = "height"

    def validate(self) -> None:
        for name in ("x", "y", "width", "height"):
            validate_expression(getattr(self, name), name)
        if isinstance(self.fps, bool) or not isinstance(self.fps, int):
            raise ValueError("fps must be an integer")
        numeric_fields = {
            "spawnrate": self.spawnrate, "lifetime_min": self.lifetime_min,
            "lifetime_max": self.lifetime_max, "fade_in": self.fade_in,
            "fade_out": self.fade_out, "alpha_min": self.alpha_min,
            "alpha_max": self.alpha_max,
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
        if isinstance(self.direction, bool) or not isinstance(self.direction, (str, int, float)):
            raise ValueError("direction must be left, right, or a number from 0 to 1")
        if isinstance(self.direction, str):
            direction = self.direction.lower()
            if direction in {"left", "right"}:
                self.direction = direction
            else:
                try:
                    self.direction = float(direction)
                except ValueError:
                    raise ValueError("direction must be left, right, or a number from 0 to 1") from None
        if isinstance(self.direction, (int, float)):
            try:
                direction = float(self.direction)
            except (OverflowError, ValueError):
                raise ValueError("numeric direction must be between 0 and 1") from None
            if not math.isfinite(direction) or not 0.0 <= direction <= 1.0:
                raise ValueError("numeric direction must be between 0 and 1")
            self.direction = direction
        if not isinstance(self.info, bool):
            raise ValueError("info must be a boolean")
        if not isinstance(self.clear_on_resize, bool):
            raise ValueError("clear_on_resize must be a boolean")
        if not isinstance(self.socket, str):
            raise ValueError("socket must be a path string")
        for name in ("color", "background_color", "easing", "easing_type", "fade_type", "alpha_type"):
            if not isinstance(getattr(self, name), str):
                raise ValueError(f"{name} must be a string")

        self.easing = {"exp": "exponential", "sin": "sine"}.get(self.easing.lower(), self.easing.lower())
        self.easing_type = self.easing_type.lower().replace("-", "")
        self.fade_type = self.fade_type.lower()
        self.alpha_type = self.alpha_type.lower()
        self.color = self.color.lower()
        self.background_color = self.background_color.lower()

        if not 1 <= self.fps <= 240:
            raise ValueError("fps must be between 1 and 240")
        if self.spawnrate < 0:
            raise ValueError("spawnrate cannot be negative")
        if self.lifetime_min <= 0 or self.lifetime_max <= 0:
            raise ValueError("lifetime values must be greater than zero")
        if self.lifetime_min > self.lifetime_max:
            self.lifetime_min = self.lifetime_max
        if self.lifetime_min > 86400.0 or self.lifetime_max > 86400.0:
            raise ValueError("lifetime values cannot exceed 86400 seconds")
        if self.background_color not in {"default", "random", "randombright"}:
            try:
                parse_color(self.background_color)
            except ValueError as error:
                raise ValueError(f"background_color: {error}") from None
        if self.color not in {"random", "randombright"}:
            try:
                parse_color(self.color)
            except ValueError as error:
                raise ValueError(f"color: {error}") from None
        if self.easing not in {"linear", "quad", "cubic", "exponential", "sine"}:
            raise ValueError("easing must be linear, quad, cubic, exponential, or sine")
        if self.easing_type not in {"in", "out", "inout"}:
            raise ValueError("easing_type must be in, out, or inout")
        if not 0.0 <= self.fade_in <= 1.0 or not 0.0 <= self.fade_out <= 1.0:
            raise ValueError("fade values must be between 0 and 1")
        if self.fade_type not in {"default", "random", "distance", "invdistance"}:
            raise ValueError("fade_type must be default, random, distance, or invdistance")
        if self.alpha_type not in {"distance", "random"}:
            raise ValueError("alpha_type must be distance or random")
        if not 0.0 <= self.alpha_min <= 1.0 or not 0.0 <= self.alpha_max <= 1.0:
            raise ValueError("alpha values must be between 0 and 1")
        if self.alpha_min > self.alpha_max:
            raise ValueError("alpha_min cannot exceed alpha_max")

    def with_settings(self, settings: dict) -> Config:
        if not isinstance(settings, dict) or not settings:
            raise ValueError("settings must be a non-empty object")
        aliases = {
            "r": "spawnrate", "lm": "lifetime_min", "lx": "lifetime_max",
            "d": "direction", "e": "easing", "et": "easing_type",
            "fi": "fade_in", "fo": "fade_out", "ft": "fade_type", "at": "alpha_type",
            "am": "alpha_min", "ax": "alpha_max", "c": "color", "bc": "background_color",
            "i": "info", "clearonresize": "clear_on_resize", "w": "width", "h": "height", "W": "width", "H": "height",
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
        if "lifetime_min" in normalized and "lifetime_max" not in normalized:
            normalized["lifetime_max"] = normalized["lifetime_min"] + 2.0
        elif "lifetime_max" in normalized and "lifetime_min" not in normalized:
            normalized["lifetime_min"] = normalized["lifetime_max"] - 2.0
        candidate = replace(self, **normalized)
        candidate.validate()
        return candidate

    def apply_setting(self, key: str, value: str) -> bool:
        try:
            normalized = key.lower().replace("-", "_")
            aliases = {
                "r": "spawnrate", "lm": "lifetime_min", "lx": "lifetime_max",
                "d": "direction", "e": "easing", "et": "easing_type",
                "fi": "fade_in", "fo": "fade_out", "ft": "fade_type", "at": "alpha_type",
                "am": "alpha_min", "ax": "alpha_max", "c": "color", "bc": "background_color",
                "i": "info", "clearonresize": "clear_on_resize", "w": "width", "h": "height", "W": "width", "H": "height",
            }
            normalized = aliases.get(normalized, normalized)
            current = getattr(self, normalized, None)
            if isinstance(current, bool):
                if value.lower() not in {"1", "0", "true", "false", "yes", "no"}:
                    return False
                parsed = value.lower() in {"1", "true", "yes"}
            elif normalized in {"x", "y", "width", "height"}:
                parsed = value
            elif normalized == "direction":
                parsed = value
            elif isinstance(current, int):
                parsed = int(value)
            elif isinstance(current, float):
                parsed = float(value)
            else:
                parsed = value
            self.__dict__.update(self.with_settings({normalized: parsed}).__dict__)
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
    options = dict(options)
    if "lifetime_min" in options and "lifetime_max" not in options:
        options["lifetime_max"] = options["lifetime_min"] + 2.0
    elif "lifetime_max" in options and "lifetime_min" not in options:
        options["lifetime_min"] = options["lifetime_max"] - 2.0
    config = Config(**options)
    config.validate()
    return config
