<p align="center">
  <img src="docs/images/readme-banner.png" alt="shiptext terminal simulation banner" width="100%">
</p>

# shiptext

<p align="center">
  <img src="docs/images/under-development.svg" alt="Under development" width="300">
</p>

**Animated ASCII ships for your terminal.**

shiptext fills your terminal with small ships that drift across the screen. Tune their speed, lifetime, direction, colors, opacity, and fading—or combine six independent render flags while the animation is running.

- Trail options: `-t` (`--trail`), `-ta` (`--trail-alpha`), `-td` (`--trail-attenuation`).
- Adjustable spawn rate, lifetime range, direction, and 11 movement easing curves: `linear` (`off`), `sine` (`sin`), `quad`, `cubic`, `quart`, `quint`, `exponential` (`exp`), `circular` (`circ`), `back`, `elastic`, and `bounce`. Modes: `in`, `out`, `inout` (`in-out`).
- ANSI, RGB, hexadecimal, and randomized colors.
- Distance-based or random opacity and configurable edge fading.
- Six independent render flags, switchable at runtime.
- Custom ship shapes and weighted star symbols loaded from JSON.
- Optional static background stars with configurable density and color.
- Ship-shaped trail particles with independent brightness and fade controls.
- TOML startup configuration and an optional JSON control socket.

## Requirements

- Python 3.11 or newer
- [Blessed](https://pypi.org/project/blessed/) 1.26.0 or newer
- [NumPy](https://pypi.org/project/numpy/) 2.0.0 or newer

Blessed provides terminal colors, cursor positioning, and keyboard input; NumPy accelerates rendering. Both are installed automatically. shiptext works with Linux, macOS, and Windows terminals. The JSON control socket uses Unix-domain sockets and is available on platforms that support `AF_UNIX`.

## Installation

Clone the repository and install shiptext in editable mode:

```bash
git clone --depth 1 https://github.com/the-koroche/shiptext.git
cd shiptext

python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

On Windows, use PowerShell:

```powershell
git clone --depth 1 https://github.com/the-koroche/shiptext.git
cd shiptext

py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

Then start shiptext:

```bash
shiptext
```

You can also run it without relying on the console script:

```bash
python -m shiptext
```

## Quick start

Start with the defaults, then try a preset that changes the animation's character.

### 1. A calm stream

A small number of ships, longer lifetimes, and a cool color:

```bash
shiptext --spawn-rate 3 --lifetime-min 4 --lifetime-max 8 --direction 0.5 --color brightcyan --stars on
```

### 2. A busier scene

More ships, a wider range of lifetimes, and a randomized bright palette:

```bash
shiptext --spawn-rate 25 --lifetime-min 2 --lifetime-max 6 --direction 0.5 --color randombright --fade-in 0.2 --fade-out 0.2
```

### 3. Dense, left-moving depth effect

A more elaborate preset combining a high spawn rate, varied lifetimes, depth-based opacity, inverse distance fading, and a 90 FPS target:

```bash
shiptext --spawn-rate 200 --lifetime-min 1.5 --lifetime-max 30 --alpha-type distance --alpha-min 0 --alpha-max 1 --color brightred --fade-in 0.5 --fade-out 0 --fade-type invdistance --easing linear --easing-type in --fps 90 --direction left
```

Here, ships spawn at a rate of 200 per second and move left. Their lifetimes vary from 1.5 to 30 seconds; opacity is mapped across that lifetime range. The inverse-distance fade gives longer-lived, farther ships more fading, while the shorter-lived ships have less edge fading. The fade-in distance is half the viewport width, and fade-out is disabled.

**Heads-up:** 200 ships per second is intentionally dense and can put significant load on the terminal and CPU. Reduce `--spawn-rate` if rendering becomes sluggish.

Presets are starting points: combine or change individual options to get the result you want. Run `shiptext --help` for the CLI summary, or see the [configuration reference](CONFIGURATION.md) for every setting and its behavior.

## Keyboard controls

Controls are available in the default interaction mode.

| Key | Action |
| --- | --- |
| `1`–`6` | Toggle render flags independently (number row or numpad with Num Lock enabled) |
| `Q` | Quit |
| `P` | Pause or resume |
| `Ctrl+S` / `Ctrl+Q` | Pause / resume |
| `I` | Cycle the info overlay: off, simple, detailed |
| `R` | Restart with an empty scene |
| `F` | Reset and fill the viewport with ships immediately |
| `C` | Write the current detailed diagnostics report to standard error (detailed info only) |

### Render flags

| Key | Flag | What it does |
| --- | --- | --- |
| `1` | Show shapes | Toggle ship characters versus solid blocks. |
| `2` | Show alpha | Toggle individual alpha shading on ships and trails. |
| `3` | Show fade | Toggle edge fading. |
| `4` | Show trails | Toggle trail visibility without stopping its simulation. |
| `5` | Show color | Toggle configured colors; when off, the background is black and ships are white. |
| `6` | Show stars | Toggle star visibility without changing star generation. |

The flags are independent and can be combined freely. Each has a matching `--show-* [on|off]` CLI option and a boolean setting in
the `[render]` TOML table. Omitting the CLI value means `on`; for example,
`--show-alpha` and `--show-alpha on` are equivalent. Defaults enable shapes,
alpha, fade, trails, color, and stars. A render flag does not enable its underlying effect: stars require `--stars on` **and** `--show-stars on`; trails require `--trail trail` **and** `--show-trails on`.

## Configuration

For repeatable setups, put your preferred values in a TOML file instead of keeping a long command in your shell history.

For example, save this as `config.toml`:

```toml
[simulation]
spawn_rate = 12.0
lifetime_min = 2.0
lifetime_max = 7.0
direction = 0.5
easing = "cubic"
easing_type = "inout"

[visual.ships]
color = "brightcyan"

[visual.background]
color = "default"

[visual.fade]
fade_in = 0.15
fade_out = 0.15
fade_type = "distance"

[visual.alpha]
alpha_type = "distance"
alpha_min = 0.2
alpha_max = 1.0

[visual.trails]
mode = "trail"
alpha = 0.8
attenuation = 4.0

[visual.stars]
enabled = true
color = "#ffeeee"
density = 0.01
regenerate_on_reset = false

[render]
fps = 60
show_shapes = true
show_alpha = true
show_fade = true
show_trails = true
show_color = true
show_stars = true

[runtime]
info = "simple"
```

Load it with:

```bash
shiptext --config config.toml
```

You can still pass CLI options alongside a valid config file; explicitly supplied command-line values override the corresponding TOML values. Supplying just one lifetime bound derives the other (see the reference).

Try the included presets:

```bash
shiptext --config examples/showcase.toml
shiptext --config examples/redshift.toml
```

The [configuration reference](CONFIGURATION.md) documents all CLI options, TOML settings, render flags, viewport expressions, resize behavior, and the JSON control socket.

## Colors and direction

The `--color` and `--background-color` options accept ANSI color names (including bright variants), `#RGB` and `#RRGGBB` hex values, `rgb(R,G,B)`, and indexed colors such as `ansi256(123)`. Use `random` or `randombright` for randomized ship and background colors. A random background is chosen when its setting changes. The background also accepts `default` to keep the terminal's own background.

The `--direction` option controls the probability that a newly spawned ship moves right:

- `left` or `0`: all ships move left.
- `right` or `1`: all ships move right.
- `0.5`: an even mix of left- and right-moving ships.
- Any value between `0` and `1`: the corresponding probability of moving right.

## Custom ship shapes

You can provide your own ship shapes in an art JSON file:

```json
{
  "ships": {
    "left": ["<==", "<==\\\n<==/"],
    "right": ["==>", "\\==>\n/==>"]
  },
  "stars": [
    {"symbol": ".", "weight": 45},
    {"symbol": "·", "weight": 40},
    {"symbol": "*", "weight": 15}
  ]
}
```

Load the file with:

```bash
shiptext --art art.json
```

Each direction has its own list of shapes. A shape can contain multiple lines; shiptext moves it as one object. At least one of the two arrays must contain a shape. The optional `stars` array defines the available static star symbols and their relative weights. If omitted, the built-in symbols are used. If no file is supplied, the built-in ship shapes and star symbols are used.

Enable stars with `--stars on`; hide or reveal the same field with `--show-stars off/on` or key `6`; set their color and density with `--stars-color` and `--stars-density`. Density is the fraction of viewport cells occupied by stars: `0.01` means 1% (about 72 stars in a 160 × 45 viewport). Stars are static and retain their positions when the terminal is resized; newly exposed space is populated at the configured star density. Pressing `R` preserves the star field by default. Set `regenerate_on_reset = true` in `[visual.stars]` to generate a new field on restart.

## Remote control

Start shiptext with `--socket /tmp/shiptext.sock` on a Unix-like platform to enable the JSON control interface. For example, from a second terminal:

```bash
printf '%s\n' '{"command":"status","request_id":1}' | socat - UNIX-CONNECT:/tmp/shiptext.sock
```

The example requires `socat`. See [JSON control socket](CONFIGURATION.md#json-control-socket) for the protocol, accepted settings, and commands.

## Terminal resizing

By default, resizing does not change the target coordinates or depth values of ships already in the scene. To make existing right-moving ships continue toward an expanded right edge at their current speed and scale the depth of all existing ships proportionally when the viewport width increases, enable the TOML-only setting:

```toml
[simulation]
continue_after_resize = true
```

Use `--clear-on-resize` if you want the terminal cleared when its dimensions change.

## Contributing

Development setup, testing instructions, and project guidelines are documented in [CONTRIBUTING.md](CONTRIBUTING.md).

## License

shiptext is released under the [MIT License](LICENSE).

### Batch spawning

Use `--spawn-interval 3` with `--spawn-rate 5` to spawn 15 ships every three simulation seconds. Alternatively use `--spawn-interval-min 1.8 --spawn-interval-max 2.2` for random intervals. Both bounds default to zero (continuous spawning); otherwise both must be positive, ordered and at most 86400 seconds. Fractional ship credit carries across batches. The first automatic batch waits for its interval. Existing `--prefill` still fills the initial scene continuously.

```toml
[simulation]
spawn_rate = 5
spawn_interval_min = 1.8
spawn_interval_max = 2.2
```

The socket `set` and `status` use `simulation.spawn_interval_min` and `simulation.spawn_interval_max`. Set both bounds together when switching modes.

Fixed intervals can also be configured as `spawn_interval = 2` in `[simulation]`, or as `simulation.spawn_interval` in socket settings. Do not combine the shorthand with either bound in the same request or TOML table. Socket status reports the shorthand as `null` for unequal bounds.
