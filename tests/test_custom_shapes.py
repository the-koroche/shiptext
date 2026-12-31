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
        left, right = self._load({
            "ships": {
                "left": ["<==", r"<==\n<==/"],
                "right": ["==>", r"\\==>\n/==>"],
            }
        })
        self.assertEqual(left, ("<==", "<==\n<==/"))
        self.assertEqual(right, ("==>", "\\\\==>\n/==>"))

    def test_shapes_support_explicit_line_arrays(self):
        left, right = self._load({
            "ships": {
                "left": ["<==", ["<==\\", "<==/"]],
                "right": ["==>", ["\\\\==>", "/==>"]],
            }
        })
        self.assertEqual(left, ("<==", "<==\\\n<==/"))
        self.assertEqual(right, ("==>", "\\\\==>\n/==>"))

    def test_invalid_shape_array_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "array of strings"):
            self._load({"ships": {"left": [["valid", 3]], "right": []}})


if __name__ == "__main__":
    unittest.main()
