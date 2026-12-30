import io
import sys
import unittest
from unittest.mock import patch

from shiptext.animation import Animation
from shiptext.config import Config
from shiptext.terminal import _draw, _fade_rgb, _visual_mode_for_key


class FakeTerminal:
    does_styling = True
    normal = ""
    bold = ""
    clear = ""

    def move_xy(self, x, y):
        return ""

    def color_rgb(self, r, g, b):
        return f"<FG:{r},{g},{b}>"

    def on_color_rgb(self, r, g, b):
        return f"<BG:{r},{g},{b}>"


class RenderModeTests(unittest.TestCase):
    def test_configuration_accepts_all_render_modes(self):
        for mode in ("default", "depth", "color", "fade"):
            with self.subTest(mode=mode):
                config = Config(visual_mode=mode)
                config.validate()
                self.assertEqual(config.visual_mode, mode)

    def test_numeric_keys_select_all_render_modes(self):
        expected = {
            "1": "default",
            "2": "depth",
            "3": "color",
            "4": "fade",
        }
        for key, mode in expected.items():
            with self.subTest(key=key):
                self.assertEqual(_visual_mode_for_key(key), mode)

    def test_explicit_keypad_keys_select_render_modes(self):
        expected = {
            "KEY_KP_1": "default",
            "KEY_KP_2": "depth",
            "KEY_KP_3": "color",
            "KEY_KP_4": "fade",
        }
        for key, mode in expected.items():
            with self.subTest(key=key):
                self.assertEqual(_visual_mode_for_key(key), mode)

    def test_unrelated_keys_do_not_select_a_render_mode(self):
        for key in ("", "0", "5", "d", "q", "KEY_UP", "KEY_DOWN", "KEY_LEFT"):
            with self.subTest(key=key):
                self.assertIsNone(_visual_mode_for_key(key))

    def test_color_mode_renders_ship_cells_as_color_blocks(self):
        config = Config(color="#FF0000", visual_mode="color", fade_in=0.0, fade_out=0.0, alpha_min=1.0, alpha_max=1.0)
        animation = Animation(config)
        animation.spawn({"shape": "AB", "x": 1, "y": 0, "lifetime": 3.0}, 10, 2)
        output = io.StringIO()
        with patch.object(sys, "stdout", output):
            _draw(FakeTerminal(), animation, config, 60.0, 10, 2)
        rendered = output.getvalue()
        self.assertNotIn("AB", rendered)
        self.assertIn("<BG:255,0,0>", rendered)

    def test_fade_gradient_combines_horizontal_fade_and_vertical_depth(self):
        white = (255, 255, 255)
        black = (0, 0, 0)
        self.assertEqual(_fade_rgb(0, 0, 10, 3, white, black, 0.2, 0.2), black)
        self.assertEqual(_fade_rgb(2, 0, 10, 3, white, black, 0.2, 0.2), white)
        self.assertEqual(_fade_rgb(9, 0, 10, 3, white, black, 0.2, 0.2), black)
        self.assertEqual(_fade_rgb(2, 2, 10, 3, white, black, 0.2, 0.2), black)
        self.assertEqual(_fade_rgb(2, 1, 10, 3, white, black, 0.2, 0.2), (128, 128, 128))

    def test_fade_mode_draws_full_viewport_without_ship_glyphs(self):
        config = Config(color="white", visual_mode="fade", fade_in=0.0, fade_out=0.0)
        animation = Animation(config)
        animation.spawn({"shape": "SHIP", "x": 1, "y": 0, "lifetime": 3.0}, 10, 3)
        output = io.StringIO()
        with patch.object(sys, "stdout", output):
            _draw(FakeTerminal(), animation, config, 60.0, 10, 3)
        rendered = output.getvalue()
        self.assertNotIn("SHIP", rendered)
        self.assertIn("<BG:255,255,255>", rendered)
        self.assertIn("<BG:0,0,0>", rendered)


if __name__ == "__main__":
    unittest.main()
