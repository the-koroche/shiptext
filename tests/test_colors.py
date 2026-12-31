import pytest

from shiptext.colors import BRIGHT_COLORS, parse_color
from shiptext.config import Config, load_config
from shiptext.animation import Animation


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("red", (255, 70, 70)),
        ("brightred", (255, 85, 85)),
        ("brightcyan", (85, 255, 255)),
        ("gray", (128, 128, 128)),
        ("#7B2CFF", (123, 44, 255)),
        ("#abc", (170, 187, 204)),
        ("rgb(123,44,255)", (123, 44, 255)),
        ("rgb( 1, 2, 3 )", (1, 2, 3)),
        ("ansi256(0)", (0, 0, 0)),
        ("ansi256(15)", (255, 255, 255)),
        ("ansi256(16)", (0, 0, 0)),
        ("ansi256(196)", (255, 0, 0)),
        ("color256(231)", (255, 255, 255)),
        ("ansi256(232)", (8, 8, 8)),
        ("ansi256(255)", (238, 238, 238)),
    ],
)
def test_parse_color_formats(value, expected):
    assert parse_color(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "#12",
        "#12345",
        "#gggggg",
        "rgb(256,0,0)",
        "rgb(-1,0,0)",
        "rgb(1,2)",
        "ansi256(256)",
        "ansi256(-1)",
        "unknown",
    ],
)
def test_parse_color_rejects_invalid_values(value):
    with pytest.raises(ValueError):
        parse_color(value)


def test_randombright_uses_bright_palette(monkeypatch):
    monkeypatch.setattr("shiptext.colors.random.choice", lambda values: values[0])
    assert parse_color("randombright") == BRIGHT_COLORS[0]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("color", "#7B2CFF"),
        ("color", "rgb(123,44,255)"),
        ("color", "ansi256(123)"),
        ("color", "brightcyan"),
        ("background_color", "#101018"),
        ("background_color", "ansi256(232)"),
    ],
)
def test_config_accepts_expanded_colors(field, value):
    config = Config(**{field: value})
    config.validate()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("color", "rgb(999,0,0)"),
        ("color", "ansi256(300)"),
        ("background_color", "#nope"),
    ],
)
def test_config_rejects_invalid_expanded_colors(field, value):
    config = Config(**{field: value})
    with pytest.raises(ValueError):
        config.validate()



def test_toml_and_runtime_color_settings(tmp_path):
    path = tmp_path / "colors.toml"
    path.write_text(
        '[visual.ships]\ncolor = "#7B2CFF"\n[visual.background]\ncolor = "ansi256(232)"\n',
        encoding="utf-8",
    )
    config = load_config(path)
    assert config.color == "#7b2cff"
    assert config.background_color == "ansi256(232)"

    updated = config.with_settings({"visual.ships.color": "rgb(1,2,3)", "visual.background.color": "brightblue"})
    assert updated.color == "rgb(1,2,3)"
    assert updated.background_color == "brightblue"


def test_manual_ship_accepts_expanded_color():
    animation = Animation(Config())
    ship = animation.spawn(
        {"shape": "=>", "direction": "right", "color": "#7B2CFF"},
        80,
        24,
    )
    assert ship.color == (123, 44, 255)



def test_config_validation_does_not_resolve_random_colors(monkeypatch):
    def unexpected(*args, **kwargs):
        raise AssertionError("random color should only be resolved when rendered")

    monkeypatch.setattr("shiptext.colors.random.randint", unexpected)
    monkeypatch.setattr("shiptext.colors.random.choice", unexpected)
    Config(color="random", background_color="randombright").validate()
