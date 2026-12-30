import math

import pytest

from shiptext.animation import Animation
from shiptext.config import Config, load_config
from shiptext.__main__ import build_parser


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("left", "left"),
        ("LEFT", "left"),
        ("right", "right"),
        (0, 0.0),
        (0.2, 0.2),
        (0.5, 0.5),
        (1, 1.0),
    ],
)
def test_config_accepts_direction_values(value, expected):
    config = Config(direction=value)
    config.validate()
    assert config.direction == expected


@pytest.mark.parametrize("value", [-0.01, 1.01, float("nan"), float("inf"), True, "both", "sideways"])
def test_config_rejects_invalid_direction(value):
    with pytest.raises(ValueError):
        Config(direction=value).validate()


def test_runtime_direction_validation():
    config = Config()
    assert config.with_settings({"simulation.direction": 0.25}).direction == 0.25
    assert config.with_settings({"simulation.direction": "LEFT"}).direction == "left"
    with pytest.raises(ValueError):
        config.with_settings({"simulation.direction": 1.5})


def test_toml_direction_number_and_string(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text("[simulation]\ndirection = 0.35\n", encoding="utf-8")
    assert load_config(path).direction == 0.35
    path.write_text('[simulation]\ndirection = "left"\n', encoding="utf-8")
    assert load_config(path).direction == "left"


@pytest.mark.parametrize(
    ("value", "expected"),
    [("0", 0.0), ("0.2", 0.2), ("0.5", 0.5), ("1", 1.0), ("left", "left"), ("right", "right")],
)
def test_cli_parses_direction(value, expected):
    args = build_parser().parse_args(["--direction", value])
    assert args.direction == expected


@pytest.mark.parametrize("value", ["both", "-0.1", "1.1", "nope"])
def test_cli_rejects_invalid_direction(value):
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--direction", value])


@pytest.mark.parametrize(
    ("probability", "roll", "expected_right"),
    [(0.0, 0.0, False), (0.2, 0.19, True), (0.2, 0.2, False), (0.5, 0.4, True), (0.5, 0.6, False), (1.0, 0.99, True)],
)
def test_spawn_uses_rightward_probability(monkeypatch, probability, roll, expected_right):
    monkeypatch.setattr("shiptext.animation.random.random", lambda: roll)
    animation = Animation(Config(direction=probability), ships_left=("L",), ships_right=("R",))
    animation._spawn(80, 24)
    assert animation.ships[0].go_right is expected_right


@pytest.mark.parametrize(
    ("probability", "left", "right", "expected_right"),
    [
        (1.0, (), ("R",), True),
        (0.0, ("L",), (), False),
        (0.0, (), ("R",), True),
        (1.0, ("L",), (), False),
    ],
)
def test_spawn_falls_back_to_available_custom_direction(
    monkeypatch, probability, left, right, expected_right
):
    monkeypatch.setattr("shiptext.animation.random.random", lambda: 0.99)
    animation = Animation(Config(direction=probability), ships_left=left, ships_right=right)
    animation._spawn(80, 24)
    assert animation.ships[0].go_right is expected_right
