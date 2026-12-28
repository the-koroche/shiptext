from __future__ import annotations

from dataclasses import dataclass
import json
import math
import random
from pathlib import Path

from shiptext.config import Config


SHIPS_RIGHT = (
    "=>", "->", ">=", ">-", "-=>", ">>", ")=>", ")==}", ">=]", "|=>",
    "H=}", "<=>", "]==>", "[=>", "}=>>", "O=>", "D=>", "P=>", "X=>",
    "Q=>", "/=>", "\\=>", "|->", "==>>", "<==>", "}=}", "]-=>",
)
SHIPS_LEFT = (
    "<=", "<-", "=<", "-<", "<=-", "<<", "<=(", "{==(", "[<=", "<=|",
    "{=H", "<=>", "<==[", "]<=", "<<={", "<=O", "<=D", "<=P", "<=X",
    "<=Q", "<=\\", "<=/", "<-|", "<<==", "<==>", "{={", "<=-[",
)
COLORS = {
    "white": (255, 255, 255), "red": (255, 70, 70),
    "green": (80, 230, 110), "yellow": (255, 220, 70),
    "blue": (90, 140, 255), "magenta": (230, 100, 230),
    "cyan": (70, 220, 230),
}
MAX_BATCH = 256
MAX_SHAPE_LENGTH = 128


def shape_dimensions(shape: str) -> tuple[int, int]:
    lines = shape.split("\n")
    return max(map(len, lines), default=0), len(lines)


def load_ship_shapes(path: str | Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    try:
        with Path(path).open("r", encoding="utf-8") as stream:
            data = json.load(stream)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"cannot load ships file: {error}") from error
    if not isinstance(data, dict) or set(data) != {"left", "right"}:
        raise ValueError('ships file must be an object with exactly "left" and "right" arrays')
    result = {}
    for direction in ("left", "right"):
        shapes = data[direction]
        if not isinstance(shapes, list):
            raise ValueError(f'"{direction}" must be an array')
        if len(shapes) > MAX_BATCH:
            raise ValueError(f'"{direction}" accepts at most {MAX_BATCH} shapes')
        for index, shape in enumerate(shapes):
            if (not isinstance(shape, str) or not shape or len(shape) > MAX_SHAPE_LENGTH
                    or any(ord(char) < 32 and char != "\n" for char in shape)):
                raise ValueError(f'"{direction}[{index}]" must contain 1 to {MAX_SHAPE_LENGTH} printable characters (newlines allowed)')
            if any(len(line) > MAX_SHAPE_LENGTH for line in shape.split("\n")):
                raise ValueError(f'"{direction}[{index}]" has a line longer than {MAX_SHAPE_LENGTH} characters')
        result[direction] = tuple(shapes)
    if not result["left"] and not result["right"]:
        raise ValueError('at least one of "left" or "right" must contain a ship shape')
    return result["left"], result["right"]


MAX_COORDINATE = 1_000_000.0


def ease(progress: float, kind: str, easing_type: str) -> float:
    t = min(max(progress, 0.0), 1.0)
    if kind == "linear":
        return t
    if kind == "quad":
        if easing_type == "in":
            return t * t
        if easing_type == "out":
            return 1.0 - (1.0 - t) ** 2
        return 2.0 * t * t if t < 0.5 else 1.0 - (-2.0 * t + 2.0) ** 2 / 2.0
    if kind == "cubic":
        if easing_type == "in":
            return t ** 3
        if easing_type == "out":
            return 1.0 - (1.0 - t) ** 3
        return 4.0 * t ** 3 if t < 0.5 else 1.0 - (-2.0 * t + 2.0) ** 3 / 2.0
    if kind == "exponential":
        if easing_type == "in":
            return 0.0 if t == 0.0 else 2.0 ** (10.0 * t - 10.0)
        if easing_type == "out":
            return 1.0 if t == 1.0 else 1.0 - 2.0 ** (-10.0 * t)
        if t in (0.0, 1.0):
            return t
        return 2.0 ** (20.0 * t - 10.0) / 2.0 if t < 0.5 else (2.0 - 2.0 ** (-20.0 * t + 10.0)) / 2.0
    if kind == "sine":
        if easing_type == "in":
            return 1.0 - math.cos(t * math.pi / 2.0)
        if easing_type == "out":
            return math.sin(t * math.pi / 2.0)
        return -(math.cos(math.pi * t) - 1.0) / 2.0
    raise ValueError(f"unknown easing kind: {kind}")


def _number(value, name: str, minimum=None, maximum=None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{name} must be a finite number") from None
    if not math.isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    if minimum is not None and result < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    if maximum is not None and result > maximum:
        raise ValueError(f"{name} must be at most {maximum}")
    return result


def _row(value, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer")
    if abs(value) > MAX_COORDINATE:
        raise ValueError(f"{name} is outside the supported coordinate range")
    return value


def parse_color(value) -> tuple[int, int, int]:
    if isinstance(value, str):
        name = value.lower()
        if name == "random":
            return tuple(random.randint(0, 255) for _ in range(3))
        if name == "randombright":
            return random.choice(tuple(COLORS.values()))
        if name not in COLORS:
            raise ValueError(f"unsupported color: {value}")
        return COLORS[name]
    if isinstance(value, (list, tuple)) and len(value) == 3:
        channels = []
        for channel in value:
            if isinstance(channel, bool) or not isinstance(channel, int) or not 0 <= channel <= 255:
                raise ValueError("RGB color channels must be integers from 0 to 255")
            channels.append(channel)
        return tuple(channels)
    raise ValueError("color must be a color name or an RGB array")


@dataclass
class Ship:
    shape: str
    x: float
    y: int
    lifetime: float
    go_right: bool
    color: tuple[int, int, int]
    alpha: float = 1.0
    age: float = 0.0
    id: str = ""
    start_x: float | None = None
    target_x: float | None = None
    easing: str = "cubic"
    easing_type: str = "inout"

    def __post_init__(self) -> None:
        if self.start_x is None:
            self.start_x = self.x
        if self.target_x is None:
            self.target_x = self.x

    def edge_alpha(self, width: int, fade_in: float, fade_out: float) -> float:
        alpha = 1.0
        fade_in_px = fade_in * width
        fade_out_px = fade_out * width
        shape_width, _ = shape_dimensions(self.shape)
        right_edge = self.x + shape_width
        if fade_in_px > 0.0:
            if self.go_right and self.x < fade_in_px:
                alpha = min(alpha, max(0.0, self.x / fade_in_px))
            elif not self.go_right:
                distance = width - right_edge
                if distance < fade_in_px:
                    alpha = min(alpha, max(0.0, distance / fade_in_px))
        if fade_out_px > 0.0:
            if self.go_right:
                distance = width - right_edge
                if distance < fade_out_px:
                    alpha = min(alpha, max(0.0, distance / fade_out_px))
            elif self.x < fade_out_px:
                alpha = min(alpha, max(0.0, self.x / fade_out_px))
        return alpha

    def rendered_color(self, width: int, config: Config,
                       background_rgb: tuple[int, int, int] = (0, 0, 0)) -> tuple[int, int, int]:
        factor = min(max(self.edge_alpha(width, config.fade_in, config.fade_out) * self.alpha, 0.0), 1.0)
        return tuple(round(background * (1.0 - factor) + foreground * factor)
                     for foreground, background in zip(self.color, background_rgb))

    def as_dict(self) -> dict:
        return {
            "id": self.id, "shape": self.shape, "x": self.x, "y": self.y,
            "direction": "right" if self.go_right else "left",
            "lifetime": self.lifetime, "age": self.age, "color": list(self.color),
            "alpha": self.alpha, "easing": self.easing,
            "easing_type": self.easing_type, "target_x": self.target_x,
        }


class Animation:
    def __init__(self, config: Config, ships_left=None, ships_right=None) -> None:
        self.config = config
        self.ships_left = tuple(SHIPS_LEFT if ships_left is None else ships_left)
        self.ships_right = tuple(SHIPS_RIGHT if ships_right is None else ships_right)
        self.ships: list[Ship] = []
        self.spawn_clock = 0.0
        self.elapsed = 0.0
        self._next_id = 1

    @property
    def max_ships(self) -> int:
        """Maximum active ships implied by the configured spawn rate and lifetime."""
        return max(1, math.ceil(self.config.lifetime_max * self.config.spawnrate))

    def _id(self) -> str:
        value = f"ship-{self._next_id}"
        self._next_id += 1
        return value

    @staticmethod
    def _color(name: str) -> tuple[int, int, int]:
        return parse_color(name)

    def _make_ship(self, values: dict, width: int, height: int) -> Ship:
        if not isinstance(values, dict):
            raise ValueError("ship definition must be an object")
        allowed = {"x", "y", "shape", "direction", "lifetime", "color", "alpha",
                   "easing", "easing_type", "target_x"}
        unknown = set(values) - allowed
        if unknown:
            raise ValueError(f"unknown ship field(s): {', '.join(sorted(unknown))}")
        direction = values.get("direction", "right")
        if direction not in {"left", "right"}:
            raise ValueError("ship direction must be left or right")
        go_right = direction == "right"
        shape = values.get("shape")
        if shape is None:
            available = self.ships_right if go_right else self.ships_left
            if not available:
                raise ValueError(f"no custom ship shapes configured for direction: {direction}")
            shape = random.choice(available)
        if (not isinstance(shape, str) or not shape or len(shape) > MAX_SHAPE_LENGTH
                or any(ord(char) < 32 and char != "\n" for char in shape)):
            raise ValueError(f"shape must contain 1 to {MAX_SHAPE_LENGTH} printable characters (newlines allowed)")
        shape_width, _ = shape_dimensions(shape)
        x = _number(values.get("x", -shape_width if go_right else width), "x", -MAX_COORDINATE, MAX_COORDINATE)
        y = _row(values.get("y", max(0, height // 2)), "y")
        default_lifetime = random.uniform(self.config.lifetime_min, self.config.lifetime_max)
        lifetime = _number(values.get("lifetime", default_lifetime), "lifetime", 0.01, 86400.0)
        alpha = _number(values.get("alpha", 1.0), "alpha", 0.0, 1.0)
        easing_name = values.get("easing", self.config.easing)
        easing_type = values.get("easing_type", self.config.easing_type)
        if not isinstance(easing_name, str) or not isinstance(easing_type, str):
            raise ValueError("easing and easing_type must be strings")
        easing_name = {"exp": "exponential", "sin": "sine"}.get(easing_name.lower(), easing_name.lower())
        easing_type = easing_type.lower().replace("-", "")
        if easing_name not in {"linear", "quad", "cubic", "exponential", "sine"}:
            raise ValueError("unsupported easing")
        if easing_type not in {"in", "out", "inout"}:
            raise ValueError("easing_type must be in, out, or inout")
        target_default = float(width if go_right else -shape_width)
        target_x = _number(values.get("target_x", target_default), "target_x", -MAX_COORDINATE, MAX_COORDINATE)
        return Ship(shape, x, y, lifetime, go_right, parse_color(values.get("color", self.config.color)),
                    alpha, 0.0, self._id(), x, target_x, easing_name, easing_type)

    def spawn(self, values: dict, width: int, height: int) -> Ship:
        if len(self.ships) >= self.max_ships:
            raise ValueError("ship limit reached")
        ship = self._make_ship(values, width, height)
        self.ships.append(ship)
        return ship

    def spawn_many(self, definitions: list, width: int, height: int) -> list[Ship]:
        if not isinstance(definitions, list) or not definitions:
            raise ValueError("ships must be a non-empty array")
        if len(definitions) > MAX_BATCH:
            raise ValueError(f"spawn_many accepts at most {MAX_BATCH} ships")
        if len(self.ships) + len(definitions) > self.max_ships:
            raise ValueError("ship limit would be exceeded")
        first_id = self._next_id
        try:
            ships = [self._make_ship(item, width, height) for item in definitions]
        except Exception:
            self._next_id = first_id
            raise
        self.ships.extend(ships)
        return ships

    def find_ship(self, ship_id: str) -> Ship:
        for ship in self.ships:
            if ship.id == ship_id:
                return ship
        raise KeyError(f"unknown ship id: {ship_id}")

    def remove_ship(self, ship_id: str) -> None:
        self.ships.remove(self.find_ship(ship_id))

    def update_ship(self, ship_id: str, changes: dict, width: int, height: int) -> Ship:
        ship = self.find_ship(ship_id)
        if not isinstance(changes, dict) or not changes:
            raise ValueError("changes must be a non-empty object")
        values = ship.as_dict()
        values.update(changes)
        values.pop("id", None)
        values.pop("age", None)
        next_id = self._next_id
        try:
            replacement = self._make_ship(values, width, height)
        finally:
            self._next_id = next_id
        replacement.id = ship.id
        replacement.age = 0.0 if "x" in changes else ship.age
        if "x" not in changes:
            replacement.x = ship.x
            replacement.start_x = ship.start_x
        self.ships[self.ships.index(ship)] = replacement
        return replacement

    def update(self, dt: float, width: int, height: int) -> None:
        dt = min(max(dt, 0.0), 0.1)
        self.elapsed += dt
        if self.config.spawnrate > 0 and width > 0 and height > 0 and len(self.ships) < self.max_ships:
            self.spawn_clock += dt
            interval = 1.0 / self.config.spawnrate
            while self.spawn_clock >= interval and len(self.ships) < self.max_ships:
                self.spawn_clock -= interval
                self._spawn(width, height)
        for ship in self.ships:
            ship.age += dt
            progress = min(ship.age / ship.lifetime, 1.0)
            eased = ease(progress, ship.easing, ship.easing_type)
            ship.x = ship.start_x + (ship.target_x - ship.start_x) * eased
        self.ships = [ship for ship in self.ships if ship.age < ship.lifetime]

    def _spawn(self, width: int, height: int) -> None:
        lifetime = random.uniform(self.config.lifetime_min, self.config.lifetime_max)
        go_right = self.config.direction == "right"
        available = self.ships_right if go_right else self.ships_left
        if self.config.direction == "both":
            directions = [direction for direction, shapes in ((True, self.ships_right), (False, self.ships_left)) if shapes]
            if not directions:
                return
            go_right = random.choice(directions)
            available = self.ships_right if go_right else self.ships_left
        elif not available:
            return
        shape = random.choice(available)
        if self.config.alpha_type == "distance":
            maximum = self.config.lifetime_max
            minimum = self.config.lifetime_min
            span = max(0.001, maximum - minimum)
            t = min(max((maximum - lifetime) / span, 0.0), 1.0)
            alpha = self.config.alpha_min + t * (self.config.alpha_max - self.config.alpha_min)
        else:
            alpha = random.uniform(self.config.alpha_min, self.config.alpha_max)
        shape_width, shape_height = shape_dimensions(shape)
        x = float(-shape_width if go_right else width)
        target = float(width if go_right else -shape_width)
        y = random.randrange(max(1, height - shape_height + 1))
        self.ships.append(Ship(shape, x, y, lifetime, go_right,
                               self._color(self.config.color), alpha, 0.0, self._id(),
                               x, target, self.config.easing, self.config.easing_type))

    def visible_ships(self):
        for ship in self.ships:
            yield ship, round(ship.x)
