import math
import unittest

from shiptext.animation import ease
from shiptext.config import Config
from shiptext.__main__ import build_parser


class ExtendedEasingTests(unittest.TestCase):
    def test_endpoints_and_symmetry(self):
        for kind in ("quart", "quint", "circular", "back", "elastic", "bounce"):
            for mode in ("in", "out", "inout"):
                with self.subTest(kind=kind, mode=mode):
                    self.assertEqual(ease(0, kind, mode), 0)
                    self.assertEqual(ease(1, kind, mode), 1)
                    self.assertTrue(all(math.isfinite(ease(i / 100, kind, mode)) for i in range(101)))
            self.assertAlmostEqual(ease(0.3, kind, "in"), 1 - ease(0.7, kind, "out"))
            self.assertAlmostEqual(ease(0.5, kind, "inout"), 0.5)

    def test_overshoot(self):
        self.assertLess(ease(0.3, "back", "in"), 0)
        self.assertGreater(ease(0.7, "back", "out"), 1)

    def test_aliases(self):
        for alias, canonical in (("off", "linear"), ("circ", "circular")):
            config = Config(easing=alias, easing_type="inout")
            config.validate()
            self.assertEqual(config.easing, canonical)
            self.assertEqual(config.easing_type, "inout")
            args = build_parser().parse_args(["-e", alias, "-et", "inout"])
            self.assertEqual(args.easing, alias)
            self.assertEqual(args.easing_type, "inout")

    def test_trail_short_options(self):
        args = build_parser().parse_args(["-t", "trail", "-ta", "0.5", "-td", "4"])
        self.assertEqual(args.trail, "trail")
        self.assertEqual(args.trail_alpha, 0.5)
        self.assertEqual(args.trail_attenuation, 4)

    def test_fixed_spawn_interval(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from shiptext.config import load_config
        with TemporaryDirectory() as directory:
            path = Path(directory) / "config.toml"
            path.write_text("[simulation]\nspawn_interval = 2\n")
            config = load_config(path)
        self.assertEqual((config.spawn_interval_min, config.spawn_interval_max), (2, 2))
        config = config.with_settings({"simulation.spawn_interval": 0})
        self.assertEqual(config.spawn_interval, 0)
        with self.assertRaises(ValueError):
            config.with_settings({"simulation.spawn_interval": 2, "simulation.spawn_interval_min": 1})
