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


class ConfigDefaultsHelpFormatter(argparse.HelpFormatter):
    def _get_help_string(self, action: argparse.Action) -> str:
        help_text = super()._get_help_string(action)
        display_default = getattr(action, "display_default", None)
        if display_default is not None:
            return f"{help_text} (default: {display_default})"
        return help_text



def _parse_direction(value: str) -> float | str:
    direction = value.lower()
    if direction in {"left", "right"}:
        return direction
    try:
        result = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            "direction must be left, right, or a number from 0 to 1"
        ) from None
    if not 0.0 <= result <= 1.0:
        raise argparse.ArgumentTypeError(
            "numeric direction must be between 0 and 1"
        )
    return result

def build_parser() -> argparse.ArgumentParser:
    defaults = Config()
    parser = argparse.ArgumentParser(
        prog="shiptext",
        description="Animated ASCII ships for your terminal.",
        formatter_class=ConfigDefaultsHelpFormatter,
    )

    def add_argument(*args, display_default=None, **kwargs):
        action = parser.add_argument(*args, **kwargs)
        action.display_default = display_default
        return action
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-c", "--config", metavar="PATH", help="load settings from a TOML file")
    parser.add_argument("-sf", "--ships-file", metavar="PATH", help="load custom left/right ship shapes from a JSON file")
    add_argument("-x", help="left edge of the rendering area; supports arithmetic expressions", display_default="0")
    add_argument("-y", help="top edge of the rendering area; supports arithmetic expressions", display_default="0")
    add_argument("-W", "--width", help="rendering area width; supports viewport variables and arithmetic expressions", display_default="width")
    add_argument("-H", "--height", help="rendering area height; supports viewport variables and arithmetic expressions", display_default="height")
    add_argument("-f", "--fps", type=int, display_default=str(defaults.fps))
    add_argument("-s", "--spawnrate", type=float, display_default=f"{defaults.spawnrate:g}")
    add_argument("-l", "--lifetime", type=float, help="set lifetime range to VALUE-2 through VALUE+2", display_default=f"{defaults.lifetime_min:g}–{defaults.lifetime_max:g} s")
    add_argument("-lm", "--lifetime-min", type=float, help="minimum ship lifetime in seconds", display_default=f"{defaults.lifetime_min:g} s")
    add_argument("-lx", "--lifetime-max", type=float, help="maximum ship lifetime in seconds", display_default=f"{defaults.lifetime_max:g} s")
    add_argument(
        "-d", "--direction", type=_parse_direction, metavar="{left,right,0..1}",
        help="rightward spawn probability; 0 = left, 1 = right, 0.5 = even mix (left/right also accepted)",
        display_default=str(defaults.direction),
    )
    add_argument("-C", "--color", help="ship color: ANSI names, #RGB/#RRGGBB, rgb(R,G,B), ansi256(N), random", display_default=defaults.color)
    add_argument("-bg", "--background-color", help="terminal background: same formats as --color, or default", display_default=defaults.background_color)
    add_argument("-e", "--easing", choices=("linear", "quad", "cubic", "exponential", "exp", "sine", "sin"), help="movement interpolation curve; controls how ships accelerate and decelerate", display_default=defaults.easing)
    add_argument("-et", "--easing-type", choices=("in", "out", "inout", "in-out"), help="curve direction: in accelerates, out decelerates, inout combines both", display_default=defaults.easing_type)
    add_argument("-fi", "--fade-in", type=float, help="fade ships in near their starting edge (fraction of terminal width, 0–1)", display_default=f"{defaults.fade_in:g}")
    add_argument("-fo", "--fade-out", type=float, help="fade ships out near their destination edge (fraction of terminal width, 0–1)", display_default=f"{defaults.fade_out:g}")
    add_argument("-ft", "--fade-type", choices=("default", "random", "distance", "invdistance"), help="fade behavior: screen-edge position, per-ship random values, or normal/inverted ship depth", display_default=defaults.fade_type)
    add_argument("-at", "--alpha-type", choices=("distance", "random"), help="derive alpha from ship lifetime or choose it randomly", display_default=defaults.alpha_type)
    add_argument("-am", "--alpha-min", type=float, help="minimum ship opacity (0 = transparent, 1 = opaque)", display_default=f"{defaults.alpha_min:g}")
    add_argument("-ax", "--alpha-max", type=float, help="maximum ship opacity (0 = transparent, 1 = opaque)", display_default=f"{defaults.alpha_max:g}")
    parser.add_argument("-S", "--socket", metavar="PATH", help="Unix-domain JSON control socket")
    add_argument("-i", "--info", action="store_true", default=None, help="show FPS and ship count", display_default="off")
    add_argument("--prefill", action="store_true", help="fill the viewport with ships immediately at startup", display_default="off")
    add_argument("--clear-on-resize", nargs="?", const="on", choices=("on", "off"), default=None,
                 help="clear the terminal when its dimensions change (optionally on/off)",
                 display_default="off")
    add_argument("--block", action="store_true", help="ignore keyboard quit; control through the JSON socket", display_default="off")
    add_argument("--screensaver", action="store_true", help="quit on keyboard input", display_default="off")
    add_argument("--depth", action="store_true", help="start in depth-texture rendering mode", display_default="off")
    add_argument("--ignore-runtime-exceptions", nargs="?", const="on", choices=("on", "off"), default=None,
                 help="keep rendering after recoverable runtime errors (optionally on/off)",
                 display_default="off")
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
            "fade_in": "fade_in", "fade_out": "fade_out", "fade_type": "fade_type",
            "alpha_type": "alpha_type", "alpha_min": "alpha_min",
            "alpha_max": "alpha_max", "socket": "socket",
            "x": "x", "y": "y", "width": "width", "height": "height",
        }
        for arg_name, config_name in mapping.items():
            value = getattr(args, arg_name)
            if value is not None:
                setattr(config, config_name, value)
        if args.info is not None:
            config.info = args.info
        if args.clear_on_resize is not None:
            config.clear_on_resize = args.clear_on_resize == "on"
        if args.block and not config.socket:
            config.socket = _default_socket_path()
        config.validate()
    except (OSError, ValueError) as error:
        parser.error(str(error))

    try:
        run(config, block=args.block, screensaver=args.screensaver, ship_shapes=ship_shapes,
            depth=args.depth, prefill=args.prefill,
            ignore_runtime_exceptions=(
                args.ignore_runtime_exceptions == "on"
                if args.ignore_runtime_exceptions is not None
                else False
            ))
    except (OSError, ValueError) as error:
        print(f"shiptext: runtime error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
