import unittest

from shiptext.animation import Animation
from shiptext.config import Config


class RuntimeApiModelTests(unittest.TestCase):
    def test_custom_ship_uses_requested_position_and_properties(self):
        animation = Animation(Config(spawn_rate=0))
        ship = animation.spawn({
            "x": 12.5, "y": 4, "shape": "<==>", "direction": "right",
            "lifetime": 3, "color": [10, 20, 30], "alpha": 0.4,
            "easing": "linear", "target_x": 80,
        }, 100, 30)
        self.assertEqual(ship.x, 12.5)
        self.assertEqual(ship.y, 4)
        self.assertEqual(ship.color, (10, 20, 30))
        self.assertEqual(ship.alpha, 0.4)
        self.assertEqual(ship.target_x, 80)
        animation.update(0.1, 100, 30)
        self.assertAlmostEqual(ship.x, 12.5 + (80 - 12.5) * (0.1 / 3))

    def test_spawn_many_is_atomic(self):
        animation = Animation(Config(spawn_rate=0))
        with self.assertRaises(ValueError):
            animation.spawn_many([{"x": 0, "y": 0}, {"x": 0, "y": 0, "brightness": 2}], 80, 24)
        self.assertEqual(animation.ships, [])
        first = animation.spawn({"x": 1, "y": 2}, 80, 24)
        self.assertEqual(first.id, "ship-1")

    def test_update_and_remove_ship(self):
        animation = Animation(Config(spawn_rate=0))
        ship = animation.spawn({"x": 1, "y": 2, "shape": ">"}, 80, 24)
        updated = animation.update_ship(ship.id, {"x": 20, "y": 5, "alpha": 0.3}, 80, 24)
        self.assertEqual(updated.x, 20)
        self.assertEqual(updated.y, 5)
        self.assertEqual(updated.alpha, 0.3)
        animation.remove_ship(ship.id)
        self.assertEqual(animation.ships, [])

    def test_metadata_update_preserves_resize_continuation_and_depth(self):
        animation = Animation(Config(
            spawn_rate=0,
            lifetime_min=2,
            lifetime_max=6,
            continue_after_resize=True,
        ))
        ship = animation.spawn({
            "x": 0, "y": 2, "shape": ">", "direction": "right", "lifetime": 4,
        }, 120, 24)
        animation.update(0.1, 120, 24)
        animation.update(0.1, 180, 24)
        continuation = ship.continuation_speed
        depth = ship.depth
        position = ship.x

        updated = animation.update_ship(ship.id, {"alpha": 0.4, "y": 3}, 180, 24)

        self.assertEqual(updated.alpha, 0.4)
        self.assertEqual(updated.y, 3)
        self.assertEqual(updated.x, position)
        self.assertEqual(updated.depth, depth)
        self.assertEqual(updated.continuation_speed, continuation)
        self.assertEqual(updated.target_x, 180)

    def test_runtime_settings_are_validated_atomically(self):
        config = Config()
        with self.assertRaises(ValueError):
            config.with_settings({"render.fps": 30, "visual.brightness_min": 1.2})
        self.assertEqual(config.fps, 60)
        changed = config.with_settings({"render.fps": 30, "visual.fade.fade_in": 0.2})
        self.assertEqual(changed.fps, 30)
        self.assertEqual(changed.fade_in, 0.2)

    def test_dispatch_handles_spawn_and_stop(self):
        from shiptext.terminal import _dispatch

        class FakeControl:
            def __init__(self):
                self.responses = []

            def send_response(self, request_id, status, data=None, error=None):
                self.responses.append((request_id, status, data, error))

            def send_error(self, request_id, code, message):
                self.responses.append((request_id, "error", None, {"code": code, "message": message}))

        config = Config(spawn_rate=0)
        animation = Animation(config)
        control = FakeControl()
        state = {"paused": False, "stop": False}
        stopped = _dispatch({
            "request_id": "spawn-1", "command": "spawn",
            "ship": {"x": 7, "y": 2, "shape": "=>", "direction": "right"},
        }, config, control, animation, state, 80, 24)
        self.assertFalse(stopped)
        self.assertEqual(len(animation.ships), 1)
        self.assertEqual(control.responses[-1][0:2], ("spawn-1", "ok"))

        stopped = _dispatch({"request_id": 2, "command": "stop"},
                            config, control, animation, state, 80, 24)
        self.assertTrue(stopped)
        self.assertTrue(state["stop"])
        self.assertEqual(control.responses[-1][0:2], (2, "ok"))


if __name__ == "__main__":
    unittest.main()
