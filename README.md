<p align="center">
  <img src="docs/images/readme-banner.png" alt="shiptext terminal simulation banner" width="100%">
</p>

# shiptext

<p align="center">
  <img src="docs/images/under-development.svg" alt="Under development" width="300">
</p>

**Animated ASCII ships for your terminal.**

shiptext fills your terminal with small ships that drift across the screen. Tune their speed, lifetime, direction, colors, opacity, and fading—or switch between six render modes while the animation is running.

- Adjustable spawn rate, lifetime range, direction, and movement easing.
- ANSI, RGB, hexadecimal, and randomized colors.
- Depth-aware opacity and configurable edge fading.
- Six render modes, switchable at runtime.
- Custom ship shapes and weighted star symbols loaded from JSON.
- Optional static background stars with configurable density and color.
- TOML startup configuration and an optional JSON control socket.

## Requirements

- Python 3.11 or newer
- [Blessed](https://pypi.org/project/blessed/)

Blessed provides terminal colors, cursor positioning, and keyboard input. shiptext works with Linux, macOS, and Windows terminals. The JSON control socket uses Unix-domain sockets and is available on platforms that support `AF_UNIX`.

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
.venv\\Scripts\\Activate.ps1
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

Here, ships spawn at a rate of 200 per second and move left. Their lifetimes vary from 1.5 to 30 seconds; opacity is mapped across that lifetime range. The inverse-distance fade gives longer-lived, farther ships more fading, while the shorter-lived ships retain more of their fade effect. The fade-in distance is half the viewport width, and fade-out is disabled.

**Heads-up:** 200 ships per second is intentionally dense and can put significant load on the terminal and CPU. Reduce `--spawn-rate` if rendering becomes sluggish.

Presets are starting points: combine or change individual options to get the result you want. Run `shiptext --help` for the CLI summary, or see the [configuration reference](CONFIGURATION.md) for every setting and its behavior.

## Keyboard controls

Controls are available in the default interaction mode. Press `Alt+G` to
open the in-terminal keyboard help. The simulation pauses while the help is
open; press `Enter` or click outside the popup to close it.

Default bindings:

| Key | Action |
| --- | --- |
| `1`–`6` | Select a render mode |
| `Q` | Quit |
| `P` | Pause or resume |
| `Ctrl+S` / `Ctrl+Q` | Pause / resume |
| `I` | Cycle the info overlay |
| `R` | Restart with an empty scene |
| `F` | Fill the viewport with ships immediately |
| `Alt+G` | Show keyboard help |

All single-key bindings and action permissions can be customized in the
`[input]` TOML table. See the [configuration reference](CONFIGURATION.md).

### Render modes

| Key | Mode | What it does |
| --- | --- | --- |
| `1` | Normal | Ship characters with configured colors, opacity, and edge fading. |
| `2` | No Shape | Colored blocks instead of ship characters; other Normal effects remain. |
| `3` | Depth | Grayscale blocks representing ship depth. |
| `4` | No Depth | Ship characters without lifetime-derived opacity; edge fading remains. |
| `5` | Color | Solid blocks in each ship's original color, without opacity or fading. |
| `6` | Fade | A full-viewport fade field with a vertical depth gradient. |

The initial mode can be selected with `--visual-mode`.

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
spawn_ship_on_click = true

[input]
allow_visual_mode_switch = true
allow_restart = true
allow_fill = true
allow_pause = true
spawn_ship_on_click = true

# key_visual_mode_normal = "1"
# key_visual_mode_noshape = "2"
# key_visual_mode_depth = "3"
# key_visual_mode_nodepth = "4"
# key_visual_mode_color = "5"
# key_visual_mode_fade = "6"
# key_pause = "p"
# key_quit = "q"
# key_restart = "r"
# key_fill = "f"
# key_info = "i"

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

[visual.stars]
enabled = true
color = "#ffeeee"
density = 0.01
regenerate_on_reset = false

[render]
fps = 60
visual_mode = "normal"

[runtime]
info = "simple"
```

Load it with:

```bash
shiptext --config config.toml
```

You can still pass CLI options alongside a config file; explicitly supplied command-line values override the corresponding TOML values.

The [configuration reference](CONFIGURATION.md) documents all CLI options, TOML settings, render modes, viewport expressions, resize behavior, and the JSON control socket. Left-click inside the viewport to spawn a ship; set `spawn_ship_on_click = false` in `[input]` to disable it.

## Colors and direction

The `--color` and `--background-color` options accept ANSI color names (including bright variants), `#RGB` and `#RRGGBB` hex values, `rgb(R,G,B)`, and indexed colors such as `ansi256(123)`. Use `random` or `randombright` for randomized ship colors. The background also accepts `default` to keep the terminal's own background.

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
    "left": ["<==", "<==\\n<==/"],
    "right": ["==>", "\\\\==>\\n/==>"]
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

Enable stars with `--stars on`; set their color and density with `--stars-color` and `--stars-density`. Density is the fraction of viewport cells occupied by stars: `0.01` means 1% (about 72 stars in a 160 × 45 viewport). Stars are static and retain their positions when the terminal is resized; newly exposed space is populated at the configured star density. Pressing `R` preserves the star field by default. Set `regenerate_on_reset = true` in `[visual.stars]` to generate a new field on restart.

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
