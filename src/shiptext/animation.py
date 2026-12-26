from __future__ import annotations

from dataclasses import dataclass
import math
import random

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
    "white": (255, 255, 255),
    "red": (255, 70, 70),
    "green": (80, 230, 110),
    "yellow": (255, 220, 70),
    "blue": (90, 140, 255),
    "magenta": (230, 100, 230),
    "cyan": (70, 220, 230),
}


def ease(progress: float, kind: str, easing_type: str) -> float:
    """Map normalized lifetime progress through an easing curve."""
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
        if t == 0.0 or t == 1.0:
            return t
        if t < 0.5:
            return 2.0 ** (20.0 * t - 10.0) / 2.0
        return (2.0 - 2.0 ** (-20.0 * t + 10.0)) / 2.0
    if kind == "sine":
        if easing_type == "in":
            return 1.0 - math.cos(t * math.pi / 2.0)
        if easing_type == "out":
            return math.sin(t * math.pi / 2.0)
        return -(math.cos(math.pi * t) - 1.0) / 2.0
    raise ValueError(f"unknown easing kind: {kind}")


@dataclass
class Ship:
    shape: str
    x: float
    y: int
    lifetime: float
    go_right: bool
    color: tuple[int, int, int]
    brightness: float = 1.0
    age: float = 0.0

    def edge_alpha(self, width: int, fade_in: float, fade_out: float) -> float:
        alpha = 1.0
        fade_in_px = fade_in * width
        fade_out_px = fade_out * width
        right_edge = self.x + len(self.shape)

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

    def rendered_color(self, width: int, config: Config) -> tuple[int, int, int]:
        factor = self.edge_alpha(width, config.fade_in, config.fade_out) * self.brightness
        return tuple(int(channel * factor) for channel in self.color)


class Animation:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.ships: list[Ship] = []
        self.spawn_clock = 0.0
        self.elapsed = 0.0

    @staticmethod
    def _color(name: str) -> tuple[int, int, int]:
        if name == "random":
            return tuple(random.randint(0, 255) for _ in range(3))
        if name == "randombright":
            return random.choice(tuple(COLORS.values()))
        return COLORS[name]

    def update(self, dt: float, width: int, height: int) -> None:
        dt = min(max(dt, 0.0), 0.1)
        self.elapsed += dt
        if self.config.spawnrate > 0 and width > 0 and height > 0:
            self.spawn_clock += dt
            interval = 1.0 / self.config.spawnrate
            while self.spawn_clock >= interval:
                self.spawn_clock -= interval
                self._spawn(width, height)

        for ship in self.ships:
            ship.age += dt
            progress = min(ship.age / ship.lifetime, 1.0)
            eased = ease(progress, self.config.easing, self.config.easing_type)
            travel = width + len(ship.shape)
            ship.x = (
                eased * travel - len(ship.shape) if ship.go_right
                else (1.0 - eased) * travel - len(ship.shape)
            )
        self.ships = [ship for ship in self.ships if ship.age < ship.lifetime]

    def _spawn(self, width: int, height: int) -> None:
        variation = self.config.lifetime_random
        lifetime = max(0.1, self.config.lifetime + random.uniform(-variation, variation))
        go_right = (
            self.config.direction == "right"
            or (self.config.direction == "both" and random.choice((True, False)))
        )
        shape = random.choice(SHIPS_RIGHT if go_right else SHIPS_LEFT)

        if self.config.brightness_type == "distance":
            maximum = self.config.lifetime + variation
            minimum = max(0.01, self.config.lifetime - variation)
            span = max(0.001, maximum - minimum)
            t = min(max((maximum - lifetime) / span, 0.0), 1.0)
            brightness = self.config.brightness_min + t * (
                self.config.brightness_max - self.config.brightness_min
            )
        else:
            brightness = random.uniform(
                self.config.brightness_min, self.config.brightness_max
            )

        self.ships.append(Ship(
            shape=shape,
            x=float(-len(shape) if go_right else width),
            y=random.randrange(height),
            lifetime=lifetime,
            go_right=go_right,
            color=self._color(self.config.color),
            brightness=brightness,
        ))

    def visible_ships(self):
        for ship in self.ships:
            yield ship, round(ship.x)
