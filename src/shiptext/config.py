from __future__ import annotations

from dataclasses import dataclass, replace
import math
from pathlib import Path
import tomllib

from shiptext.colors import parse_color
from shiptext.expressions import validate_expression

NAMESPACES = {
    "simulation": {"spawn_rate": "spawn_rate", "lifetime_min": "lifetime_min", "lifetime_max": "lifetime_max", "direction": "direction", "easing": "easing", "easing_type": "easing_type", "continue_after_resize": "continue_after_resize"},
    "visual.ships": {"color": "color", "art_path": "art_path"},
    "visual.fade": {"fade_in": "fade_in", "fade_out": "fade_out", "fade_type": "fade_type"},
    "visual.alpha": {"alpha_min": "alpha_min", "alpha_max": "alpha_max", "alpha_type": "alpha_type"},
    "visual.stars": {"enabled": "stars", "color": "stars_color", "density": "stars_density", "regenerate_on_reset": "stars_regenerate_on_reset"},
    "visual.background": {"color": "background_color"},
    "render": {"x": "x", "y": "y", "width": "width", "height": "height", "fps": "fps", "clear_on_resize": "clear_on_resize", "visual_mode": "visual_mode"},
    "runtime": {"socket": "socket", "info": "info", "interactive": "interactive"},
    "input": {"allow_visual_mode_switch": "allow_visual_mode_switch", "allow_restart": "allow_restart", "allow_fill": "allow_fill", "allow_pause": "allow_pause", "spawn_ship_on_click": "spawn_ship_on_click", "key_visual_mode_normal": "key_visual_mode_normal", "key_visual_mode_noshape": "key_visual_mode_noshape", "key_visual_mode_depth": "key_visual_mode_depth", "key_visual_mode_nodepth": "key_visual_mode_nodepth", "key_visual_mode_color": "key_visual_mode_color", "key_visual_mode_fade": "key_visual_mode_fade", "key_pause": "key_pause", "key_quit": "key_quit", "key_restart": "key_restart", "key_fill": "key_fill", "key_info": "key_info"},
}
PUBLIC_TO_INTERNAL = {f"{ns}.{name}": field for ns, values in NAMESPACES.items() for name, field in values.items()}


@dataclass
class Config:
    fps: int = 60
    spawn_rate: float = 10.0
    lifetime_min: float = 2.0
    lifetime_max: float = 5.0
    direction: float | str = 1.0
    color: str = "white"
    background_color: str = "default"
    art_path: Path | None = None
    stars: bool = False
    stars_color: str = "#ffeeee"
    stars_density: float = 0.01
    stars_regenerate_on_reset: bool = False
    easing: str = "cubic"
    easing_type: str = "inout"
    continue_after_resize: bool = False
    allow_visual_mode_switch: bool = True
    allow_restart: bool = True
    allow_fill: bool = True
    allow_pause: bool = True
    spawn_ship_on_click: bool = True
    key_visual_mode_normal: str = "1"
    key_visual_mode_noshape: str = "2"
    key_visual_mode_depth: str = "3"
    key_visual_mode_nodepth: str = "4"
    key_visual_mode_color: str = "5"
    key_visual_mode_fade: str = "6"
    key_pause: str = "p"
    key_quit: str = "q"
    key_restart: str = "r"
    key_fill: str = "f"
    key_info: str = "i"
    fade_in: float = 0.15
    fade_out: float = 0.15
    fade_type: str = "default"
    alpha_type: str = "distance"
    alpha_min: float = 0.2
    alpha_max: float = 1.0
    info: str = "off"
    interactive: str = "default"
    visual_mode: str = "normal"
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
        numeric = {"spawn_rate": self.spawn_rate, "lifetime_min": self.lifetime_min, "lifetime_max": self.lifetime_max, "fade_in": self.fade_in, "fade_out": self.fade_out, "alpha_min": self.alpha_min, "alpha_max": self.alpha_max, "stars_density": self.stars_density}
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
        if not isinstance(self.info, str) or self.info not in {"off", "simple", "detailed"}:
            raise ValueError("info must be off, simple, or detailed")
        if not isinstance(self.interactive, str) or self.interactive not in {"default", "screensaver", "block"}:
            raise ValueError("interactive must be default, screensaver, or block")
        if not isinstance(self.visual_mode, str) or self.visual_mode not in {"normal", "no-shape", "depth", "no-depth", "color", "fade"}:
            raise ValueError("visual_mode must be normal, no-shape, depth, no-depth, color, or fade")
        if not isinstance(self.stars, bool):
            raise ValueError("stars must be a boolean")
        if not isinstance(self.stars_regenerate_on_reset, bool):
            raise ValueError("stars_regenerate_on_reset must be a boolean")
        if not isinstance(self.clear_on_resize, bool):
            raise ValueError("clear_on_resize must be a boolean")
        if not isinstance(self.continue_after_resize, bool):
            raise ValueError("continue_after_resize must be a boolean")
        for name in ("allow_visual_mode_switch", "allow_restart", "allow_fill", "allow_pause", "spawn_ship_on_click"):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} must be a boolean")
        key_names = ("key_visual_mode_normal", "key_visual_mode_noshape", "key_visual_mode_depth",
                     "key_visual_mode_nodepth", "key_visual_mode_color", "key_visual_mode_fade",
                     "key_pause", "key_quit", "key_restart", "key_fill", "key_info")
        keys = []
        for name in key_names:
            value = getattr(self, name)
            if not isinstance(value, str) or len(value) != 1 or not value.isascii() or not value.isalnum():
                raise ValueError(f"{name} must be a single ASCII letter or digit")
            value = value.lower()
            setattr(self, name, value)
            if value in keys:
                raise ValueError("input key bindings must be unique")
            keys.append(value)
        if not isinstance(self.socket, str):
            raise ValueError("socket must be a path string")
        if self.art_path is not None and not isinstance(self.art_path, Path):
            raise ValueError("art_path must be a path or None")
        for name in ("color", "background_color", "stars_color", "easing", "easing_type", "fade_type", "alpha_type"):
            if not isinstance(getattr(self, name), str):
                raise ValueError(f"{name} must be a string")
        self.easing = {"exp": "exponential", "sin": "sine"}.get(self.easing.lower(), self.easing.lower())
        self.easing_type = self.easing_type.lower().replace("-", "")
        self.fade_type = self.fade_type.lower()
        self.alpha_type = self.alpha_type.lower()
        self.color = self.color.lower()
        self.background_color = self.background_color.lower()
        self.stars_color = self.stars_color.lower()
        if not 1 <= self.fps <= 240:
            raise ValueError("fps must be between 1 and 240")
        if self.spawn_rate < 0:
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
        try: parse_color(self.stars_color)
        except ValueError as error: raise ValueError(f"stars_color: {error}") from None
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
        if not 0 <= self.stars_density <= 1:
            raise ValueError("stars_density must be between 0 and 1")
        if not 0 <= self.alpha_min <= 1 or not 0 <= self.alpha_max <= 1:
            raise ValueError("alpha values must be between 0 and 1")
        if self.alpha_min > self.alpha_max:
            raise ValueError("alpha_min cannot exceed alpha_max")

    def with_settings(self, settings: dict) -> Config:
        if not isinstance(settings, dict) or not settings:
            raise ValueError("settings must be a non-empty object")
        normalized = {}
        for key, value in settings.items():
            if not isinstance(key, str):
                raise ValueError("setting names must be strings")
            field = PUBLIC_TO_INTERNAL.get(key)
            if field is None:
                raise ValueError(f"unknown or unqualified setting: {key}")
            if field in {"socket", "interactive", "art_path", "continue_after_resize", "stars_regenerate_on_reset", "spawn_ship_on_click"}:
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
                return False
            if field in {"socket", "interactive", "art_path", "continue_after_resize", "stars_regenerate_on_reset", "spawn_ship_on_click"}:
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

    def visit(table: dict, prefix: str = "") -> None:
        for name, values in table.items():
            namespace = f"{prefix}.{name}" if prefix else name
            allowed = NAMESPACES.get(namespace)
            if allowed is not None:
                if not isinstance(values, dict):
                    raise ValueError(f"[{namespace}] must be a TOML table")
                unknown = set(values) - set(allowed)
                if unknown:
                    raise ValueError(f"unknown option(s) in [{namespace}]: {', '.join(sorted(unknown))}")
                for option, value in values.items():
                    flattened[allowed[option]] = value
                continue
            if any(candidate.startswith(namespace + ".") for candidate in NAMESPACES):
                if not isinstance(values, dict):
                    raise ValueError(f"[{namespace}] must contain nested TOML tables")
                visit(values, namespace)
                continue
            if prefix:
                raise ValueError(f"unknown option(s) in [{prefix}]: {name}")
            raise ValueError(f"unknown configuration namespace: {namespace}")

    visit(data)
    return flattened

def load_config(path: str | Path) -> Config:
    with Path(path).open("rb") as stream:
        data = tomllib.load(stream)
    options = _flatten_namespaced(data)
    if "art_path" in options:
        if not isinstance(options["art_path"], str) or not options["art_path"]:
            raise ValueError("visual.ships.art_path must be a non-empty path string")
        art_path = Path(options["art_path"]).expanduser()
        if not art_path.is_absolute():
            art_path = Path(path).expanduser().resolve().parent / art_path
        options["art_path"] = art_path.resolve()
    if "lifetime_min" in options and "lifetime_max" not in options:
        options["lifetime_max"] = options["lifetime_min"] + 2.0
    elif "lifetime_max" in options and "lifetime_min" not in options:
        options["lifetime_min"] = options["lifetime_max"] - 2.0
    config = Config(**options)
    config.validate()
    return config
