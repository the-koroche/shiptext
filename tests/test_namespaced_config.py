import tempfile
import unittest
from pathlib import Path

from shiptext.config import Config, load_config
from shiptext.__main__ import build_parser


class NamespacedConfigurationTests(unittest.TestCase):
    def test_toml_loads_all_namespaces(self):
        source = """
[simulation]
spawn_rate = 25.0
lifetime_min = 3.0
lifetime_max = 8.0
direction = 0.25
easing = "sine"
easing_type = "in"

[visual.ships]
color = "cyan"
art_path = "./fleet/art.json"

[visual.fade]
fade_in = 0.2
fade_out = 0.3
fade_type = "random"

[visual.alpha]
alpha_min = 0.1
alpha_max = 0.9

[visual.stars]
enabled = true
color = "#ffeeee"
density = 0.02
regenerate_on_reset = false

[visual.background]
color = "#101018"

[render]
fps = 75
visual_mode = "depth"
width = "width-10"

[runtime]
info = "detailed"
interactive = "block"
socket = "/tmp/shiptext.sock"

[input]
allow_visual_mode_switch = false
allow_restart = false
allow_fill = true
allow_pause = true
spawn_ship_on_click = false
key_visual_mode_normal = "a"
key_pause = "p"
key_quit = "q"
key_restart = "r"
key_fill = "f"
key_info = "i"
"""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text(source, encoding="utf-8")
            config = load_config(path)
        self.assertEqual(config.spawn_rate, 25.0)
        self.assertEqual(config.color, "cyan")
        self.assertEqual(config.fade_in, 0.2)
        self.assertEqual(config.fade_type, "random")
        self.assertEqual(config.background_color, "#101018")
        self.assertEqual(config.art_path, path.parent / "fleet" / "art.json")
        self.assertTrue(config.stars)
        self.assertEqual(config.stars_color, "#ffeeee")
        self.assertEqual(config.stars_density, 0.02)
        self.assertFalse(config.stars_regenerate_on_reset)
        self.assertEqual(config.fps, 75)
        self.assertEqual(config.visual_mode, "depth")
        self.assertEqual(config.info, "detailed")
        self.assertEqual(config.interactive, "block")
        self.assertEqual(config.socket, "/tmp/shiptext.sock")
        self.assertFalse(config.allow_visual_mode_switch)
        self.assertFalse(config.allow_restart)
        self.assertTrue(config.allow_fill)
        self.assertTrue(config.allow_pause)
        self.assertFalse(config.spawn_ship_on_click)
        self.assertEqual(config.key_visual_mode_normal, "a")

    def test_star_regeneration_is_disabled_by_default(self):
        self.assertFalse(Config().stars_regenerate_on_reset)

    def test_star_settings_are_validated(self):
        for values, expected in (
            ({"stars": "on"}, "stars must be a boolean"),
            ({"stars_regenerate_on_reset": "off"}, "stars_regenerate_on_reset must be a boolean"),
            ({"stars_density": -0.1}, "stars_density must be between 0 and 1"),
            ({"stars_density": 1.1}, "stars_density must be between 0 and 1"),
            ({"stars_color": "not-a-color"}, "stars_color"),
        ):
            with self.subTest(values=values), self.assertRaisesRegex(ValueError, expected):
                Config(**values).validate()

    def test_input_key_bindings_are_validated(self):
        for values, expected in (
            ({"allow_fill": "yes"}, "allow_fill must be a boolean"),
            ({"key_pause": "й"}, "single ASCII letter or digit"),
            ({"key_pause": "pp"}, "single ASCII letter or digit"),
            ({"key_pause": "q"}, "input key bindings must be unique"),
        ):
            with self.subTest(values=values), self.assertRaisesRegex(ValueError, expected):
                Config(**values).validate()

    def test_unknown_namespace_and_key_are_rejected(self):
        for source, expected in (
            ("[other]\nvalue = 1\n", "namespace"),
            ("[visual]\nunknown = 1\n", "unknown option"),
        ):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "config.toml"
                path.write_text(source, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, expected):
                    load_config(path)

    def test_socket_settings_require_qualified_names(self):
        config = Config()
        updated = config.with_settings({
            "simulation.spawn_rate": 30,
            "visual.ships.color": "red",
            "visual.alpha.alpha_type": "random",
            "visual.fade.fade_in": 0.2,
            "visual.background.color": "#101018",
            "render.visual_mode": "depth",
            "runtime.info": "detailed",
            "input.allow_pause": False,
            "input.key_pause": "z",
        })
        self.assertEqual(updated.spawn_rate, 30)
        self.assertEqual(updated.color, "red")
        self.assertEqual(updated.alpha_type, "random")
        self.assertEqual(updated.fade_in, 0.2)
        self.assertEqual(updated.background_color, "#101018")
        self.assertEqual(updated.visual_mode, "depth")
        self.assertEqual(updated.info, "detailed")
        self.assertFalse(updated.allow_pause)
        self.assertEqual(updated.key_pause, "z")
        stars_updated = config.with_settings({"visual.stars.enabled": True, "visual.stars.density": 0.02})
        self.assertTrue(stars_updated.stars)
        self.assertEqual(stars_updated.stars_density, 0.02)
        with self.assertRaisesRegex(ValueError, "unknown or unqualified"):
            config.with_settings({"spawn_rate": 30})
        with self.assertRaisesRegex(ValueError, "startup-only"):
            config.with_settings({"runtime.interactive": "block"})
        with self.assertRaisesRegex(ValueError, "startup-only"):
            config.with_settings({"visual.ships.art_path": "./other.json"})
        with self.assertRaisesRegex(ValueError, "startup-only"):
            config.with_settings({"visual.stars.regenerate_on_reset": False})

    def test_cli_uses_canonical_options_and_modes(self):
        args = build_parser().parse_args([
            "--spawn-rate", "12", "--info", "detailed",
            "--interactive", "screensaver", "--visual-mode", "fade",
            "--stars", "on", "--stars-color", "cyan", "--stars-density", "0.02",
        ])
        self.assertEqual(args.spawn_rate, 12)
        self.assertEqual(args.info, "detailed")
        self.assertEqual(args.interactive, "screensaver")
        self.assertEqual(args.visual_mode, "fade")
        self.assertEqual(args.stars, "on")
        self.assertEqual(args.stars_color, "cyan")
        self.assertEqual(args.stars_density, 0.02)

    def test_replaced_cli_options_are_rejected(self):
        for option in ("--spawnrate", "--depth", "--block", "--screensaver", "--ships-file", "--art-file"):
            with self.subTest(option=option), self.assertRaises(SystemExit):
                build_parser().parse_args([option])

    def test_control_set_uses_fully_qualified_keys(self):
        from shiptext.animation import Animation
        from shiptext.terminal import _dispatch

        class FakeControl:
            def __init__(self):
                self.responses = []

            def send_response(self, request_id, status, data=None, error=None):
                self.responses.append((status, data, error))

            def send_error(self, request_id, code, message):
                self.responses.append(("error", None, {"code": code, "message": message}))

        config = Config()
        control = FakeControl()
        animation = Animation(config)
        state = {"paused": False, "stop": False}
        _dispatch({"command": "set", "settings": {
            "simulation.spawn_rate": 42,
            "visual.alpha.alpha_type": "random",
            "visual.fade.fade_in": 0.25,
            "visual.background.color": "#101018",
        }}, config, control, animation, state, 80, 24)
        self.assertEqual(config.spawn_rate, 42)
        self.assertEqual(config.alpha_type, "random")
        self.assertEqual(config.fade_in, 0.25)
        self.assertEqual(config.background_color, "#101018")
        self.assertEqual(control.responses[-1][0], "ok")
        _dispatch({"command": "set", "settings": {"spawn_rate": 12}},
                  config, control, animation, state, 80, 24)
        self.assertEqual(control.responses[-1][0], "error")
        self.assertEqual(control.responses[-1][2]["code"], "INVALID_ARGUMENT")


if __name__ == "__main__":
    unittest.main()
