import tempfile
import unittest
from pathlib import Path
import sys
from unittest.mock import patch

from shiptext.animation import Ship
from shiptext.config import Config, load_config
from shiptext.__main__ import main
from shiptext.terminal import _terminal_background_rgb


class AlphaTests(unittest.TestCase):
    def test_alpha_settings_validate_and_load_from_toml(self):
        config = Config(alpha_type="random", alpha_min=0.25, alpha_max=0.8)
        config.validate()
        self.assertEqual((config.alpha_type, config.alpha_min, config.alpha_max), ("random", 0.25, 0.8))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text(
                '[visual.alpha]\nalpha_type = "distance"\nalpha_min = 0.3\nalpha_max = 0.9\n',
                encoding="utf-8",
            )
            loaded = load_config(path)
            self.assertEqual((loaded.alpha_type, loaded.alpha_min, loaded.alpha_max), ("distance", 0.3, 0.9))

    def test_old_brightness_configuration_is_not_supported(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text("[visual]\nbrightness_min = 0.3\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unknown option"):
                load_config(path)

    def test_runtime_settings_use_namespaced_keys(self):
        config = Config()
        changed = config.with_settings({"visual.alpha.alpha_min": 0.3, "visual.alpha.alpha_max": 0.7, "visual.alpha.alpha_type": "random"})
        self.assertEqual((changed.alpha_min, changed.alpha_max, changed.alpha_type), (0.3, 0.7, "random"))
        self.assertTrue(config.apply_setting("visual.alpha.alpha_min", "0.4"))
        self.assertEqual(config.alpha_min, 0.4)
        self.assertTrue(config.apply_setting("visual.alpha.alpha_type", "random"))
        self.assertEqual(config.alpha_type, "random")
        self.assertFalse(config.apply_setting("bm", "0.4"))

    def test_new_cli_options_are_accepted(self):
        with patch.object(sys, "argv", ["shiptext", "--alpha-min", "0.3", "--alpha-max", "0.8", "--alpha-type", "random"]):
            with patch("shiptext.__main__.run") as run:
                self.assertEqual(main(), 0)
                config = run.call_args.args[0]
                self.assertEqual((config.alpha_min, config.alpha_max, config.alpha_type), (0.3, 0.8, "random"))

    def test_old_cli_options_are_rejected(self):
        for option in ("-bm", "-bx", "-bt", "--brightness-min", "--brightness-max", "--brightness-type"):
            with self.subTest(option=option):
                with patch.object(sys, "argv", ["shiptext", option, "0.5"]):
                    with self.assertRaises(SystemExit):
                        main()

    def test_zero_alpha_and_fade_edges_resolve_to_background(self):
        config = Config(fade_in=0.2, fade_out=0.2)
        ship = Ship("==>", 0.0, 0, 5.0, True, (255, 80, 20), alpha=1.0)
        background = (24, 36, 48)
        self.assertEqual(ship.rendered_color(100, config, background), background)

        ship.x = 97.0
        self.assertEqual(ship.rendered_color(100, config, background), background)

        ship.alpha = 0.0
        ship.x = 50.0
        self.assertEqual(ship.rendered_color(100, config, background), background)

        config.fade_in = 0.0
        config.fade_out = 0.0
        ship.alpha = 0.5
        self.assertEqual(ship.rendered_color(100, config, background), (140, 58, 34))

    def test_terminal_background_query_and_fallback(self):
        class TerminalWithBackground:
            def get_bgcolor(self, timeout, bits):
                return (12, 34, 56)

        class TerminalWithoutBackground:
            def get_bgcolor(self, timeout, bits):
                return (-1, -1, -1)

        self.assertEqual(_terminal_background_rgb(TerminalWithBackground()), (12, 34, 56))
        self.assertEqual(_terminal_background_rgb(TerminalWithoutBackground()), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
