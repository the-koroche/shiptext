import pytest

from shiptext.animation import Animation
from shiptext.config import Config, load_config


def test_right_moving_ship_continues_at_current_speed_after_width_increase():
    animation = Animation(Config(spawn_rate=0, lifetime_min=4, lifetime_max=4))
    ship = animation.spawn(
        {"x": 0, "shape": ">", "direction": "right", "lifetime": 4},
        120,
        24,
    )

    animation.update(0.5, 120, 24)
    speed_before_resize = ship.velocity
    x_before_resize = ship.x
    assert speed_before_resize > 0

    animation.update(0.1, 180, 24)
    assert ship.x == pytest.approx(x_before_resize + speed_before_resize * 0.1)
    assert ship.target_x == 180

    animation.update(0.1, 180, 24)
    assert ship.x == pytest.approx(x_before_resize + speed_before_resize * 0.2)


def test_resize_continuation_can_be_disabled():
    animation = Animation(Config(
        spawn_rate=0,
        lifetime_min=4,
        lifetime_max=4,
        continue_after_resize=False,
    ))
    ship = animation.spawn(
        {"x": 0, "shape": ">", "direction": "right", "lifetime": 4},
        120,
        24,
    )

    animation.update(0.5, 120, 24)
    old_target = ship.target_x
    animation.update(0.1, 180, 24)

    assert ship.target_x == old_target
    assert ship.continuation_speed is None


def test_resize_continuation_setting_is_toml_only(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(
        "[simulation]\ncontinue_after_resize = false\n",
        encoding="utf-8",
    )

    assert load_config(path).continue_after_resize is False
    assert Config().continue_after_resize is True
    with pytest.raises(ValueError, match="startup-only"):
        Config().with_settings({"simulation.continue_after_resize": False})
    assert Config().apply_setting("simulation.continue_after_resize", "false") is False


def test_resize_continuation_setting_requires_boolean(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(
        '[simulation]\ncontinue_after_resize = "false"\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="continue_after_resize must be a boolean"):
        load_config(path)
