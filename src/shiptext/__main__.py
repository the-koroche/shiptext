from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import tempfile

from shiptext import __version__
from shiptext.animation import load_art
from shiptext.config import Config, infer_lifetime_bounds, load_config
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
        return f"{help_text} (default: {display_default})" if display_default is not None else help_text


def _parse_direction(value: str) -> float | str:
    direction = value.lower()
    if direction in {"left", "right"}:
        return direction
    try:
        result = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError("direction must be left, right, or a number from 0 to 1") from None
    if not 0.0 <= result <= 1.0:
        raise argparse.ArgumentTypeError("numeric direction must be between 0 and 1")
    return result


def build_parser() -> argparse.ArgumentParser:
    defaults = Config()
    parser = argparse.ArgumentParser(
        prog="shiptext", description="Animated ASCII ships for your terminal.",
        formatter_class=ConfigDefaultsHelpFormatter,
    )

    def add_argument(*args, display_default=None, **kwargs):
        action = parser.add_argument(*args, **kwargs)
        action.display_default = display_default
        return action

    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-c", "--config", metavar="PATH", help="load settings from a TOML file")
    parser.add_argument("--art", metavar="PATH", help="load custom visual elements from a JSON file")
    add_argument("--stars", nargs="?", const="on", choices=("off", "on"), help="enable static background star generation (optionally on/off)", display_default="off")
    add_argument("--stars-color", help="star color: ANSI names, #RGB/#RRGGBB, rgb(R,G,B), ansi256(N)", display_default=defaults.stars_color)
    add_argument("--stars-density", type=float, help="fraction of terminal cells occupied by stars (0–1)", display_default=f"{defaults.stars_density:g}")
    add_argument("-t", "--trail", choices=("off", "trail"), help="trail effect: off or ship-shaped trail", display_default=defaults.trail)
    add_argument("-ta", "--trail-alpha", type=float, help="trail brightness multiplier (0–1)", display_default=f"{defaults.trail_alpha:g}")
    add_argument("-td", "--trail-attenuation", type=float, help="opacity reduction per second (0 = no fading; values above 1 fade faster)", display_default=f"{defaults.trail_attenuation:g}")
    add_argument("-x", help="left edge of the rendering area; supports arithmetic expressions", display_default="0")
    add_argument("-y", help="top edge of the rendering area; supports arithmetic expressions", display_default="0")
    add_argument("-W", "--width", help="rendering area width; supports viewport variables and arithmetic expressions", display_default="width")
    add_argument("-H", "--height", help="rendering area height; supports viewport variables and arithmetic expressions", display_default="height")
    add_argument("-f", "--fps", type=int, help="target frame rate (1–240)", display_default=str(defaults.fps))
    add_argument("-s", "--spawn-rate", dest="spawn_rate", type=float,
                 help="automatic ship spawn rate per second",
                 display_default=f"{defaults.spawn_rate:g}")
    add_argument("--spawn-interval", type=float, help="fixed batch spawn interval in seconds (0 = continuous)", display_default="0")
    add_argument("--spawn-interval-min", type=float, help="minimum batch interval in seconds", display_default="0")
    add_argument("--spawn-interval-max", type=float, help="maximum batch interval in seconds", display_default="0")
    add_argument("-l", "--lifetime", type=float, help="set lifetime range to VALUE-2 through VALUE+2",
                 display_default=f"{defaults.lifetime_min:g}–{defaults.lifetime_max:g} s")
    add_argument("-lm", "--lifetime-min", type=float, help="minimum ship lifetime in seconds",
                 display_default=f"{defaults.lifetime_min:g} s")
    add_argument("-lx", "--lifetime-max", type=float, help="maximum ship lifetime in seconds",
                 display_default=f"{defaults.lifetime_max:g} s")
    add_argument("-d", "--direction", type=_parse_direction, metavar="{left,right,0..1}",
                 help="rightward spawn probability; 0 = left, 1 = right, 0.5 = even mix",
                 display_default=str(defaults.direction))
    add_argument("-C", "--color", help="ship color: ANSI names, #RGB/#RRGGBB, rgb(R,G,B), ansi256(N), random, randombright",
                 display_default=defaults.color)
    add_argument("-bg", "--background-color", help="terminal background color", display_default=defaults.background_color)
    add_argument("-e", "--easing", type=str.lower, choices=("linear", "off", "quad", "cubic", "quart", "quint", "exponential", "exp", "sine", "sin", "circular", "circ", "back", "elastic", "bounce"),
                 help="movement interpolation curve", display_default=defaults.easing)
    add_argument("-et", "--easing-type", type=str.lower, choices=("in", "out", "inout", "in-out"),
                 help="curve direction", display_default=defaults.easing_type)
    add_argument("-fi", "--fade-in", type=float, help="fade distance at the starting edge (0–1)",
                 display_default=f"{defaults.fade_in:g}")
    add_argument("-fo", "--fade-out", type=float, help="fade distance at the destination edge (0–1)",
                 display_default=f"{defaults.fade_out:g}")
    add_argument("-ft", "--fade-type", type=str.lower, choices=("default", "random", "distance", "invdistance"),
                 help="fade behavior", display_default=defaults.fade_type)
    add_argument("-at", "--alpha-type", type=str.lower, choices=("distance", "random"), help="opacity behavior",
                 display_default=defaults.alpha_type)
    add_argument("-am", "--alpha-min", type=float, help="minimum ship opacity", display_default=f"{defaults.alpha_min:g}")
    add_argument("-ax", "--alpha-max", type=float, help="maximum ship opacity", display_default=f"{defaults.alpha_max:g}")
    parser.add_argument("-S", "--socket", metavar="PATH", help="Unix-domain JSON control socket")
    add_argument("-i", "--info", nargs="?", const="simple", choices=("off", "simple", "detailed"),
                 help="diagnostic overlay level", display_default=defaults.info)
    add_argument("--interactive", choices=("default", "screensaver", "block"),
                 help="application interaction mode", display_default=defaults.interactive)
    for name, description in (
        ("show-shapes", "render ship characters instead of solid blocks"),
        ("show-alpha", "apply individual alpha shading to ships and trails"),
        ("show-fade", "apply edge fading"),
        ("show-trails", "render trail particles"),
        ("show-color", "use configured ship and background colors"),
        ("show-stars", "render enabled static background stars"),
    ):
        field = name.replace("-", "_")
        add_argument(f"--{name}", nargs="?", const="on", choices=("on", "off"), default=None,
                     help=f"{description} (optionally on/off)", display_default="on" if getattr(defaults, field) else "off")
    add_argument("--prefill", action="store_true", help="fill the viewport with ships immediately at startup",
                 display_default="off")
    add_argument("--clear-on-resize", nargs="?", const="on", choices=("on", "off"), default=None,
                 help="clear the terminal when its dimensions change (optionally on/off)", display_default="off")
    add_argument("--ignore-runtime-exceptions", nargs="?", const="on", choices=("on", "off"), default=None,
                 help="keep rendering after recoverable runtime errors (optionally on/off)", display_default="off")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        config = load_config(args.config) if args.config else Config()
        if args.art is not None:
            config.art_path = Path(args.art).expanduser().resolve()
        art = load_art(config.art_path) if config.art_path is not None else None
        ship_shapes = art[:2] if art is not None else None
        star_types = art[2] if art is not None else None
        if args.lifetime is not None and (args.lifetime_min is not None or args.lifetime_max is not None):
            parser.error("--lifetime cannot be combined with --lifetime-min or --lifetime-max")
        if args.lifetime is not None:
            config.lifetime_min, config.lifetime_max = args.lifetime - 2.0, args.lifetime + 2.0
        else:
            bounds = {name: getattr(args, name) for name in ("lifetime_min", "lifetime_max")
                      if getattr(args, name) is not None}
            infer_lifetime_bounds(bounds)
            for name, value in bounds.items():
                setattr(config, name, value)

        if args.spawn_interval is not None:
            if args.spawn_interval_min is not None or args.spawn_interval_max is not None:
                parser.error("--spawn-interval cannot be combined with interval bounds")
            config.spawn_interval_min = config.spawn_interval_max = args.spawn_interval
        mapping = {
            "spawn_interval_min": "spawn_interval_min", "spawn_interval_max": "spawn_interval_max",
            "fps": "fps", "spawn_rate": "spawn_rate", "direction": "direction",
            "color": "color", "background_color": "background_color", "easing": "easing",
            "easing_type": "easing_type", "fade_in": "fade_in", "fade_out": "fade_out",
            "fade_type": "fade_type", "alpha_type": "alpha_type", "alpha_min": "alpha_min",
            "alpha_max": "alpha_max", "stars_color": "stars_color", "stars_density": "stars_density",
            "trail": "trail", "trail_alpha": "trail_alpha",
            "trail_attenuation": "trail_attenuation",
            "socket": "socket", "x": "x", "y": "y",
            "width": "width", "height": "height",
            "show_shapes": "show_shapes", "show_alpha": "show_alpha",
            "show_fade": "show_fade", "show_trails": "show_trails", "show_color": "show_color",
            "show_stars": "show_stars",
        }
        for arg_name, config_name in mapping.items():
            value = getattr(args, arg_name)
            if value is not None:
                setattr(config, config_name, value == "on" if config_name.startswith("show_") else value)
        if args.stars is not None:
            config.stars = args.stars == "on"
        if args.info is not None:
            config.info = args.info
        if args.interactive is not None:
            config.interactive = args.interactive
        if args.clear_on_resize is not None:
            config.clear_on_resize = args.clear_on_resize == "on"
        if config.interactive == "block" and not config.socket:
            config.socket = _default_socket_path()
        config.validate()
    except (OSError, ValueError) as error:
        parser.error(str(error))

    try:
        run(config, ship_shapes=ship_shapes, star_types=star_types, prefill=args.prefill,
            ignore_runtime_exceptions=args.ignore_runtime_exceptions == "on"
            if args.ignore_runtime_exceptions is not None else False)
    except (OSError, ValueError) as error:
        print(f"shiptext: runtime error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
