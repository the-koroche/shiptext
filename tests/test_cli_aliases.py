import unittest

from shiptext.__main__ import build_parser


class CliAliasTests(unittest.TestCase):
    def test_short_aliases_map_to_expected_arguments(self):
        args = build_parser().parse_args([
            "-sf", "ships.json",
            "-f", "30",
            "-s", "5",
            "-l", "4",
            "-d", "both",
            "-C", "cyan",
            "-bg", "default",
        ])
        self.assertEqual(args.ships_file, "ships.json")
        self.assertEqual(args.fps, 30)
        self.assertEqual(args.spawnrate, 5.0)
        self.assertEqual(args.lifetime, 4.0)
        self.assertEqual(args.direction, "both")
        self.assertEqual(args.color, "cyan")
        self.assertEqual(args.background_color, "default")

    def test_socket_short_alias_does_not_conflict_with_spawnrate(self):
        args = build_parser().parse_args(["-s", "5", "-S", "/tmp/shiptext.sock"])
        self.assertEqual(args.spawnrate, 5.0)
        self.assertEqual(args.socket, "/tmp/shiptext.sock")


if __name__ == "__main__":
    unittest.main()
