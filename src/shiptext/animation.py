from __future__ import annotations

from dataclasses import dataclass
import time
import json
import math
import random
from pathlib import Path

from shiptext.colors import parse_color
from shiptext.config import Config, finite_number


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
MAX_BATCH = 256
MAX_SHAPE_LENGTH = 128
DEFAULT_STAR_TYPES = ((".", 45.0), ("·", 40.0), ("*", 15.0))


def shape_dimensions(shape: str) -> tuple[int, int]:
    lines = shape.split("\n")
    return max(map(len, lines), default=0), len(lines)


def load_art(path: str | Path) -> tuple[tuple[str, ...], tuple[str, ...], tuple[tuple[str, float], ...]]:
    try:
        with Path(path).open("r", encoding="utf-8") as stream:
            data = json.load(stream)
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"cannot load art file: {error}") from error
    if not isinstance(data, dict) or not {"ships"} <= set(data) or set(data) - {"ships", "stars"}:
        raise ValueError('art file must contain a "ships" object and may contain a "stars" array')
    ships = data["ships"]
    if not isinstance(ships, dict) or set(ships) != {"left", "right"}:
        raise ValueError('art "ships" must be an object with exactly "left" and "right" arrays')
    result = {}
    for direction in ("left", "right"):
        shapes = ships[direction]
        if not isinstance(shapes, list):
            raise ValueError(f'"ships.{direction}" must be an array')
        if len(shapes) > MAX_BATCH:
            raise ValueError(f'"ships.{direction}" accepts at most {MAX_BATCH} shapes')
        normalized = []
        for index, shape in enumerate(shapes):
            if isinstance(shape, str):
                shape = shape.replace("\\n", "\n")
            elif isinstance(shape, list):
                if not shape or any(not isinstance(line, str) for line in shape):
                    raise ValueError(f'"ships.{direction}[{index}]" must be a non-empty array of strings')
                if any("\n" in line or "\r" in line for line in shape):
                    raise ValueError(f'"ships.{direction}[{index}]" array entries must each represent one line')
                shape = "\n".join(shape)
            else:
                raise ValueError(f'"ships.{direction}[{index}]" must be a string or an array of strings')
            if (not shape or len(shape) > MAX_SHAPE_LENGTH
                    or any(not char.isprintable() and char != "\n" for char in shape)):
                raise ValueError(f'"ships.{direction}[{index}]" must contain 1 to {MAX_SHAPE_LENGTH} printable characters (newlines allowed)')
            if any(len(line) > MAX_SHAPE_LENGTH for line in shape.split("\n")):
                raise ValueError(f'"ships.{direction}[{index}]" has a line longer than {MAX_SHAPE_LENGTH} characters')
            normalized.append(shape)
        result[direction] = tuple(normalized)
    if not result["left"] and not result["right"]:
        raise ValueError('at least one of "ships.left" or "ships.right" must contain a ship shape')
    star_types = DEFAULT_STAR_TYPES
    if "stars" in data:
        definitions = data["stars"]
        if not isinstance(definitions, list) or not definitions or len(definitions) > 256:
            raise ValueError('"stars" must be a non-empty array with at most 256 entries')
        parsed = []
        for index, definition in enumerate(definitions):
            if not isinstance(definition, dict) or set(definition) != {"symbol", "weight"}:
                raise ValueError(f'"stars[{index}]" must contain exactly "symbol" and "weight"')
            symbol = definition["symbol"]
            if not isinstance(symbol, str) or len(symbol) != 1 or symbol.isspace() or not symbol.isprintable():
                raise ValueError(f'"stars[{index}].symbol" must be one printable non-whitespace character')
            weight = _number(definition["weight"], f"stars[{index}].weight", 0.000001, 1_000_000.0)
            parsed.append((symbol, weight))
        star_types = tuple(parsed)
    return result["left"], result["right"], star_types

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
    if kind in {"quart", "quint", "circular", "back", "elastic", "bounce"}:
        def curve(x: float) -> float:
            if x == 0.0 or x == 1.0:
                return x
            if kind == "quart":
                return x ** 4
            if kind == "quint":
                return x ** 5
            if kind == "circular":
                return 1.0 - math.sqrt(1.0 - x * x)
            if kind == "back":
                return 2.70158 * x ** 3 - 1.70158 * x * x
            if kind == "elastic":
                return -(2.0 ** (10.0 * x - 10.0)) * math.sin((10.0 * x - 10.75) * 2.0 * math.pi / 3.0)
            u = 1.0 - x
            if u < 1.0 / 2.75:
                return 1.0 - 7.5625 * u * u
            if u < 2.0 / 2.75:
                return 1.0 - (7.5625 * (u - 1.5 / 2.75) ** 2 + 0.75)
            if u < 2.5 / 2.75:
                return 1.0 - (7.5625 * (u - 2.25 / 2.75) ** 2 + 0.9375)
            return 1.0 - (7.5625 * (u - 2.625 / 2.75) ** 2 + 0.984375)

        if easing_type == "in":
            return curve(t)
        if easing_type == "out":
            return 1.0 - curve(1.0 - t)
        return curve(2.0 * t) / 2.0 if t < 0.5 else 1.0 - curve(2.0 - 2.0 * t) / 2.0
    raise ValueError(f"unknown easing kind: {kind}")


def _number(value, name: str, minimum=None, maximum=None) -> float:
    result = finite_number(value, name)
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



def edge_fade_distances(width: int, go_right: bool, fade_in: float,
                        fade_out: float) -> tuple[float, float]:
    """Return left and right fade widths in terminal cells."""
    return ((fade_in * width, fade_out * width) if go_right
            else (fade_out * width, fade_in * width))


def cell_edge_alpha(width: int, x: float, left: float, right: float,
                    span: int = 1) -> float:
    """Spatial opacity of a cell (or legacy whole-ship span)."""
    alpha = 1.0
    if left > 0.0 and x < left:
        alpha = max(0.0, x / left)
    distance = width - x - span
    if right > 0.0 and distance < right:
        alpha = min(alpha, max(0.0, distance / right))
    return alpha


@dataclass
class TrailParticle:
    x: int
    y: float
    char: str
    color: tuple[int, int, int]
    depth: float
    lifetime: float
    age: float = 0.0
    attenuation: float = 0.5
    trail_alpha: float = 1.0
    fade_alpha: float = 1.0
    # Keep the originating direction and per-ship factors, not the ship itself.
    # Cache the spatial fade until viewport width or fade settings change.
    fade_profile: tuple[bool, float, float] | None = None
    fade_context: tuple[int, float, float] | None = None
    ship_alpha: float = 1.0

    def refresh_edge_alpha(self, context: tuple[int, float, float]) -> None:
        if self.fade_profile is None or self.fade_context == context:
            return
        width, fade_in, fade_out = context
        go_right, in_factor, out_factor = self.fade_profile
        left, right = edge_fade_distances(
            width, go_right, fade_in * in_factor, fade_out * out_factor)
        self.fade_alpha = cell_edge_alpha(width, self.x, left, right)
        self.fade_context = context

    @property
    def alpha(self) -> float:
        return max(0.0, 1.0 - self.age * self.attenuation)

    @property
    def brightness(self) -> float:
        return self.ship_alpha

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
    fade_in_factor: float = 1.0
    fade_out_factor: float = 1.0
    velocity: float = 0.0
    continuation_start_x: float | None = None
    continuation_start_age: float | None = None
    continuation_speed: float | None = None
    depth: float = 0.0
    # Captured range for automatically generated distance alpha only.
    distance_alpha_range: tuple[float, float] | None = None

    def refresh_distance_alpha(self) -> None:
        if self.distance_alpha_range is not None:
            minimum, maximum = self.distance_alpha_range
            self.alpha = maximum - self.depth * (maximum - minimum)
            self.alpha = min(max(self.alpha, minimum), maximum)

    def __post_init__(self) -> None:
        if self.start_x is None:
            self.start_x = self.x
        if self.target_x is None:
            self.target_x = self.x

    def edge_alpha(self, width: int, fade_in: float, fade_out: float,
                   position_x: float | None = None, object_width: int | None = None) -> float:
        x = self.x if position_x is None else position_x
        shape_width = shape_dimensions(self.shape)[0] if object_width is None else object_width
        left, right = edge_fade_distances(width, self.go_right, fade_in, fade_out)
        return cell_edge_alpha(width, x, left, right, shape_width)

    def rendered_color(self, width: int, config: Config,
                       background_rgb: tuple[int, int, int] = (0, 0, 0),
                       ignore_alpha: bool = False) -> tuple[int, int, int]:
        fade_in = config.fade_in * self.fade_in_factor
        fade_out = config.fade_out * self.fade_out_factor
        alpha = self.alpha if config.show_alpha and not ignore_alpha else 1.0
        factor = min(max(self.edge_alpha(width, fade_in, fade_out) * alpha, 0.0), 1.0)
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
    def __init__(self, config: Config, ships_left=None, ships_right=None, star_types=None) -> None:
        self.config = config
        self.ships_left = tuple(SHIPS_LEFT if ships_left is None else ships_left)
        self.ships_right = tuple(SHIPS_RIGHT if ships_right is None else ships_right)
        self.star_types = tuple(DEFAULT_STAR_TYPES if star_types is None else star_types)
        self.stars: list[tuple[int, int, str]] = []
        self._stars_settings: tuple[bool, float] | None = None
        self._stars_viewport_size: tuple[int, int] | None = None
        self.ships: list[Ship] = []
        self.trails: list[TrailParticle] = []
        self.spawn_clock = 0.0
        self._spawn_bounds = None
        self._batch_interval = 0.0
        self._batch_credit = 0.0
        self.elapsed = 0.0
        self._next_id = 1
        self._last_width: int | None = None
        self.last_update_profile: list[tuple[str, float]] = []
        self.last_visible_profile: list[tuple[str, float]] = []


    def _id(self) -> str:
        value = f"ship-{self._next_id}"
        self._next_id += 1
        return value

    @staticmethod
    def _color(name: str) -> tuple[int, int, int]:
        return parse_color(name)

    def _depth_for_lifetime(self, lifetime: float) -> float:
        minimum = self.config.lifetime_min
        maximum = self.config.lifetime_max
        if maximum <= minimum:
            return 0.0
        return min(max((lifetime - minimum) / (maximum - minimum), 0.0), 1.0)

    def _assign_generated_alpha(self, ship: Ship) -> None:
        if self.config.alpha_type == "distance":
            ship.distance_alpha_range = (self.config.alpha_min, self.config.alpha_max)
            ship.refresh_distance_alpha()
        else:
            ship.alpha = random.uniform(self.config.alpha_min, self.config.alpha_max)

    def _fade_factors(self, lifetime: float) -> tuple[float, float]:
        if self.config.fade_type == "random":
            return random.random(), random.random()
        if self.config.fade_type in {"distance", "invdistance"}:
            minimum = self.config.lifetime_min
            maximum = self.config.lifetime_max
            if maximum <= minimum:
                factor = 1.0
            elif self.config.fade_type == "distance":
                factor = (maximum - lifetime) / (maximum - minimum)
            else:
                factor = (lifetime - minimum) / (maximum - minimum)
            factor = min(max(factor, 0.0), 1.0)
            return factor, factor
        return 1.0, 1.0

    def _make_ship(self, values: dict, width: int, height: int) -> Ship:
        if not isinstance(values, dict):
            raise ValueError("ship definition must be an object")
        allowed = {"x", "y", "shape", "direction", "lifetime", "color", "alpha",
                   "easing", "easing_type", "target_x"}
        unknown = set(values) - allowed
        if unknown:
            raise ValueError(f"unknown ship field(s): {', '.join(sorted(unknown))}")
        direction = values.get("direction", "right")
        if not isinstance(direction, str) or direction not in {"left", "right"}:
            raise ValueError("ship direction must be left or right")
        go_right = direction == "right"
        shape = values.get("shape")
        if "shape" not in values:
            available = self.ships_right if go_right else self.ships_left
            if not available:
                raise ValueError(f"no custom ship shapes configured for direction: {direction}")
            shape = random.choice(available)
        if (not isinstance(shape, str) or not shape or len(shape) > MAX_SHAPE_LENGTH
                or any(not char.isprintable() and char != "\n" for char in shape)):
            raise ValueError(f"shape must contain 1 to {MAX_SHAPE_LENGTH} printable characters (newlines allowed)")
        shape_width, _ = shape_dimensions(shape)
        x = _number(values.get("x", -shape_width if go_right else width), "x", -MAX_COORDINATE, MAX_COORDINATE)
        y = _row(values.get("y", max(0, height // 2)), "y")
        default_lifetime = random.uniform(self.config.lifetime_min, self.config.lifetime_max)
        lifetime = _number(values.get("lifetime", default_lifetime), "lifetime", maximum=86400.0)
        if lifetime <= 0:
            raise ValueError("lifetime must be greater than zero")
        alpha = _number(values.get("alpha", 1.0), "alpha", 0.0, 1.0)
        easing_name = values.get("easing", self.config.easing)
        easing_type = values.get("easing_type", self.config.easing_type)
        if not isinstance(easing_name, str) or not isinstance(easing_type, str):
            raise ValueError("easing and easing_type must be strings")
        easing_name = {"exp": "exponential", "sin": "sine", "circ": "circular", "off": "linear"}.get(easing_name.lower(), easing_name.lower())
        easing_type = easing_type.lower().replace("in-out", "inout").replace("both", "inout")
        if easing_name not in {"linear", "quad", "cubic", "quart", "quint", "exponential", "sine", "circular", "back", "elastic", "bounce"}:
            raise ValueError("unsupported easing")
        if easing_type not in {"in", "out", "inout"}:
            raise ValueError("easing_type must be in, out, or inout")
        target_default = float(width if go_right else -shape_width)
        target_x = _number(values.get("target_x", target_default), "target_x", -MAX_COORDINATE, MAX_COORDINATE)
        fade_in_factor, fade_out_factor = self._fade_factors(lifetime)
        ship = Ship(shape, x, y, lifetime, go_right, parse_color(values.get("color", self.config.color)),
                    alpha, 0.0, self._id(), x, target_x, easing_name, easing_type,
                    fade_in_factor, fade_out_factor)
        ship.depth = self._depth_for_lifetime(lifetime)
        if "alpha" not in values:
            self._assign_generated_alpha(ship)
        return ship

    def spawn(self, values: dict, width: int, height: int) -> Ship:
        ship = self._make_ship(values, width, height)
        self.ships.append(ship)
        return ship

    def spawn_many(self, definitions: list, width: int, height: int) -> list[Ship]:
        if not isinstance(definitions, list) or not definitions:
            raise ValueError("ships must be a non-empty array")
        if len(definitions) > MAX_BATCH:
            raise ValueError(f"spawn_many accepts at most {MAX_BATCH} ships")
        first_id = self._next_id
        try:
            ships = [self._make_ship(item, width, height) for item in definitions]
        except Exception:
            self._next_id = first_id
            raise
        self.ships.extend(ships)
        return ships

    def fill(self, width: int, height: int) -> list[Ship]:
        """Build a scene equivalent to one that has been running for lifetime_max seconds."""
        self.ships.clear()
        self.spawn_clock = 0.0
        self._spawn_bounds = None
        self._batch_interval = 0.0
        self._batch_credit = 0.0
        self.elapsed = 0.0
        self._next_id = 1
        self._last_width = width
        if width <= 0 or height <= 0 or self.config.spawn_rate <= 0:
            return []

        # Recreate the normal spawn timeline, newest event first. Since no ship
        # can live longer than lifetime_max, older events cannot still be active.
        event_count = min(math.ceil(self.config.spawn_rate * self.config.lifetime_max), 4096)
        created = []
        for event in range(event_count):
            age = event / self.config.spawn_rate
            direction = self.config.direction
            if direction == "left":
                go_right = False
            elif direction == "right":
                go_right = True
            else:
                go_right = random.random() < direction
            if go_right and not self.ships_right:
                go_right = False
            elif not go_right and not self.ships_left:
                go_right = True

            available = self.ships_right if go_right else self.ships_left
            if not available:
                continue
            shape = random.choice(available)
            shape_width, shape_height = shape_dimensions(shape)
            lifetime = random.uniform(self.config.lifetime_min, self.config.lifetime_max)
            if age >= lifetime:
                continue

            start_x = float(-shape_width if go_right else width)
            target_x = float(width if go_right else -shape_width)
            y = random.randrange(max(1, height - shape_height + 1))
            ship = self._make_ship({
                "x": start_x,
                "y": y,
                "shape": shape,
                "direction": "right" if go_right else "left",
                "lifetime": lifetime,
                "target_x": target_x,
            }, width, height)

            ship.age = age
            progress = age / lifetime
            eased = ease(progress, ship.easing, ship.easing_type)
            ship.x = ship.start_x + (ship.target_x - ship.start_x) * eased
            created.append(ship)

        # Draw farther ships first so nearer ships remain in the foreground.
        created.sort(key=lambda ship: ship.depth, reverse=True)
        self.ships.extend(created)
        return created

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
        if {"id", "age"}.intersection(changes):
            raise ValueError("id and age cannot be changed")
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
        if "lifetime" not in changes:
            replacement.fade_in_factor = ship.fade_in_factor
            replacement.fade_out_factor = ship.fade_out_factor
            replacement.depth = ship.depth
        if "alpha" not in changes:
            replacement.distance_alpha_range = ship.distance_alpha_range
            if "lifetime" in changes:
                replacement.refresh_distance_alpha()
        replacement.age = 0.0 if "x" in changes else ship.age
        if "x" not in changes:
            replacement.x = ship.x
            replacement.start_x = ship.start_x
        motion_fields = {"x", "direction", "lifetime", "easing", "easing_type", "target_x"}
        if not motion_fields.intersection(changes):
            replacement.velocity = ship.velocity
            replacement.continuation_start_x = ship.continuation_start_x
            replacement.continuation_start_age = ship.continuation_start_age
            replacement.continuation_speed = ship.continuation_speed
        self.ships[self.ships.index(ship)] = replacement
        return replacement

    def inherit_stars(self, other: Animation) -> None:
        """Keep the existing star field when creating a new ship animation."""
        self.stars = other.stars.copy()
        self._stars_settings = other._stars_settings
        self._stars_viewport_size = other._stars_viewport_size

    def _ensure_stars(self, width: int, height: int) -> None:
        settings = (self.config.stars, self.config.stars_density)
        if self._stars_settings != settings:
            self._stars_settings = settings
            self.stars = []
            self._stars_viewport_size = None

        if not self.config.stars or width <= 0 or height <= 0 or self.config.stars_density <= 0:
            self.stars = []
            self._stars_viewport_size = (width, height)
            return

        previous_size = self._stars_viewport_size
        if previous_size == (width, height):
            return

        self.stars = [(x, y, symbol) for x, y, symbol in self.stars
                      if 0 <= x < width and 0 <= y < height]

        if previous_size is None:
            new_positions = list(range(width * height))
        else:
            previous_width, previous_height = previous_size
            new_positions = [
                y * width + x
                for y in range(height)
                for x in range(width)
                if x >= previous_width or y >= previous_height
            ]

        new_count = min(len(new_positions), round(len(new_positions) * self.config.stars_density))
        if new_count:
            positions = random.sample(new_positions, new_count)
            symbols, weights = zip(*self.star_types)
            self.stars.extend(
                (position % width, position // width,
                 random.choices(symbols, weights=weights, k=1)[0])
                for position in positions
            )
        self._stars_viewport_size = (width, height)

    def _emit_trail_particles(self, ship: Ship, previous_x: float, width: int) -> None:
        if self.config.trail == "off":
            return
        previous_cell, current_cell = round(previous_x), round(ship.x)
        if previous_cell == current_cell:
            return
        step = 1 if current_cell > previous_cell else -1
        samples = range(previous_cell + step, current_cell + step, step)

        fade_context = (width, self.config.fade_in, self.config.fade_out)
        fade_profile = (ship.go_right, ship.fade_in_factor, ship.fade_out_factor)
        left, right = edge_fade_distances(
            width, ship.go_right, self.config.fade_in * ship.fade_in_factor,
            self.config.fade_out * ship.fade_out_factor)
        tail_cells = []
        for row, line in enumerate(ship.shape.split("\n")):
            columns = [column for column, char in enumerate(line) if char != " "]
            if columns:
                column = min(columns) if ship.go_right else max(columns)
                tail_cells.append((row, column, line[column]))
        if not tail_cells:
            return
        lifetime = max(0.25, self.config.lifetime_max)
        for sample_x in samples:
            for row, column, char in tail_cells:
                self.trails.append(TrailParticle(
                    sample_x + column, ship.y + row, char, ship.color,
                    ship.depth, lifetime,
                    attenuation=self.config.trail_attenuation,
                    trail_alpha=self.config.trail_alpha,
                    fade_alpha=cell_edge_alpha(width, sample_x + column, left, right),
                    fade_profile=fade_profile,
                    fade_context=fade_context,
                    ship_alpha=ship.alpha,
                ))

    def update(self, dt: float, width: int, height: int) -> list[Ship]:
        profile = []
        started = time.perf_counter()
        self._ensure_stars(width, height)
        dt = min(max(dt, 0.0), 0.1)
        self.elapsed += dt
        if self._last_width is not None and width > self._last_width:
            self._continue_ships_after_resize(self._last_width, width)
        self._last_width = width
        bounds = (self.config.spawn_interval_min, self.config.spawn_interval_max)
        if bounds != self._spawn_bounds:
            if self._spawn_bounds is not None:
                self.spawn_clock = 0.0
            self._spawn_bounds = bounds
            self._batch_credit = 0.0
            self._batch_interval = random.uniform(*bounds) if bounds[1] else 0.0
        if self.config.spawn_rate > 0 and width > 0 and height > 0:
            if self._batch_interval > 0:
                remaining = dt
                while remaining > 0:
                    step = min(remaining, self._batch_interval - self.spawn_clock)
                    self.spawn_clock += step
                    self._batch_credit += step * self.config.spawn_rate
                    remaining -= step
                    if self.spawn_clock + 1e-12 >= self._batch_interval:
                        count = math.floor(self._batch_credit + 1e-9)
                        self._batch_credit = max(0.0, self._batch_credit - count)
                        self.spawn_clock = 0.0
                        self._batch_interval = random.uniform(*bounds)
                        for _ in range(count):
                            self._spawn(width, height)
            else:
                self.spawn_clock += dt
                interval = 1.0 / self.config.spawn_rate
                while self.spawn_clock >= interval:
                    self.spawn_clock -= interval
                    self._spawn(width, height)
        profile.append(("World preparation", (time.perf_counter() - started) * 1000.0))

        started = time.perf_counter()
        previous_positions = {ship.id: ship.x for ship in self.ships}
        for ship in self.ships:
            previous_x = ship.x
            ship.age += dt
            if ship.continuation_speed is not None:
                ship.x = ship.continuation_start_x + ship.continuation_speed * (
                    ship.age - ship.continuation_start_age
                )
            else:
                progress = min(ship.age / ship.lifetime, 1.0)
                eased = ease(progress, ship.easing, ship.easing_type)
                ship.x = ship.start_x + (ship.target_x - ship.start_x) * eased
                if dt > 0.0:
                    ship.velocity = (ship.x - previous_x) / dt
        profile.append(("Ships update", (time.perf_counter() - started) * 1000.0))

        started = time.perf_counter()
        if self.config.trail != "off":
            for ship in self.ships:
                self._emit_trail_particles(ship, previous_positions[ship.id], width)
        profile.append(("Emit particles", (time.perf_counter() - started) * 1000.0))

        started = time.perf_counter()
        for particle in self.trails:
            particle.age += dt
        profile.append(("Particles update", (time.perf_counter() - started) * 1000.0))

        started = time.perf_counter()
        self.trails = [particle for particle in self.trails if particle.alpha > 0.0]
        profile.append(("Particles cleanup", (time.perf_counter() - started) * 1000.0))

        started = time.perf_counter()
        survivors = []
        destroyed = []
        for ship in self.ships:
            if ship.continuation_speed is not None:
                alive = ship.x < ship.target_x if ship.go_right else ship.x > ship.target_x
            else:
                alive = ship.age < ship.lifetime
            (survivors if alive else destroyed).append(ship)
        self.ships = survivors
        profile.append(("Ships cleanup", (time.perf_counter() - started) * 1000.0))
        self.last_update_profile = profile
        return destroyed

    def _continue_ships_after_resize(self, old_width: int, new_width: int) -> None:
        if not self.config.continue_after_resize:
            return
        depth_scale = new_width / old_width if old_width > 0 else 1.0
        for ship in self.ships:
            if old_width > 0:
                ship.depth = min(max(ship.depth * depth_scale, 0.0), 1.0)
                ship.refresh_distance_alpha()
            if not ship.go_right:
                continue
            if ship.continuation_speed is None:
                if ship.target_x != old_width:
                    continue
                speed = ship.velocity

                if speed <= 0.0:
                    distance = ship.target_x - ship.start_x
                    speed = distance / ship.lifetime
                ship.continuation_start_x = ship.x
                ship.continuation_start_age = ship.age
                ship.continuation_speed = speed
            elif ship.target_x >= new_width:
                continue
            ship.target_x = float(new_width)

    def _spawn(self, width: int, height: int) -> None:
        lifetime = random.uniform(self.config.lifetime_min, self.config.lifetime_max)
        direction = self.config.direction
        if direction == "left":
            go_right = False
        elif direction == "right":
            go_right = True
        else:
            go_right = random.random() < direction
        if go_right and not self.ships_right:
            go_right = False
        elif not go_right and not self.ships_left:
            go_right = True
        available = self.ships_right if go_right else self.ships_left
        if not available:
            return
        shape = random.choice(available)
        shape_width, shape_height = shape_dimensions(shape)
        x = float(-shape_width if go_right else width)
        target = float(width if go_right else -shape_width)
        y = random.randrange(max(1, height - shape_height + 1))
        fade_in_factor, fade_out_factor = self._fade_factors(lifetime)
        ship = Ship(shape, x, y, lifetime, go_right,
                    self._color(self.config.color), 1.0, 0.0, self._id(),
                    x, target, self.config.easing, self.config.easing_type,
                    fade_in_factor, fade_out_factor)
        ship.depth = self._depth_for_lifetime(lifetime)
        self._assign_generated_alpha(ship)
        self.ships.append(ship)

    def visible_ships(self):
        for ship in sorted(self.ships, key=lambda item: item.depth, reverse=True):
            yield ship, round(ship.x)

    def visible_objects(self, include_trails: bool = True):
        """Yield ships and trail particles by depth without sorting every particle."""
        started = time.perf_counter()
        ships_by_depth = {}
        for ship in self.ships:
            ships_by_depth.setdefault(ship.depth, []).append(ship)

        trails_by_depth = {}
        if include_trails:
            for particle in self.trails:
                trails_by_depth.setdefault(particle.depth, []).append(particle)
        grouping_ms = (time.perf_counter() - started) * 1000.0

        started = time.perf_counter()
        depths = sorted(ships_by_depth.keys() | trails_by_depth.keys(), reverse=True)
        sorting_ms = (time.perf_counter() - started) * 1000.0
        self.last_visible_profile = [("Group objects", grouping_ms), ("Sort depths", sorting_ms)]
        for depth in depths:
            # Preserve the previous tie-breaker: ships render before trails
            # at the same depth, while insertion order remains stable.
            for ship in ships_by_depth.get(depth, ()):
                yield "ship", ship
            for particle in trails_by_depth.get(depth, ()):
                yield "trail", particle
