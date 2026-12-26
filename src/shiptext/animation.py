from __future__ import annotations

from dataclasses import dataclass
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


@dataclass
class Ship:
    shape: str
    x: float
    y: int
    speed: float
    color: tuple[int, int, int]
    age: float = 0.0


class Animation:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.ships: list[Ship] = []
        self.spawn_clock = 0.0
        self.elapsed = 0.0

    @staticmethod
    def _color(name: str) -> tuple[int, int, int]:
        if name == "random":
            return tuple(random.randint(80, 255) for _ in range(3))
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
            ship.x += ship.speed * dt
        self.ships = [
            ship for ship in self.ships
            if ship.age < self.config.lifetime
            and -len(ship.shape) <= ship.x <= width
        ]

    def _spawn(self, width: int, height: int) -> None:
        go_right = (
            self.config.direction == "right"
            or (self.config.direction == "both" and random.choice((True, False)))
        )
        shape = random.choice(SHIPS_RIGHT if go_right else SHIPS_LEFT)
        travel = width + len(shape)
        speed = travel / self.config.lifetime
        x = -len(shape) if go_right else width
        self.ships.append(Ship(
            shape=shape,
            x=float(x),
            y=random.randrange(height),
            speed=speed if go_right else -speed,
            color=self._color(self.config.color),
        ))

    def visible_ships(self):
        for ship in self.ships:
            yield ship, round(ship.x)
