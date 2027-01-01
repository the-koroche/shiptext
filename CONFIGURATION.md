# Configuration and control interface

This reference documents shiptext's startup CLI, TOML configuration, and
Unix-domain JSON control socket.

## Naming conventions

Every configurable setting has one canonical name and belongs to exactly one
namespace.

| Interface | Naming convention | Example |
| --- | --- | --- |
| TOML | `namespace.snake_case` | `[simulation]` → `spawn_rate` |
| CLI | `--kebab-case` | `--spawn-rate` |
| Socket | Fully qualified TOML key | `simulation.spawn_rate` |

Rules:

- TOML table names and socket prefixes are identical.
- Replace underscores with hyphens when deriving a CLI long option.
- Short CLI aliases are optional conveniences; they are not canonical names.
- Do not introduce socket-only aliases or camelCase spellings.
- A setting must not be duplicated across namespaces.
- The same value type, validation rules, and semantics apply to CLI, TOML, and
  socket configuration.

The top-level namespaces are `simulation`, `visual`, `render`, `runtime`,
and `input`. The `visual` namespace is divided into focused subsections:

| Namespace | Responsibility |
| --- | --- |
| `simulation` | Ship spawning, lifetime, direction, and movement |
| `visual.ships` | Ship color and custom art path |
| `visual.fade` | Edge fading |
| `visual.alpha` | Ship opacity, including distance-based and random opacity |
| `visual.stars` | Static background stars |
| `visual.background` | Terminal background color |
| `render` | Render viewport, frame rate, and rendering mode |
| `runtime` | Diagnostics, socket control, and application interaction mode |
| `input` | Keyboard bindings, action permissions, and mouse interaction |

## Configuration reference

Each table below is the reference for its namespace, including the default values. A dash in the CLI column means that the setting has no direct CLI option; its configuration method is explained in the description.

### `[simulation]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `spawn_rate` | `--spawn-rate` | `10.0` | Automatic ship spawn rate per second. Zero disables automatic spawning. |
| `lifetime_min` | `--lifetime-min` | `2.0` | Minimum ship lifetime in seconds. |
| `lifetime_max` | `--lifetime-max` | `5.0` | Maximum ship lifetime in seconds. |
| `direction` | `--direction` | `1.0` | Probability that a spawned ship travels right: 0 means all left, 1 means all right, and 0.5 means an even mix. |
| `easing` | `--easing` | `cubic` | Movement curve: `linear`, `quad`, `cubic`, `exponential` (or `exp`), or `sine` (or `sin`). |
| `easing_type` | `--easing-type` | `inout` | Curve direction: `in`, `out`, or `inout` (also `in-out`). |
| `continue_after_resize` | — | `false` | Continue existing right-moving ships to the new edge at their current speed and scale all existing ships' depth proportionally when the viewport width increases. TOML-only and read at startup. When disabled, existing ships keep their target coordinates and depth values after a viewport width increase. |


Lifetime values must be positive and cannot exceed 86400 seconds. If the
minimum exceeds the maximum, it is clamped to the maximum. The CLI convenience
option `--lifetime VALUE` sets a range from VALUE−2 through VALUE+2 seconds
and is mutually exclusive with explicit lifetime bounds.

### `[input]`

| Name | Default | Description |
| --- | --- | --- |
| `allow_visual_mode_switch` | `true` | Allow keyboard shortcuts to switch between the six render modes. |
| `allow_restart` | `true` | Allow the restart shortcut to reset the scene. |
| `allow_fill` | `true` | Allow the fill shortcut to reset and immediately fill the viewport. Independent of `allow_restart`; fill remains available when restart is disabled. |
| `allow_pause` | `true` | Allow pause/resume keyboard shortcuts, including Ctrl+S and Ctrl+Q. |
| `spawn_ship_on_click` | `true` | Spawn a ship at a left click inside the render viewport. Requires terminal mouse support. |
| `key_visual_mode_normal` | `"1"` | Key for Normal mode. |
| `key_visual_mode_noshape` | `"2"` | Key for No Shape mode. |
| `key_visual_mode_depth` | `"3"` | Key for Depth mode. |
| `key_visual_mode_nodepth` | `"4"` | Key for No Depth mode. |
| `key_visual_mode_color` | `"5"` | Key for Color mode. |
| `key_visual_mode_fade` | `"6"` | Key for Fade mode. |
| `key_pause` | `"p"` | Pause/resume toggle key. |
| `key_quit` | `"q"` | Quit key. |
| `key_restart` | `"r"` | Restart key. |
| `key_fill` | `"f"` | Fill key. |
| `key_info` | `"i"` | Cycle diagnostic overlay levels. |

Every configurable key must be one unique ASCII letter or digit. Matching is
case-insensitive. Press `Alt+G` to open the keyboard-help popup; the
simulation pauses until `Enter` or a click outside the popup closes it.
The popup lists only actions currently enabled by their `allow_*` settings.
The popup itself is available in the default interaction mode.

### `[visual.ships]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `color` | `--color` | `white` | Default ship color. |
| `art_path` | — | built-in art | Optional JSON file containing custom ship shapes and star symbols. Relative paths are resolved from the TOML file directory. Startup-only; `--art` overrides it. |

### `[visual.fade]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `fade_in` | `--fade-in` | `0.15` | Fade distance at the starting edge, as a fraction of viewport width; range 0–1. |
| `fade_out` | `--fade-out` | `0.15` | Fade distance at the destination edge, as a fraction of viewport width; range 0–1. |
| `fade_type` | `--fade-type` | `default` | Fade behavior: `default`, `random`, `distance`, or `invdistance`. |

### `[visual.alpha]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `alpha_min` | `--alpha-min` | `0.2` | Minimum ship opacity; range 0–1. |
| `alpha_max` | `--alpha-max` | `1.0` | Maximum ship opacity; range 0–1. |
| `alpha_type` | `--alpha-type` | `distance` | Opacity behavior: derive opacity from lifetime/depth (`distance`) or randomize it (`random`). |

### `[visual.stars]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `enabled` | `--stars` | `false` | Show static background stars; `--stars` is equivalent to `--stars on`, and `--stars off` disables them. TOML uses a boolean. |
| `color` | `--stars-color` | `#ffeeee` | Star color. |
| `density` | `--stars-density` | `0.01` | Fraction of viewport cells occupied by stars; range 0–1. |
| `regenerate_on_reset` | — | `false` | Regenerate the star field when `R` restarts the animation. When `false`, retain existing stars. TOML-only. |

### `[visual.background]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `color` | `--background-color` | `default` | Terminal background used for rendering and compositing. |

Color-valued settings accept ANSI names (including bright variants), `#RGB`,
`#RRGGBB`, `rgb(R,G,B)`, `ansi256(N)`, or `color256(N)`. N ranges from
0 to 255; RGB channels range from 0 to 255. `random` and `randombright`
are supported where applicable. The background setting also accepts
`default`.

### `[render]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `x` | `-x` | `0` | Viewport left coordinate. |
| `y` | `-y` | `0` | Viewport top coordinate. |
| `width` | `--width` | `"width"` | Viewport width. |
| `height` | `--height` | `"height"` | Viewport height. |
| `fps` | `--fps` | `60` | Target frame rate; range 1–240. |
| `clear_on_resize` | `--clear-on-resize` | `false` | Clear the terminal when its dimensions change. |
| `visual_mode` | `--visual-mode` | `normal` | Select one of six render modes: `normal`, `no-shape`, `depth`, `no-depth`, `color`, or `fade`. |

Viewport values may be numeric or expressions. Expressions support `+`,
`-`, `*`, `/`, `//`, `%`, parentheses, and unary signs. Variables:
`rwidth`, `rheight`, `x`, `y`, `width`, and `height`. Expressions are
re-evaluated after terminal resizes. The origin is resolved first; viewport
dimensions are then evaluated relative to the remaining terminal area.
Coordinates cannot be negative and resolved dimensions must be positive.

### `[runtime]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `socket` | `--socket` | `disabled` | Enable the Unix-domain JSON control socket at the specified path. |
| `info` | `--info` | `off` | Diagnostic overlay level: `off`, `simple`, or `detailed`. |
| `interactive` | `--interactive` | `default` | Application interaction mode: `default`, `screensaver`, or `block`. |

Info levels:

- `off`: no diagnostic overlay.
- `simple`: an overlay showing FPS and active ship count.
- `detailed`: all simple information plus 1% low FPS, the count of ships
  destroyed in the last 10 seconds, render resolution in terminal cells and
  its cell-count product, and the shiptext version.

The 1% low FPS value is calculated from frame-time samples in a rolling
window. The destruction count covers a rolling 10-second window. Render
resolution is shown as dimensions and total cells, for example
`120 × 40 (4800 cells)`.

Interaction modes:

- `default`: normal keyboard interaction.
- `screensaver`: exit when keyboard input is received.
- `block`: disable keyboard controls; use the control socket instead. If no
  socket path is supplied, select a default per-user socket path.

Default keyboard shortcuts in `default` mode (single-key bindings can be changed in `[input]`):

- Q: quit.
- P: toggle pause; Ctrl+S pauses and Ctrl+Q resumes.
- 1–6 (number row or numpad with Num Lock enabled): select Normal, No Shape, Depth, No Depth, Color, or Fade render mode.
- I: cycle diagnostic overlay levels.
- R: restart with an empty scene.
- F: reset and prefill the scene.

### Startup-only options

These options control startup or exceptional runtime behavior rather than
belonging to one of the four persistent configuration namespaces.

| Option | Value | Default | Description |
| --- | --- | --- | --- |
| `-c, --config` | PATH | — | Load startup settings from TOML. |
| `--art` | PATH | built-in shapes | Load custom left/right ship shapes from JSON. |
| `--prefill` | — | `false` | Fill the viewport with ships immediately at startup. |
| `--ignore-runtime-exceptions` | optional `on\|off` | `false` | Continue after recoverable runtime rendering errors; omitting the value means on. |
| `--help` | — | — | Show CLI help. |
| `--version` | — | — | Show the version. |

### Render modes

- `normal`: ship glyphs with the configured opacity and edge-fade effects.
- `no-shape`: colored blocks in place of glyphs; all Normal opacity and
  edge-fade effects remain active.
- `depth`: grayscale blocks representing each ship's depth.
- `no-depth`: ship glyphs with edge fading, but without lifetime-derived
  depth opacity. Random opacity remains active when `alpha_type = "random"`.
- `color`: solid blocks in each ship's original color, without opacity,
  edge-fade, or depth effects.
- `fade`: a full-viewport horizontal fade-in/fade-out combined with a
  vertical depth gradient. The static gradient is cached and rebuilt when
  viewport dimensions or any gradient input changes.

## TOML configuration

Visual settings are grouped into dedicated subsections. Flat keys under the
former `[visual]` table are no longer accepted; move each setting into its
corresponding `[visual.*]` subsection as shown below. The same subsection
paths are used by the JSON control socket.

A complete example using the canonical namespaced layout:

```toml
[simulation]
spawn_rate = 10.0
lifetime_min = 2.0
lifetime_max = 5.0
direction = 1.0
easing = "cubic"
easing_type = "inout"
continue_after_resize = false
spawn_ship_on_click = true

[visual.ships]
color = "white"
art_path = "./art.json"

[visual.fade]
fade_in = 0.15
fade_out = 0.15
fade_type = "default"

[visual.alpha]
alpha_min = 0.2
alpha_max = 1.0
alpha_type = "distance"

[visual.stars]
enabled = true
color = "#ffeeee"
density = 0.01
regenerate_on_reset = false

[visual.background]
color = "default"

[render]
x = 0
y = 0
width = "width"
height = "height"
fps = 60
clear_on_resize = false
visual_mode = "normal"

[runtime]
info = "off"
interactive = "default"

[input]
allow_visual_mode_switch = true
allow_restart = true
allow_fill = true
allow_pause = true
spawn_ship_on_click = true
# socket = "/tmp/shiptext.sock"
```

Stars that remain inside the viewport keep their positions when the terminal
is resized. Stars outside the new bounds are removed. Newly exposed areas are
populated at the configured star density, without redistributing new stars
across the existing viewport. Pressing `R` preserves the star field by default.
Set `visual.stars.regenerate_on_reset = true` to generate a new field on reset.

Load it with:

```bash
shiptext --config config.toml
```

CLI options override matching TOML values. Unspecified values retain defaults.
Unknown keys and invalid values should be reported as configuration errors.
The socket path is restart-only. Configuration files use the namespaces documented in this reference:
`[simulation]`, the `[visual.*]` subsections, `[render]`, and `[runtime]`.

## JSON control socket

### Transport and framing

The control interface is a Unix-domain stream socket, on platforms supporting
AF_UNIX.

- Each request is one UTF-8 JSON object followed by a newline.
- Each response is one JSON object followed by a newline.
- Multiple requests may be sent over one connection.
- One client is served at a time; another may connect after it disconnects.
- Maximum message size is 65536 bytes.
- The socket path is configured at startup and cannot be changed at runtime.
- The socket file is created with owner-only permissions (0600).

### Request and response envelope

A request may include a caller-chosen `request_id` (string or integer):

```json
{"request_id":"r1","command":"status"}
```

Successful response:

```json
{"request_id":"r1","status":"ok","data":{"paused":false,"ships":0}}
```

Error response:

```json
{"request_id":"r1","status":"error","error":{"code":"INVALID_ARGUMENT","message":"..."}}
```

If omitted, `request_id` is returned as null. Error codes include
`INVALID_REQUEST_ID`, `INVALID_REQUEST`, `INVALID_JSON`,
`MESSAGE_TOO_LARGE`, `UNKNOWN_COMMAND`, `NOT_FOUND`,
`INVALID_ARGUMENT`, and `INTERNAL_ERROR`.

### Commands

| Command | Required fields | Behavior |
| --- | --- | --- |
| `status` | — | Return pause state, active ship count, current settings, and socket path. |
| `pause` | — | Pause simulation updates. |
| `resume` | — | Resume simulation updates. |
| `stop` | — | Stop shiptext cleanly. |
| `set` | settings object | Validate and atomically apply global settings. |
| `spawn` | optional ship object | Create one ship. |
| `spawn_many` | ships array | Create a batch atomically; maximum 256 ships. |
| `get_ship` | id string | Return one ship by ID. |
| `update_ship` | id string, changes object | Update a ship's properties. |
| `remove` | id string | Remove one ship. |
| `clear` | — | Remove all active ships. |
| `help` | — | Return supported command names. |

### Changing global settings

Socket setting names are fully qualified TOML paths:

```json
{
  "request_id": "settings-1",
  "command": "set",
  "settings": {
    "simulation.spawn_rate": 0,
    "simulation.lifetime_min": 2.0,
    "simulation.lifetime_max": 8.0,
    "visual.background.color": "#101018",
    "visual.alpha.alpha_type": "random",
    "visual.fade.fade_in": 0.2,
    "visual.stars.enabled": true,
    "visual.stars.density": 0.02,
    "render.visual_mode": "depth",
    "runtime.info": "detailed"
  }
}
```

All settings in one `set` request are validated together. If any value is
invalid, none are applied. Runtime changes affect global configuration; they
do not retroactively change movement or appearance properties already stored
on existing ships. Restart-only settings, including the socket path, cannot
be changed at runtime.

Unknown or unqualified setting names should be rejected with a clear
`INVALID_ARGUMENT` response. The accepted keys and validation must match the
TOML and CLI interfaces.

### Ship objects

A `spawn` request contains a ship object. `spawn_many` contains an array of
ship objects.

| Field | Type | Default / behavior |
| --- | --- | --- |
| `x` | number | Spawn position; defaults to the entering edge for direction. |
| `y` | integer | Vertical row; defaults to vertical center. |
| `shape` | string | Explicit shape; otherwise a configured shape is selected randomly. Newlines create multiple rows. |
| `direction` | string | Right by default; may be left or right. |
| `lifetime` | number | Random value from configured lifetime range; >0 and <=86400 seconds. |
| `color` | color | Configured default ship color. |
| `alpha` | number | 1.0; range 0–1. |
| `easing` | string | Configured movement curve. |
| `easing_type` | string | Configured curve direction. |
| `target_x` | number | Opposite viewport edge based on direction. |

The response includes the created ship, including generated ID, current
position, age, direction, RGB color array, alpha, easing, and target position.
A batch must contain 1–256 definitions and is validated before any ship is
added.

Example:

```json
{
  "request_id": "spawn-1",
  "command": "spawn",
  "ship": {
    "x": 12,
    "y": 4,
    "shape": "<==>",
    "direction": "right",
    "lifetime": 5,
    "color": [80, 180, 255],
    "alpha": 0.8,
    "easing": "sine",
    "easing_type": "inout",
    "target_x": 100
  }
}
```

### Updating a ship

`update_ship` accepts the same ship fields as `spawn`, except `id` and
`age`. Only supplied fields are changed and the ship keeps its ID. Changing
`x` resets its movement origin and age; otherwise current position and age
are retained. Changing lifetime recalculates per-ship fade factors.

```json
{
  "request_id": "update-1",
  "command": "update_ship",
  "id": "ship-1",
  "changes": {"x": 25, "alpha": 0.5}
}
```

## Custom art JSON

The file selected by `visual.ships.art_path` or `--art` is JSON, not TOML.
It must contain a `ships` object with `left` and `right` arrays. At least one
array must be non-empty. An optional `stars` array defines one-character star
symbols and their relative positive weights; weights do not need to sum to a
particular value. Each shape may be written either as a string (where
literal `\\n` sequences represent line breaks) or as an array of strings, one
per line. `--art` takes precedence over `visual.ships.art_path`.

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

The equivalent explicit-line representation is:

```json
{
  "ships": {
    "left": ["<==", ["<==\\", "<==/"]],
    "right": ["==>", ["\\\\==>", "/==>"]]
  }
}
```

Each shape must contain 1–128 printable characters (newlines are allowed);
each line is limited to 128 characters. Each direction accepts at most
256 shapes. Both representations are normalized to newline-separated strings
before rendering.

