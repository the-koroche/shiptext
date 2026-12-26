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
            curses.COLOR_CYAN if g > 140 and b > 140 else curses.COLOR_WHITE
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


def _error(control: ControlServer, request_id, code: str, message: str) -> None:
    control.send_error(request_id, code, message)


def _dispatch(request: dict, config: Config, control: ControlServer,
              animation: Animation, state: dict, width: int, height: int) -> bool:
    request_id = request.get("request_id")
    if request_id is not None and (isinstance(request_id, bool) or not isinstance(request_id, (str, int))):
        _error(control, None, "INVALID_REQUEST_ID", "request_id must be a string, integer, or null")
        return False
    command = request.get("command")
    if not isinstance(command, str):
        _error(control, request_id, "INVALID_REQUEST", "command must be a string")
        return False
    try:
        if command == "status":
            control.send_response(request_id, "ok", {
                "paused": state["paused"], "ships": len(animation.ships),
                "settings": {key: value for key, value in config.__dict__.items() if key != "socket"},
                "socket": config.socket,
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
            candidate = config.with_settings(request.get("settings"))
            config.__dict__.update(candidate.__dict__)
            animation.config = config
            control.send_response(request_id, "ok", {"settings": request["settings"]})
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
            _error(control, request_id, "UNKNOWN_COMMAND", f"unknown command: {command}")
    except KeyError as error:
        _error(control, request_id, "NOT_FOUND", str(error).strip("'"))
    except (TypeError, ValueError) as error:
        _error(control, request_id, "INVALID_ARGUMENT", str(error))
    except Exception as error:
        _error(control, request_id, "INTERNAL_ERROR", str(error))
    return False


def _main(stdscr, config: Config, block: bool = False, screensaver: bool = False) -> None:
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    stdscr.nodelay(True)
    stdscr.keypad(True)
    if screensaver:
        try:
            curses.mousemask(curses.ALL_MOUSE_EVENTS | curses.REPORT_MOUSE_POSITION)
        except curses.error:
            pass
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
    state = {"paused": False, "stop": False}

    with ControlServer(config.socket) as control:
        while not state["stop"]:
            key = stdscr.getch()
            if screensaver and key != curses.ERR and key != curses.KEY_RESIZE:
                break
            if not block and not screensaver and key in (ord("q"), ord("Q")):
                break

            for request in control.poll():
                height, width = stdscr.getmaxyx()
                _dispatch(request, config, control, animation, state, width, height)
                if state["stop"]:
                    break

            now = time.monotonic()
            dt = min(now - previous, 0.1)
            previous = now
            height, width = stdscr.getmaxyx()
            if not state["paused"]:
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
            if not state["paused"]:
                time.sleep(delay)


def run(config: Config, block: bool = False, screensaver: bool = False) -> None:
    curses.wrapper(_main, config, block, screensaver)
