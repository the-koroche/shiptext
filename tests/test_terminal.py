import signal
import unittest

import shiptext.terminal as terminal_module

from unittest.mock import Mock, call, patch

from shiptext.terminal import (_QuitRequested, _handle_quit_signal, _key_matches,
                               _is_help_key, _is_enter_key, _normalized_key, _help_lines, _help_click_outside,
                               _read_key, _signal_policy, _disable_software_flow_control, _draw)
from shiptext.config import Config


class DrawTests(unittest.TestCase):
    def test_help_popup_is_rendered_when_visible(self):
        term = Mock()
        term.clear = ""
        term.normal = ""
        term.does_styling = False
        animation = Mock()
        animation.visible_ships.return_value = []
        animation.stars = []
        config = Config(stars=False, info="off")

        with patch("shiptext.terminal._draw_help_popup") as draw_popup, \
             patch("shiptext.terminal.sys.stdout.write"), \
             patch("shiptext.terminal.sys.stdout.flush"):
            _draw(term, animation, config, 0.0, 20, 10, help_visible=True)

        draw_popup.assert_called_once()

    def test_resize_clear_is_written_together_with_the_new_frame(self):
        term = Mock()
        term.clear = "<clear>"
        term.move_xy.return_value = "<move>"
        term.normal = ""
        term.does_styling = False
        animation = Mock()
        animation.visible_ships.return_value = []
        config = Mock()
        config.info = False

        with patch("shiptext.terminal.sys.stdout.write") as write, \
             patch("shiptext.terminal.sys.stdout.flush") as flush:
            _draw(term, animation, config, 0.0, 1, 1, clear_screen=True)

        write.assert_called_once()
        self.assertTrue(write.call_args.args[0].startswith("<clear>"))
        self.assertTrue(write.call_args.args[0].endswith(" "))
        flush.assert_called_once_with()



    def test_detailed_info_is_rendered_as_seven_rows(self):
        term = Mock()
        term.move_xy.side_effect = lambda x, y: f"<{x},{y}>"
        term.normal = ""
        term.does_styling = False
        animation = Mock()
        animation.visible_ships.return_value = []
        animation.ships = [object(), object()]
        config = Mock()
        config.info = "detailed"
        config.visual_mode = "normal"

        with patch("shiptext.terminal.sys.stdout.write") as write, \
             patch("shiptext.terminal.sys.stdout.flush"):
            _draw(term, animation, config, 60.0, 100, 30, diagnostics={
                "low_fps": 42.0, "frametime_ms": 16.67, "destroyed_10s": 7,
            })

        output = write.call_args.args[0]
        expected = [
            f"shiptext ({terminal_module.__version__})",
            "100x30 (3000)",
            "FPS: 60",
            "FPS 1% low: 42",
            "Frame time: 16.67 ms",
            "Ships count: 2",
            "Ships destroyed: 7/10s",
        ]
        for row, label in enumerate(expected):
            with self.subTest(row=row):
                self.assertIn(f"<0,{row}>{label}", output)


class InputKeyTests(unittest.TestCase):
    def test_configured_keys_are_case_insensitive(self):
        self.assertTrue(_key_matches("q", "q"))
        self.assertTrue(_key_matches("Q", "q"))
        self.assertFalse(_key_matches("й", "q"))

    def test_non_ascii_keys_are_ignored(self):
        for key in ("й", "ض", "K"):
            with self.subTest(key=key):
                self.assertEqual(_normalized_key(key), "")

    def test_numpad_keys_map_to_their_digit_bindings(self):
        for digit in "123456":
            with self.subTest(digit=digit):
                event = Mock()
                event.name = f"KEY_KP_{digit}"
                self.assertEqual(_normalized_key(event), digit)
                self.assertEqual(_normalized_key(digit), digit)

    def test_alt_g_opens_help(self):
        event = Mock()
        event.is_alt.return_value = True
        self.assertTrue(_is_help_key(event))
        event.is_alt.assert_called_once_with("g")

    def test_enter_closes_help(self):
        event = Mock()
        event.is_enter.return_value = True
        self.assertTrue(_is_enter_key(event))

    def test_help_lists_only_enabled_actions(self):
        config = Config(allow_visual_mode_switch=False, allow_restart=False,
                        allow_fill=True, allow_pause=False, spawn_ship_on_click=False)
        lines = _help_lines(config)
        self.assertIn("F      Fill viewport", lines)
        self.assertNotIn("P      Pause / resume", lines)
        self.assertNotIn("R      Restart", lines)
        self.assertFalse(any("Normal" in line for line in lines))
        self.assertFalse(any("Spawn a ship" in line for line in lines))

    def test_click_outside_help_popup_closes_it(self):
        config = Config()
        event = Mock()
        event.is_mouse_left.return_value = True
        event.mouse_xy = (0, 0)
        self.assertTrue(_help_click_outside(event, 0, 0, 80, 24, config))

    def test_click_inside_help_popup_does_not_close_it(self):
        config = Config()
        event = Mock()
        event.is_mouse_left.return_value = True
        left, top, popup_width, popup_height = terminal_module._help_popup_bounds(80, 24, config)
        event.mouse_xy = (left + 1, top + 1)
        self.assertFalse(_help_click_outside(event, 0, 0, 80, 24, config))

    def test_read_key_disables_escape_delay(self):
        terminal = Mock()
        terminal.inkey.return_value = "x"
        self.assertEqual(_read_key(terminal, False), "x")
        terminal.inkey.assert_called_once_with(timeout=0, esc_delay=0)

    def test_block_mode_does_not_read_keyboard(self):
        terminal = Mock()
        self.assertEqual(_read_key(terminal, True), "")
        terminal.inkey.assert_not_called()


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


class SoftwareFlowControlTests(unittest.TestCase):
    def test_disables_ixon_and_restores_original_terminal_attributes(self):
        original = [0x100 | terminal_module.termios.IXON, 0x200, 0x300, 0x400, 0x500, 0x600, [0] * 32]
        expected = original.copy()
        expected[0] &= ~terminal_module.termios.IXON

        with (
            patch.object(terminal_module.termios, "tcgetattr", return_value=original) as get_attrs,
            patch.object(terminal_module.termios, "tcsetattr") as set_attrs,
        ):
            with _disable_software_flow_control(7):
                get_attrs.assert_called_once_with(7)
                set_attrs.assert_called_once_with(7, terminal_module.termios.TCSANOW, expected)
            self.assertEqual(set_attrs.call_args_list[-1].args,
                             (7, terminal_module.termios.TCSANOW, original))


if __name__ == "__main__":
    unittest.main()
