import pytest

from shiptext.animation import Animation
from shiptext.config import Config, load_config


def test_right_moving_ship_continues_at_current_speed_after_width_increase():
    animation = Animation(Config(spawn_rate=0, lifetime_min=4, lifetime_max=4, continue_after_resize=True))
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
    assert Config().continue_after_resize is False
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



def test_width_increase_scales_existing_ship_depth_proportionally():
    animation = Animation(Config(spawn_rate=0, lifetime_min=2, lifetime_max=6, continue_after_resize=True))
    ship = animation.spawn({"x": 0, "shape": ">", "direction": "right", "lifetime": 4}, 120, 24)
    assert ship.depth == pytest.approx(0.5)
    animation.update(0.1, 120, 24)
    animation.update(0.1, 180, 24)
    assert ship.depth == pytest.approx(0.75)
    animation.update(0.1, 240, 24)
    assert ship.depth == pytest.approx(1.0)


def test_width_decrease_does_not_change_existing_ship_depth():
    animation = Animation(Config(spawn_rate=0, lifetime_min=2, lifetime_max=6))
    ship = animation.spawn({"x": 0, "shape": ">", "direction": "right", "lifetime": 4}, 180, 24)
    animation.update(0.1, 180, 24)
    animation.update(0.1, 120, 24)
    assert ship.depth == pytest.approx(0.5)


def test_new_ships_keep_their_default_depth_after_resize():
    animation = Animation(Config(spawn_rate=0, lifetime_min=2, lifetime_max=6, continue_after_resize=True))
    old_ship = animation.spawn({"x": 0, "shape": ">", "direction": "right", "lifetime": 4}, 120, 24)
    animation.update(0.1, 120, 24)
    animation.update(0.1, 180, 24)
    new_ship = animation.spawn({"x": 0, "shape": ">", "direction": "right", "lifetime": 4}, 180, 24)
    assert old_ship.depth == pytest.approx(0.75)
    assert new_ship.depth == pytest.approx(0.5)



def test_width_increase_scales_depth_of_all_existing_ships():
    animation = Animation(Config(spawn_rate=0, lifetime_min=2, lifetime_max=6, continue_after_resize=True))
    right_ship = animation.spawn(
        {"x": 0, "shape": ">", "direction": "right", "lifetime": 4}, 120, 24
    )
    left_ship = animation.spawn(
        {"x": 60, "shape": "<", "direction": "left", "lifetime": 4}, 120, 24
    )

    animation.update(0.1, 120, 24)
    animation.update(0.1, 180, 24)

    assert right_ship.depth == pytest.approx(0.75)
    assert left_ship.depth == pytest.approx(0.75)
    assert right_ship.target_x == 180
    assert left_ship.target_x == -1
    assert left_ship.continuation_speed is None


def test_disabling_resize_continuation_also_keeps_existing_depth():
    animation = Animation(Config(
        spawn_rate=0,
        lifetime_min=2,
        lifetime_max=6,
        continue_after_resize=False,
    ))
    ship = animation.spawn(
        {"x": 0, "shape": ">", "direction": "right", "lifetime": 4}, 120, 24
    )
    animation.update(0.1, 120, 24)
    animation.update(0.1, 180, 24)

    assert ship.depth == pytest.approx(0.5)


def test_continued_ship_is_not_destroyed_at_original_lifetime():
    animation = Animation(Config(spawn_rate=0, lifetime_min=0.1, lifetime_max=0.1, continue_after_resize=True))
    ship = animation.spawn(
        {"x": 0, "shape": ">", "direction": "right", "lifetime": 0.1, "target_x": 1},
        1,
        24,
    )

    assert animation.update(0.05, 1, 24) == []
    animation.update(0.05, 2, 24)

    assert ship in animation.ships
    assert ship.age >= ship.lifetime
    assert animation.update(0.05, 2, 24) == []
    destroyed = animation.update(0.05, 2, 24)

    assert destroyed == [ship]
    assert animation.ships == []


def test_continued_ship_extends_again_after_shrink_then_growth():
    animation = Animation(Config(spawn_rate=0, lifetime_min=4, lifetime_max=4, continue_after_resize=True))
    ship = animation.spawn(
        {"x": 0, "shape": ">", "direction": "right", "lifetime": 4}, 120, 24
    )

    animation.update(0.1, 120, 24)
    animation.update(0.1, 180, 24)
    assert ship.target_x == 180

    animation.update(0.1, 120, 24)
    assert ship.target_x == 180

    animation.update(0.1, 150, 24)
    assert ship.target_x == 180

    animation.update(0.1, 240, 24)
    assert ship.target_x == 240
