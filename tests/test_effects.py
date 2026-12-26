import unittest

from shiptext.animation import Ship
from shiptext.config import Config


class EffectsTests(unittest.TestCase):
    def make_ship(self, x, go_right=True):
        return Ship("==>", x, 0, 2.0, go_right, (200, 100, 50), brightness=0.5)

    def test_fade_in_at_entry_edge(self):
        config = Config(fade_in=0.5, fade_out=0.0)
        ship = self.make_ship(0.0, True)
        self.assertEqual(ship.rendered_color(100, config), (0, 0, 0))
        ship.x = 25.0
        self.assertEqual(ship.rendered_color(100, config), (50, 25, 12))

    def test_fade_out_at_exit_edge(self):
        config = Config(fade_in=0.0, fade_out=0.5)
        ship = self.make_ship(97.0, True)
        self.assertEqual(ship.edge_alpha(100, 0.0, 0.5), 0.0)

    def test_reverse_direction_edges(self):
        config = Config(fade_in=0.5, fade_out=0.0)
        ship = self.make_ship(97.0, False)
        self.assertEqual(ship.edge_alpha(100, config.fade_in, config.fade_out), 0.0)

    def test_brightness_validation(self):
        with self.assertRaises(ValueError):
            Config(brightness_min=0.8, brightness_max=0.2).validate()
        with self.assertRaises(ValueError):
            Config(brightness_type="other").validate()


if __name__ == "__main__":
    unittest.main()
