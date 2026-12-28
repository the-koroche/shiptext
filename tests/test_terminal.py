import unittest

from shiptext.terminal import _is_quit_key, _is_depth_key


class QuitKeyTests(unittest.TestCase):
    def test_english_quit_keys(self):
        self.assertTrue(_is_quit_key("q"))
        self.assertTrue(_is_quit_key("Q"))

    def test_cyrillic_quit_keys(self):
        self.assertTrue(_is_quit_key("й"))
        self.assertTrue(_is_quit_key("Й"))

    def test_depth_toggle_keys(self):
        for key in ("d", "D", "в", "В"):
            with self.subTest(key=key):
                self.assertTrue(_is_depth_key(key))

    def test_other_keys_do_not_quit(self):
        for key in ("a", "я", "е", "", " "):
            with self.subTest(key=key):
                self.assertFalse(_is_quit_key(key))


if __name__ == "__main__":
    unittest.main()
