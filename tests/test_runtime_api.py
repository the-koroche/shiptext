import unittest

from shiptext.animation import Animation
from shiptext.config import Config


class RuntimeApiModelTests(unittest.TestCase):
    def test_custom_ship_uses_requested_position_and_properties(self):
        animation = Animation(Config(spawnrate=0))
        ship = animation.spawn({
            "x": 12.5, "y": 4, "shape": "<==>", "direction": "right",
            "lifetime": 3, "color": [10, 20, 30], "brightness": 0.4,
            "easing": "linear", "target_x": 80,
        }, 100, 30)
        self.assertEqual(ship.x, 12.5)
        self.assertEqual(ship.y, 4)
        self.assertEqual(ship.color, (10, 20, 30))
        self.assertEqual(ship.target_x, 80)
        animation.update(0.1, 100, 30)
        self.assertAlmostEqual(ship.x, 12.5 + (80 - 12.5) * (0.1 / 3))

    def test_spawn_many_is_atomic(self):
        animation = Animation(Config(spawnrate=0))
        with self.assertRaises(ValueError):
            animation.spawn_many([{"x": 0, "y": 0}, {"x": 0, "y": 0, "brightness": 2}], 80, 24)
        self.assertEqual(animation.ships, [])
        first = animation.spawn({"x": 1, "y": 2}, 80, 24)
        self.assertEqual(first.id, "ship-1")

    def test_update_and_remove_ship(self):
        animation = Animation(Config(spawnrate=0))
        ship = animation.spawn({"x": 1, "y": 2, "shape": ">"}, 80, 24)
        updated = animation.update_ship(ship.id, {"x": 20, "y": 5, "brightness": 0.3}, 80, 24)
        self.assertEqual(updated.x, 20)
        self.assertEqual(updated.y, 5)
        self.assertEqual(updated.brightness, 0.3)
        animation.remove_ship(ship.id)
        self.assertEqual(animation.ships, [])

    def test_runtime_settings_are_validated_atomically(self):
        config = Config()
        with self.assertRaises(ValueError):
            config.with_settings({"fps": 30, "brightness_min": 1.2})
        self.assertEqual(config.fps, 60)
        changed = config.with_settings({"fps": 30, "fade-in": 0.2})
        self.assertEqual(changed.fps, 30)
        self.assertEqual(changed.fade_in, 0.2)


if __name__ == "__main__":
    unittest.main()
