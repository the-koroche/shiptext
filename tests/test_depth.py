import io
import sys
import unittest
from unittest.mock import patch

from shiptext.animation import Animation
from shiptext.config import Config
from shiptext.__main__ import main
from shiptext.terminal import _draw


class FakeTerminal:
    does_styling = True
    home = "<HOME>"
    normal = "<NORMAL>"
    bold = "<BOLD>"

    def move_xy(self, x, y):
        return f"<MOVE:{x},{y}>"

    def color_rgb(self, r, g, b):
        return f"<FG:{r},{g},{b}>"

    def on_color_rgb(self, r, g, b):
        return f"<BG:{r},{g},{b}>"


class AlphaRenderFlagTests(unittest.TestCase):
    def test_alpha_shading_preserves_ship_shape_and_color(self):
        config = Config(color="#ff0000", info="off", show_alpha=True, show_fade=False)
        animation = Animation(config)
        ship = animation.spawn({"shape": "###\\n##", "x": 1, "y": 0, "lifetime": 3.5}, 20, 3)
        ship.depth = 0.9
        ship.alpha = 0.5
        output = io.StringIO()
        with patch.object(sys, "stdout", output):
            _draw(FakeTerminal(), animation, config, 60.0, 20, 3)
        rendered = output.getvalue()
        self.assertIn("<FG:128,0,0>", rendered)
        self.assertIn("###", rendered)
        self.assertIn("##", rendered)

    def test_alpha_disabled_does_not_dim_objects(self):
        config = Config(color="#ff0000", show_alpha=False, show_fade=False)
        animation = Animation(config)
        ship = animation.spawn({"shape": "X", "x": 1, "y": 0, "lifetime": 3.5}, 20, 3)
        ship.depth = 0.95
        output = io.StringIO()
        with patch.object(sys, "stdout", output):
            _draw(FakeTerminal(), animation, config, 60.0, 20, 3)
        self.assertIn("<FG:255,0,0>", output.getvalue())

    def test_show_alpha_cli_flag_enables_alpha_rendering(self):
        with patch.object(sys, "argv", ["shiptext", "--show-alpha"]):
            with patch("shiptext.__main__.run") as run:
                self.assertEqual(main(), 0)
                self.assertTrue(run.call_args.args[0].show_alpha)


if __name__ == "__main__":
    unittest.main()
