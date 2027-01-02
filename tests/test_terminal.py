import signal
import sys
import unittest

import shiptext.terminal as terminal_module

from unittest.mock import Mock, call, patch

from shiptext.terminal import (_FrameBuffer, _blend_rgb_batch, _QuitRequested, _handle_quit_signal, _is_quit_key,
                               _is_info_key, _is_restart_key, _is_pause_key, _is_resume_key,
                               _is_pause_toggle_key, _is_copy_info_key, _read_key, _signal_policy,
                               _disable_software_flow_control, _draw, _write_debug_report)



class DebugReportTests(unittest.TestCase):
    def test_report_is_written_on_normal_screen_and_fullscreen_is_restored(self):
        events = []
        stdout = Mock()
        stderr = Mock()
        stdout.isatty.return_value = True
        stderr.isatty.return_value = True
        stdout.write.side_effect = lambda value: events.append(("stdout", value))
        stderr.write.side_effect = lambda value: events.append(("stderr", value))
        term = Mock()
        term.exit_fullscreen = "<exit-fullscreen>"
        term.enter_fullscreen = "<enter-fullscreen>"

        with patch("shiptext.terminal.sys.stdout", stdout), \
             patch("shiptext.terminal.sys.stderr", stderr):
            _write_debug_report(term, "debug report")

        self.assertEqual(events, [
            ("stdout", "<exit-fullscreen>"),
            ("stderr", "debug report\n"),
            ("stdout", "<enter-fullscreen>"),
        ])
        self.assertEqual(stdout.flush.call_count, 2)
        stderr.flush.assert_called_once_with()

    def test_redirected_stderr_does_not_leave_fullscreen(self):
        stdout = Mock()
        stderr = Mock()
        stdout.isatty.return_value = True
        stderr.isatty.return_value = False
        term = Mock()

        with patch("shiptext.terminal.sys.stdout", stdout), \
             patch("shiptext.terminal.sys.stderr", stderr):
            _write_debug_report(term, "debug report")

        stdout.write.assert_not_called()
        stderr.write.assert_called_once_with("debug report\n")
        stderr.flush.assert_called_once_with()


class DrawTests(unittest.TestCase):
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



    def test_detailed_info_masks_only_overlay_width_and_profiles_masking(self):
        term = Mock()
        term.move_xy.side_effect = lambda x, y: f"<{x},{y}>"
        term.normal = ""
        term.bold = ""
        term.italic = ""
        term.does_styling = True
        term.color_rgb.side_effect = lambda r, g, b: f"<fg:{r},{g},{b}>"
        term.on_color_rgb.side_effect = lambda r, g, b: f"<bg:{r},{g},{b}>"

        ship = Mock()
        ship.x = 80
        ship.y = 0
        ship.shape = "X"
        ship.color = (255, 0, 0)
        ship.alpha = 1.0
        animation = Mock()
        animation.visible_ships.return_value = [(ship, None)]
        animation.ships = [ship]
        animation.trails = []
        config = Mock()
        config.info = "detailed"
        config.show_shapes = False
        config.show_alpha = False
        config.show_fade = False
        config.fps = 60

        with (
            patch("shiptext.terminal.sys.stdout.write") as write,
            patch("shiptext.terminal.sys.stdout.flush"),
        ):
            timings = _draw(term, animation, config, 60.0, 100, 30,
                            background_rgb=(12, 34, 56), diagnostics={
                "low_fps": 60.0, "frametime_ms": 16.67, "destroyed_10s": 0,
                "ui_ms": 0.631, "overlay_mask_ms": 0.093,
            })

        background_calls = term.on_color_rgb.call_args_list
        self.assertIn(call(0, 0, 0), background_calls)
        self.assertIn(call(255, 0, 0), background_calls)
        output = write.call_args.args[0]
        self.assertIn("<bg:12,34,56>shiptext", output)
        self.assertIn("UI:", timings["debug_text"])
        self.assertIn("Masking overlay:", timings["debug_text"])
        self.assertIn("UI:   0.631 ms", output)
        self.assertIn("Masking overlay:   0.093 ms", output)
        self.assertGreater(timings["UI"], 0)
        self.assertGreater(timings["Masking overlay"], 0)
        self.assertGreaterEqual(timings["Render"], timings["UI"])
        self.assertGreaterEqual(timings["UI"], timings["Masking overlay"])

    def test_info_panels_use_separate_backgrounds_and_preserve_scene(self):
        from shiptext.animation import Animation
        from shiptext.config import Config

        term = Mock()
        term.normal = ""
        term.move_xy.return_value = ""
        term.does_styling = False
        config = Config(info="simple", show_shapes=False, show_alpha=False, show_fade=False)
        animation = Animation(config)
        animation.spawn({"shape": "X", "x": 1, "y": 0, "color": "#ff0000"}, 100, 30)
        animation.spawn({"shape": "X", "x": 80, "y": 0, "color": "#ff0000"}, 100, 30)
        animation.spawn({"shape": "X", "x": 1, "y": 29, "color": "#ff0000"}, 100, 30)
        animation.spawn({"shape": "X", "x": 80, "y": 29, "color": "#ff0000"}, 100, 30)
        buffer = _FrameBuffer()
        bg = (12, 34, 56)

        def render(background):
            with patch("shiptext.terminal.sys.stdout.write"), patch("shiptext.terminal.sys.stdout.flush"):
                return _draw(term, animation, config, 27, 100, 30,
                             background_rgb=background, frame_buffer=buffer)

        timings = render(bg)
        label = "FPS: 27, Ships: 4"
        self.assertEqual("".join(buffer.chars[0][:len(label)]), label)
        self.assertEqual(buffer.backgrounds[0][:len(label)], [bg] * len(label))
        self.assertEqual(buffer.backgrounds[0][80], (255, 0, 0))
        self.assertGreater(timings["UI"], 0)
        self.assertGreater(timings["Masking overlay"], 0)
        config.info = "detailed"
        render(bg)
        self.assertEqual(buffer.backgrounds[0][1], bg)
        self.assertEqual(buffer.backgrounds[0][80], (255, 0, 0))
        self.assertEqual(buffer.backgrounds[29][1], (0, 0, 0))
        self.assertEqual(buffer.backgrounds[29][80], (255, 0, 0))
        render(None)
        self.assertIsNone(buffer.backgrounds[0][1])
        self.assertEqual(buffer.backgrounds[29][1], (0, 0, 0))
        config.info = "off"
        timings = render(bg)
        self.assertEqual(timings["UI"], 0)
        self.assertEqual(timings["Masking overlay"], 0)
        self.assertEqual(buffer.backgrounds[0][1], (255, 0, 0))

    def test_info_text_contrasts_with_effective_background(self):
        from shiptext.animation import Animation
        from shiptext.config import Config

        term = Mock()
        term.normal = ""
        term.move_xy.return_value = ""
        term.does_styling = False
        config = Config()
        animation = Animation(config)
        buffer = _FrameBuffer()
        black, white = (0, 0, 0), (255, 255, 255)
        cases = [
            (white, None, True, black),
            ((240, 230, 120), None, True, black),
            ((0, 255, 0), None, True, black),
            ((118, 118, 118), None, True, black),
            ((100, 100, 100), None, True, white),
            ((0, 0, 255), None, True, white),
            (black, None, True, white),
            (None, white, True, black),  # Detected default terminal background.
            (None, black, True, white),
            (white, white, False, white),  # Show color off forces black.
        ]
        for mode in ("simple", "detailed"):
            for bg, detected, show_color, expected in cases:
                with self.subTest(mode=mode, bg=bg, detected=detected, show_color=show_color):
                    config.info = mode
                    config.show_color = show_color
                    with patch("shiptext.terminal.sys.stdout.write"), patch("shiptext.terminal.sys.stdout.flush"):
                        _draw(term, animation, config, 27, 100, 30, background_rgb=bg,
                              blend_background_rgb=detected, frame_buffer=buffer)
                    rows = 8 if mode == "detailed" else 1
                    for row in range(rows):
                        self.assertTrue(all(
                            color == expected for char, color in zip(buffer.chars[row], buffer.foregrounds[row])
                            if char != " "
                        ))
                    if mode == "detailed":
                        self.assertEqual(buffer.backgrounds[29][0], black)
                        self.assertEqual(buffer.foregrounds[29][0], white)

    def test_detailed_info_is_rendered_with_particle_count(self):
        term = Mock()
        term.move_xy.side_effect = lambda x, y: f"<{x},{y}>"
        term.normal = ""
        term.does_styling = False
        animation = Mock()
        animation.visible_ships.return_value = []
        animation.ships = [object(), object()]
        animation.trails = [object(), object(), object()]
        config = Mock()
        config.info = "detailed"
        config.show_shapes = True
        config.fps = 60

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
            "Trails count: 3",
            "Ships destroyed: 7/10s",
        ]
        for row, label in enumerate(expected):
            with self.subTest(row=row):
                self.assertIn(f"<0,{row}>{label}", output)



class NumpyBlendTests(unittest.TestCase):
    def test_batch_blending_matches_python_rounding(self):
        for base, foreground, alpha in [
            ((0, 0, 0), (255, 128, 32), 0.5),
            ((12, 34, 56), (200, 150, 100), 0.25),
            ((255, 255, 255), (0, 0, 0), 1.0),
            ((0, 0, 0), (255, 255, 255), 0.0),
        ]:
            with self.subTest(base=base, foreground=foreground, alpha=alpha):
                expected = tuple(round(bg * (1.0 - alpha) + fg * alpha)
                                 for bg, fg in zip(base, foreground))
                actual = _blend_rgb_batch(base, foreground, alpha, 20)
                self.assertEqual(actual.shape, (20, 3))
                self.assertTrue(all(tuple(map(int, row)) == expected for row in actual))


class FrameBufferTests(unittest.TestCase):
    def test_prepare_reuses_planes_and_resets_previous_frame(self):
        buffer = _FrameBuffer()
        chars, foregrounds, bolds, backgrounds, italic = buffer.prepare(3, 2, (0, 0, 0))
        first_row = chars[0]
        chars[0][0] = "X"
        foregrounds[0][0] = (255, 0, 0)
        bolds[0][0] = True
        backgrounds[0][0] = (1, 2, 3)
        italic.add((0, 0))

        next_chars, next_foregrounds, next_bolds, next_backgrounds, next_italic = buffer.prepare(
            3, 2, (0, 0, 0)
        )

        self.assertIs(next_chars[0], first_row)
        self.assertEqual(next_chars[0], [" "] * 3)
        self.assertEqual(next_foregrounds[0], [None] * 3)
        self.assertEqual(next_bolds[0], [False] * 3)
        self.assertEqual(next_backgrounds[0], [(0, 0, 0)] * 3)
        self.assertIs(next_italic, italic)
        self.assertEqual(next_italic, set())

    def test_prepare_rebuilds_storage_when_dimensions_change(self):
        buffer = _FrameBuffer()
        chars, _, _, _, _ = buffer.prepare(2, 2, None)
        previous_row = chars[0]

        resized_chars, resized_foregrounds, resized_bolds, resized_backgrounds, _ = buffer.prepare(
            4, 1, None
        )

        self.assertEqual((len(resized_chars), len(resized_chars[0])), (1, 4))
        self.assertEqual((len(resized_foregrounds[0]), len(resized_bolds[0]),
                          len(resized_backgrounds[0])), (4, 4, 4))
        self.assertIsNot(resized_chars[0], previous_row)

    def test_prepare_updates_background_for_reused_storage(self):
        buffer = _FrameBuffer()
        _, _, _, backgrounds, _ = buffer.prepare(2, 1, (0, 0, 0))
        previous_row = backgrounds[0]

        _, _, _, next_backgrounds, _ = buffer.prepare(2, 1, (12, 34, 56))

        self.assertIs(next_backgrounds[0], previous_row)
        self.assertEqual(next_backgrounds[0], [(12, 34, 56)] * 2)


class QuitKeyTests(unittest.TestCase):
    def test_english_quit_keys(self):
        self.assertTrue(_is_quit_key("q"))
        self.assertTrue(_is_quit_key("Q"))

    def test_info_toggle_keys(self):
        for key in ("i", "I"):
            self.assertTrue(_is_info_key(key))

    def test_restart_keys(self):
        for key in ("r", "R"):
            self.assertTrue(_is_restart_key(key))


    def test_keyboard_shortcuts_are_latin_only(self):
        self.assertTrue(_is_quit_key("q"))
        self.assertTrue(_is_quit_key("Q"))
        self.assertTrue(_is_info_key("i"))
        self.assertTrue(_is_info_key("I"))
        self.assertTrue(_is_restart_key("r"))
        self.assertTrue(_is_restart_key("R"))
        self.assertTrue(terminal_module._is_fill_key("f"))
        self.assertTrue(terminal_module._is_fill_key("F"))
        self.assertTrue(_is_copy_info_key("c"))
        self.assertTrue(_is_copy_info_key("C"))
        self.assertFalse(_is_copy_info_key("с"))
        self.assertFalse(_is_copy_info_key("С"))
        for key in ("й", "Й", "ш", "Ш", "к", "К", "а", "А", "з", "З"):
            with self.subTest(key=key):
                self.assertFalse(_is_quit_key(key))
                self.assertFalse(_is_info_key(key))
                self.assertFalse(_is_restart_key(key))
                self.assertFalse(terminal_module._is_fill_key(key))

    def test_pause_and_resume_control_keys(self):
        self.assertTrue(_is_pause_key("\x11"))
        self.assertTrue(_is_resume_key("\x13"))
        self.assertFalse(_is_pause_key("\x13"))
        self.assertFalse(_is_resume_key("\x11"))

    def test_pause_toggle_keys_are_latin_only(self):
        for key in ("p", "P"):
            with self.subTest(key=key):
                self.assertTrue(_is_pause_toggle_key(key))
        for key in ("з", "З"):
            with self.subTest(key=key):
                self.assertFalse(_is_pause_toggle_key(key))

    def test_unhandled_keys_are_not_pause_controls(self):
        for key in ("a", "я", " ", "", "\x04", "\x12"):
            with self.subTest(key=key):
                self.assertFalse(_is_pause_key(key))
                self.assertFalse(_is_resume_key(key))
                self.assertFalse(_is_pause_toggle_key(key))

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
