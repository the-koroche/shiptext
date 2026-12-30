import io
import sys
import unittest
from unittest.mock import patch

from shiptext.animation import Animation
from shiptext.config import Config
from shiptext.__main__ import main
from shiptext.terminal import _depth_rgb, _draw, _is_depth_key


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


class DepthModeTests(unittest.TestCase):
    def test_lifetime_maps_to_grayscale(self):
        self.assertEqual(_depth_rgb(2.0, 2.0, 5.0), (255, 255, 255))
        self.assertEqual(_depth_rgb(5.0, 2.0, 5.0), (0, 0, 0))
        self.assertEqual(_depth_rgb(3.5, 2.0, 5.0), (128, 128, 128))

    def test_lifetime_outside_range_is_clamped(self):
        self.assertEqual(_depth_rgb(1.0, 2.0, 5.0), (255, 255, 255))
        self.assertEqual(_depth_rgb(8.0, 2.0, 5.0), (0, 0, 0))

    def test_equal_lifetime_bounds_are_white(self):
        self.assertEqual(_depth_rgb(4.0, 4.0, 4.0), (255, 255, 255))

    def test_depth_keys_support_english_and_russian_layouts(self):
        for key in ("d", "D", "в", "В"):
            self.assertTrue(_is_depth_key(key))
        for key in ("q", "Q", "й", "a", ""):
            self.assertFalse(_is_depth_key(key))

    def test_depth_render_uses_only_background_color_and_ship_shape_size(self):
        config = Config(lifetime_min=2.0, lifetime_max=5.0, fade_in=1.0, fade_out=1.0,
                        alpha_min=0.0, alpha_max=0.0, alpha_type="random", info="simple", visual_mode="depth")
        animation = Animation(config)
        animation.spawn({"shape": "###\n##", "x": 1, "y": 0, "lifetime": 3.5}, 20, 3)
        output = io.StringIO()
        with patch.object(sys, "stdout", output):
            _draw(FakeTerminal(), animation, config, 60.0, 20, 3)
        rendered = output.getvalue()
        self.assertIn("<BG:0,0,0>", rendered)
        self.assertIn("<BG:128,128,128>", rendered)
        self.assertNotIn("<FG:", rendered)
        self.assertNotIn("#", rendered)
        self.assertIn("FPS", rendered)
        self.assertIn("Ships", rendered)

    def test_depth_cli_flag_starts_in_depth_mode(self):
        with patch.object(sys, "argv", ["shiptext", "--visual-mode", "depth"]):
            with patch("shiptext.__main__.run") as run:
                self.assertEqual(main(), 0)
                self.assertEqual(run.call_args.args[0].visual_mode, "depth")


if __name__ == "__main__":
    unittest.main()
