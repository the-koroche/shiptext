import unittest

from shiptext.__main__ import build_parser
from shiptext.config import Config
from shiptext.expressions import evaluate_expression
from shiptext.terminal import _resolve_viewport


class ViewportExpressionTests(unittest.TestCase):
    def test_clear_on_resize_cli_flag(self):
        parser = build_parser()
        self.assertEqual(parser.parse_args(["--clear-on-resize"]).clear_on_resize, "on")
        self.assertEqual(parser.parse_args(["--clear-on-resize", "on"]).clear_on_resize, "on")
        self.assertEqual(parser.parse_args(["--clear-on-resize", "off"]).clear_on_resize, "off")
        self.assertIsNone(parser.parse_args([]).clear_on_resize)
        with self.assertRaises(SystemExit):
            parser.parse_args(["--clear-on-resize", "ON"])

    def test_clear_on_resize_config_and_socket_setting(self):
        config = Config(clear_on_resize=True)
        config.validate()
        self.assertTrue(config.clear_on_resize)

        updated = Config().with_settings({"render.clear_on_resize": True})
        self.assertTrue(updated.clear_on_resize)

        with self.assertRaisesRegex(ValueError, "clear_on_resize must be a boolean"):
            Config(clear_on_resize="yes").validate()

    def test_arithmetic_and_terminal_variables(self):
        self.assertEqual(evaluate_expression("width-10", 100, 40), 90)
        self.assertEqual(evaluate_expression("height+10", 100, 40), 50)
        self.assertEqual(evaluate_expression("(width+height)/2", 100, 40), 70)
        self.assertEqual(evaluate_expression("width/2-5", 100, 40), 45)
        variables = {"x": 5, "y": 5, "rwidth": 100, "rheight": 40}
        self.assertEqual(evaluate_expression("rwidth-x", 95, 35, variables=variables), 95)
        self.assertEqual(evaluate_expression("rheight-y", 95, 35, variables=variables), 35)
        self.assertEqual(evaluate_expression("(rwidth+rheight)/2", 95, 35, variables=variables), 70)

    def test_rejects_unsupported_or_invalid_expressions(self):
        for expression in ("unknown+1", "__import__('os')", "width**2", "width/0", "width+"):
            with self.subTest(expression=expression):
                with self.assertRaises(ValueError):
                    evaluate_expression(expression, 80, 24)

    def test_viewport_uses_terminal_dimensions_and_clips_to_terminal(self):
        config = Config(x="width/4", y="height/4", width="width/2", height="height/2")
        config.validate()
        self.assertEqual(_resolve_viewport(config, 100, 40), (25, 10, 37, 15))

        config = Config(x=5, y=5, width="width-10", height="rheight-y")
        self.assertEqual(_resolve_viewport(config, 120, 40), (5, 5, 105, 35))

        config = Config(x=90, y=35, width=30, height=20)
        self.assertEqual(_resolve_viewport(config, 100, 40), (90, 35, 10, 5))

        with self.assertRaisesRegex(ValueError, "must be greater than zero"):
            _resolve_viewport(Config(x=100), 100, 40)

    def test_invalid_resolved_viewport_raises(self):
        with self.assertRaisesRegex(ValueError, "must be greater than zero"):
            _resolve_viewport(Config(width="width-100"), 80, 24)
        with self.assertRaisesRegex(ValueError, "must not be negative"):
            _resolve_viewport(Config(x=-1), 80, 24)

    def test_ignore_runtime_exceptions_cli_flag(self):
        parser = build_parser()
        self.assertEqual(parser.parse_args(["--ignore-runtime-exceptions"]).ignore_runtime_exceptions, "on")
        self.assertEqual(parser.parse_args(["--ignore-runtime-exceptions", "on"]).ignore_runtime_exceptions, "on")
        self.assertEqual(parser.parse_args(["--ignore-runtime-exceptions", "off"]).ignore_runtime_exceptions, "off")
        self.assertIsNone(parser.parse_args([]).ignore_runtime_exceptions)
        with self.assertRaises(SystemExit):
            parser.parse_args(["--ignore-runtime-exceptions", "OFF"])

    def test_config_accepts_expression_settings_atomically(self):
        config = Config()
        updated = config.with_settings({"render.width": "width-10", "render.height": "(height+10)/2"})
        self.assertEqual(updated.width, "width-10")
        self.assertEqual(updated.height, "(height+10)/2")

        updated = config.with_settings({"render.x": 5, "render.y": 5, "render.width": "width-10", "render.height": "rheight-y"})
        self.assertEqual(_resolve_viewport(updated, 120, 40), (5, 5, 105, 35))
        with self.assertRaises(ValueError):
            config.with_settings({"render.width": "width/0", "render.fps": 30})
        self.assertEqual(config.fps, 60)


if __name__ == "__main__":
    unittest.main()
