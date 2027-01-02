import io
import sys
import unittest
from unittest.mock import patch
from shiptext.animation import Animation, TrailParticle
from shiptext.config import Config
from shiptext.terminal import _draw, _visual_flag_for_key

class FakeTerminal:
    does_styling=True
    normal=""
    bold=""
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
                          config.show_trails,config.show_color),(True,False,True,True,True))

    def test_number_keys_map_to_independent_flags(self):
        expected={"1":"show_shapes","2":"show_depth","3":"show_fade","4":"show_trails","5":"show_color"}
        for key,flag in expected.items():
            self.assertEqual(_visual_flag_for_key(key),flag)
            self.assertEqual(_visual_flag_for_key("KEY_KP_"+key),flag)
            self.assertEqual(_visual_flag_for_key("KP_"+key),flag)
        for key in ("","0","6","7","q","KEY_UP"):
            self.assertIsNone(_visual_flag_for_key(key))

    def test_shapes_off_renders_blocks(self):
        config=Config(show_shapes=False,show_fade=False)
        animation=Animation(config)
        animation.spawn({"shape":"AB","x":1,"y":0,"lifetime":3.0},20,5)
        output=self.render(config,animation)
        self.assertNotIn("AB",output)
        self.assertIn("<BG:255,255,255>",output)

    def test_depth_renders_grayscale_blocks(self):
        config=Config(show_depth=True,show_fade=False)
        animation=Animation(config)
        ship=animation.spawn({"shape":"AB","x":1,"y":0,"lifetime":3.0},20,5)
        output=self.render(config,animation)
        value=round((1-ship.depth)*255)
        self.assertNotIn("AB",output)
        self.assertIn(f"<BG:{value},{value},{value}>",output)

    def test_color_off_forces_black_background_and_white_ships(self):
        config=Config(color="#ff0000",background_color="#123456",show_color=False,show_fade=False)
        animation=Animation(config)
        animation.spawn({"shape":"X","x":1,"y":0,"lifetime":3.0},20,5)
        output=self.render(config,animation)
        self.assertNotIn("<BG:18,52,86>",output)
        self.assertIn("<FG:255,255,255>",output)
        self.assertIn("<BG:0,0,0>",output)

    def test_depth_trails_render_as_grayscale_blocks(self):
        config=Config(show_depth=True,show_fade=False)
        animation=Animation(config)
        animation.trails.append(TrailParticle(2,1,"*", (255,0,0), 0.5, 2.0))
        output=self.render(config,animation)
        self.assertIn("<BG:128,128,128>",output)
        self.assertNotIn("<FG:255,0,0>",output)

    def test_depth_and_fade_remain_effective_without_color(self):
        config=Config(show_color=False,show_depth=True,show_fade=True,fade_in=0.5,fade_out=0.0)
        animation=Animation(config)
        animation.spawn({"shape":"X","x":0,"y":0,"lifetime":3.0},20,5)
        self.assertIn("<BG:0,0,0>",self.render(config,animation))

    def test_hidden_trails_still_exist_but_are_not_rendered(self):
        config=Config(trail="trail",show_trails=False,show_shapes=False,spawn_rate=0.0)
        animation=Animation(config)
        ship=animation.spawn({"shape":"Z","x":0,"y":0,"lifetime":3.0},20,5)
        ship.x=2
        animation._emit_trail_particles(ship,0.0)
        self.assertTrue(animation.trails)
        output=self.render(config,animation)
        for particle in animation.trails:
            self.assertNotIn(particle.char,output)

    def test_detailed_info_includes_performance_sections(self):
        config=Config(info="detailed")
        animation=Animation(config)
        animation.spawn({"shape":"X","x":1,"y":0,"lifetime":3.0},20,5)
        output=io.StringIO()
        with patch.object(sys,"stdout",output):
            _draw(FakeTerminal(),animation,config,60.0,100,30,diagnostics={"simulation_ms":3.275,"draw_ms":10.331})
        for label in ("Simulation:","Render:","Draw:"):
            self.assertIn(label,output.getvalue())

if __name__=="__main__":
    unittest.main()
