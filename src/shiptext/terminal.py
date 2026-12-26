from __future__ import annotations

import curses
import time

from shiptext.animation import Animation
from shiptext.config import Config
from shiptext.control import ControlServer


def _color_pair(stdscr, rgb: tuple[int, int, int], cache: dict) -> int:
    if not curses.has_colors():
        return 0
    if curses.COLORS >= 256:
        r, g, b = (round(component * 5 / 255) for component in rgb)
        foreground = 16 + 36 * r + 6 * g + b
    else:
        r, g, b = rgb
        foreground = (
            curses.COLOR_RED if r > 160 and g < 100 and b < 100 else
            curses.COLOR_GREEN if g > 160 and r < 130 else
            curses.COLOR_YELLOW if r > 160 and g > 130 else
            curses.COLOR_BLUE if b > 160 and r < 130 else
            curses.COLOR_MAGENTA if r > 140 and b > 140 else
            curses.COLOR_CYAN if g > 140 and b > 140 else
            curses.COLOR_WHITE
        )
    if foreground in cache:
        return cache[foreground]
    pair_id = len(cache) + 1
    if pair_id >= curses.COLOR_PAIRS:
        return 0
    try:
        curses.init_pair(pair_id, foreground, -1)
    except curses.error:
        curses.init_pair(pair_id, foreground, curses.COLOR_BLACK)
    cache[foreground] = pair_id
    return pair_id


def _draw(stdscr, animation: Animation, config: Config, color_cache: dict,
          fps: float, width: int, height: int) -> None:
    stdscr.erase()
    for ship, x in animation.visible_ships():
        if not 0 <= ship.y < height:
            continue
        rgb = ship.rendered_color(width, config)
        pair = _color_pair(stdscr, rgb, color_cache)
        attr = curses.color_pair(pair) if pair else curses.A_NORMAL
        for offset, char in enumerate(ship.shape):
            column = x + offset
            if 0 <= column < width:
                try:
                    stdscr.addch(ship.y, column, char, attr)
                except curses.error:
                    pass
    if config.info and width >= 12 and height:
        label = f"FPS {fps:3.0f}  Ships {len(animation.ships)}"
        try:
            stdscr.addnstr(0, 0, label, width - 1, curses.A_BOLD)
        except curses.error:
            pass
    stdscr.refresh()


def _handle_command(command: str, config: Config, control: ControlServer,
                    animation: Animation, paused: bool) -> tuple[bool, bool]:
    parts = command.strip().split()
    if not parts:
        control.send("ERR empty command")
        return paused, False
    action = parts[0].lower()
    if action in {"quit", "exit"}:
        control.send("OK quitting")
        return paused, True
    if action == "pause":
        control.send("OK paused")
        return True, False
    if action == "resume":
        control.send("OK resumed")
        return False, False
    if action == "help":
        control.send("OK commands: status | pause | resume | set <key> <value> | quit")
        return paused, False
    if action == "status":
        control.send(
            f"OK fps={config.fps} spawnrate={config.spawnrate:g} "
            f"lifetime={config.lifetime:g} lifetime-random={config.lifetime_random:g} "
            f"direction={config.direction} color={config.color} "
            f"brightness-type={config.brightness_type} "
            f"brightness-min={config.brightness_min:g} brightness-max={config.brightness_max:g} "
            f"fade-in={config.fade_in:g} fade-out={config.fade_out:g} "
            f"ships={len(animation.ships)} paused={'yes' if paused else 'no'} "
            f"info={'yes' if config.info else 'no'}"
        )
        return paused, False
    if action == "set":
        if len(parts) != 3:
            control.send("ERR usage: set <key> <value>")
        elif config.apply_setting(parts[1], parts[2]):
            control.send(f"OK {parts[1]}={parts[2]}")
        else:
            control.send(f"ERR invalid set {parts[1]} {parts[2]}")
        return paused, False
    control.send("ERR unknown command (try help)")
    return paused, False


def _main(stdscr, config: Config) -> None:
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    stdscr.nodelay(True)
    stdscr.keypad(True)
    if curses.has_colors():
        curses.start_color()
        try:
            curses.use_default_colors()
        except curses.error:
            pass

    animation = Animation(config)
    color_cache: dict[int, int] = {}
    previous = time.monotonic()
    fps_started = previous
    frames = 0
    fps = float(config.fps)
    paused = False

    with ControlServer(config.socket) as control:
        while True:
            key = stdscr.getch()
            if key in (ord("q"), ord("Q"), 27):
                break

            for command in control.poll():
                paused, should_quit = _handle_command(
                    command, config, control, animation, paused
                )
                if should_quit:
                    return

            now = time.monotonic()
            dt = min(now - previous, 0.1)
            previous = now
            height, width = stdscr.getmaxyx()
            if not paused:
                animation.update(dt, width, height)
                frames += 1
                if now - fps_started >= 1.0:
                    fps = frames / (now - fps_started)
                    frames = 0
                    fps_started = now
                _draw(stdscr, animation, config, color_cache, fps, width, height)
            else:
                time.sleep(0.04)

            delay = max(0.0, 1.0 / config.fps - (time.monotonic() - now))
            if not paused:
                time.sleep(delay)


def run(config: Config) -> None:
    curses.wrapper(_main, config)
