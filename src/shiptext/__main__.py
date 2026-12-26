from __future__ import annotations

import argparse
import curses
import sys

from shiptext import __version__
from shiptext.config import Config, load_config
from shiptext.terminal import run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shiptext",
        description="Animated ASCII ships for your terminal.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-c", "--config", metavar="PATH", help="load settings from a TOML file")
    parser.add_argument("--fps", type=int, help="target frames per second")
    parser.add_argument("--spawnrate", type=float, help="ships spawned per second")
    parser.add_argument("--lifetime", type=float, help="base ship lifetime in seconds")
    parser.add_argument("--lifetime-random", type=float, help="random lifetime variation in seconds")
    parser.add_argument("--direction", choices=("left", "right", "both"))
    parser.add_argument("--color", help="ship color: white, red, green, cyan, random")
    parser.add_argument(
        "-e", "--easing",
        choices=("linear", "quad", "cubic", "exponential", "exp", "sine", "sin"),
        help="movement easing curve",
    )
    parser.add_argument(
        "-et", "--easing-type",
        choices=("in", "out", "inout", "in-out"),
        help="easing direction (ignored by linear)",
    )
    parser.add_argument("-fi", "--fade-in", type=float, help="fade at the entry edge (0..1 of region width)")
    parser.add_argument("-fo", "--fade-out", type=float, help="fade at the exit edge (0..1 of region width)")
    parser.add_argument("-bt", "--brightness-type", choices=("distance", "random"))
    parser.add_argument("-bm", "--brightness-min", type=float, help="minimum brightness multiplier (0..1)")
    parser.add_argument("-bx", "--brightness-max", type=float, help="maximum brightness multiplier (0..1)")
    parser.add_argument("-s", "--socket", metavar="PATH", help="Unix-domain socket for runtime control")
    parser.add_argument("-i", "--info", action="store_true", default=None, help="show FPS and ship count")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        config = load_config(args.config) if args.config else Config()
        mapping = {
            "fps": "fps", "spawnrate": "spawnrate", "lifetime": "lifetime",
            "lifetime_random": "lifetime_random", "direction": "direction",
            "color": "color", "easing": "easing", "easing_type": "easing_type",
            "fade_in": "fade_in", "fade_out": "fade_out",
            "brightness_type": "brightness_type", "brightness_min": "brightness_min",
            "brightness_max": "brightness_max", "socket": "socket",
        }
        for arg_name, config_name in mapping.items():
            value = getattr(args, arg_name)
            if value is not None:
                setattr(config, config_name, value)
        if args.info is not None:
            config.info = args.info
        config.validate()
    except (OSError, ValueError) as error:
        parser.error(str(error))

    try:
        run(config)
    except (curses.error, OSError) as error:
        print(f"shiptext: runtime error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
