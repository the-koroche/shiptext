import tempfile
import unittest
from pathlib import Path
import sys
from unittest.mock import patch

from shiptext.config import Config, load_config
from shiptext.__main__ import main


class BackgroundColorTests(unittest.TestCase):
    def test_default_preserves_terminal_background(self):
        config = Config()
        config.validate()
        self.assertEqual(config.background_color, "default")

    def test_named_and_random_colors_are_accepted(self):
        for color in ("white", "red", "green", "yellow", "blue", "magenta", "cyan", "random", "randombright"):
            with self.subTest(color=color):
                config = Config(background_color=color)
                config.validate()
                self.assertEqual(config.background_color, color)

    def test_invalid_background_color_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "background_color"):
            Config(background_color="ultraviolet").validate()

    def test_toml_background_color(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text('[visual.background]\ncolor = "magenta"\n', encoding="utf-8")
            self.assertEqual(load_config(path).background_color, "magenta")

    def test_runtime_background_color(self):
        config = Config()
        self.assertEqual(config.with_settings({"visual.background.color": "cyan"}).background_color, "cyan")
        with self.assertRaisesRegex(ValueError, "unknown or unqualified"):
            config.with_settings({"background_color": "red"})

    def test_cli_background_color(self):
        with patch.object(sys, "argv", ["shiptext", "--background-color", "green"]):
            with patch("shiptext.__main__.run") as run:
                self.assertEqual(main(), 0)
                self.assertEqual(run.call_args.args[0].background_color, "green")


if __name__ == "__main__":
    unittest.main()
