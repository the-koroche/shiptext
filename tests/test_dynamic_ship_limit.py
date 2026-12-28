import unittest

from shiptext.animation import Animation
from shiptext.config import Config


class DynamicShipLimitTests(unittest.TestCase):
    def test_limit_is_derived_from_lifetime_and_spawnrate(self):
        animation = Animation(Config(lifetime_max=5.0, spawnrate=10.0))
        self.assertEqual(animation.max_ships, 50)

    def test_manual_spawn_respects_dynamic_limit(self):
        animation = Animation(Config(lifetime_max=2.0, spawnrate=2.0))
        animation.spawn_many([{} for _ in range(4)], 80, 24)
        with self.assertRaisesRegex(ValueError, "ship limit reached"):
            animation.spawn({}, 80, 24)

    def test_spawn_many_cannot_exceed_dynamic_limit(self):
        animation = Animation(Config(lifetime_max=2.0, spawnrate=2.0))
        with self.assertRaisesRegex(ValueError, "ship limit would be exceeded"):
            animation.spawn_many([{} for _ in range(5)], 80, 24)
        self.assertEqual(animation.ships, [])

    def test_zero_spawnrate_allows_one_manual_ship(self):
        animation = Animation(Config(spawnrate=0.0))
        self.assertEqual(animation.max_ships, 1)
        animation.spawn({}, 80, 24)
        with self.assertRaisesRegex(ValueError, "ship limit reached"):
            animation.spawn({}, 80, 24)

    def test_automatic_spawning_stops_at_dynamic_limit(self):
        config = Config(lifetime_min=2.0, lifetime_max=2.0, spawnrate=2.0)
        animation = Animation(config)
        animation.spawn_many([{} for _ in range(4)], 80, 24)
        animation.update(0.1, 80, 24)
        self.assertEqual(len(animation.ships), 4)


if __name__ == "__main__":
    unittest.main()
