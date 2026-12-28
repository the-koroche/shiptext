import json
import tempfile
import unittest
from pathlib import Path

from shiptext.animation import Animation, load_ship_shapes, shape_dimensions
from shiptext.config import Config


class CustomShipTests(unittest.TestCase):
    def test_loads_single_and_multiline_shapes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ships.json"
            path.write_text(json.dumps({
                "left": ["<==", "<==\\n<==/"],
                "right": ["==>", "\\\\==>\\n/==>"],
            }), encoding="utf-8")

            left, right = load_ship_shapes(path)

        self.assertEqual(left, ("<==", "<==\\n<==/"))
        self.assertEqual(right, ("==>", "\\\\==>\\n/==>"))
        self.assertEqual(shape_dimensions(left[1]), (4, 2))

    def test_rejects_missing_or_empty_direction(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ships.json"
            path.write_text('{"left": [], "right": ["=>"]}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, '"left" must be a non-empty array'):
                load_ship_shapes(path)

    def test_custom_shapes_are_used_for_automatic_spawns(self):
        animation = Animation(Config(spawnrate=1), ("<==\\n<==/",), ("\\==>\\n/==>",))
        animation._spawn(80, 24)
        ship = animation.ships[0]
        self.assertEqual(ship.shape, "\\==>\\n/==>")
        self.assertEqual(ship.x, -4.0)
        self.assertGreaterEqual(ship.y, 0)
        self.assertLessEqual(ship.y + 1, 24)


if __name__ == "__main__":
    unittest.main()
