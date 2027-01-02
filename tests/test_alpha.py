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


class GeneratedAlphaTests(unittest.TestCase):
    def make_config(self, **overrides):
        settings = dict(lifetime_min=2.0, lifetime_max=6.0,
                        alpha_min=0.25, alpha_max=0.75,
                        fade_in=0.0, fade_out=0.0,
                        color="#c86432", trail="trail", info="off")
        settings.update(overrides)
        return Config(**settings)

    def test_distance_alpha_is_mapped_to_configured_bounds_on_spawn(self):
        from shiptext.animation import Animation
        animation = Animation(self.make_config())
        for lifetime, expected in ((2, 0.75), (4, 0.5), (6, 0.25)):
            with self.subTest(lifetime=lifetime):
                with patch("shiptext.animation.random.uniform", return_value=lifetime):
                    animation._spawn(20, 5)
                ship = animation.ships[-1]
                self.assertAlmostEqual(ship.alpha, expected)
                self.assertEqual(ship.rendered_color(20, animation.config),
                                 tuple(round(c * expected) for c in ship.color))

    def test_random_alpha_is_independent_of_depth(self):
        from shiptext.animation import Animation
        animation = Animation(self.make_config(alpha_type="random"))
        with patch("shiptext.animation.random.uniform", side_effect=[6.0, 0.7]) as uniform:
            animation._spawn(20, 5)
        self.assertEqual(uniform.call_args.args, (0.25, 0.75))
        ship = animation.ships[0]
        self.assertEqual(ship.depth, 1)
        self.assertEqual(ship.alpha, 0.7)
        self.assertEqual(ship.rendered_color(20, animation.config), (140, 70, 35))

    def test_prefill_manual_spawn_and_equal_range_use_same_alpha_generator(self):
        from shiptext.animation import Animation
        for mode in ("random", "distance"):
            with self.subTest(mode=mode):
                config = self.make_config(alpha_type=mode, alpha_min=0.4, alpha_max=0.4)
                animation = Animation(config)
                self.assertTrue(animation.fill(40, 5))
                self.assertTrue(all(ship.alpha == 0.4 for ship in animation.ships))
                self.assertEqual(animation.spawn({"lifetime": 4}, 40, 5).alpha, 0.4)
                self.assertEqual(animation.spawn({"alpha": 0.8}, 40, 5).alpha, 0.8)

    def test_equal_lifetimes_use_maximum_in_distance_mode(self):
        from shiptext.animation import Animation
        animation = Animation(self.make_config(lifetime_min=4, lifetime_max=4))
        animation._spawn(20, 5)
        self.assertEqual(animation.ships[0].alpha, 0.75)

    def test_resize_updates_only_generated_distance_alpha(self):
        from shiptext.animation import Animation
        animation = Animation(self.make_config(continue_after_resize=True))
        generated = animation.spawn({"lifetime": 4}, 20, 5)
        explicit = animation.spawn({"lifetime": 4, "alpha": 0.8}, 20, 5)
        animation.config.alpha_type = "random"
        random_ship = animation.spawn({"lifetime": 4}, 20, 5)
        random_alpha = random_ship.alpha
        animation._continue_ships_after_resize(20, 30)
        self.assertAlmostEqual(generated.alpha, 0.375)
        self.assertEqual(explicit.alpha, 0.8)
        self.assertEqual(random_ship.alpha, random_alpha)
        overridden = animation.update_ship(generated.id, {"alpha": 0.9}, 30, 5)
        animation._continue_ships_after_resize(30, 40)
        self.assertEqual(overridden.alpha, 0.9)

    def test_actual_renderer_uses_captured_alpha_and_independent_trail_attenuation(self):
        from shiptext.animation import Animation
        from shiptext.terminal import _draw, _FrameBuffer

        class Terminal:
            does_styling = False
            normal = ""
            def move_xy(self, x, y):
                return ""

        for mode in ("distance", "random"):
            with self.subTest(mode=mode):
                config = self.make_config(alpha_type=mode, alpha_min=0.4, alpha_max=0.4,
                                          trail_alpha=0.5, trail_attenuation=1.0)
                animation = Animation(config)
                ship = animation.spawn({"shape": "X", "x": 3, "y": 1, "lifetime": 6}, 20, 5)
                ship.x = 5
                animation._emit_trail_particles(ship, 3, 20)
                particle = animation.trails[0]
                self.assertEqual(particle.ship_alpha, ship.alpha)
                particle.age = 0.5
                animation.trails[:] = [particle]
                buffer = _FrameBuffer()

                def render():
                    with patch("shiptext.terminal.sys.stdout.write"), patch("shiptext.terminal.sys.stdout.flush"):
                        _draw(Terminal(), animation, config, 60, 20, 5,
                              background_rgb=(20, 40, 60), frame_buffer=buffer)

                render()
                self.assertEqual(buffer.foregrounds[1][5], (92, 64, 56))
                self.assertEqual(buffer.foregrounds[1][4], (38, 46, 59))
                config.show_alpha = False
                render()
                self.assertEqual(buffer.foregrounds[1][5], (200, 100, 50))
                self.assertEqual(buffer.foregrounds[1][4], (65, 55, 58))
                config.show_alpha = True
                render()
                self.assertEqual(buffer.foregrounds[1][4], (38, 46, 59))
                self.assertEqual(particle.age, 0.5)
                self.assertEqual(ship.alpha, 0.4)


if __name__ == "__main__":
    unittest.main()
