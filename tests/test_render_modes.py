import io
import sys
import unittest
from unittest.mock import patch

from shiptext.animation import Animation
from shiptext.config import Config
from shiptext.terminal import _draw, _fade_frame, _fade_rgb, _visual_mode_for_key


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
        for mode in ("normal", "no-shape", "depth", "no-depth", "color", "fade"):
            with self.subTest(mode=mode):
                config = Config(visual_mode=mode)
                config.validate()
                self.assertEqual(config.visual_mode, mode)

    def test_numeric_keys_select_all_render_modes(self):
        expected = {
            "1": "normal",
            "2": "no-shape",
            "3": "depth",
            "4": "no-depth",
            "5": "color",
            "6": "fade",
        }
        for key, mode in expected.items():
            with self.subTest(key=key):
                self.assertEqual(_visual_mode_for_key(key), mode)

    def test_explicit_keypad_keys_select_render_modes(self):
        expected = {
            "KEY_KP_1": "normal",
            "KEY_KP_2": "no-shape",
            "KEY_KP_3": "depth",
            "KEY_KP_4": "no-depth",
            "KEY_KP_5": "color",
            "KEY_KP_6": "fade",
        }
        for key, mode in expected.items():
            with self.subTest(key=key):
                self.assertEqual(_visual_mode_for_key(key), mode)

    def test_unrelated_keys_do_not_select_a_render_mode(self):
        for key in ("", "0", "7", "d", "q", "KEY_UP", "KEY_DOWN", "KEY_LEFT"):
            with self.subTest(key=key):
                self.assertIsNone(_visual_mode_for_key(key))

    def test_static_stars_are_rendered_with_configured_color(self):
        config = Config(stars=True, stars_color="#ffeeee")
        animation = Animation(config)
        animation.update(0.0, 20, 10)
        self.assertEqual(len(animation.stars), 2)
        output = io.StringIO()
        with patch.object(sys, "stdout", output):
            _draw(FakeTerminal(), animation, config, 60.0, 20, 10)
        self.assertIn("<FG:255,238,238>", output.getvalue())

    def test_stars_are_hidden_in_depth_and_fade_modes(self):
        for mode in ("depth", "fade"):
            with self.subTest(mode=mode):
                config = Config(stars=True, visual_mode=mode, info="off")
                animation = Animation(config, star_types=(("Z", 1.0),))
                animation.update(0.0, 20, 10)
                self.assertTrue(animation.stars)
                output = io.StringIO()
                with patch.object(sys, "stdout", output):
                    _draw(FakeTerminal(), animation, config, 60.0, 20, 10)
                self.assertNotIn("Z", output.getvalue())

    def test_depth_mode_preserves_spaces_in_multiline_ship_shapes(self):
        config = Config(visual_mode="depth", info="off")
        animation = Animation(config)
        animation.spawn({"shape": "A B", "x": 1, "y": 0,
                         "lifetime": config.lifetime_min}, 10, 2)
        output = io.StringIO()
        with patch.object(sys, "stdout", output):
            _draw(FakeTerminal(), animation, config, 60.0, 10, 2)
        # The two occupied cells are separated by a space, so they must
        # produce two independent depth-color runs rather than one solid bar.
        self.assertEqual(output.getvalue().count("<BG:255,255,255>"), 2)

    def test_star_field_is_preserved_when_viewport_resizes(self):
        config = Config(stars=True, stars_density=0.1)
        animation = Animation(config)
        animation.update(0.0, 20, 10)
        original = set(animation.stars)
        self.assertEqual(len(original), 20)

        animation.update(0.0, 30, 12)
        expanded = set(animation.stars)
        self.assertTrue(original <= expanded)
        self.assertEqual(len(expanded), 36)
        added = expanded - original
        self.assertTrue(added)
        self.assertTrue(all(x >= 20 or y >= 10 for x, y, _ in added))
        self.assertEqual(len(added), 16)

        animation.update(0.0, 10, 8)
        shrunk = set(animation.stars)
        retained = {star for star in expanded if star[0] < 10 and star[1] < 8}
        self.assertTrue(retained <= shrunk)
        self.assertTrue(all(0 <= x < 10 and 0 <= y < 8 for x, y, _ in shrunk))

    def test_star_field_can_be_inherited_by_restarted_animation(self):
        config = Config(stars=True)
        original = Animation(config)
        original.update(0.0, 20, 10)
        restarted = Animation(config)
        restarted.inherit_stars(original)
        self.assertEqual(restarted.stars, original.stars)
        self.assertEqual(restarted._stars_settings, original._stars_settings)
        self.assertEqual(restarted._stars_viewport_size, original._stars_viewport_size)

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

    def test_no_depth_ignores_distance_alpha_but_keeps_edge_fade(self):
        config = Config(color="#FF0000", visual_mode="no-depth", alpha_type="distance",
                        fade_in=0.0, fade_out=0.0)
        animation = Animation(config)
        ship = animation.spawn({"shape": "X", "x": 1, "y": 0, "lifetime": 3.0,
                                "alpha": 0.1}, 10, 2)
        ship.alpha = 0.1
        self.assertEqual(ship.rendered_color(10, config, (0, 0, 0), ignore_depth_alpha=True),
                         (255, 0, 0))

    def test_color_mode_uses_original_color_without_alpha_or_fade(self):
        config = Config(color="#FF0000", visual_mode="color", fade_in=0.5,
                        fade_out=0.5, alpha_type="distance")
        animation = Animation(config)
        animation.spawn({"shape": "X", "x": 1, "y": 0, "lifetime": 3.0,
                         "alpha": 0.1}, 10, 2)
        animation.ships[0].alpha = 0.1
        output = io.StringIO()
        with patch.object(sys, "stdout", output):
            _draw(FakeTerminal(), animation, config, 60.0, 10, 2)
        self.assertIn("<BG:255,0,0>", output.getvalue())

    def test_no_shape_uses_color_blocks(self):
        config = Config(color="#00FF00", visual_mode="no-shape", fade_in=0.0, fade_out=0.0)
        animation = Animation(config)
        animation.spawn({"shape": "AB", "x": 1, "y": 0, "lifetime": 3.0}, 10, 2)
        output = io.StringIO()
        with patch.object(sys, "stdout", output):
            _draw(FakeTerminal(), animation, config, 60.0, 10, 2)
        self.assertNotIn("AB", output.getvalue())
        self.assertIn("<BG:0,255,0>", output.getvalue())

    def test_fade_frame_is_cached_by_all_render_inputs(self):
        _fade_frame.cache_clear()
        first = _fade_frame(10, 3, (255, 255, 255), (0, 0, 0), 0.2, 0.2)
        second = _fade_frame(10, 3, (255, 255, 255), (0, 0, 0), 0.2, 0.2)
        changed = _fade_frame(10, 3, (255, 255, 255), (0, 0, 0), 0.3, 0.2)
        self.assertIs(first, second)
        self.assertIsNot(first, changed)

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
