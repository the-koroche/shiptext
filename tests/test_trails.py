import io
import sys
import unittest
from unittest.mock import patch

from shiptext.animation import Animation
from shiptext.config import Config
from shiptext.__main__ import build_parser, main
from shiptext.terminal import _draw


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


class TrailTests(unittest.TestCase):
    def test_trail_configuration_accepts_modes_and_rejects_invalid_values(self):
        for mode in ("off", "trail", "fire"):
            config = Config(trail=mode)
            config.validate()
            self.assertEqual(config.trail, mode)
        with self.assertRaisesRegex(ValueError, "trail must be"):
            Config(trail="smoke").validate()
        with self.assertRaisesRegex(ValueError, "trail_width"):
            Config(trail_width=0).validate()
        with self.assertRaisesRegex(ValueError, "trail_attenuation"):
            Config(trail_attenuation=-0.1).validate()
        Config(trail_attenuation=2.5).validate()

    def test_trail_cli_options_are_available(self):
        args = build_parser().parse_args([
            "--trail", "fire", "--trail-color", "#ff3300", "--trail-width", "9",
            "--trail-attenuation", "1.25"
        ])
        self.assertEqual(args.trail, "fire")
        self.assertEqual(args.trail_color, "#ff3300")
        self.assertEqual(args.trail_width, 9)
        self.assertEqual(args.trail_attenuation, 1.25)

    def test_ship_shaped_trail_uses_ship_color_and_captured_depth(self):
        config = Config(trail="trail", spawn_rate=0.0, lifetime_min=1.0, lifetime_max=1.0,
                        fade_in=0.0, fade_out=0.0)
        animation = Animation(config)
        ship = animation.spawn({
            "shape": "AB\n C", "x": 1, "y": 1, "target_x": 10,
            "lifetime": 0.2, "color": "#00ff00", "easing": "linear"
        }, 12, 5)
        original_depth = ship.depth

        animation.update(0.1, 12, 5)

        self.assertTrue(animation.trails)
        self.assertTrue(all(p.color == (0, 255, 0) for p in animation.trails))
        self.assertTrue(all(p.depth == original_depth for p in animation.trails))
        self.assertTrue(any(p.char == "A" for p in animation.trails))

    def test_trail_survives_the_ship_that_created_it(self):
        config = Config(trail="trail", spawn_rate=0.0, lifetime_min=1.0, lifetime_max=1.0,
                        fade_in=0.0, fade_out=0.0)
        animation = Animation(config)
        animation.spawn({
            "shape": "=>", "x": 1, "y": 1, "target_x": 10,
            "lifetime": 0.2, "easing": "linear"
        }, 12, 5)

        animation.update(0.1, 12, 5)
        self.assertTrue(animation.trails)
        animation.update(0.1, 12, 5)

        self.assertFalse(animation.ships)
        self.assertTrue(animation.trails)

    def test_fire_transitions_from_flame_to_smoke_then_fades(self):
        config = Config(trail="fire", trail_color="#ff0000", trail_width=4,
                        spawn_rate=0.0, lifetime_min=1.0, lifetime_max=1.0)
        animation = Animation(config)
        ship = animation.spawn({
            "shape": "=>", "x": 1, "y": 1, "target_x": 10,
            "lifetime": 1.0, "easing": "linear"
        }, 12, 5)

        animation.update(0.1, 12, 5)
        particles = animation.trails
        self.assertTrue(particles)
        self.assertTrue(all(p.fire for p in particles))
        self.assertEqual({p.y for p in particles}, {ship.y})
        particle = particles[0]
        self.assertEqual(particle.rendered_color, (255, 0, 0))

        particle.age = particle.lifetime * 0.7
        smoke_y = particle.y
        self.assertEqual(particle.rendered_color, (128, 128, 128))
        animation.update(0.1, 12, 5)
        self.assertGreater(particle.y, smoke_y)
        self.assertLess(particle.alpha, 0.4)

    def test_fire_uses_each_occupied_rear_row_of_multiline_ships(self):
        config = Config(trail="fire", trail_width=1, spawn_rate=0.0,
                        lifetime_min=1.0, lifetime_max=1.0)
        animation = Animation(config)
        ship = animation.spawn({
            "shape": "AB\n C", "x": 1, "y": 2, "target_x": 10,
            "lifetime": 1.0, "easing": "linear"
        }, 12, 6)

        animation.update(0.1, 12, 6)

        self.assertEqual({p.y for p in animation.trails}, {ship.y, ship.y + 1})
        self.assertTrue(all(p.fire for p in animation.trails))

    def test_trail_attenuation_fades_smoothly_per_second(self):
        from shiptext.animation import TrailParticle
        particle = TrailParticle(0, 0, "x", (255, 255, 255), 0.0, 5.0,
                                attenuation=0.25)
        self.assertEqual(particle.alpha, 1.0)
        particle.age = 1.0
        self.assertAlmostEqual(particle.alpha, 0.75)
        particle.age = 2.0
        self.assertAlmostEqual(particle.alpha, 0.5)
        particle.age = 4.0
        self.assertEqual(particle.alpha, 0.0)

    def test_trail_particles_inherit_ship_edge_fade(self):
        config = Config(trail="trail", spawn_rate=0.0, fade_in=0.5, fade_out=0.5)
        animation = Animation(config)
        ship = animation.spawn({
            "shape": "X", "x": 0, "y": 0, "target_x": 10,
            "lifetime": 2.0, "easing": "linear"
        }, 10, 2)

        ship.x = 2
        animation._emit_trail_particles(ship, 0, 10)
        fade_in_values = [particle.fade_alpha for particle in animation.trails]
        self.assertEqual(fade_in_values, [0.2, 0.4])

        animation.trails.clear()
        ship.x = 9
        animation._emit_trail_particles(ship, 7, 10)
        fade_out_values = [particle.fade_alpha for particle in animation.trails]
        self.assertEqual(fade_out_values, [0.2, 0.0])

    def test_trail_brightness_tracks_ship_depth(self):
        from shiptext.animation import TrailParticle
        near = TrailParticle(0, 0, "x", (255, 255, 255), 0.0, 2.0)
        far = TrailParticle(0, 0, "x", (255, 255, 255), 1.0, 2.0)
        middle = TrailParticle(0, 0, "x", (255, 255, 255), 0.5, 2.0)
        self.assertEqual(near.brightness, 1.0)
        self.assertEqual(far.brightness, 0.0)
        self.assertEqual(middle.brightness, 0.5)

    def test_scene_objects_are_sorted_by_depth(self):
        config = Config(trail="trail", lifetime_min=1.0, lifetime_max=5.0)
        animation = Animation(config)
        far_ship = animation.spawn({"shape": "F", "x": 1, "y": 0, "lifetime": 5.0}, 10, 2)
        near_ship = animation.spawn({"shape": "N", "x": 1, "y": 1, "lifetime": 1.0}, 10, 2)
        from shiptext.animation import TrailParticle
        animation.trails.append(TrailParticle(2, 0, "T", (255, 255, 255), 0.5, 2.0))

        depths = [item.depth for _, item in animation.visible_objects()]
        self.assertEqual(depths, sorted(depths, reverse=True))
        self.assertEqual(far_ship.depth, 1.0)
        self.assertEqual(near_ship.depth, 0.0)

    def test_renderer_draws_persistent_trail_particles(self):
        config = Config(trail="trail", info="off")
        animation = Animation(config)
        from shiptext.animation import TrailParticle
        animation.trails.append(TrailParticle(2, 1, "X", (0, 255, 0), 0.5, 2.0))
        output = io.StringIO()
        with patch.object(sys, "stdout", output):
            _draw(FakeTerminal(), animation, config, 60.0, 8, 3)
        self.assertIn("X", output.getvalue())


if __name__ == "__main__":
    unittest.main()
