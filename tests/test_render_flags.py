import io
import sys
import unittest
from unittest.mock import patch
from shiptext.animation import Animation, TrailParticle
from shiptext.config import Config
from shiptext.terminal import _draw, _frametime_graph, _frametime_graph_cached, _visual_flag_for_key
from shiptext.__main__ import build_parser

class FakeTerminal:
    does_styling=True
    normal=""
    bold=""
    italic="<ITALIC>"
    clear=""
    def move_xy(self,x,y): return ""
    def color_rgb(self,r,g,b): return f"<FG:{r},{g},{b}>"
    def on_color_rgb(self,r,g,b): return f"<BG:{r},{g},{b}>"

class RenderFlagTests(unittest.TestCase):
    def render(self,config,animation):
        output=io.StringIO()
        with patch.object(sys,"stdout",output):
            _draw(FakeTerminal(),animation,config,60.0,20,5)
        return output.getvalue()

    def test_default_flags(self):
        config=Config()
        self.assertEqual((config.show_shapes,config.show_depth,config.show_fade,
                          config.show_trails,config.show_color),(True,True,True,True,True))

    def test_show_flags_accept_optional_on_off_values(self):
        parser = build_parser()
        args = parser.parse_args([
            "--show-shapes", "--show-depth", "off", "--show-fade", "off",
            "--show-trails", "on", "--show-color", "off",
        ])
        self.assertEqual(
            (args.show_shapes, args.show_depth, args.show_fade, args.show_trails, args.show_color),
            ("on", "off", "off", "on", "off"),
        )
        self.assertEqual(parser.parse_args(["--show-depth"]).show_depth, "on")
        with self.assertRaises(SystemExit):
            parser.parse_args(["--no-show-depth"])

    def test_number_keys_map_to_independent_flags(self):
        expected={"1":"show_shapes","2":"show_depth","3":"show_fade","4":"show_trails","5":"show_color","6":"stars"}
        for key,flag in expected.items():
            self.assertEqual(_visual_flag_for_key(key),flag)
            self.assertEqual(_visual_flag_for_key("KEY_KP_"+key),flag)
            self.assertEqual(_visual_flag_for_key("KP_"+key),flag)
        for key in ("","0","7","q","KEY_UP"):
            self.assertIsNone(_visual_flag_for_key(key))

    def test_shapes_off_renders_blocks(self):
        config=Config(show_shapes=False,show_depth=False,show_fade=False)
        animation=Animation(config)
        animation.spawn({"shape":"AB","x":1,"y":0,"lifetime":3.0},20,5)
        output=self.render(config,animation)
        self.assertNotIn("AB",output)
        self.assertIn("<BG:255,255,255>",output)

    def test_depth_dims_ship_color_without_replacing_shape(self):
        config=Config(show_depth=True,show_fade=False,color="#ff0000")
        animation=Animation(config)
        ship=animation.spawn({"shape":"AB","x":1,"y":0,"lifetime":3.0},20,5)
        ship.depth=0.5
        output=self.render(config,animation)
        self.assertIn("AB",output)
        self.assertIn("<FG:128,0,0>",output)
        self.assertNotIn("<BG:128,128,128>",output)

    def test_depth_toggle_does_not_apply_distance_alpha_twice(self):
        config = Config(show_depth=True, show_fade=False, alpha_type="distance", color="#ff0000")
        animation = Animation(config)
        ship = animation.spawn({"shape":"X","x":1,"y":0,"lifetime":3.0},20,5)
        ship.depth = 0.5
        ship.alpha = 0.5  # distance-derived opacity from the spawn path
        enabled = self.render(config, animation)
        self.assertIn("<FG:128,0,0>", enabled)

        config.show_depth = False
        disabled = self.render(config, animation)
        self.assertIn("<FG:255,0,0>", disabled)

    def test_depth_off_keeps_full_ship_brightness(self):
        config=Config(show_depth=False,show_fade=False,color="#ff0000")
        animation=Animation(config)
        ship=animation.spawn({"shape":"AB","x":1,"y":0,"lifetime":3.0},20,5)
        ship.depth=0.9
        output=self.render(config,animation)
        self.assertIn("AB",output)
        self.assertIn("<FG:255,0,0>",output)

    def test_color_off_forces_black_background_and_white_ships(self):
        config=Config(color="#ff0000",background_color="#123456",show_color=False,show_depth=False,show_fade=False)
        animation=Animation(config)
        animation.spawn({"shape":"X","x":1,"y":0,"lifetime":3.0},20,5)
        output=self.render(config,animation)
        self.assertNotIn("<BG:18,52,86>",output)
        self.assertIn("<FG:255,255,255>",output)
        self.assertIn("<BG:0,0,0>",output)

    def test_depth_dims_trails_without_replacing_their_characters(self):
        config=Config(show_depth=True,show_fade=False)
        animation=Animation(config)
        animation.trails.append(TrailParticle(2,1,"*", (255,0,0), 0.5, 2.0))
        output=self.render(config,animation)
        self.assertIn("*",output)
        self.assertIn("<FG:128,0,0>",output)

    def test_depth_off_keeps_full_trail_brightness(self):
        config=Config(show_depth=False,show_fade=False)
        animation=Animation(config)
        animation.trails.append(TrailParticle(2,1,"*", (255,0,0), 0.9, 2.0))
        output=self.render(config,animation)
        self.assertIn("*",output)
        self.assertIn("<FG:255,0,0>",output)

    def test_depth_and_fade_remain_effective_without_color(self):
        config=Config(show_color=False,show_depth=True,show_fade=True,fade_in=0.5,fade_out=0.0)
        animation=Animation(config)
        ship=animation.spawn({"shape":"X","x":5,"y":0,"lifetime":3.0},20,5)
        ship.depth=0.5
        output=self.render(config,animation)
        self.assertIn("<BG:0,0,0>",output)
        self.assertIn("<FG:64,64,64>",output)

    def test_hidden_trails_still_exist_but_are_not_rendered(self):
        config=Config(trail="trail",show_trails=False,show_shapes=False,spawn_rate=0.0)
        animation=Animation(config)
        ship=animation.spawn({"shape":"Z","x":0,"y":0,"lifetime":3.0},20,5)
        ship.x=2
        animation._emit_trail_particles(ship,0.0,20)
        self.assertTrue(animation.trails)
        output=self.render(config,animation)
        for particle in animation.trails:
            self.assertNotIn(particle.char,output)

    def test_trail_fade_flag_can_be_disabled_without_changing_particle_lifetime(self):
        config = Config(show_depth=False, show_fade=True)
        animation = Animation(config)
        animation.trails.append(TrailParticle(2, 1, "X", (255, 255, 255), 0.5, 2.0,
                                              fade_alpha=0.0))
        self.assertNotIn("X", self.render(config, animation))
        config.show_fade = False
        self.assertIn("X", self.render(config, animation))

    def test_frametime_graph_uses_one_column_per_frame_and_vertical_half_blocks(self):
        samples = [16.0, 1000 / (60 * 0.75), 1000 / (60 * 0.55), 1000 / (60 * 0.40), 50.0]
        rows, colors = _frametime_graph(samples, 20, target_fps=60)
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(len(line) <= 20 for line in rows))
        # Five input frames produce five adjacent graph columns, without rolling maxima.
        self.assertEqual(rows[1][:6], "   50│")
        self.assertEqual(rows[-2][:6], "   16│")
        graph = "".join(rows)
        self.assertTrue(any(glyph in graph for glyph in ("▀", "▄")))
        self.assertNotIn("▌", graph)
        self.assertNotIn("▐", graph)
        plot_width = min(48, max(0, 20 - 10))
        first_sample_column = 6 + plot_width - len(samples)
        column_colors = [
            next(
                colors[row][first_sample_column + index]
                for row in range(1, 7)
                if colors[row][first_sample_column + index] is not None
            )
            for index in range(len(samples))
        ]
        self.assertEqual(column_colors[0], (0, 200, 0))
        self.assertEqual(column_colors[1], (255, 220, 0))
        self.assertGreater(column_colors[2][1], 0)
        self.assertGreater(column_colors[2][0], 0)
        self.assertEqual(column_colors[3], (255, 0, 0))
        self.assertEqual(column_colors[4], (255, 0, 0))

    def test_frametime_graph_uses_integer_milliseconds_and_aligned_baseline(self):
        rows, _ = _frametime_graph([12.2, 12.8, 13.4], 20)
        self.assertEqual(rows[1][:6], "   13│")
        self.assertNotIn(".", "".join(rows))
        self.assertEqual(rows[-1], "     └" + "─" * 10 + "→ t")

    def test_frametime_graph_cache_reuses_unchanged_history(self):
        samples = tuple(float(value) for value in range(12))
        _frametime_graph(samples, 20)
        before = _frametime_graph_cached.cache_info().hits
        _frametime_graph(samples, 20)
        after = _frametime_graph_cached.cache_info().hits
        self.assertEqual(after, before + 1)

    def test_frametime_graph_constant_range_is_green(self):
        rows, colors = _frametime_graph([12] * 10, 20)
        self.assertEqual(rows[1][:6], "   12│")
        self.assertIn((0, 200, 0), colors[1])

    def test_detailed_info_includes_performance_sections(self):
        config=Config(info="detailed")
        animation=Animation(config)
        animation.spawn({"shape":"X","x":1,"y":0,"lifetime":3.0},20,5)
        output=io.StringIO()
        with patch.object(sys,"stdout",output):
            _draw(FakeTerminal(),animation,config,60.0,100,30,diagnostics={"simulation_ms":3.275,"draw_ms":10.331,"frame_times_ms":list(range(1,16))})
        rendered = output.getvalue()
        for label in ("Simulation:","Render:","Draw:","Shapes","Depth","Fade","Trails","Color","Stars","ms","15│","9│","1│","→ t"):
            self.assertIn(label, rendered)
        self.assertIn("<BG:0,128,0>", rendered)
        self.assertIn("<BG:0,0,0>", rendered)
        self.assertIn("<FG:128,128,128>", rendered)
        self.assertIn("<ITALIC>", rendered)

if __name__=="__main__":
    unittest.main()
