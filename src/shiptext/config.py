from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib


@dataclass
class Config:
    fps: int = 60
    spawnrate: float = 10.0
    lifetime: float = 2.5
    direction: str = "right"
    color: str = "white"
    info: bool = False

    def validate(self) -> None:
        if not 1 <= self.fps <= 240:
            raise ValueError("fps must be between 1 and 240")
        if self.spawnrate < 0:
            raise ValueError("spawnrate cannot be negative")
        if self.lifetime <= 0:
            raise ValueError("lifetime must be greater than zero")
        if self.direction not in {"left", "right", "both"}:
            raise ValueError("direction must be left, right, or both")
        if self.color not in {
            "white", "red", "green", "yellow", "blue", "magenta", "cyan",
            "random", "randombright",
        }:
            raise ValueError("unsupported color")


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
