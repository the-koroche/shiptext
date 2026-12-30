import sys
import unittest
from unittest.mock import patch

from shiptext.animation import Animation
from shiptext.config import Config
from shiptext.__main__ import build_parser, main
from shiptext.terminal import _is_fill_key


class AnimationPrefillTests(unittest.TestCase):
    def test_fill_replaces_scene_with_ships_at_different_lifecycle_stages(self):
        config = Config(spawn_rate=10, lifetime_min=2, lifetime_max=5,
                        direction=0.5, alpha_min=0.2, alpha_max=1.0)
        animation = Animation(config)
        animation.spawn({"x": 1, "y": 1}, 40, 12)

        ships = animation.fill(40, 12)

        self.assertGreater(len(ships), 0)
        self.assertEqual(animation.ships, ships)
        self.assertEqual(animation.elapsed, 0.0)
        self.assertEqual(animation.spawn_clock, 0.0)
        self.assertEqual(len({ship.id for ship in ships}), len(ships))
        self.assertTrue(all(0.0 <= ship.age < ship.lifetime for ship in ships))
        self.assertTrue(all(config.lifetime_min <= ship.lifetime <= config.lifetime_max
                            for ship in ships))
        self.assertTrue(all(config.alpha_min <= ship.alpha <= config.alpha_max
                            for ship in ships))
        self.assertTrue(all(0 <= ship.y < 12 for ship in ships))
        self.assertTrue(all(0 <= ship.y < 12 for ship in ships))
        self.assertLessEqual(len(ships), 50)
        self.assertGreater(len({round(ship.age / ship.lifetime, 2) for ship in ships}), 1)
        self.assertEqual([ship.lifetime for ship in ships],
                         sorted((ship.lifetime for ship in ships), reverse=True))

    def test_fill_respects_spawn_rate_times_maximum_lifetime(self):
        config = Config(spawn_rate=110, lifetime_min=5, lifetime_max=5)
        animation = Animation(config)

        ships = animation.fill(160, 40)

        self.assertEqual(len(ships), 550)
        self.assertLessEqual(len(ships), config.spawn_rate * config.lifetime_max)

    def test_fill_with_zero_spawn_rate_clears_existing_ships(self):
        animation = Animation(Config(spawn_rate=0))
        animation.spawn({}, 20, 5)
        self.assertEqual(animation.fill(20, 5), [])
        self.assertEqual(animation.ships, [])

    def test_fill_handles_empty_viewport_and_clears_existing_ships(self):
        animation = Animation(Config(spawn_rate=0))
        animation.spawn({}, 20, 5)
        self.assertEqual(animation.fill(0, 5), [])
        self.assertEqual(animation.ships, [])

    def test_fill_key_supports_english_and_russian_layouts(self):
        for key in ("f", "F", "а", "А"):
            with self.subTest(key=key):
                self.assertTrue(_is_fill_key(key))
        for key in ("r", "R", "ф", "я"):
            with self.subTest(key=key):
                self.assertFalse(_is_fill_key(key))

    def test_prefill_cli_flag_is_forwarded_to_runtime(self):
        self.assertTrue(build_parser().parse_args(["--prefill"]).prefill)
        with patch.object(sys, "argv", ["shiptext", "--prefill"]):
            with patch("shiptext.__main__.run") as run:
                self.assertEqual(main(), 0)
        self.assertTrue(run.call_args.kwargs["prefill"])


if __name__ == "__main__":
    unittest.main()
