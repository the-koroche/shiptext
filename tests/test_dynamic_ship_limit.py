import unittest

from shiptext.animation import Animation
from shiptext.config import Config


class DynamicShipCapacityTests(unittest.TestCase):
    def test_manual_spawn_has_no_global_limit(self):
        animation = Animation(Config(lifetime_max=2.0, spawn_rate=2.0))
        ships = animation.spawn_many([{} for _ in range(10)], 80, 24)
        self.assertEqual(len(ships), 10)
        self.assertEqual(len(animation.ships), 10)
        animation.spawn({}, 80, 24)
        self.assertEqual(len(animation.ships), 11)

    def test_spawn_many_keeps_per_batch_limit(self):
        animation = Animation(Config(spawn_rate=0.0))
        with self.assertRaisesRegex(ValueError, "at most 256"):
            animation.spawn_many([{} for _ in range(257)], 80, 24)
        self.assertEqual(animation.ships, [])

    def test_spawn_many_is_atomic_when_a_definition_is_invalid(self):
        animation = Animation(Config(spawn_rate=0.0))
        with self.assertRaises(ValueError):
            animation.spawn_many([{}, {"direction": "up"}], 80, 24)
        self.assertEqual(animation.ships, [])

    def test_zero_spawn_rate_disables_only_automatic_spawning(self):
        animation = Animation(Config(spawn_rate=0.0))
        animation.spawn({}, 80, 24)
        animation.spawn_many([{}, {}], 80, 24)
        animation.update(1.0, 80, 24)
        self.assertEqual(len(animation.ships), 3)

    def test_automatic_spawning_is_not_capped_by_active_ship_count(self):
        config = Config(lifetime_min=2.0, lifetime_max=2.0, spawn_rate=10.0)
        animation = Animation(config)
        animation.update(0.1, 80, 24)
        self.assertEqual(len(animation.ships), 1)
        animation.spawn_many([{} for _ in range(20)], 80, 24)
        animation.update(0.1, 80, 24)
        self.assertEqual(len(animation.ships), 22)


if __name__ == "__main__":
    unittest.main()
