import signal
import unittest

from unittest.mock import Mock, call, patch

from shiptext.terminal import _QuitRequested, _handle_quit_signal, _is_quit_key, _is_depth_key, _is_info_key, _is_restart_key, _read_key, _signal_policy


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
    def test_normal_mode_maps_interrupt_suspend_and_quit_to_clean_exit(self):
        signals = (signal.SIGINT, signal.SIGTSTP, signal.SIGQUIT)
        previous = {signum: object() for signum in signals}

        with patch("shiptext.terminal.signal.signal",
                   side_effect=lambda signum, handler: previous[signum]) as set_signal:
            with _signal_policy(False):
                self.assertEqual(set_signal.call_args_list, [
                    call(signum, _handle_quit_signal) for signum in signals
                ])
                for signum in signals:
                    with self.subTest(signal=signum):
                        with self.assertRaises(_QuitRequested):
                            _handle_quit_signal(signum, None)
            self.assertEqual(set_signal.call_args_list[-3:], [
                call(signum, previous[signum]) for signum in signals
            ])

    def test_block_mode_ignores_all_exit_signals_and_restores_handlers(self):
        signals = (signal.SIGINT, signal.SIGTSTP, signal.SIGQUIT)
        previous = {signum: object() for signum in signals}

        with patch("shiptext.terminal.signal.signal",
                   side_effect=lambda signum, handler: previous[signum]) as set_signal:
            with _signal_policy(True):
                self.assertEqual(set_signal.call_args_list, [
                    call(signum, signal.SIG_IGN) for signum in signals
                ])
            self.assertEqual(set_signal.call_args_list[-3:], [
                call(signum, previous[signum]) for signum in signals
            ])


if __name__ == "__main__":
    unittest.main()
