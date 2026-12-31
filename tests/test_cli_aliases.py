import unittest

from shiptext.__main__ import build_parser


class CliAliasTests(unittest.TestCase):
    def test_art_option_maps_to_expected_argument(self):
        args = build_parser().parse_args([
            "--art", "art.json", "--stars", "on", "--stars-color", "cyan", "--stars-density", "0.02",
            "-f", "30",
            "-s", "5",
            "-l", "4",
            "-d", "0.5",
            "-C", "cyan",
            "-bg", "default",
        ])
        self.assertEqual(args.art, "art.json")
        self.assertEqual(args.stars, "on")
        self.assertEqual(args.stars_color, "cyan")
        self.assertEqual(args.stars_density, 0.02)
        self.assertEqual(args.fps, 30)
        self.assertEqual(args.spawn_rate, 5.0)
        self.assertEqual(args.lifetime, 4.0)
        self.assertEqual(args.direction, 0.5)
        self.assertEqual(args.color, "cyan")
        self.assertEqual(args.background_color, "default")

    def test_on_off_options_default_to_on_when_value_is_omitted(self):
        parser = build_parser()
        for option in ("--stars", "--clear-on-resize", "--ignore-runtime-exceptions"):
            with self.subTest(option=option):
                self.assertEqual(getattr(parser.parse_args([option]), option[2:].replace("-", "_")), "on")

    def test_on_off_options_accept_explicit_off(self):
        args = build_parser().parse_args(["--stars", "off", "--clear-on-resize", "off", "--ignore-runtime-exceptions", "off"])
        self.assertEqual(args.stars, "off")
        self.assertEqual(args.clear_on_resize, "off")
        self.assertEqual(args.ignore_runtime_exceptions, "off")

    def test_socket_short_alias_does_not_conflict_with_spawnrate(self):
        args = build_parser().parse_args(["-s", "5", "-S", "/tmp/shiptext.sock"])
        self.assertEqual(args.spawn_rate, 5.0)
        self.assertEqual(args.socket, "/tmp/shiptext.sock")


if __name__ == "__main__":
    unittest.main()
