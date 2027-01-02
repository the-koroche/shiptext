import json
from pathlib import Path
import re
import shlex
import sys
import tempfile
import unittest
from unittest.mock import patch

from shiptext.__main__ import main
from shiptext.animation import Animation, load_art
from shiptext.config import Config, PUBLIC_TO_INTERNAL, load_config
from shiptext.control import ControlServer
from shiptext.terminal import _dispatch


ROOT = Path(__file__).resolve().parents[1]


class InterfaceContractTests(unittest.TestCase):
    def test_documented_json_and_toml_examples(self):
        for name in ("README.md", "CONFIGURATION.md"):
            document = (ROOT / name).read_text(encoding="utf-8")
            for language, code in re.findall(r"```(json|toml)\n(.*?)\n```", document, re.S):
                with self.subTest(document=name, code=code[:80]), tempfile.TemporaryDirectory() as temp:
                    path = Path(temp) / f"example.{language}"
                    path.write_text(code, encoding="utf-8")
                    if language == "toml":
                        load_config(path)
                    else:
                        value = json.loads(code)
                        if isinstance(value.get("ships"), dict):
                            load_art(path)

    def test_example_presets_and_cli_commands(self):
        commands = []
        for path in (ROOT / "examples").glob("*.toml"):
            load_config(path)
            commands.append(["shiptext", "--config", str(path)])
        for line in (ROOT / "README.md").read_text(encoding="utf-8").splitlines():
            if line.startswith("shiptext ") and "--" in line and not any(
                placeholder in line for placeholder in ("config.toml", "art.json", "examples/")
            ):
                commands.append(shlex.split(line))
        for command in commands:
            with self.subTest(command=command), patch.object(sys, "argv", command), patch("shiptext.__main__.run"):
                self.assertEqual(main(), 0)

    def test_status_serializes_art_path_and_all_settings(self):
        config = Config(art_path=Path("/tmp/art.json"))
        control = ControlServer()
        responses = []
        control._queue = lambda payload: responses.append(json.loads(json.dumps(payload, allow_nan=False)))
        _dispatch({"command": "status"}, config, control, Animation(config), {"paused": False}, 80, 24)
        settings = responses[0]["data"]["settings"]
        self.assertEqual(settings["visual.ships.art_path"], "/tmp/art.json")
        self.assertEqual(set(settings), set(PUBLIC_TO_INTERNAL))

    def test_cli_art_override_is_visible_to_status(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "art.json"
            path.write_text('{"ships":{"left":["<"],"right":[">"]}}', encoding="utf-8")
            with patch.object(sys, "argv", ["shiptext", "--art", str(path)]), patch("shiptext.__main__.run") as run:
                self.assertEqual(main(), 0)
                self.assertEqual(run.call_args.args[0].art_path, path.resolve())

    def test_invalid_lifetime_bound_rejected_consistently(self):
        for value in (True, "4", 10 ** 400, float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Config().with_settings({"simulation.lifetime_min": value})
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "config.toml"
            path.write_text("[simulation]\nlifetime_min = true\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(path)

    def test_runtime_mutations_request_redraw_and_return_effective_values(self):
        config = Config()
        animation = Animation(config)
        state = {"paused": True}
        control = ControlServer()
        responses = []
        control._queue = responses.append
        _dispatch({"command": "set", "settings": {"simulation.lifetime_min": 4, "visual.alpha.alpha_type": "RANDOM", "render.show_stars": False}},
                  config, control, animation, state, 80, 24)
        self.assertTrue(state.pop("redraw"))
        self.assertEqual(responses[-1]["data"]["settings"], {"simulation.lifetime_min": 4, "simulation.lifetime_max": 6, "visual.alpha.alpha_type": "random", "render.show_stars": False})
        _dispatch({"command": "spawn", "ship": {"lifetime": 0.001}}, config, control, animation, state, 80, 24)
        self.assertTrue(state.pop("redraw"))
        self.assertEqual(responses[-1]["status"], "ok")
        ship = animation.ships[0]
        for field in ("id", "age"):
            _dispatch({"command": "update_ship", "id": ship.id, "changes": {field: 2}}, config, control, animation, state, 80, 24)
            self.assertEqual(responses[-1]["error"]["code"], "INVALID_ARGUMENT")
            self.assertNotIn("redraw", state)
        _dispatch({"command": "clear"}, config, control, animation, state, 80, 24)
        self.assertTrue(state.pop("redraw"))
        self.assertTrue(state["paused"])
        self.assertEqual(animation.ships, [])

    def test_ordered_transport_dispatch_all_commands(self):
        config = Config(spawn_rate=0)
        animation = Animation(config)
        state = {"paused": False, "stop": False}
        control = ControlServer()
        responses = []
        control._queue = responses.append
        commands = [
            {"command": "help"}, {"command": "pause"},
            {"command": "set", "settings": {"visual.stars.enabled": False, "render.show_stars": True}},
            {"command": "spawn", "ship": {"shape": ">"}},
            {"command": "spawn_many", "ships": [{}, {}]},
            {"command": "get_ship", "id": "ship-1"},
            {"command": "update_ship", "id": "ship-1", "changes": {"x": 10}},
            {"command": "remove", "id": "ship-1"}, {"command": "clear"},
            {"command": "resume"}, {"command": "status"}, {"command": "stop"},
        ]
        for index, command in enumerate(commands):
            command["request_id"] = index
        lines = [json.dumps(command).encode() for command in commands]
        lines.insert(1, b"{bad}")
        for event in control._feed(b"\n".join(lines) + b"\n"):
            if _dispatch(event, config, control, animation, state, 80, 24):
                break
        self.assertEqual([r["request_id"] for r in responses], [0, None, *range(1, len(commands))])
        self.assertEqual(responses[1]["error"]["code"], "INVALID_JSON")
        self.assertTrue(all(r["status"] == "ok" for r in responses if r["request_id"] is not None))
        self.assertTrue(config.show_stars)
        self.assertFalse(config.stars)
        self.assertTrue(state["stop"])
        self.assertFalse(state["paused"])
        self.assertFalse(animation.ships)

    def test_every_public_setting_is_documented(self):
        document = (ROOT / "CONFIGURATION.md").read_text(encoding="utf-8")
        for qualified in PUBLIC_TO_INTERNAL:
            namespace, key = qualified.rsplit(".", 1)
            section = document.split(f"### `[{namespace}]`", 1)[1].split("\n### ", 1)[0]
            self.assertIn(f"| `{key}` |", section, qualified)
