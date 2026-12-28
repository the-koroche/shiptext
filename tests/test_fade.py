import unittest
from unittest.mock import patch

from shiptext.animation import Animation
from shiptext.config import Config
from shiptext.__main__ import build_parser


class FadeTypeTests(unittest.TestCase):
    def test_invdistance_is_accepted_by_config_and_cli(self):
        config = Config(fade_type="invdistance")
        config.validate()
        self.assertEqual(config.fade_type, "invdistance")
        args = build_parser().parse_args(["-ft", "invdistance"])
        self.assertEqual(args.fade_type, "invdistance")

    def test_invdistance_increases_fade_with_distance(self):
        animation = Animation(Config(lifetime_min=2.0, lifetime_max=5.0, fade_type="invdistance"))
        self.assertEqual(animation._fade_factors(2.0), (0.0, 0.0))
        self.assertEqual(animation._fade_factors(3.5), (0.5, 0.5))
        self.assertEqual(animation._fade_factors(5.0), (1.0, 1.0))

    def test_distance_is_the_inverse_of_invdistance(self):
        distance = Animation(Config(lifetime_min=2.0, lifetime_max=5.0, fade_type="distance"))
        inverse = Animation(Config(lifetime_min=2.0, lifetime_max=5.0, fade_type="invdistance"))
        for lifetime in (2.0, 2.5, 3.5, 4.5, 5.0):
            with self.subTest(lifetime=lifetime):
                direct_factor = distance._fade_factors(lifetime)[0]
                inverse_factor = inverse._fade_factors(lifetime)[0]
                self.assertAlmostEqual(direct_factor + inverse_factor, 1.0)

    def test_equal_lifetime_bounds_use_full_fade_factor(self):
        animation = Animation(Config(lifetime_min=4.0, lifetime_max=4.0, fade_type="invdistance"))
        self.assertEqual(animation._fade_factors(4.0), (1.0, 1.0))


if __name__ == "__main__":
    unittest.main()
