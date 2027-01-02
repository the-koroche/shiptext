from __future__ import annotations

import signal
import sys
from datetime import datetime
from functools import lru_cache
import time
from collections import deque

import numpy as np
from contextlib import contextmanager

try:
    import termios
except ImportError:  # pragma: no cover - termios is unavailable on Windows
    termios = None

from blessed import Terminal

from shiptext import __version__
from shiptext.animation import Animation, cell_edge_alpha, edge_fade_distances, parse_color
from shiptext.config import Config, NAMESPACES
from shiptext.control import ControlServer, ProtocolError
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
        f"{namespace}.{name}": (str(config.art_path) if config.art_path is not None else None)
        if field == "art_path" else getattr(config, field)
        for namespace, values in NAMESPACES.items()
        for name, field in values.items()
    }


def _dispatch(request: dict | ProtocolError, config: Config, control: ControlServer,
              animation: Animation, state: dict, width: int, height: int,
              terminal_width: int | None = None, terminal_height: int | None = None) -> bool:
    if isinstance(request, ProtocolError):
        control.send_error(None, request.code, request.message)
        return False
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
            applied = _public_settings(config)
            keys = set(settings)
            if keys.intersection({"simulation.spawn_interval", "simulation.spawn_interval_min", "simulation.spawn_interval_max"}):
                keys.update({"simulation.spawn_interval", "simulation.spawn_interval_min", "simulation.spawn_interval_max"})
            if keys.intersection({"simulation.lifetime_min", "simulation.lifetime_max"}):
                keys.update({"simulation.lifetime_min", "simulation.lifetime_max"})
            control.send_response(request_id, "ok", {"settings": {key: applied[key] for key in sorted(keys)}})
            state["redraw"] = True
        elif command == "spawn":
            ship = animation.spawn(request.get("ship", {}), width, height)
            control.send_response(request_id, "ok", {"ship": ship.as_dict()})
            state["redraw"] = True
        elif command == "spawn_many":
            ships = animation.spawn_many(request.get("ships"), width, height)
            control.send_response(request_id, "ok", {"ships": [ship.as_dict() for ship in ships]})
            state["redraw"] = True
        elif command == "remove":
            ship_id = request.get("id")
            if not isinstance(ship_id, str):
                raise ValueError("id must be a string")
            animation.remove_ship(ship_id)
            control.send_response(request_id, "ok", {"removed": ship_id})
            state["redraw"] = True
        elif command == "clear":
            count = len(animation.ships)
            animation.ships.clear()
            control.send_response(request_id, "ok", {"removed": count})
            state["redraw"] = True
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
            state["redraw"] = True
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


_NUMPY_BLEND_THRESHOLD = 16


def _blend_rgb_batch(base_rgb: tuple[int, int, int],
                     foreground_rgb: tuple[int, int, int],
                     alpha: float | np.ndarray, count: int) -> np.ndarray:
    """Blend one RGB color over many cells with uniform or per-cell opacity."""
    base = np.asarray(base_rgb, dtype=np.float64)
    foreground = np.asarray(foreground_rgb, dtype=np.float64)
    if isinstance(alpha, np.ndarray):
        alpha = alpha[:, None]
    mixed = base * (1.0 - alpha) + foreground * alpha
    return np.broadcast_to(np.rint(mixed).astype(np.uint8), (count, 3))


def _color_sequence(term: Terminal, rgb: tuple[int, int, int]) -> str:
    return term.color_rgb(*rgb) if term.does_styling else ""


def _interpolate_palette(value: float) -> tuple[int, int, int]:
    """Interpolate the shared performance palette at a 0..1 ratio."""
    stops = ((0.0, (147, 51, 234)), (0.30, (239, 68, 68)),
             (0.60, (250, 204, 21)), (0.90, (16, 185, 129)),
             (1.0, (6, 182, 212)))
    value = min(max(value, 0.0), 1.0)
    for index in range(1, len(stops)):
        upper, upper_color = stops[index]
        lower, lower_color = stops[index - 1]
        if value <= upper:
            amount = (value - lower) / (upper - lower)
            return tuple(round(a + (b - a) * amount)
                         for a, b in zip(lower_color, upper_color))
    return stops[-1][1]


def _timing_color(ratio: float) -> tuple[int, int, int]:
    """Color a timing by the remaining fraction of the target frame budget."""
    return _interpolate_palette(1.0 - max(0.0, ratio))


def _performance_color(performance: float) -> tuple[int, int, int]:
    """Map achieved FPS relative to target FPS to the shared color palette."""
    return _interpolate_palette(performance)


def _timing_tree_lines(frame_ms: float, target_fps: float,
                       sections: list[tuple[str, float, list]]) -> list[tuple[str, tuple[int, int, int]]]:
    """Format ordered, recursively nested timings as a colored branch tree."""
    budget_ms = 1000.0 / target_fps if target_fps > 0 else 0.0
    performance = (1000.0 / frame_ms / target_fps) if frame_ms > 0 and target_fps > 0 else 1.0
    lines = [(f"Frame: {frame_ms:7.3f} ms", _performance_color(performance))]

    def append_nodes(nodes: list, prefix: str = "") -> None:
        for index, (name, elapsed_ms, children) in enumerate(nodes):
            last = index == len(nodes) - 1
            connector = "└─ " if last else "├─ "
            ratio = elapsed_ms / budget_ms if budget_ms > 0 else 0.0
            lines.append((f"{prefix}{connector}{name}: {elapsed_ms:7.3f} ms",
                          _timing_color(ratio)))
            if children:
                append_nodes(children, prefix + ("   " if last else "│  "))

    append_nodes(sections)
    return lines


def _is_copy_info_key(key: str) -> bool:
    return key in ("c", "C")

def _write_debug_report(term: Terminal, report: str) -> None:
    """Write the report to the normal screen when stderr is the terminal."""
    restore_fullscreen = sys.stdout.isatty() and sys.stderr.isatty()
    if restore_fullscreen:
        sys.stdout.write(term.exit_fullscreen)
        sys.stdout.flush()
    try:
        sys.stderr.write(report + "\n")
        sys.stderr.flush()
    finally:
        if restore_fullscreen:
            sys.stdout.write(term.enter_fullscreen)
            sys.stdout.flush()


def _terminal_background_rgb(term: Terminal) -> tuple[int, int, int]:
    try:
        rgb = term.get_bgcolor(timeout=0.2, bits=8)
    except Exception:
        return (0, 0, 0)
    if (not isinstance(rgb, (tuple, list)) or len(rgb) != 3
            or any(isinstance(channel, bool) or not isinstance(channel, int) or not 0 <= channel <= 255 for channel in rgb)):
        return (0, 0, 0)
    return tuple(rgb)


@lru_cache(maxsize=32)
def _info_text_color(background: tuple[int, int, int]) -> tuple[int, int, int]:
    """Choose black or white for the greater contrast against an sRGB background."""
    def linear(channel: int) -> float:
        value = channel / 255.0
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = map(linear, background)
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    # Compare contrast against black and white; their ratios intersect here.
    return (0, 0, 0) if luminance >= (1.05 * 0.05) ** 0.5 - 0.05 else (255, 255, 255)


def _frametime_graph(samples: list[float] | tuple[float, ...], width: int,
                     target_fps: float = 60.0) -> tuple[list[str], list[list[tuple[int, int, int] | None]]]:
    """Build a cached per-frame graph with FPS-relative green/yellow/red colors."""
    return _frametime_graph_cached(tuple(samples), width, float(target_fps))


@lru_cache(maxsize=8)
def _frametime_graph_cached(samples: tuple[float, ...], width: int,
                            target_fps: float) -> tuple[list[str], list[list[tuple[int, int, int] | None]]]:
    plot_width = min(48, max(0, width - 10))
    if plot_width < 1:
        return [], []

    # Every frame contributes its own column; do not group or smooth samples.
    values = [max(0.0, value) for value in samples][-plot_width:]
    if not values:
        values = [0.0]

    minimum = min(values)
    maximum = max(values)
    span = maximum - minimum

    def color_for(frame_time_ms: float) -> tuple[int, int, int]:
        if frame_time_ms <= 0.0 or target_fps <= 0.0:
            performance = 1.0
        else:
            performance = 1000.0 / (frame_time_ms * target_fps)
        return _performance_color(performance)

    padding = plot_width - len(values)
    colors = [None] * padding + [color_for(value) for value in values]
    levels = [0] * padding + [
        12 if span <= 0.000001 else 1 + round((value - minimum) / span * 11)
        for value in values
    ]

    def axis(value: float) -> str:
        return f"{value:5.0f}│"

    rows = ["ms"]
    color_rows: list[list[tuple[int, int, int] | None]] = [[None] * (6 + plot_width)]

    # Six terminal rows provide twelve vertical sub-rows via ▀ and ▄.
    for row_index in range(6):
        glyphs = []
        row_colors: list[tuple[int, int, int] | None] = [None] * 6
        upper_threshold = 12 - row_index * 2
        lower_threshold = upper_threshold - 1
        for column, level in enumerate(levels):
            upper = level >= upper_threshold
            lower = level >= lower_threshold
            glyphs.append("█" if upper and lower else "▀" if upper else "▄" if lower else " ")
            row_colors.append(colors[column] if upper or lower else None)
        label_value = maximum - (span * row_index / 5 if span > 0.000001 else 0)
        rows.append(axis(label_value) + "".join(glyphs))
        color_rows.append(row_colors)

    # The vertical axis occupies column 5; the horizontal baseline starts there.
    rows.append("     └" + "─" * plot_width + "→ t")
    color_rows.append([None] * len(rows[-1]))
    return rows, color_rows

class _FrameBuffer:
    """Reusable frame storage with characters and styles kept in separate planes."""

    def __init__(self) -> None:
        self.width = 0
        self.height = 0
        self.background_rgb = None
        self.chars = []
        self.foregrounds = []
        self.bolds = []
        self.backgrounds = []
        self.italic_cells: set[tuple[int, int]] = set()

    def prepare(self, width: int, height: int,
                background_rgb: tuple[int, int, int] | None):
        dimensions_changed = (width != self.width or height != self.height)
        background_changed = background_rgb != self.background_rgb
        if dimensions_changed:
            self.width, self.height = width, height
            self.background_rgb = background_rgb
            self.chars = [[" "] * width for _ in range(height)]
            self.foregrounds = [[None] * width for _ in range(height)]
            self.bolds = [[False] * width for _ in range(height)]
            self.backgrounds = [[background_rgb] * width for _ in range(height)]
        else:
            if background_changed:
                self.background_rgb = background_rgb
            blank_background = [background_rgb] * width
            for row in self.backgrounds:
                row[:] = blank_background
            blank_chars = [" "] * width
            blank_foregrounds = [None] * width
            blank_bolds = [False] * width
            for row in self.chars:
                row[:] = blank_chars
            for row in self.foregrounds:
                row[:] = blank_foregrounds
            for row in self.bolds:
                row[:] = blank_bolds
        self.italic_cells.clear()
        return (self.chars, self.foregrounds, self.bolds,
                self.backgrounds, self.italic_cells)


def _draw(term: Terminal, animation: Animation, config: Config,
          fps: float, width: int, height: int,
          background_rgb: tuple[int, int, int] | None = None,
          blend_background_rgb: tuple[int, int, int] | None = None,
          origin_x: int = 0, origin_y: int = 0,
          clear_screen: bool = False, diagnostics: dict | None = None,
          frame_buffer: _FrameBuffer | None = None) -> dict[str, object]:
    if width <= 0 or height <= 0:
        return {}

    def flag(name: str, default: bool) -> bool:
        value = getattr(config, name, default)
        return value if isinstance(value, bool) else default

    show_shapes = flag("show_shapes", True)
    show_alpha = flag("show_alpha", True)
    show_fade = flag("show_fade", True)
    show_trails = flag("show_trails", True)
    show_color = flag("show_color", True)
    show_stars = flag("show_stars", True)
    stars_visible = show_stars and getattr(config, "stars", False) is True
    trails_visible = show_trails and getattr(config, "trail", "off") == "trail"
    frame_started = time.perf_counter()
    frame_background_rgb = background_rgb if show_color else (0, 0, 0)
    blend_rgb = (blend_background_rgb or background_rgb or (0, 0, 0)) if show_color else (0, 0, 0)
    if frame_buffer is None:
        chars = [[" "] * width for _ in range(height)]
        foregrounds = [[None] * width for _ in range(height)]
        bolds = [[False] * width for _ in range(height)]
        backgrounds = [[frame_background_rgb] * width for _ in range(height)]
        italic_cells: set[tuple[int, int]] = set()
    else:
        chars, foregrounds, bolds, backgrounds, italic_cells = frame_buffer.prepare(
            width, height, frame_background_rgb
        )
    overlay_mask_ms = 0.0

    def clear_overlay_row(row: int, overlay_width: int,
                          background: tuple[int, int, int] | None = (0, 0, 0)) -> None:
        nonlocal overlay_mask_ms
        mask_started = time.perf_counter()
        overlay_width = min(width, max(0, overlay_width))
        if overlay_width:
            chars[row][:overlay_width] = [" "] * overlay_width
            foregrounds[row][:overlay_width] = [None] * overlay_width
            bolds[row][:overlay_width] = [False] * overlay_width
            # Mask only the actual overlay footprint; preserve the scene to its right.
            backgrounds[row][:overlay_width] = [background] * overlay_width
            italic_cells.difference_update(
                (row, col) for col in range(overlay_width)
            )
        overlay_mask_ms += (time.perf_counter() - mask_started) * 1000.0

    section_times = {"Ships": 0.0, "Alpha": 0.0, "Fade": 0.0, "Trails": 0.0}
    stars_ms = None
    if stars_visible:
        stars_started = time.perf_counter()
        star_rgb = parse_color(config.stars_color) if show_color else (255, 255, 255)
        for star_x, star_y, symbol in animation.stars:
            if 0 <= star_x < width and 0 <= star_y < height:
                chars[star_y][star_x] = symbol
                foregrounds[star_y][star_x] = star_rgb
                bolds[star_y][star_x] = False
        stars_ms = (time.perf_counter() - stars_started) * 1000.0

    # Most particles emitted by one ship share the same color/alpha settings.
    # Cache their alpha-adjusted foreground RGB instead of rebuilding it
    # for every particle on every frame.
    trail_foreground_cache = {}
    fade_context = (width, config.fade_in, config.fade_out) if show_fade else None
    visible_objects = (animation.visible_objects(include_trails=trails_visible) if isinstance(animation, Animation)
                       else (("ship", ship) for ship, _ in animation.visible_ships()))
    current_kind = None
    segment_started = time.perf_counter()
    for kind, item in visible_objects:
        if kind != current_kind:
            if current_kind == "trail":
                section_times["Trails"] += time.perf_counter() - segment_started
            elif current_kind == "ship":
                section_times["Alpha" if show_alpha else "Ships"] += time.perf_counter() - segment_started
            current_kind = kind
            segment_started = time.perf_counter()
        if kind == "trail":
            if not trails_visible:
                continue
            particle = item
            py = round(particle.y)
            if 0 <= particle.x < width and 0 <= py < height:
                old_rgb = foregrounds[py][particle.x]
                old_bg = backgrounds[py][particle.x]
                ship_alpha = particle.ship_alpha if show_alpha else 1.0
                color_key = (particle.color, particle.trail_alpha, ship_alpha)
                foreground = trail_foreground_cache.get(color_key)
                if foreground is None:
                    foreground = particle.color if show_color else (255, 255, 255)
                    brightness = particle.trail_alpha * ship_alpha
                    # Keep fractional RGB until final compositing so spatial
                    # fade does not introduce an intermediate rounding error.
                    foreground = tuple(bg * (1.0 - brightness) + fg * brightness
                                       for bg, fg in zip(blend_rgb, foreground))
                    trail_foreground_cache[color_key] = foreground
                char = particle.char
                if show_fade and particle.fade_profile is not None and particle.fade_context != fade_context:
                    particle.refresh_edge_alpha(fade_context)
                alpha = particle.alpha * (particle.fade_alpha if show_fade else 1.0)
                if alpha > 0.01:
                    base = old_rgb or old_bg or blend_rgb
                    mixed = tuple(round(bg * (1.0-alpha) + fg*alpha)
                                  for bg, fg in zip(base, foreground))
                    if alpha >= 0.5 or old_rgb is None:
                        chars[py][particle.x] = char
                        foregrounds[py][particle.x] = mixed
                        bolds[py][particle.x] = bool(sum(mixed)>128)
                    else:
                        foregrounds[py][particle.x] = mixed
            continue

        ship = item
        x = round(ship.x)
        left, right = (edge_fade_distances(
            width, ship.go_right, config.fade_in * ship.fade_in_factor,
            config.fade_out * ship.fade_out_factor) if show_fade else (0.0, 0.0))
        foreground = ship.color if show_color else (255, 255, 255)
        # Alpha is the sole per-ship shading factor; depth only orders layers.
        alpha = ship.alpha if show_alpha else 1.0
        uniform_rgb = tuple(round(bg * (1.0 - alpha) + fg * alpha)
                            for bg, fg in zip(blend_rgb, foreground))
        for row_offset, line in enumerate(ship.shape.split("\n")):
            row = ship.y + row_offset
            if not 0 <= row < height:
                continue
            output_characters = []
            columns = []
            for col_offset, char in enumerate(line):
                col = x + col_offset
                if 0 <= col < width and char != " ":
                    columns.append(col)
                    output_characters.append(char if show_shapes else " ")

            if not columns:
                continue

            # Interior cells all reuse the same RGB; only rows reaching a fade
            # zone need individual alpha values, regardless of the ship's width.
            if columns[0] >= left and width - columns[-1] - 1 >= right:
                mixed_colors = (uniform_rgb for _ in columns)
            else:
                alphas = [alpha * cell_edge_alpha(width, col, left, right)
                          for col in columns]
                if len(columns) >= _NUMPY_BLEND_THRESHOLD:
                    batch = _blend_rgb_batch(blend_rgb, foreground,
                                             np.asarray(alphas), len(columns))
                    mixed_colors = (tuple(map(int, rgb)) for rgb in batch)
                else:
                    mixed_colors = (
                        tuple(round(bg * (1.0 - opacity) + fg * opacity)
                              for bg, fg in zip(blend_rgb, foreground))
                        for opacity in alphas
                    )
            for col, output_char, mixed in zip(columns, output_characters, mixed_colors):
                chars[row][col] = output_char
                foregrounds[row][col] = mixed if output_char != " " else None
                bolds[row][col] = bool(sum(mixed) > 128) if output_char != " " else False
                backgrounds[row][col] = mixed if output_char == " " else frame_background_rgb
    if current_kind == "trail":
        section_times["Trails"] += time.perf_counter() - segment_started
    elif current_kind == "ship":
        section_times["Alpha" if show_alpha else "Ships"] += time.perf_counter() - segment_started

    scene_ms = (time.perf_counter() - frame_started) * 1000.0
    stats = diagnostics or {}
    debug_text = ""
    ui_ms = 0.0
    ui_visible = config.info != "off" and width >= 12 and height > 0
    if ui_visible:
        ui_started = time.perf_counter()
        info_rgb = _info_text_color(frame_background_rgb if frame_background_rgb is not None else blend_rgb)
        if config.info == "detailed":
            labels = [f"shiptext ({__version__})", f"{width}x{height} ({width*height})",
                      f"FPS: {fps:.0f}", f"FPS 1% low: {stats.get('low_fps',fps):.0f}",
                      f"Frame time: {stats.get('frametime_ms',0.0):.2f} ms",
                      f"Ships count: {len(animation.ships)}",
                      f"Trails count: {len(animation.trails)}",
                      f"Ships destroyed: {stats.get('destroyed_10s',0)}/10s"]
            for row, label in enumerate(labels[:height]):
                clear_overlay_row(row, len(label[:width]), frame_background_rgb)
                for col, char in enumerate(label[:width]):
                    chars[row][col] = char
                    foregrounds[row][col] = info_rgb
                    bolds[row][col] = True

            simulation_children = [(name, value, [])
                                   for name, value in stats.get("simulation_profile", [])]
            depth_children = ([(name, value, []) for name, value in
                               getattr(animation, "last_visible_profile", [])]
                              if isinstance(animation, Animation) else [])
            # UI timing is self-referential on screen. Show the previous
            # completed UI render (like Draw); the copied report uses current times.
            previous_ui_ms = stats.get("ui_ms", 0.0)
            previous_mask_ms = stats.get("overlay_mask_ms", 0.0)
            render_children = [("UI", previous_ui_ms, [
                ("Masking overlay", previous_mask_ms, []),
            ])]
            if stars_ms is not None:
                render_children.append(("Stars", stars_ms, []))
            if section_times["Ships"] > 0:
                render_children.append(("Ships", section_times["Ships"] * 1000.0, []))
            if show_alpha and section_times["Alpha"] > 0:
                render_children.append(("Alpha shading / ships", section_times["Alpha"] * 1000.0, []))
            if trails_visible and (section_times["Trails"] > 0 or depth_children):
                trails_children = [(name, value, []) for name, value, _ in depth_children]
                trails_children.append(("Particle compositing", section_times["Trails"] * 1000.0, []))
                trails_ms = sum(value for _, value, _ in trails_children)
                render_children.append(("Trails pipeline", trails_ms, trails_children))
            tree = [
                ("Simulation", stats.get("simulation_ms", 0.0), simulation_children),
                ("Render", scene_ms + previous_ui_ms, render_children),
                ("Draw", stats.get("draw_ms", 0.0),
                 [(name, value, []) for name, value in stats.get("draw_profile", [])]),
            ]
            timing_lines = _timing_tree_lines(stats.get("frametime_ms", 0.0), config.fps, tree)
            graph_lines, graph_colors = _frametime_graph(stats.get("frame_times_ms", []), width, config.fps)
            flag_segments = [
                ("Shapes", show_shapes),
                ("Alpha", show_alpha),
                ("Fade", show_fade),
                ("Trails", show_trails),
                ("Color", show_color),
                ("Stars", show_stars),
            ]
            # Keep the graph at the bottom, with the compact flag legend directly
            # above it and timing details above the legend.
            fixed_lines = len(graph_lines) + 1
            timing_limit = max(0, height - len(labels) - fixed_lines)
            timing_lines = timing_lines[:timing_limit]
            graph_start = height - len(graph_lines)
            flag_row = graph_start - 1
            for index, line in enumerate(timing_lines):
                row = flag_row - len(timing_lines) + index
                if row < len(labels):
                    continue
                line_text, line_color = line
                clear_overlay_row(row, len(line_text[:width]))
                for col, char in enumerate(line_text[:width]):
                    chars[row][col] = char
                    foregrounds[row][col] = line_color
                    bolds[row][col] = True

            if flag_row >= len(labels) and flag_row < height:
                flag_width = min(width, sum(len(label) for label, _ in flag_segments) + len(flag_segments) - 1)
                clear_overlay_row(flag_row, flag_width)
                column = 0
                for index, (label, enabled) in enumerate(flag_segments):
                    foreground = (255, 255, 255) if enabled else (128, 128, 128)
                    background = (0, 128, 0) if enabled else (0, 0, 0)
                    for char in label:
                        if column >= width:
                            break
                        chars[flag_row][column] = char
                        foregrounds[flag_row][column] = foreground
                        bolds[flag_row][column] = enabled
                        backgrounds[flag_row][column] = background
                        if not enabled:
                            italic_cells.add((flag_row, column))
                        column += 1
                    if index < len(flag_segments) - 1 and column < width:
                        chars[flag_row][column] = " "
                        foregrounds[flag_row][column] = (128, 128, 128)
                        bolds[flag_row][column] = False
                        backgrounds[flag_row][column] = (0, 0, 0)
                        italic_cells.add((flag_row, column))
                        column += 1

            for index, line in enumerate(graph_lines):
                row = graph_start + index
                if row < len(labels) or row >= height:
                    continue
                clear_overlay_row(row, len(line[:width]))
                for col, char in enumerate(line[:width]):
                    color = graph_colors[index][col] if col < len(graph_colors[index]) else None
                    chars[row][col] = char
                    foregrounds[row][col] = color or (255,255,255)
                    bolds[row][col] = True

        else:
            label = f"FPS: {fps:.0f}, Ships: {len(animation.ships)}"
            clear_overlay_row(0, len(label[:width]), frame_background_rgb)
            for col,char in enumerate(label[:width]):
                chars[0][col] = char
                foregrounds[0][col] = info_rgb
                bolds[0][col] = True

        ui_ms = (time.perf_counter() - ui_started) * 1000.0
    render_ms = (time.perf_counter() - frame_started) * 1000.0

    if ui_visible and config.info == "detailed":
        render_children[0] = ("UI", ui_ms, [("Masking overlay", overlay_mask_ms, [])])
        tree[1] = ("Render", render_ms, render_children)
        timing_lines = _timing_tree_lines(stats.get("frametime_ms", 0.0), config.fps, tree)
        enabled_flags = [name for name, enabled in flag_segments if enabled]
        disabled_flags = [name for name, enabled in flag_segments if not enabled]
        frame_ms = stats.get("frametime_ms", 0.0)
        generated_at = datetime.now().astimezone()
        debug_lines = [
            "# Debug statistics info",
            "",
            f"Version: shiptext ({__version__})",
            f"Timestamp: {int(generated_at.timestamp())}",
            f"Date/time: {generated_at.isoformat(timespec='seconds')}",
            "",
            f"Resolution: {width}x{height} ({width * height})",
            "",
            f"FPS: {fps:.0f}",
            f"FPS 1% low: {stats.get('low_fps', fps):.0f}",
            f"Frame time: {frame_ms:.2f} ms",
            "",
            f"Ships count: {len(animation.ships)}",
            f"Trails count: {len(animation.trails)}",
            f"Ships destroyed: {stats.get('destroyed_10s', 0)}/10s",
            "",
            "Profiling:",
            *(line for line, _ in timing_lines),
            "",
            f"Enabled: {', '.join(enabled_flags) if enabled_flags else '<none>'}",
            f"Disabled: {', '.join(disabled_flags) if disabled_flags else '<none>'}",
        ]
        debug_text = "\n".join(debug_lines)

    draw_started=time.perf_counter()
    output=[term.clear] if clear_screen else []
    output_runs = 0

    # Italic is only used by a small number of overlay cells. Group columns
    # once per affected row so the hot path for ordinary rows does no set lookup.
    italic_columns_by_row: dict[int, set[int]] = {}
    for italic_row, italic_column in italic_cells:
        italic_columns_by_row.setdefault(italic_row, set()).add(italic_column)

    for row_index, row_chars in enumerate(chars):
        output.append(term.move_xy(origin_x, origin_y + row_index))
        row_text = "".join(row_chars)
        row_foregrounds = foregrounds[row_index]
        row_bolds = bolds[row_index]
        row_backgrounds = backgrounds[row_index]
        italic_columns = italic_columns_by_row.get(row_index)
        column = 0
        while column < width:
            output_runs += 1
            rgb = row_foregrounds[column]
            bold = row_bolds[column]
            bg_rgb = row_backgrounds[column]
            italic = italic_columns is not None and column in italic_columns
            end = column + 1
            while end < width:
                if (row_foregrounds[end] != rgb or row_bolds[end] != bold
                        or row_backgrounds[end] != bg_rgb):
                    break
                if italic_columns is not None and (end in italic_columns) != italic:
                    break
                end += 1
            output.append(term.normal)
            if rgb is not None: output.append(_color_sequence(term,rgb))
            if bg_rgb is not None and term.does_styling: output.append(term.on_color_rgb(*bg_rgb))
            if bold and term.does_styling: output.append(term.bold)
            if italic and term.does_styling: output.append(getattr(term, "italic", ""))
            output.append(row_text[column:end])
            if rgb is not None or bold or bg_rgb is not None: output.append(term.normal)
            column=end
    output_compose_ms = (time.perf_counter() - draw_started) * 1000.0
    join_started = time.perf_counter()
    output_text = "".join(output)
    output_join_ms = (time.perf_counter() - join_started) * 1000.0
    output_characters = len(output_text)
    output_bytes = len(output_text.encode("utf-8"))
    output_fragments = len(output)
    output_started = time.perf_counter()
    sys.stdout.write(output_text)
    sys.stdout.flush()
    output_ms = (time.perf_counter() - output_started) * 1000.0
    if debug_text:
        debug_text += ("\n\nTerminal output:\n"
                       f"Output fragments: {output_fragments}\n"
                       f"Style runs: {output_runs}\n"
                       f"Output characters: {output_characters}\n"
                       f"Output bytes (UTF-8): {output_bytes}\n"
                       f"Join time: {output_join_ms:.3f} ms")
    return {"Simulation":float(stats.get("simulation_ms",0.0)),
            **{name: value * 1000.0 for name, value in section_times.items()},
            "Render":render_ms,"Draw":output_compose_ms + output_join_ms + output_ms,
            "Draw composition":output_compose_ms + output_join_ms,"Terminal output":output_ms,
            **({"Stars": stars_ms} if stars_ms is not None else {}),
            "UI": ui_ms, "Masking overlay": overlay_mask_ms,
            "debug_text":debug_text if config.info == "detailed" else ""}


def _is_quit_key(key: str) -> bool:
    return key in ("q", "Q")



def _visual_flag_for_key(key: str) -> str | None:
    """Return the render flag toggled by a number-row or keypad key."""
    flags = {
        "1": "show_shapes", "KEY_KP_1": "show_shapes", "KP_1": "show_shapes",
        "2": "show_alpha", "KEY_KP_2": "show_alpha", "KP_2": "show_alpha",
        "3": "show_fade", "KEY_KP_3": "show_fade", "KP_3": "show_fade",
        "4": "show_trails", "KEY_KP_4": "show_trails", "KP_4": "show_trails",
        "5": "show_color", "KEY_KP_5": "show_color", "KP_5": "show_color",
        "6": "show_stars", "KEY_KP_6": "show_stars", "KP_6": "show_stars",
    }
    return flags.get(key)


def _is_info_key(key: str) -> bool:
    return key in ("i", "I")


def _is_restart_key(key: str) -> bool:
    return key in ("r", "R")


def _is_fill_key(key: str) -> bool:
    return key in ("f", "F")


def _is_pause_key(key: str) -> bool:
    return key == "\x11"


def _is_resume_key(key: str) -> bool:
    return key == "\x13"


def _is_pause_toggle_key(key: str) -> bool:
    return key in ("p", "P")


def _read_key(term: Terminal, block: bool) -> str:
    return "" if block else str(term.inkey(timeout=0, esc_delay=0))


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
    last_draw_ms = 0.0
    last_draw_profile = []
    last_ui_ms = last_overlay_mask_ms = 0.0
    last_debug_text = ""
    background_name = None
    background_rgb = None
    blend_background_rgb = (0, 0, 0)
    initial_width, initial_height = max(0, term.width), max(0, term.height)
    previous_terminal_size = (initial_width, initial_height)
    last_viewport = (0, 0, max(1, initial_width), max(1, initial_height))

    simulation_ms = 0.0
    frame_buffer = _FrameBuffer()
    with ControlServer(config.socket) as control:
        while not state["stop"]:
            key = _read_key(term, block)
            if screensaver and key:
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
                elif (visual_flag := _visual_flag_for_key(key)) is not None:
                    setattr(config, visual_flag, not getattr(config, visual_flag))
                    redraw_requested = True
                elif _is_info_key(key):
                    config.info = {"off": "simple", "simple": "detailed", "detailed": "off"}[config.info]
                    redraw_requested = True
                elif _is_copy_info_key(key) and config.info == "detailed":
                    if last_debug_text:
                        _write_debug_report(term, last_debug_text)
                        redraw_requested = True
                elif _is_restart_key(key):
                    previous_animation = animation
                    animation = Animation(config, *(ship_shapes or (None, None)), star_types=star_types)
                    if not config.stars_regenerate_on_reset:
                        animation.inherit_stars(previous_animation)
                    redraw_requested = True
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
            for request in control.poll():
                _dispatch(request, config, control, animation, state, width, height, terminal_width, terminal_height)
                if state["stop"]:
                    break
                if state.pop("redraw", False):
                    redraw_requested = True
                    # A following request in the same batch uses the updated viewport.
                    if isinstance(request, dict) and request.get("command") == "set":
                        origin_x, origin_y, width, height = _resolve_viewport(
                            config, terminal_width, terminal_height)
            if state["stop"]:
                control.finish()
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
                        simulation_started = time.perf_counter()
                        destroyed_ships = animation.update(dt, width, height)
                        simulation_ms = (time.perf_counter() - simulation_started) * 1000.0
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
                        "simulation_ms": simulation_ms if not state["paused"] else 0.0,
                        "simulation_profile": list(animation.last_update_profile) if not state["paused"] else [],
                        "draw_ms": last_draw_ms,
                        "draw_profile": last_draw_profile,
                        "ui_ms": last_ui_ms,
                        "overlay_mask_ms": last_overlay_mask_ms,
                        "low_fps": low_fps,
                        "frametime_ms": frame_elapsed * 1000.0,
                        "frame_times_ms": [sample * 1000.0 for sample in frame_times],
                        "destroyed_10s": len(destroyed_times),
                    }
                    animation._ensure_stars(width, height)
                    timings = _draw(term, animation, config, fps, width, height, background_rgb,
                                    blend_background_rgb, origin_x, origin_y, clear_screen, diagnostics,
                                    frame_buffer)
                    last_draw_ms = timings.get("Draw", last_draw_ms)
                    last_draw_profile = [("Compose terminal output", timings.get("Draw composition", 0.0)),
                                         ("Write and flush", timings.get("Terminal output", 0.0))]
                    last_ui_ms = timings.get("UI", 0.0)
                    last_overlay_mask_ms = timings.get("Masking overlay", 0.0)
                    last_debug_text = timings.get("debug_text", last_debug_text)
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
                with _disable_software_flow_control(sys.stdin.fileno()):
                    _run_loop(term, config, ship_shapes, star_types, ignore_runtime_exceptions, prefill)
    except _QuitRequested:
        pass
