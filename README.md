# shiptext

Animated ASCII ships for your terminal.

## Requirements

- Python 3.11 or newer
- [Blessed](https://pypi.org/project/blessed/) for terminal capabilities, colors, positioning, and keyboard input

Blessed supports Linux, macOS, and Windows terminals. Unix-domain JSON control sockets are available on platforms that provide `AF_UNIX`.

## Install

```bash
python -m pip install -e .
shiptext
```

Run it as a module with `python -m shiptext`.

## Startup options

```text
shiptext --help
shiptext -f 30 -s 5 -d 0.5 -C brightcyan
shiptext -C "#7B2CFF" -bg "#101018"
shiptext -C "rgb(123,44,255)"
shiptext -C "ansi256(123)"
shiptext -sf ships.json -bg default -l 4
shiptext --background-color cyan
shiptext --lifetime-min 2 --lifetime-max 5
shiptext --lifetime 4
shiptext --ships-file ships.json
shiptext --easing cubic --easing-type inout
shiptext --fade-in 0.15 --fade-out 0.15
shiptext --fade-type distance
shiptext --fade-type invdistance
shiptext --alpha-type distance --alpha-min 0.2 --alpha-max 1.0
shiptext -S /tmp/shiptext.sock
shiptext --interactive block
shiptext --interactive screensaver
shiptext --info
shiptext --prefill
shiptext --ignore-runtime-exceptions
shiptext --ignore-runtime-exceptions off
shiptext --clear-on-resize
shiptext --clear-on-resize off
shiptext -x 10 -y 5 -W "width-10" -H "height-10"
```

Short aliases are available: `-sf` (`--ships-file`), `-f` (`--fps`), `-s` (`--spawn-rate`), `-l` (`--lifetime`), `-d` (`--direction`), `-C` (`--color`), `-bg` (`--background-color`), and `-ft` (`--fade-type`). The socket option uses `-S` (`--socket`).

## Terminal resize

When the terminal width increases, existing ships shift proportionally deeper in Depth mode. Existing right-moving ships also continue toward the new right edge at their current speed instead of stopping at the previous edge. New ships retain their normal depth. This is enabled by default; set `simulation.continue_after_resize = false` in TOML to disable both behaviors. The option is TOML-only and cannot be changed through the runtime control socket.

Use `--clear-on-resize [on|off]` to control whether the terminal is cleared whenever its dimensions change. Omitting the value means `on`; the default is `off`. The setting is also available as `clear_on_resize = true` in TOML or `render.clear_on_resize: true` through the JSON control socket `set` command. The screen is cleared only when a resize is detected, not on every frame.

## Render viewport

Use `-x` and `-y` to position the top-left corner of the rendering area, and `-W` / `--width` and `-H` / `--height` to set its dimensions. Values are measured in terminal character cells. Defaults are `x = 0`, `y = 0`, `width = width`, and `height = height`, so the default viewport fills the terminal.

Each value accepts a number or an arithmetic expression. Expressions support `+`, `-`, `*`, `/`, `//`, and `%`, parentheses, and unary signs. Results are converted to whole character cells. Expressions are re-evaluated every frame, so they adapt when the terminal is resized.

Available variables:

- `rwidth` and `rheight`: actual full terminal dimensions.
- `x` and `y`: resolved viewport origin.
- `width`: available width after applying `x`, equal to `rwidth - x`.
- `height`: available height after applying `y`, equal to `rheight - y`.

The `x` and `y` expressions are resolved first, using the full terminal dimensions (`width`/`height` and `rwidth`/`rheight` are equivalent at that stage). The `width` and `height` expressions are then evaluated with all six variables available.

Examples:

```bash
shiptext -x 10 -y 5 -W "width-10" -H "height-10"
shiptext -x 5 -y 5 -W "width-10" -H "rheight-y"
shiptext -x "rwidth/4" -y "rheight/4" -W "width/2" -H "height/2"
```

The same settings can be used in the `[render]` TOML namespace.

They can also be changed atomically through the JSON control socket using the `set` command, for example `{"command":"set","settings":{"render.x":"rwidth/4","render.y":"rheight/4","render.width":"width/2","render.height":"height/2"}}`. Expressions are evaluated safely; arbitrary Python code is not executed. Invalid formula syntax is always rejected. Invalid runtime dimensions are rejected as runtime errors.

Use `--ignore-runtime-exceptions [on|off]` to control whether rendering continues after recoverable runtime errors, such as a formula resolving to a zero or negative viewport dimension after a terminal resize. Omitting the value means `on`; the default is `off`. The last valid viewport is retained until the expressions produce a valid geometry again. Invalid JSON `set` parameters are rejected without applying a partial update; the animation continues running.

The `--direction` option controls the probability that each automatically spawned ship moves right. Use a number from `0` to `1`: `0` means only left, `1` means only right, and `0.5` gives an even mix. For example, `0.2` means 20% right and 80% left. The strings `left` and `right` are also accepted as shortcuts for `0` and `1`. With custom ship shapes configured for only one direction, ships always use the available direction. The default is `1` (right).

Use `--ships-file PATH` to load custom ship shapes from a JSON file. The file must contain `left` and `right` arrays of strings (at least one array must be non-empty); each string may contain `\n` escapes for multi-line shapes. When omitted, the built-in shapes are used. See [Custom ship shapes](#custom-ship-shapes) below.

Use `--prefill` to start with the viewport immediately populated by ships at different points in their lifetimes. Press `F` to reset the world and fill it again instantly. Ships keep moving and aging normally after the fill. The `r` restart shortcut still starts with an empty scene.

Use `--background-color` to set the terminal background using the same color formats as `--color`; `default` preserves the terminal background. The setting is also available as `visual.background_color` in TOML and through the runtime control socket. Press `1`–`4` (number row or numpad) to select a render mode; `D` still toggles between Default and Depth. Press `Q` to quit, `I` to toggle the info overlay, and `R` to restart the world (clear ships and restart the simulation). `--interactive block` disables all keyboard controls and requires the JSON control socket; if no socket path is configured, shiptext creates one in `$XDG_RUNTIME_DIR/shiptext.sock` (or a per-user path in the system temporary directory). `--interactive screensaver` exits on keyboard input. The two modes cannot be combined. Press `D` at any time to toggle depth-texture mode.

Color values support the basic and bright ANSI names (`black`, `red`, `brightcyan`, `brightwhite`, etc.), `#RGB` / `#RRGGBB` hexadecimal strings, `rgb(R,G,B)` strings, and indexed ANSI colors written as `ansi256(N)` or `color256(N)` (where N is 0–255). `random` chooses a random RGB color, while `randombright` chooses from the bright ANSI palette. The same formats work for `--background-color`, TOML settings, runtime settings, and per-ship colors in the JSON control socket. Colors are normalized to RGB internally, so fading and background compositing work consistently across all formats.

## Render modes

Use `--visual-mode` to choose the initial render mode. Press `1`–`6` at runtime to switch between Normal, No Shape, Depth, No Depth, Color, and Fade; both the top number row and the numeric keypad (with Num Lock enabled) are supported. `D` toggles between Normal and Depth. The info overlay remains available in every mode.

- `default`: render ship characters using their configured colors, alpha, and edge fading.
- `depth`: render each ship as a grayscale block matching its shape dimensions. The grayscale value is based on lifetime: `lifetime_min` is white (closest), `lifetime_max` is black (farthest), with linear interpolation between them. Lifetimes outside the configured range are clamped. This mode ignores alpha and edge fading.
- `color`: render each occupied ship cell as a solid block using the ship’s rendered color. Ship glyphs are hidden; color, alpha, and edge fading remain visible.
- `fade`: render a full-viewport color field. Horizontal fade-in is applied at the left edge, fade-out at the right edge, and vertical intensity represents depth (brightest at the top, darkest at the bottom). The configured ship color is used; randomized color settings use white as a stable diagnostic color.

## Custom ship shapes

Create a JSON file with separate arrays for ships moving left and right:

```json
{
  "left": ["<==", "<==\n<==/"],
  "right": ["==>", "\\==>\n/==>"]
}
```

Pass it at startup with `shiptext --ships-file ships.json`. Newlines are preserved and each line is drawn on a consecutive terminal row. Ships move horizontally as a single object; their horizontal bounds use the longest line, and their vertical bounds use the number of lines. At least one array must contain a shape; the other may be empty.

## Terminal backend

Blessed provides terminal capability detection, 24-bit RGB color sequences, cursor positioning, keyboard input, alternate-screen handling, cursor visibility, and terminal mode restoration. The animation model and frame buffer remain independent of Blessed; shiptext builds each frame and uses Blessed to emit terminal capabilities.

## Lifetime and easing

Ships move between a start and target position over their lifetime. Each ship receives its own random lifetime in the configured range `lifetime_min` to `lifetime_max`. Use `--lifetime-min` (`-lm`) and `--lifetime-max` (`-lx`) to set the bounds. If only one bound is provided, the other is inferred with a two-second difference; defaults are 2 and 5 seconds. The legacy `--lifetime VALUE` sets the range to `VALUE-2` through `VALUE+2` and cannot be combined with either bound. Negative or zero lifetimes are rejected; if the minimum exceeds the maximum, the minimum is clamped down to the maximum. Available curves are `linear`, `quad`, `cubic`, `exponential`, and `sine`; types are `in`, `out`, and `inout`. The default is `cubic` with `inout`.

## Fading and alpha

`fade_in` and `fade_out` control fading at the drawing region edges. Values are fractions of the region width: `0.15` means 15%. Use `--fade-type` (`-ft`) to choose how each ship receives its fade distances:

- `default` (the default) keeps the existing behavior: every ship uses the configured values, and fading depends on its horizontal position relative to the screen edges.
- `random` independently chooses each ship's fade-in and fade-out factors between 0 and 1 when it is created. Each factor is retained for that ship, so the values do not flicker between frames.
- `distance` scales both configured fade values by the ship's depth factor. The factor follows the same lifetime-based depth mapping as depth mode: shorter-lifetime ships are nearer and retain more fading; longer-lifetime ships are farther and receive less fading.
- `invdistance` reverses that relationship: shorter-lifetime ships are nearer and receive less fading; longer-lifetime ships are farther and retain more fading.

Alpha can be derived from randomized lifetime (`distance`) or selected randomly (`random`). Faded ship colors are composited against the configured background; with `background_color = "default"`, shiptext queries the terminal background and falls back to black if the terminal does not report it.

## JSON control socket

The Unix-domain socket uses newline-delimited JSON (one JSON object per line). A connection can carry multiple requests. The server handles one connected client at a time; after it disconnects, another client can connect. Every request receives one JSON response.

Example request:

```json
{"request_id":"r1","command":"spawn","ship":{"x":12,"y":4,"shape":"<==>","direction":"right","lifetime":5,"color":[80,180,255],"alpha":0.8,"easing":"sine","easing_type":"inout","target_x":100}}
```

Example response:

```json
{"request_id":"r1","status":"ok","data":{"ship":{"id":"ship-1"}}}
```

Errors use `status: "error"` and include an `error.code` and an `error.message`. Supported commands:

- `{"command":"status"}`
- `{"command":"pause"}` / `{"command":"resume"}`
- `{"command":"stop"}`
- `{"command":"set","settings":{"simulation.spawn_rate":0,"visual.fade_in":0.2}}`
- `{"command":"spawn","ship":{"x":10,"y":3,"direction":"right"}}`
- `{"command":"spawn_many","ships":[{"x":0,"y":1},{"x":20,"y":4}]}`
- `{"command":"get_ship","id":"ship-1"}`
- `{"command":"update_ship","id":"ship-1","changes":{"x":25,"alpha":0.5}}`
- `{"command":"remove","id":"ship-1"}`
- `{"command":"clear"}`
- `{"command":"help"}`

A ship definition supports `x`, `y`, `shape`, `direction`, `lifetime`, `color` (a named color, hex/RGB string, ANSI 256 value, or RGB array), `alpha`, `easing`, `easing_type`, and `target_x`. Coordinates may be outside the visible terminal area. A ship moves from its initial `x` to `target_x` over its lifetime; the default target is the opposite edge. `spawn_many` validates the complete batch before adding any ships.

Runtime `set` changes global settings atomically. It does not retroactively alter existing ships' individual movement or appearance parameters. The socket path is restart-only. Messages are limited to 64 KiB and each `spawn_many` batch to 256 ships. There is no global limit on active ships: automatic and manual spawning can grow the active list dynamically, subject only to available system resources. A zero spawn rate disables automatic spawning but does not prevent manual spawning.

## TOML configuration

TOML is used only for startup configuration:

```toml
[simulation]
spawn_rate = 10.0
lifetime_min = 2.0
lifetime_max = 5.0
direction = 0.5
easing = "cubic"
easing_type = "inout"
continue_after_resize = true

[visual]
color = "randombright"
background_color = "default"
ships_path = "./ships.json"
fade_in = 0.15
fade_out = 0.15
fade_type = "default"
alpha_type = "distance"
alpha_min = 0.2
alpha_max = 1.0

[render]
fps = 60
clear_on_resize = true
x = 0
y = 0
width = "width"
height = "height"
visual_mode = "normal"

[runtime]
socket = "/tmp/shiptext.sock"
info = "simple"
interactive = "default"
```

Load it with `shiptext --config config.toml`.

## AI Assistance

This project was developed with assistance from AI tools. All design decisions, implementation direction, code review, and final changes were overseen by the project maintainer.

## License

shiptext is licensed under the [MIT License](LICENSE).
