from __future__ import annotations

import curses
import time

from shiptext.animation import Animation
from shiptext.config import Config


def _color_pair(stdscr, rgb: tuple[int, int, int], cache: dict) -> int:
    if not curses.has_colors():
        return 0
    if rgb in cache:
        return cache[rgb]
    pair_id = len(cache) + 1
    if pair_id >= curses.COLOR_PAIRS:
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
    try:
        curses.init_pair(pair_id, foreground, -1)
    except curses.error:
        curses.init_pair(pair_id, foreground, curses.COLOR_BLACK)
    cache[rgb] = pair_id
    return pair_id


def _draw(stdscr, animation: Animation, config: Config, color_cache: dict,
          fps: float, width: int, height: int) -> None:
    stdscr.erase()
    for ship, x in animation.visible_ships():
        if not 0 <= ship.y < height:
            continue
        pair = _color_pair(stdscr, ship.color, color_cache)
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
    color_cache: dict[tuple[int, int, int], int] = {}
    previous = time.monotonic()
    fps_started = previous
    frames = 0
    fps = float(config.fps)

    while True:
        key = stdscr.getch()
        if key in (ord("q"), ord("Q"), 27):
            break

        now = time.monotonic()
        dt = now - previous
        previous = now
        height, width = stdscr.getmaxyx()
        animation.update(dt, width, height)
        frames += 1
        if now - fps_started >= 1.0:
            fps = frames / (now - fps_started)
            frames = 0
            fps_started = now

        _draw(stdscr, animation, config, color_cache, fps, width, height)
        delay = max(0.0, 1.0 / config.fps - (time.monotonic() - now))
        time.sleep(delay)


def run(config: Config) -> None:
    curses.wrapper(_main, config)
