import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from shiptext.animation import Animation
from shiptext.config import Config, load_config
from shiptext.terminal import _spawn_from_click


class MouseSpawnTests(unittest.TestCase):
    def test_mouse_spawning_is_enabled_by_default(self):
        self.assertTrue(Config().spawn_ship_on_click)

    def test_mouse_spawning_can_be_disabled_in_toml(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text("[input]\nspawn_ship_on_click = false\n", encoding="utf-8")
            self.assertFalse(load_config(path).spawn_ship_on_click)

    def test_mouse_spawning_setting_requires_boolean(self):
        with self.assertRaisesRegex(ValueError, "spawn_ship_on_click must be a boolean"):
            Config(spawn_ship_on_click="false").validate()

    def test_left_click_spawns_at_viewport_relative_coordinates(self):
        config = Config(direction="right")
        animation = Animation(config)
        event = Mock()
        event.is_mouse_left.return_value = True
        event.mouse_xy = (14, 9)

        self.assertTrue(_spawn_from_click(event, animation, 4, 3, 40, 20))
        ship = animation.ships[0]
        self.assertEqual((ship.x, ship.y), (10, 6))
        self.assertTrue(ship.go_right)

    def test_spawned_ship_easing_starts_at_its_horizontal_position(self):
        config = Config(direction="right", easing="cubic", easing_type="in")
        animation = Animation(config, ships_right=("R",))
        ship = animation.spawn_at(39, 5, 80, 20)

        self.assertAlmostEqual(ship.x, 39)
        self.assertAlmostEqual(ship.start_x, -1)
        self.assertAlmostEqual(ship.age / ship.lifetime, (40 / 81) ** (1 / 3))

        previous_x = ship.x
        animation.update(0.01, 80, 20)
        self.assertGreater(ship.x, previous_x)

    def test_leftward_spawn_uses_position_along_leftward_path(self):
        config = Config(direction="left", easing="cubic", easing_type="in")
        animation = Animation(config, ships_left=("L",))
        ship = animation.spawn_at(39, 5, 80, 20)

        self.assertAlmostEqual(ship.x, 39)
        self.assertAlmostEqual(ship.start_x, 80)
        self.assertAlmostEqual(ship.age / ship.lifetime, (41 / 81) ** (1 / 3))

    def test_click_outside_viewport_is_ignored(self):
        animation = Animation(Config())
        event = Mock()
        event.is_mouse_left.return_value = True
        event.mouse_xy = (2, 9)

        self.assertFalse(_spawn_from_click(event, animation, 4, 3, 40, 20))
        self.assertEqual(animation.ships, [])

    def test_non_left_click_is_ignored(self):
        animation = Animation(Config())
        event = Mock()
        event.is_mouse_left.return_value = False

        self.assertFalse(_spawn_from_click(event, animation, 0, 0, 40, 20))
        self.assertEqual(animation.ships, [])


if __name__ == "__main__":
    unittest.main()
