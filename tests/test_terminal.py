import signal
import unittest

from unittest.mock import Mock, call, patch

from shiptext.terminal import _QuitRequested, _handle_sigint, _is_quit_key, _is_depth_key, _is_info_key, _is_restart_key, _read_key, _signal_policy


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

    def test_info_toggle_keys(self):
        for key in ("i", "I", "ш", "Ш"):
            self.assertTrue(_is_info_key(key))

    def test_restart_keys(self):
        for key in ("r", "R", "к", "К"):
            self.assertTrue(_is_restart_key(key))

    def test_read_key_disables_escape_delay(self):
        terminal = Mock()
        terminal.inkey.return_value = "x"
        self.assertEqual(_read_key(terminal, False), "x")
        terminal.inkey.assert_called_once_with(timeout=0, esc_delay=0)

    def test_block_mode_does_not_read_keyboard(self):
        terminal = Mock()
        self.assertEqual(_read_key(terminal, True), "")
        terminal.inkey.assert_not_called()

    def test_other_keys_do_not_quit(self):
        for key in ("a", "я", "е", "", " "):
            with self.subTest(key=key):
                self.assertFalse(_is_quit_key(key))



class SignalPolicyTests(unittest.TestCase):
    def test_normal_mode_handles_sigint_but_leaves_sigtstp_unchanged(self):
        previous_handler = object()
        with patch("shiptext.terminal.signal.signal", return_value=previous_handler) as set_signal:
            with _signal_policy(False):
                set_signal.assert_called_once_with(signal.SIGINT, _handle_sigint)
                with self.assertRaises(_QuitRequested):
                    _handle_sigint(signal.SIGINT, None)
            self.assertEqual(set_signal.call_args_list, [
                call(signal.SIGINT, _handle_sigint),
                call(signal.SIGINT, previous_handler),
            ])

    def test_block_mode_ignores_sigint_and_sigtstp_and_restores_handlers(self):
        previous_int = object()
        previous_tstp = object()
        previous = {signal.SIGINT: previous_int, signal.SIGTSTP: previous_tstp}

        with patch("shiptext.terminal.signal.signal",
                   side_effect=lambda signum, handler: previous[signum]) as set_signal:
            with _signal_policy(True):
                self.assertEqual(set_signal.call_args_list, [
                    call(signal.SIGINT, signal.SIG_IGN),
                    call(signal.SIGTSTP, signal.SIG_IGN),
                ])
            self.assertEqual(set_signal.call_args_list[-2:], [
                call(signal.SIGINT, previous_int),
                call(signal.SIGTSTP, previous_tstp),
            ])


if __name__ == "__main__":
    unittest.main()
