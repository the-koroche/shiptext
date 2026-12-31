import json
import tempfile
import unittest
from pathlib import Path

from shiptext.animation import load_art


class CustomShipShapeTests(unittest.TestCase):
    def _load(self, payload):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "art.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            return load_art(path)

    def test_string_shapes_support_literal_newline_escape(self):
        left, right, stars = self._load({
            "ships": {
                "left": ["<==", r"<==\n<==/"],
                "right": ["==>", r"\\==>\n/==>"],
            }
        })
        self.assertEqual(left, ("<==", "<==\n<==/"))
        self.assertEqual(right, ("==>", "\\\\==>\n/==>"))
        self.assertEqual(stars, ((".", 45.0), ("·", 40.0), ("*", 15.0)))

    def test_shapes_support_explicit_line_arrays(self):
        left, right, _ = self._load({
            "ships": {
                "left": ["<==", ["<==\\", "<==/"]],
                "right": ["==>", ["\\\\==>", "/==>"]],
            }
        })
        self.assertEqual(left, ("<==", "<==\\\n<==/"))
        self.assertEqual(right, ("==>", "\\\\==>\n/==>"))

    def test_custom_star_symbols_and_weights_are_loaded(self):
        _, _, stars = self._load({
            "ships": {"left": ["<=="], "right": []},
            "stars": [{"symbol": ".", "weight": 2}, {"symbol": "+", "weight": 1}],
        })
        self.assertEqual(stars, ((".", 2.0), ("+", 1.0)))

    def test_invalid_star_definition_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "printable non-whitespace"):
            self._load({"ships": {"left": ["<=="], "right": []}, "stars": [{"symbol": " ", "weight": 1}]})

    def test_invalid_shape_array_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "array of strings"):
            self._load({"ships": {"left": [["valid", 3]], "right": []}})


if __name__ == "__main__":
    unittest.main()
