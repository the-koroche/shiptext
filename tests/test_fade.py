import unittest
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


class CellFadeRenderTests(unittest.TestCase):
    def render(self, animation, width=20, height=3):
        from unittest.mock import patch
        from shiptext.terminal import _FrameBuffer, _draw

        class Terminal:
            does_styling = False
            normal = ""
            def move_xy(self, x, y):
                return ""

        buffer = _FrameBuffer()
        with patch("shiptext.terminal.sys.stdout.write"), patch("shiptext.terminal.sys.stdout.flush"):
            _draw(Terminal(), animation, animation.config, 60, width, height,
                  frame_buffer=buffer)
        return buffer

    def make_animation(self, shape, x, go_right=True, **settings):
        from shiptext.animation import Ship
        config = Config(info="off", show_alpha=False, fade_in=0.25, fade_out=0.5,
                        **settings)
        animation = Animation(config)
        ship = Ship(shape, x, 0, 5, go_right, (200, 100, 50))
        animation.ships.append(ship)
        return animation, ship

    def test_long_ship_crosses_entry_and_exit_one_cell_at_a_time(self):
        for go_right, x, expected in (
            (True, 2, [80, 120, 160, 200, 200]),
            (True, 8, [200, 200, 180, 160, 140]),
            (False, 2, [40, 60, 80, 100, 120]),
            (False, 13, [200, 200, 160, 120, 80]),
        ):
            with self.subTest(go_right=go_right, x=x):
                animation, _ = self.make_animation("ABCDE", x, go_right)
                buffer = self.render(animation)
                self.assertEqual([rgb[0] for rgb in buffer.foregrounds[0][x:x+5]], expected)

    def test_multiline_clipping_and_blocks_share_the_same_fade(self):
        animation, _ = self.make_animation("ABCD\n  CD", -1, show_shapes=False)
        buffer = self.render(animation)
        self.assertEqual([rgb[0] for rgb in buffer.backgrounds[0][:3]], [0, 40, 80])
        self.assertIsNone(buffer.backgrounds[1][0])
        self.assertEqual([rgb[0] for rgb in buffer.backgrounds[1][1:3]], [40, 80])
        animation.config.show_fade = False
        buffer = self.render(animation)
        self.assertEqual(buffer.backgrounds[0][:3], [(200, 100, 50)] * 3)

    def test_numpy_gradient_matches_scalar_cells(self):
        animation, _ = self.make_animation("X" * 20, 0)
        buffer = self.render(animation)
        expected = [round(200 * min(1.0, x / 5, (19 - x) / 10)) for x in range(20)]
        self.assertEqual([rgb[0] for rgb in buffer.foregrounds[0]], expected)

    def test_trail_spatial_fade_matches_ship_at_same_cells(self):
        for go_right in (True, False):
            with self.subTest(go_right=go_right):
                animation, ship = self.make_animation("ABCD\n  CD", 5, go_right, trail="trail")
                ship.fade_in_factor = 0.5
                ship.fade_out_factor = 0.8
                animation._emit_trail_particles(ship, 1 if go_right else 9, 20)
                animation.ships.clear()
                trail_buffer = self.render(animation)
                self.assertTrue(animation.trails)
                for particle in animation.trails:
                    reference, ref_ship = self.make_animation("X", particle.x, go_right)
                    ref_ship.y = particle.y
                    ref_ship.fade_in_factor = ship.fade_in_factor
                    ref_ship.fade_out_factor = ship.fade_out_factor
                    rgb = self.render(reference).foregrounds[particle.y][particle.x]
                    actual = trail_buffer.foregrounds[particle.y][particle.x]
                    self.assertEqual(actual, rgb if rgb != (0, 0, 0) else None)
                # The ship is gone, but a change in viewport or settings updates
                # every surviving particle without resetting its age/attenuation.
                particle = animation.trails[0]
                particle.age = 0.05
                self.render(animation, width=25)
                expected = ship.edge_alpha(
                    25, animation.config.fade_in * ship.fade_in_factor,
                    animation.config.fade_out * ship.fade_out_factor,
                    position_x=particle.x, object_width=1)
                self.assertAlmostEqual(particle.fade_alpha, expected)
                animation.config.fade_in = animation.config.fade_out = 0.0
                self.render(animation, width=25)
                self.assertEqual(particle.fade_alpha, 1.0)
                self.assertEqual(particle.age, 0.05)
                self.assertAlmostEqual(particle.alpha, 0.8)


if __name__ == "__main__":
    unittest.main()
