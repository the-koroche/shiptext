from __future__ import annotations

import signal
import sys
import time
from functools import lru_cache
from collections import deque
from contextlib import contextmanager, nullcontext

try:
    import termios
except ImportError:  # pragma: no cover - termios is unavailable on Windows
    termios = None

from blessed import Terminal

from shiptext import __version__
from shiptext.animation import Animation, parse_color
from shiptext.config import Config, NAMESPACES
from shiptext.control import ControlServer
from shiptext.expressions import evaluate_expression


class _QuitRequested(Exception):
    """Raised by the SIGINT handler to perform a normal, clean shutdown."""


def _handle_quit_signal(signum, frame) -> None:
    raise _QuitRequested


@contextmanager
def _disable_software_flow_control(fd: int):
    """Disable Ctrl+S/Ctrl+Q flow control while preserving other terminal flags."""
    if termios is None:
        yield
        return
    original = termios.tcgetattr(fd)
    updated = original.copy()
    updated[0] &= ~termios.IXON
    if updated[0] != original[0]:
        termios.tcsetattr(fd, termios.TCSANOW, updated)
    try:
        yield
    finally:
        termios.tcsetattr(fd, termios.TCSANOW, original)


@contextmanager
def _signal_policy(block: bool):
    signals = (signal.SIGINT, signal.SIGTSTP, signal.SIGQUIT)
    previous = {}
    try:
        for signum in signals:
            handler = signal.SIG_IGN if block else _handle_quit_signal
            previous[signum] = signal.signal(signum, handler)
        yield
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)


def _resolve_viewport(config: Config, terminal_width: int, terminal_height: int) -> tuple[int, int, int, int]:
    """Resolve the viewport using full-terminal and viewport-relative variables."""
    rwidth, rheight = terminal_width, terminal_height
    base_variables = {"rwidth": rwidth, "rheight": rheight, "x": 0, "y": 0}
    x = evaluate_expression(config.x, rwidth, rheight, variables=base_variables)
    y = evaluate_expression(config.y, rwidth, rheight, variables={**base_variables, "x": x})
    if x < 0 or y < 0:
        raise ValueError("viewport x and y must not be negative")
    width, height = rwidth - x, rheight - y
    variables = {"x": x, "y": y, "width": width, "height": height, "rwidth": rwidth, "rheight": rheight}
    requested_width = evaluate_expression(config.width, width, height, variables=variables)
    requested_height = evaluate_expression(config.height, width, height, variables=variables)
    resolved_width = max(0, min(requested_width, width))
    resolved_height = max(0, min(requested_height, height))
    if resolved_width <= 0 or resolved_height <= 0:
        raise ValueError("viewport width and height must be greater than zero")
    return x, y, resolved_width, resolved_height


def _clip_viewport(viewport: tuple[int, int, int, int], terminal_width: int,
                   terminal_height: int) -> tuple[int, int, int, int]:
    x, y, width, height = viewport
    return x, y, max(0, min(width, terminal_width - x)), max(0, min(height, terminal_height - y))


def _public_settings(config: Config) -> dict:
    return {
        f"{namespace}.{name}": getattr(config, field)
        for namespace, values in NAMESPACES.items()
        for name, field in values.items()
    }


def _dispatch(request: dict, config: Config, control: ControlServer,
              animation: Animation, state: dict, width: int, height: int,
              terminal_width: int | None = None, terminal_height: int | None = None) -> bool:
    request_id = request.get("request_id")
    if request_id is not None and (isinstance(request_id, bool) or not isinstance(request_id, (str, int))):
        control.send_error(None, "INVALID_REQUEST_ID", "request_id must be a string, integer, or null")
        return False
    command = request.get("command")
    if not isinstance(command, str):
        control.send_error(request_id, "INVALID_REQUEST", "command must be a string")
        return False
    try:
        if command == "status":
            control.send_response(request_id, "ok", {
                "paused": state["paused"], "ships": len(animation.ships),
                "settings": _public_settings(config), "socket": config.socket,
            })
        elif command == "pause":
            state["paused"] = True
            control.send_response(request_id, "ok", {"paused": True})
        elif command == "resume":
            state["paused"] = False
            control.send_response(request_id, "ok", {"paused": False})
        elif command == "stop":
            control.send_response(request_id, "ok", {"stopping": True})
            state["stop"] = True
            return True
        elif command == "set":
            settings = request.get("settings")
            candidate = config.with_settings(settings)
            _resolve_viewport(candidate, terminal_width if terminal_width is not None else width,
                              terminal_height if terminal_height is not None else height)
            config.__dict__.update(candidate.__dict__)
            animation.config = config
            control.send_response(request_id, "ok", {"settings": settings})
        elif command == "spawn":
            ship = animation.spawn(request.get("ship", {}), width, height)
            control.send_response(request_id, "ok", {"ship": ship.as_dict()})
        elif command == "spawn_many":
            ships = animation.spawn_many(request.get("ships"), width, height)
            control.send_response(request_id, "ok", {"ships": [ship.as_dict() for ship in ships]})
        elif command == "remove":
            ship_id = request.get("id")
            if not isinstance(ship_id, str):
                raise ValueError("id must be a string")
            animation.remove_ship(ship_id)
            control.send_response(request_id, "ok", {"removed": ship_id})
        elif command == "clear":
            count = len(animation.ships)
            animation.ships.clear()
            control.send_response(request_id, "ok", {"removed": count})
        elif command == "get_ship":
            ship_id = request.get("id")
            if not isinstance(ship_id, str):
                raise ValueError("id must be a string")
            control.send_response(request_id, "ok", {"ship": animation.find_ship(ship_id).as_dict()})
        elif command == "update_ship":
            ship_id = request.get("id")
            if not isinstance(ship_id, str):
                raise ValueError("id must be a string")
            ship = animation.update_ship(ship_id, request.get("changes"), width, height)
            control.send_response(request_id, "ok", {"ship": ship.as_dict()})
        elif command == "help":
            control.send_response(request_id, "ok", {"commands": [
                "status", "pause", "resume", "stop", "set", "spawn", "spawn_many",
                "remove", "clear", "get_ship", "update_ship", "help",
            ]})
        else:
            control.send_error(request_id, "UNKNOWN_COMMAND", f"unknown command: {command}")
    except KeyError as error:
        control.send_error(request_id, "NOT_FOUND", str(error).strip("'"))
    except (TypeError, ValueError) as error:
        control.send_error(request_id, "INVALID_ARGUMENT", str(error))
    except Exception as error:
        control.send_error(request_id, "INTERNAL_ERROR", str(error))
    return False


def _color_sequence(term: Terminal, rgb: tuple[int, int, int]) -> str:
    return term.color_rgb(*rgb) if term.does_styling else ""


def _terminal_background_rgb(term: Terminal) -> tuple[int, int, int]:
    try:
        rgb = term.get_bgcolor(timeout=0.2, bits=8)
    except Exception:
        return (0, 0, 0)
    if (not isinstance(rgb, (tuple, list)) or len(rgb) != 3
            or any(isinstance(channel, bool) or not isinstance(channel, int) or not 0 <= channel <= 255 for channel in rgb)):
        return (0, 0, 0)
    return tuple(rgb)


def _depth_rgb(depth: float) -> tuple[int, int, int]:
    value = round((1.0 - min(max(depth, 0.0), 1.0)) * 255)
    return (value, value, value)

def _fade_rgb(x: int, y: int, width: int, height: int,
              color: tuple[int, int, int], background: tuple[int, int, int],
              fade_in: float, fade_out: float) -> tuple[int, int, int]:
    """Render the global horizontal fade and vertical depth gradient."""
    fade_in_px = fade_in * width
    fade_out_px = fade_out * width
    horizontal = 1.0
    if fade_in_px > 0.0:
        horizontal = min(horizontal, max(0.0, x / fade_in_px))
    if fade_out_px > 0.0:
        horizontal = min(horizontal, max(0.0, (width - 1 - x) / fade_out_px))
    vertical = 1.0 if height <= 1 else 1.0 - y / (height - 1)
    factor = min(max(horizontal * vertical, 0.0), 1.0)
    return tuple(round(bg * (1.0 - factor) + fg * factor)
                 for fg, bg in zip(color, background))


@lru_cache(maxsize=4)
def _fade_frame(width: int, height: int, color: tuple[int, int, int],
                background: tuple[int, int, int], fade_in: float,
                fade_out: float) -> tuple[tuple[tuple[int, int, int], ...], ...]:
    """Build and cache the static full-viewport fade background."""
    return tuple(
        tuple(_fade_rgb(x, y, width, height, color, background, fade_in, fade_out)
              for x in range(width))
        for y in range(height)
    )


def _draw(term: Terminal, animation: Animation, config: Config,
          fps: float, width: int, height: int,
          background_rgb: tuple[int, int, int] | None = None,
          blend_background_rgb: tuple[int, int, int] | None = None,
          origin_x: int = 0, origin_y: int = 0,
          clear_screen: bool = False, diagnostics: dict | None = None) -> None:
    if width <= 0 or height <= 0:
        return
    mode = config.visual_mode
    depth = mode == "depth"
    no_shape = mode == "no-shape"
    no_depth = mode == "no-depth"
    color_only = mode == "color"
    frame_background_rgb = (0, 0, 0) if depth else background_rgb
    frame: list[list[tuple[str, tuple[int, int, int] | None, bool, tuple[int, int, int] | None]]] = [
        [(" ", None, False, frame_background_rgb) for _ in range(width)] for _ in range(height)
    ]
    blend_rgb = blend_background_rgb or background_rgb or (0, 0, 0)

    if mode == "fade":
        base_rgb = (255, 255, 255) if config.color in {"random", "randombright"} else parse_color(config.color)
        fade_rows = _fade_frame(width, height, base_rgb, blend_rgb,
                                config.fade_in, config.fade_out)
        for row_index, row in enumerate(fade_rows):
            for column, rgb in enumerate(row):
                frame[row_index][column] = (" ", None, False, rgb)

    if config.stars is True and mode not in {"depth", "fade"}:
        star_rgb = parse_color(config.stars_color)
        for star_x, star_y, symbol in animation.stars:
            if 0 <= star_x < width and 0 <= star_y < height:
                star_background = frame[star_y][star_x][3] if mode == "fade" else frame_background_rgb
                frame[star_y][star_x] = (symbol, star_rgb, False, star_background)

    if mode != "fade":
        for ship, x in animation.visible_ships():
            if depth:
                depth_rgb = _depth_rgb(ship.depth)
                for row_offset, line in enumerate(ship.shape.split("\n")):
                    row_index = ship.y + row_offset
                    if 0 <= row_index < height:
                        for column_offset, char in enumerate(line):
                            column = x + column_offset
                            if 0 <= column < width and char != " ":
                                frame[row_index][column] = (" ", None, False, depth_rgb)
                continue
            if color_only:
                rgb = ship.color
            else:
                rgb = ship.rendered_color(width, config, blend_rgb, ignore_depth_alpha=no_depth)
            bold = bool(sum(rgb) > 128)
            for row_offset, line in enumerate(ship.shape.split("\n")):
                row_index = ship.y + row_offset
                if 0 <= row_index < height:
                    for column_offset, char in enumerate(line):
                        column = x + column_offset
                        if 0 <= column < width and char != " ":
                            if no_shape or color_only:
                                frame[row_index][column] = (" ", None, False, rgb)
                            else:
                                frame[row_index][column] = (char, rgb, bold, frame_background_rgb)

    if config.info != "off" and width >= 12 and height:
        stats = diagnostics or {}
        if config.info == "detailed":
            labels = [
                f"shiptext ({__version__})",
                f"{width}x{height} ({width * height})",
                f"FPS: {fps:.0f}",
                f"FPS 1% low: {stats.get('low_fps', fps):.0f}",
                f"Frame time: {stats.get('frametime_ms', 0.0):.2f} ms",
                f"Ships count: {len(animation.ships)}",
                f"Ships destroyed: {stats.get('destroyed_10s', 0)}/10s",
            ]
        else:
            labels = [f"FPS {fps:3.0f}  Ships {len(animation.ships)}"]
        mode_labels = {"no-shape": "No Shape", "depth": "Depth", "no-depth": "No Depth",
                       "color": "Color", "fade": "Fade"}
        if mode in mode_labels:
            labels[0] += f" ({mode_labels[mode]})"
        for row_index, label in enumerate(labels[:height]):
            for column, char in enumerate(label[:width]):
                overlay_background = frame[row_index][column][3] if mode == "fade" else frame_background_rgb
                frame[row_index][column] = (char, None if depth else (255, 255, 255), True, overlay_background)

    output = [term.clear] if clear_screen else []
    for row_index, row in enumerate(frame):
        output.append(term.move_xy(origin_x, origin_y + row_index))
        column = 0
        while column < width:
            char, rgb, bold, bg_rgb = row[column]
            end = column + 1
            while end < width and row[end][1:] == (rgb, bold, bg_rgb):
                end += 1
            output.append(term.normal)
            if rgb is not None:
                output.append(_color_sequence(term, rgb))
            if bg_rgb is not None and term.does_styling:
                output.append(term.on_color_rgb(*bg_rgb))
            if bold and term.does_styling:
                output.append(term.bold)
            output.append("".join(cell[0] for cell in row[column:end]))
            if rgb is not None or bold or bg_rgb is not None:
                output.append(term.normal)
            column = end
    sys.stdout.write("".join(output))
    sys.stdout.flush()


def _is_quit_key(key: str) -> bool:
    return key in ("q", "Q", "й", "Й")



def _visual_mode_for_key(key: str) -> str | None:
    """Return a render mode for number-row and common keypad key names."""
    modes = {
        "1": "normal", "KEY_KP_1": "normal", "KP_1": "normal",
        "2": "no-shape", "KEY_KP_2": "no-shape", "KP_2": "no-shape",
        "3": "depth", "KEY_KP_3": "depth", "KP_3": "depth",
        "4": "no-depth", "KEY_KP_4": "no-depth", "KP_4": "no-depth",
        "5": "color", "KEY_KP_5": "color", "KP_5": "color",
        "6": "fade", "KEY_KP_6": "fade", "KP_6": "fade",
    }
    return modes.get(key)


def _is_info_key(key: str) -> bool:
    return key in ("i", "I", "ш", "Ш")


def _is_restart_key(key: str) -> bool:
    return key in ("r", "R", "к", "К")


def _is_fill_key(key: str) -> bool:
    return key in ("f", "F", "а", "А")


def _is_pause_key(key: str) -> bool:
    return key == "\x11"


def _is_resume_key(key: str) -> bool:
    return key == "\x13"


def _is_pause_toggle_key(key: str) -> bool:
    return key in ("p", "P", "з", "З")


def _read_input(term: Terminal, block: bool):
    return None if block else term.inkey(timeout=0, esc_delay=0)


def _read_key(term: Terminal, block: bool) -> str:
    event = _read_input(term, block)
    return "" if event is None else str(event)


def _is_mouse_left(event) -> bool:
    predicate = getattr(event, "is_mouse_left", None)
    return bool(predicate()) if callable(predicate) else getattr(event, "name", None) == "MOUSE_LEFT"


def _spawn_from_click(event, animation: Animation, origin_x: int, origin_y: int,
                      width: int, height: int) -> bool:
    if not _is_mouse_left(event):
        return False
    mouse_x, mouse_y = event.mouse_xy
    x, y = mouse_x - origin_x, mouse_y - origin_y
    if not (0 <= x < width and 0 <= y < height):
        return False
    return animation.spawn_at(x, y, width, height) is not None


def _run_loop(term: Terminal, config: Config, ship_shapes=None, star_types=None,
              ignore_runtime_exceptions: bool = False, prefill: bool = False) -> None:
    block = config.interactive == "block"
    screensaver = config.interactive == "screensaver"
    animation = Animation(config, *(ship_shapes or (None, None)), star_types=star_types)
    fill_requested = prefill
    redraw_requested = prefill
    previous = time.monotonic()
    fps_started = previous
    frames = 0
    fps = float(config.fps)
    frame_times = deque(maxlen=600)
    destroyed_times = deque()
    state = {"paused": False, "stop": False}
    background_name = None
    background_rgb = None
    blend_background_rgb = (0, 0, 0)
    initial_width, initial_height = max(0, term.width), max(0, term.height)
    previous_terminal_size = (initial_width, initial_height)
    last_viewport = (0, 0, max(1, initial_width), max(1, initial_height))

    with ControlServer(config.socket) as control:
        while not state["stop"]:
            event = _read_input(term, block)
            key = "" if event is None else str(event)
            is_mouse_event = (getattr(event, "name", "") or "").startswith("MOUSE_")
            if screensaver and (key or is_mouse_event):
                break
            if not block and not screensaver:
                if _is_quit_key(key):
                    break
                if _is_pause_key(key):
                    state["paused"] = True
                elif _is_resume_key(key):
                    state["paused"] = False
                elif _is_pause_toggle_key(key):
                    state["paused"] = not state["paused"]
                elif _visual_mode_for_key(key) is not None:
                    config.visual_mode = _visual_mode_for_key(key)
                elif _is_info_key(key):
                    config.info = {"off": "simple", "simple": "detailed", "detailed": "off"}[config.info]
                elif _is_restart_key(key):
                    previous_animation = animation
                    animation = Animation(config, *(ship_shapes or (None, None)), star_types=star_types)
                    if not config.stars_regenerate_on_reset:
                        animation.inherit_stars(previous_animation)
                elif _is_fill_key(key):
                    previous_animation = animation
                    animation = Animation(config, *(ship_shapes or (None, None)), star_types=star_types)
                    if not config.stars_regenerate_on_reset:
                        animation.inherit_stars(previous_animation)
                    fill_requested = True
                    redraw_requested = True

            terminal_width, terminal_height = max(0, term.width), max(0, term.height)
            try:
                viewport = _resolve_viewport(config, terminal_width, terminal_height)
                last_viewport = viewport
            except (ArithmeticError, OverflowError, ValueError):
                if not ignore_runtime_exceptions:
                    raise
                viewport = _clip_viewport(last_viewport, terminal_width, terminal_height)
            origin_x, origin_y, width, height = viewport
            if (not block and not screensaver and config.spawn_on_click
                    and _spawn_from_click(event, animation, origin_x, origin_y, width, height)):
                redraw_requested = True
            for request in control.poll():
                _dispatch(request, config, control, animation, state, width, height, terminal_width, terminal_height)
                if state["stop"]:
                    break
            if config.background_color != background_name:
                background_name = config.background_color
                if background_name == "default":
                    background_rgb = None
                    blend_background_rgb = _terminal_background_rgb(term)
                else:
                    background_rgb = parse_color(background_name)
                    blend_background_rgb = background_rgb

            now = time.monotonic()
            frame_elapsed = max(0.0, now - previous)
            dt = min(frame_elapsed, 0.1)
            previous = now
            terminal_width, terminal_height = max(0, term.width), max(0, term.height)
            try:
                viewport = _resolve_viewport(config, terminal_width, terminal_height)
                last_viewport = viewport
            except (ArithmeticError, OverflowError, ValueError):
                if not ignore_runtime_exceptions:
                    raise
                viewport = _clip_viewport(last_viewport, terminal_width, terminal_height)
            origin_x, origin_y, width, height = viewport
            if fill_requested:
                animation.fill(width, height)
                fill_requested = False
                redraw_requested = True
            terminal_size = (terminal_width, terminal_height)
            resized = terminal_size != previous_terminal_size
            if resized:
                previous_terminal_size = terminal_size
            clear_screen = resized and config.clear_on_resize
            if not state["paused"] or resized or redraw_requested:
                try:
                    if not state["paused"]:
                        destroyed_ships = animation.update(dt, width, height)
                        destroyed_times.extend(now for _ in destroyed_ships)
                        frame_times.append(frame_elapsed)
                        while destroyed_times and destroyed_times[0] < now - 10.0:
                            destroyed_times.popleft()
                    if not state["paused"]:
                        frames += 1
                    if not state["paused"] and now - fps_started >= 1.0:
                        fps = frames / (now - fps_started)
                        frames = 0
                        fps_started = now
                    sorted_times = sorted(frame_times)
                    if sorted_times:
                        p99_index = min(len(sorted_times) - 1, int(len(sorted_times) * 0.99))
                        low_fps = 1.0 / max(sorted_times[p99_index], 1e-9)
                    else:
                        low_fps = fps
                    diagnostics = {
                        "low_fps": low_fps,
                        "frametime_ms": frame_elapsed * 1000.0,
                        "destroyed_10s": len(destroyed_times),
                    }
                    animation._ensure_stars(width, height)
                    _draw(term, animation, config, fps, width, height, background_rgb,
                          blend_background_rgb, origin_x, origin_y, clear_screen, diagnostics)
                    redraw_requested = False
                except Exception:
                    if not ignore_runtime_exceptions:
                        raise
            else:
                time.sleep(0.04)
            if not state["paused"]:
                delay = max(0.0, 1.0 / config.fps - (time.monotonic() - now))
                if delay:
                    time.sleep(delay)


def run(config: Config, ship_shapes=None, star_types=None, ignore_runtime_exceptions: bool = False,
        prefill: bool = False) -> None:
    term = Terminal()
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise OSError("shiptext requires an interactive terminal")
    try:
        with _signal_policy(config.interactive == "block"):
            with term.fullscreen(), term.hidden_cursor(), term.cbreak(), term.no_line_wrap():
                mouse_supported = (config.spawn_on_click and config.interactive == "default"
                                   and term.does_mouse(timeout=0.1))
                mouse_context = term.mouse_enabled() if mouse_supported else nullcontext()
                with mouse_context:
                    with _disable_software_flow_control(sys.stdin.fileno()):
                        _run_loop(term, config, ship_shapes, star_types, ignore_runtime_exceptions, prefill)
    except _QuitRequested:
        pass
