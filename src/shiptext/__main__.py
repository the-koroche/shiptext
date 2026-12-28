from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import tempfile

from shiptext import __version__
from shiptext.animation import load_ship_shapes
from shiptext.config import Config, load_config
from shiptext.terminal import run


def _default_socket_path() -> str:
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
    if runtime_dir:
        return str(Path(runtime_dir) / "shiptext.sock")
    uid = getattr(os, "getuid", lambda: 0)()
    return str(Path(tempfile.gettempdir()) / f"shiptext-{uid}.sock")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="shiptext", description="Animated ASCII ships for your terminal.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-c", "--config", metavar="PATH", help="load settings from a TOML file")
    parser.add_argument("-sf", "--ships-file", metavar="PATH", help="load custom left/right ship shapes from a JSON file")
    parser.add_argument("-f", "--fps", type=int)
    parser.add_argument("-s", "--spawnrate", type=float)
    parser.add_argument("-l", "--lifetime", type=float, help="set lifetime range to VALUE-2 through VALUE+2")
    parser.add_argument("-lm", "--lifetime-min", type=float, help="minimum ship lifetime in seconds")
    parser.add_argument("-lx", "--lifetime-max", type=float, help="maximum ship lifetime in seconds")
    parser.add_argument("-d", "--direction", choices=("left", "right", "both"))
    parser.add_argument("-C", "--color", help="ship color: white, red, green, cyan, random")
    parser.add_argument("-bg", "--background-color", help="terminal background color: same choices as --color, or default")
    parser.add_argument("-e", "--easing", choices=("linear", "quad", "cubic", "exponential", "exp", "sine", "sin"))
    parser.add_argument("-et", "--easing-type", choices=("in", "out", "inout", "in-out"))
    parser.add_argument("-fi", "--fade-in", type=float)
    parser.add_argument("-fo", "--fade-out", type=float)
    parser.add_argument("-at", "--alpha-type", choices=("distance", "random"))
    parser.add_argument("-am", "--alpha-min", type=float)
    parser.add_argument("-ax", "--alpha-max", type=float)
    parser.add_argument("-S", "--socket", metavar="PATH", help="Unix-domain JSON control socket")
    parser.add_argument("-i", "--info", action="store_true", default=None, help="show FPS and ship count")
    parser.add_argument("--block", action="store_true", help="ignore keyboard quit; control through the JSON socket")
    parser.add_argument("--screensaver", action="store_true", help="quit on keyboard input")
    parser.add_argument("--depth", action="store_true", help="start in depth-texture rendering mode")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.block and args.screensaver:
        parser.error("--block and --screensaver cannot be used together")

    try:
        ship_shapes = load_ship_shapes(args.ships_file) if args.ships_file else None
        config = load_config(args.config) if args.config else Config()
        if args.lifetime is not None and (args.lifetime_min is not None or args.lifetime_max is not None):
            parser.error("--lifetime cannot be combined with --lifetime-min or --lifetime-max")
        if args.lifetime is not None:
            config.lifetime_min = args.lifetime - 2.0
            config.lifetime_max = args.lifetime + 2.0
        elif args.lifetime_min is not None and args.lifetime_max is None:
            config.lifetime_min = args.lifetime_min
            config.lifetime_max = args.lifetime_min + 2.0
        elif args.lifetime_max is not None and args.lifetime_min is None:
            config.lifetime_min = args.lifetime_max - 2.0
            config.lifetime_max = args.lifetime_max
        elif args.lifetime_min is not None and args.lifetime_max is not None:
            config.lifetime_min = args.lifetime_min
            config.lifetime_max = args.lifetime_max

        mapping = {
            "fps": "fps", "spawnrate": "spawnrate", "direction": "direction",
            "color": "color", "background_color": "background_color", "easing": "easing", "easing_type": "easing_type",
            "fade_in": "fade_in", "fade_out": "fade_out",
            "alpha_type": "alpha_type", "alpha_min": "alpha_min",
            "alpha_max": "alpha_max", "socket": "socket",
        }
        for arg_name, config_name in mapping.items():
            value = getattr(args, arg_name)
            if value is not None:
                setattr(config, config_name, value)
        if args.info is not None:
            config.info = args.info
        if args.block and not config.socket:
            config.socket = _default_socket_path()
        config.validate()
    except (OSError, ValueError) as error:
        parser.error(str(error))

    try:
        run(config, block=args.block, screensaver=args.screensaver, ship_shapes=ship_shapes, depth=args.depth)
    except OSError as error:
        print(f"shiptext: runtime error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
