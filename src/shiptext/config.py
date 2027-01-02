from __future__ import annotations

from dataclasses import dataclass, replace
import math
from pathlib import Path
import tomllib

from shiptext.colors import parse_color
from shiptext.expressions import validate_expression

NAMESPACES = {
    "simulation": {"spawn_rate": "spawn_rate", "spawn_interval": "spawn_interval", "spawn_interval_min": "spawn_interval_min", "spawn_interval_max": "spawn_interval_max", "lifetime_min": "lifetime_min", "lifetime_max": "lifetime_max", "direction": "direction", "easing": "easing", "easing_type": "easing_type", "continue_after_resize": "continue_after_resize"},
    "visual.ships": {"color": "color", "art_path": "art_path"},
    "visual.fade": {"fade_in": "fade_in", "fade_out": "fade_out", "fade_type": "fade_type"},
    "visual.alpha": {"alpha_min": "alpha_min", "alpha_max": "alpha_max", "alpha_type": "alpha_type"},
    "visual.stars": {"enabled": "stars", "color": "stars_color", "density": "stars_density", "regenerate_on_reset": "stars_regenerate_on_reset"},
    "visual.trails": {"mode": "trail", "alpha": "trail_alpha", "attenuation": "trail_attenuation"},
    "visual.background": {"color": "background_color"},
    "render": {"x": "x", "y": "y", "width": "width", "height": "height", "fps": "fps", "clear_on_resize": "clear_on_resize", "show_shapes": "show_shapes", "show_alpha": "show_alpha", "show_fade": "show_fade", "show_trails": "show_trails", "show_color": "show_color", "show_stars": "show_stars"},
    "runtime": {"socket": "socket", "info": "info", "interactive": "interactive"},
}
PUBLIC_TO_INTERNAL = {f"{ns}.{name}": field for ns, values in NAMESPACES.items() for name, field in values.items()}


def finite_number(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(value)
    except OverflowError:
        raise ValueError(f"{name} must be a finite number") from None
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    return result


def infer_lifetime_bounds(options: dict) -> None:
    """Apply the same single-bound shorthand to TOML, CLI and socket settings."""
    for name in ("lifetime_min", "lifetime_max"):
        if name in options:
            finite_number(options[name], name)
    if "lifetime_min" in options and "lifetime_max" not in options:
        options["lifetime_max"] = options["lifetime_min"] + 2.0
    elif "lifetime_max" in options and "lifetime_min" not in options:
        options["lifetime_min"] = options["lifetime_max"] - 2.0


def expand_spawn_interval(options: dict) -> None:
    if "spawn_interval" not in options:
        return
    if "spawn_interval_min" in options or "spawn_interval_max" in options:
        raise ValueError("spawn_interval cannot be combined with interval bounds")
    value = finite_number(options.pop("spawn_interval"), "spawn_interval")
    options["spawn_interval_min"] = options["spawn_interval_max"] = value


@dataclass
class Config:
    fps: int = 60
    spawn_rate: float = 10.0
    spawn_interval_min: float = 0.0
    spawn_interval_max: float = 0.0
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
    trail: str = "off"
    trail_alpha: float = 1.0
    trail_attenuation: float = 4.0
    easing: str = "cubic"
    easing_type: str = "inout"
    continue_after_resize: bool = False
    fade_in: float = 0.15
    fade_out: float = 0.15
    fade_type: str = "default"
    alpha_type: str = "distance"
    alpha_min: float = 0.2
    alpha_max: float = 1.0
    info: str = "off"
    interactive: str = "default"
    show_shapes: bool = True
    show_alpha: bool = True
    show_fade: bool = True
    show_trails: bool = True
    show_color: bool = True
    show_stars: bool = True
    clear_on_resize: bool = False
    socket: str = ""
    x: int | float | str = 0
    y: int | float | str = 0
    width: int | float | str = "width"
    height: int | float | str = "height"

    @property
    def spawn_interval(self) -> float | None:
        return self.spawn_interval_min if self.spawn_interval_min == self.spawn_interval_max else None

    def validate(self) -> None:
        for name in ("x", "y", "width", "height"):
            validate_expression(getattr(self, name), name)
        if isinstance(self.fps, bool) or not isinstance(self.fps, int):
            raise ValueError("fps must be an integer")
        numeric = {"spawn_interval_min": self.spawn_interval_min, "spawn_interval_max": self.spawn_interval_max, "spawn_rate": self.spawn_rate, "lifetime_min": self.lifetime_min, "lifetime_max": self.lifetime_max, "fade_in": self.fade_in, "fade_out": self.fade_out, "alpha_min": self.alpha_min, "alpha_max": self.alpha_max, "stars_density": self.stars_density, "trail_alpha": self.trail_alpha, "trail_attenuation": self.trail_attenuation}
        for name, value in numeric.items():
            finite_number(value, name)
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
            self.direction = finite_number(self.direction, "direction")
            if not 0 <= self.direction <= 1:
                raise ValueError("numeric direction must be between 0 and 1")
        if not isinstance(self.info, str) or self.info not in {"off", "simple", "detailed"}:
            raise ValueError("info must be off, simple, or detailed")
        if not isinstance(self.interactive, str) or self.interactive not in {"default", "screensaver", "block"}:
            raise ValueError("interactive must be default, screensaver, or block")
        for name in ("show_shapes", "show_alpha", "show_fade", "show_trails", "show_color", "show_stars"):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"{name} must be a boolean")
        if not isinstance(self.stars, bool):
            raise ValueError("stars must be a boolean")
        if not isinstance(self.stars_regenerate_on_reset, bool):
            raise ValueError("stars_regenerate_on_reset must be a boolean")
        if not isinstance(self.trail, str) or self.trail not in {"off", "trail"}:
            raise ValueError("trail must be off or trail")
        if not 0 <= self.trail_alpha <= 1:
            raise ValueError("trail_alpha must be between 0 and 1")
        if self.trail_attenuation < 0:
            raise ValueError("trail_attenuation cannot be negative")
        if not isinstance(self.clear_on_resize, bool):
            raise ValueError("clear_on_resize must be a boolean")
        if not isinstance(self.continue_after_resize, bool):
            raise ValueError("continue_after_resize must be a boolean")
        if not isinstance(self.socket, str):
            raise ValueError("socket must be a path string")
        if self.art_path is not None and not isinstance(self.art_path, Path):
            raise ValueError("art_path must be a path or None")
        for name in ("color", "background_color", "stars_color", "easing", "easing_type", "fade_type", "alpha_type"):
            if not isinstance(getattr(self, name), str):
                raise ValueError(f"{name} must be a string")
        self.easing = {"exp": "exponential", "sin": "sine", "circ": "circular", "off": "linear"}.get(self.easing.lower(), self.easing.lower())
        self.easing_type = self.easing_type.lower().replace("in-out", "inout")
        self.fade_type = self.fade_type.lower()
        self.alpha_type = self.alpha_type.lower()
        self.color = self.color.lower()
        self.background_color = self.background_color.lower()
        self.stars_color = self.stars_color.lower()
        if not 1 <= self.fps <= 240:
            raise ValueError("fps must be between 1 and 240")
        if not 0 <= self.spawn_interval_min <= self.spawn_interval_max <= 86400:
            raise ValueError("spawn intervals must satisfy 0 <= min <= max <= 86400")
        if self.spawn_interval_min == 0 and self.spawn_interval_max != 0:
            raise ValueError("spawn intervals must both be positive or both zero")
        if self.spawn_rate < 0:
            raise ValueError("spawn_rate cannot be negative")
        if self.lifetime_min <= 0 or self.lifetime_max <= 0:
            raise ValueError("lifetime values must be greater than zero")
        if self.lifetime_min > 86400 or self.lifetime_max > 86400:
            raise ValueError("lifetime values cannot exceed 86400 seconds")
        if self.lifetime_min > self.lifetime_max:
            self.lifetime_min = self.lifetime_max
        if self.background_color not in {"default", "random", "randombright"}:
            try: parse_color(self.background_color)
            except ValueError as error: raise ValueError(f"background_color: {error}") from None
        if self.color not in {"random", "randombright"}:
            try: parse_color(self.color)
            except ValueError as error: raise ValueError(f"color: {error}") from None
        try: parse_color(self.stars_color)
        except ValueError as error: raise ValueError(f"stars_color: {error}") from None
        if self.easing not in {"linear", "quad", "cubic", "quart", "quint", "exponential", "sine", "circular", "back", "elastic", "bounce"}:
            raise ValueError("unsupported easing curve")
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
            if field in {"socket", "interactive", "art_path", "continue_after_resize", "stars_regenerate_on_reset"}:
                raise ValueError(f"{key} is a startup-only setting")
            normalized[field] = value
        expand_spawn_interval(normalized)
        infer_lifetime_bounds(normalized)
        candidate = replace(self, **normalized)
        candidate.validate()
        return candidate

    def apply_setting(self, key: str, value: str) -> bool:
        try:
            field = PUBLIC_TO_INTERNAL.get(key)
            if field is None:
                return False
            if field in {"socket", "interactive", "art_path", "continue_after_resize", "stars_regenerate_on_reset"}:
                return False
            current = getattr(self, field)
            if isinstance(current, bool):
                if value.lower() not in {"1", "0", "true", "false", "yes", "no"}: return False
                parsed = value.lower() in {"1", "true", "yes"}
            elif field in {"x", "y", "width", "height", "direction"}: parsed = value
            elif isinstance(current, int): parsed = int(value)
            elif field == "spawn_interval" or isinstance(current, float): parsed = float(value)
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
    with Path(path).expanduser().open("rb") as stream:
        data = tomllib.load(stream)
    options = _flatten_namespaced(data)
    if "art_path" in options:
        if not isinstance(options["art_path"], str) or not options["art_path"]:
            raise ValueError("visual.ships.art_path must be a non-empty path string")
        art_path = Path(options["art_path"]).expanduser()
        if not art_path.is_absolute():
            art_path = Path(path).expanduser().resolve().parent / art_path
        options["art_path"] = art_path.resolve()
    expand_spawn_interval(options)
    infer_lifetime_bounds(options)
    config = Config(**options)
    config.validate()
    return config
