from __future__ import annotations

from dataclasses import dataclass, replace
import math
from pathlib import Path
import tomllib

from shiptext.colors import parse_color
from shiptext.expressions import validate_expression

NAMESPACES = {
    "simulation": {"spawn_rate": "spawnrate", "lifetime_min": "lifetime_min", "lifetime_max": "lifetime_max", "direction": "direction", "easing": "easing", "easing_type": "easing_type"},
    "visual": {"background_color": "background_color", "color": "color", "fade_in": "fade_in", "fade_out": "fade_out", "fade_type": "fade_type", "alpha_min": "alpha_min", "alpha_max": "alpha_max", "alpha_type": "alpha_type"},
    "render": {"x": "x", "y": "y", "width": "width", "height": "height", "fps": "fps", "clear_on_resize": "clear_on_resize", "visual_mode": "visual_mode"},
    "runtime": {"socket": "socket", "info": "info", "interactive": "interactive"},
}
PUBLIC_TO_INTERNAL = {f"{ns}.{name}": field for ns, values in NAMESPACES.items() for name, field in values.items()}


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
    info: str = "off"
    interactive: str = "default"
    visual_mode: str = "default"
    clear_on_resize: bool = False
    socket: str = ""
    x: int | float | str = 0
    y: int | float | str = 0
    width: int | float | str = "width"
    height: int | float | str = "height"

    @property
    def spawn_rate(self) -> float:
        return self.spawnrate

    @spawn_rate.setter
    def spawn_rate(self, value: float) -> None:
        self.spawnrate = value

    def validate(self) -> None:
        for name in ("x", "y", "width", "height"):
            validate_expression(getattr(self, name), name)
        if isinstance(self.fps, bool) or not isinstance(self.fps, int):
            raise ValueError("fps must be an integer")
        numeric = {"spawn_rate": self.spawnrate, "lifetime_min": self.lifetime_min, "lifetime_max": self.lifetime_max, "fade_in": self.fade_in, "fade_out": self.fade_out, "alpha_min": self.alpha_min, "alpha_max": self.alpha_max}
        for name, value in numeric.items():
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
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
            self.direction = float(self.direction)
            if not math.isfinite(self.direction) or not 0 <= self.direction <= 1:
                raise ValueError("numeric direction must be between 0 and 1")
        if isinstance(self.info, bool):
            self.info = "simple" if self.info else "off"
        if not isinstance(self.info, str) or self.info not in {"off", "simple", "detailed"}:
            raise ValueError("info must be off, simple, or detailed")
        if not isinstance(self.interactive, str) or self.interactive not in {"default", "screensaver", "block"}:
            raise ValueError("interactive must be default, screensaver, or block")
        if not isinstance(self.visual_mode, str) or self.visual_mode not in {"default", "depth"}:
            raise ValueError("visual_mode must be default or depth")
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
            raise ValueError("spawn_rate cannot be negative")
        if self.lifetime_min <= 0 or self.lifetime_max <= 0:
            raise ValueError("lifetime values must be greater than zero")
        if self.lifetime_min > self.lifetime_max:
            self.lifetime_min = self.lifetime_max
        if self.lifetime_min > 86400 or self.lifetime_max > 86400:
            raise ValueError("lifetime values cannot exceed 86400 seconds")
        if self.background_color not in {"default", "random", "randombright"}:
            try: parse_color(self.background_color)
            except ValueError as error: raise ValueError(f"background_color: {error}") from None
        if self.color not in {"random", "randombright"}:
            try: parse_color(self.color)
            except ValueError as error: raise ValueError(f"color: {error}") from None
        if self.easing not in {"linear", "quad", "cubic", "exponential", "sine"}:
            raise ValueError("easing must be linear, quad, cubic, exponential, or sine")
        if self.easing_type not in {"in", "out", "inout"}:
            raise ValueError("easing_type must be in, out, or inout")
        if not 0 <= self.fade_in <= 1 or not 0 <= self.fade_out <= 1:
            raise ValueError("fade values must be between 0 and 1")
        if self.fade_type not in {"default", "random", "distance", "invdistance"}:
            raise ValueError("fade_type must be default, random, distance, or invdistance")
        if self.alpha_type not in {"distance", "random"}:
            raise ValueError("alpha_type must be distance or random")
        if not 0 <= self.alpha_min <= 1 or not 0 <= self.alpha_max <= 1:
            raise ValueError("alpha values must be between 0 and 1")
        if self.alpha_min > self.alpha_max:
            raise ValueError("alpha_min cannot exceed alpha_max")

    def with_settings(self, settings: dict, *, strict: bool = False) -> Config:
        if not isinstance(settings, dict) or not settings:
            raise ValueError("settings must be a non-empty object")
        normalized = {}
        for key, value in settings.items():
            if not isinstance(key, str):
                raise ValueError("setting names must be strings")
            field = PUBLIC_TO_INTERNAL.get(key)
            if field is None and not strict:
                legacy = {
                    "spawnrate": "spawnrate", "spawn_rate": "spawnrate", "fps": "fps",
                    "lifetime_min": "lifetime_min", "lifetime_max": "lifetime_max",
                    "direction": "direction", "easing": "easing", "easing_type": "easing_type",
                    "color": "color", "background_color": "background_color", "fade_in": "fade_in",
                    "fade_out": "fade_out", "fade_type": "fade_type", "alpha_min": "alpha_min",
                    "alpha_max": "alpha_max", "alpha_type": "alpha_type", "info": "info",
                    "clear_on_resize": "clear_on_resize", "clearOnResize": "clear_on_resize",
                    "x": "x", "y": "y", "width": "width", "height": "height",
                    "w": "width", "h": "height", "W": "width", "H": "height",
                    "r": "spawnrate", "lm": "lifetime_min", "lx": "lifetime_max",
                    "d": "direction", "e": "easing", "et": "easing_type",
                    "fi": "fade_in", "fo": "fade_out", "ft": "fade_type", "at": "alpha_type",
                    "am": "alpha_min", "ax": "alpha_max", "c": "color", "bc": "background_color",
                    "i": "info", "clearonresize": "clear_on_resize",
                }
                field = legacy.get(key.replace("-", "_"))
            if field is None:
                raise ValueError(f"unknown or unqualified setting: {key}")
            if field in {"socket", "interactive"}:
                raise ValueError(f"{key} is a startup-only setting")
            normalized[field] = value
        if "lifetime_min" in normalized and "lifetime_max" not in normalized:
            normalized["lifetime_max"] = normalized["lifetime_min"] + 2.0
        elif "lifetime_max" in normalized and "lifetime_min" not in normalized:
            normalized["lifetime_min"] = normalized["lifetime_max"] - 2.0
        candidate = replace(self, **normalized)
        candidate.validate()
        return candidate

    def apply_setting(self, key: str, value: str) -> bool:
        try:
            field = PUBLIC_TO_INTERNAL.get(key)
            if field is None:
                legacy = {
                    "r": "simulation.spawn_rate", "lm": "simulation.lifetime_min",
                    "lx": "simulation.lifetime_max", "d": "simulation.direction",
                    "e": "simulation.easing", "et": "simulation.easing_type",
                    "fi": "visual.fade_in", "fo": "visual.fade_out", "ft": "visual.fade_type",
                    "at": "visual.alpha_type", "am": "visual.alpha_min", "ax": "visual.alpha_max",
                    "c": "visual.color", "bc": "visual.background_color", "i": "runtime.info",
                    "w": "render.width", "h": "render.height", "W": "render.width", "H": "render.height",
                }
                field = PUBLIC_TO_INTERNAL.get(legacy.get(key, ""))
            if field is None or field in {"socket", "interactive"}:
                return False
            current = getattr(self, field)
            if isinstance(current, bool):
                if value.lower() not in {"1", "0", "true", "false", "yes", "no"}: return False
                parsed = value.lower() in {"1", "true", "yes"}
            elif field in {"x", "y", "width", "height", "direction"}: parsed = value
            elif isinstance(current, int): parsed = int(value)
            elif isinstance(current, float): parsed = float(value)
            else: parsed = value
            self.__dict__.update(self.with_settings({key: parsed}).__dict__)
            return True
        except (AttributeError, TypeError, ValueError):
            return False


def _flatten_namespaced(data: dict) -> dict:
    if not isinstance(data, dict):
        raise ValueError("TOML configuration must contain namespace tables")
    flattened = {}
    unknown_tables = set(data) - set(NAMESPACES)
    if unknown_tables:
        raise ValueError(f"unknown configuration namespace(s): {', '.join(sorted(unknown_tables))}")
    for namespace, values in data.items():
        if not isinstance(values, dict):
            raise ValueError(f"[{namespace}] must be a TOML table")
        allowed = NAMESPACES[namespace]
        unknown = set(values) - set(allowed)
        if unknown:
            raise ValueError(f"unknown option(s) in [{namespace}]: {', '.join(sorted(unknown))}")
        for name, value in values.items():
            flattened[allowed[name]] = value
    return flattened


def load_config(path: str | Path) -> Config:
    with Path(path).open("rb") as stream:
        data = tomllib.load(stream)
    # Legacy flat and [shiptext] configurations remain readable for migration.
    if "shiptext" in data:
        options = data["shiptext"]
        if not isinstance(options, dict):
            raise ValueError("TOML [shiptext] must be a table")
        allowed = set(Config.__dataclass_fields__)
        unknown = set(options) - allowed
        if unknown:
            raise ValueError(f"unknown configuration option(s): {', '.join(sorted(unknown))}")
        options = dict(options)
    elif set(data).issubset(set(Config.__dataclass_fields__) | {"spawnrate"}):
        options = dict(data)
    else:
        options = _flatten_namespaced(data)
    if "spawn_rate" in options:
        options["spawnrate"] = options.pop("spawn_rate")
    if "lifetime_min" in options and "lifetime_max" not in options:
        options["lifetime_max"] = options["lifetime_min"] + 2.0
    elif "lifetime_max" in options and "lifetime_min" not in options:
        options["lifetime_min"] = options["lifetime_max"] - 2.0
    config = Config(**options)
    config.validate()
    return config
