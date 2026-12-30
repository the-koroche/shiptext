import tempfile
import unittest
from pathlib import Path
import sys
from unittest.mock import patch

from shiptext.animation import Animation
from shiptext.config import Config, load_config
from shiptext.__main__ import build_parser, main


class LifetimeRangeTests(unittest.TestCase):
    def test_defaults(self):
        config = Config()
        config.validate()
        self.assertEqual((config.lifetime_min, config.lifetime_max), (2.0, 5.0))

    def test_toml_infers_missing_bound(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text("[simulation]\nlifetime_min = 4\n", encoding="utf-8")
            config = load_config(path)
            self.assertEqual((config.lifetime_min, config.lifetime_max), (4.0, 6.0))
            path.write_text("[simulation]\nlifetime_max = 8\n", encoding="utf-8")
            config = load_config(path)
            self.assertEqual((config.lifetime_min, config.lifetime_max), (6.0, 8.0))

    def test_minimum_is_clamped_to_maximum(self):
        config = Config(lifetime_min=10, lifetime_max=5)
        config.validate()
        self.assertEqual((config.lifetime_min, config.lifetime_max), (5.0, 5.0))

    def test_non_positive_lifetime_is_rejected(self):
        for minimum, maximum in ((0, 5), (-1, 5), (1, 0), (1, -1)):
            with self.subTest(minimum=minimum, maximum=maximum):
                with self.assertRaisesRegex(ValueError, "greater than zero"):
                    Config(lifetime_min=minimum, lifetime_max=maximum).validate()

    def test_lifetime_cli_option_conflicts_with_range_options(self):
        with patch.object(sys, "argv", ["shiptext", "--lifetime", "5", "-lm", "2"]):
            with self.assertRaises(SystemExit):
                main()

    def test_cli_range_resolution(self):
        cases = [
            (["-lm", "4"], (4.0, 6.0)),
            (["-lx", "8"], (6.0, 8.0)),
            (["--lifetime", "10"], (8.0, 12.0)),
            (["-lm", "10", "-lx", "5"], (5.0, 5.0)),
        ]
        for arguments, expected in cases:
            with self.subTest(arguments=arguments):
                with patch.object(sys, "argv", ["shiptext", *arguments]):
                    with patch("shiptext.__main__.run") as run:
                        self.assertEqual(main(), 0)
                        config = run.call_args.args[0]
                        self.assertEqual((config.lifetime_min, config.lifetime_max), expected)

    def test_runtime_single_bound_infers_other_bound(self):
        config = Config()
        changed = config.with_settings({"simulation.lifetime_min": 7})
        self.assertEqual((changed.lifetime_min, changed.lifetime_max), (7.0, 9.0))
        changed = config.with_settings({"simulation.lifetime_max": 9})
        self.assertEqual((changed.lifetime_min, changed.lifetime_max), (7.0, 9.0))

    def test_each_spawn_gets_a_random_lifetime_in_range(self):
        config = Config(spawn_rate=0, lifetime_min=3, lifetime_max=7)
        animation = Animation(config)
        with patch("shiptext.animation.random.uniform", side_effect=[3.5, 6.5]):
            first = animation.spawn({}, 80, 24)
            second = animation.spawn({}, 80, 24)
        self.assertEqual(first.lifetime, 3.5)
        self.assertEqual(second.lifetime, 6.5)


if __name__ == "__main__":
    unittest.main()
