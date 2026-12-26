import unittest

from shiptext.animation import ease


class EasingTests(unittest.TestCase):
    def test_curves_start_and_end_at_expected_values(self):
        for kind in ("linear", "quad", "cubic", "exponential", "sine"):
            for easing_type in ("in", "out", "inout"):
                with self.subTest(kind=kind, easing_type=easing_type):
                    self.assertAlmostEqual(ease(0.0, kind, easing_type), 0.0)
                    self.assertAlmostEqual(ease(1.0, kind, easing_type), 1.0)

    def test_progress_is_clamped(self):
        self.assertEqual(ease(-1.0, "cubic", "inout"), 0.0)
        self.assertEqual(ease(2.0, "cubic", "inout"), 1.0)

    def test_linear_ignores_easing_type(self):
        for easing_type in ("in", "out", "inout"):
            self.assertAlmostEqual(ease(0.35, "linear", easing_type), 0.35)

    def test_cubic_inout_midpoint(self):
        self.assertAlmostEqual(ease(0.5, "cubic", "inout"), 0.5)


if __name__ == "__main__":
    unittest.main()
