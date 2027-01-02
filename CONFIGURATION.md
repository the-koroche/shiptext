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
- CLI long options use kebab-case; the tables list the exact option names (including prefixes such as `--stars-color` and `--trail-alpha`).
- Short CLI aliases are optional conveniences; they are not canonical names.
- Do not introduce socket-only aliases or camelCase spellings.
- A setting must not be duplicated across namespaces.
- The same value type, validation rules, and semantics apply to CLI, TOML, and
  socket configuration.

The top-level namespaces are `simulation`, `visual`, `render`, and
`runtime`. The `visual` namespace is divided into focused subsections:

| Namespace | Responsibility |
| --- | --- |
| `simulation` | Ship spawning, lifetime, direction, and movement |
| `visual.ships` | Ship color and custom art path |
| `visual.fade` | Edge fading |
| `visual.alpha` | Ship and inherited trail opacity, including distance-based and random opacity |
| `visual.stars` | Static background stars |
| `visual.trails` | Trail generation, brightness, and attenuation |
| `visual.background` | Terminal background color |
| `render` | Render viewport, frame rate, and independent visual flags |
| `runtime` | Diagnostics, socket control, and application interaction mode |

## Configuration reference

Use the canonical long options from the tables. Short aliases are listed by
`shiptext --help`: `-c` (config), `-W` (width), `-H` (height), `-f` (fps),
`-s` (spawn rate), `-l` (lifetime), `-lm` / `-lx` (lifetime bounds),
`-d` (direction), `-C` (ship color), `-bg` (background), `-e` / `-et`
(easing), `-fi` / `-fo` / `-ft` (fade), `-at` / `-am` / `-ax` (alpha),
`-S` (socket), and `-i` (info). Numeric settings must be finite; booleans in TOML and socket
JSON are actual booleans, while CLI switches use `on` and `off`.

Each table below is the reference for its namespace, including the default values. A dash in the CLI column means that the setting has no direct CLI option; its configuration method is explained in the description.

### `[simulation]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `spawn_rate` | `--spawn-rate` | `10.0` | Automatic ship spawn rate per second. Zero disables automatic spawning. |
| `lifetime_min` | `--lifetime-min` | `2.0` | Minimum ship lifetime in seconds. |
| `lifetime_max` | `--lifetime-max` | `5.0` | Maximum ship lifetime in seconds. |
| `direction` | `--direction` | `1.0` | Probability that a spawned ship travels right: 0 means all left, 1 means all right, and 0.5 means an even mix. Accepts `left` and `right` as aliases for 0 and 1. |
| `easing` | `--easing` | `cubic` | Movement curve: `linear` (`off`), `quad`, `cubic`, `quart`, `quint`, `exponential` (`exp`), `sine` (`sin`), `circular` (`circ`), `back`, `elastic`, or `bounce`. |
| `easing_type` | `--easing-type` | `inout` | Curve direction: `in`, `out`, or `inout` (also `in-out`). |
| `continue_after_resize` | — | `false` | Continue existing right-moving ships to the new edge at their current speed and scale all existing ships' depth proportionally when the viewport width increases (automatically generated distance alpha follows the new depth). TOML-only and read at startup. When disabled, existing ships keep their target coordinates and depth values after a viewport width increase. |

Lifetime values must be positive and cannot exceed 86400 seconds. If the
minimum exceeds the maximum, it is clamped to the maximum. The CLI convenience
option `--lifetime VALUE` sets a range from VALUE−2 through VALUE+2 seconds
and is mutually exclusive with explicit lifetime bounds. In CLI, TOML, or one
socket `set` request, supplying only the minimum derives maximum = minimum + 2;
supplying only the maximum derives minimum = maximum − 2. Both resulting bounds
must be valid. This shorthand also applies when loading a TOML file and
overriding it with only one CLI lifetime bound.

### `[visual.ships]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `color` | `--color` | `white` | Default ship color. |
| `art_path` | `--art` | built-in art | Optional JSON file containing custom ship shapes and star symbols. Relative paths are resolved from the TOML file directory. Startup-only; `--art` overrides it. |

### `[visual.fade]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `fade_in` | `--fade-in` | `0.15` | Fade distance at the starting edge, as a fraction of viewport width; range 0–1. |
| `fade_out` | `--fade-out` | `0.15` | Fade distance at the destination edge, as a fraction of viewport width; range 0–1. |
| `fade_type` | `--fade-type` | `default` | Fade behavior: `default`, `random`, `distance`, or `invdistance`. |

Fade modes scale the configured fade distances: `default` uses them unchanged,
`random` independently samples a factor from 0 to 1 for each edge,
`distance` gives shorter-lived ships more fading and `invdistance` gives
longer-lived ships more fading. Equal lifetime bounds use the full fade distance.

### `[visual.alpha]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `alpha_min` | `--alpha-min` | `0.2` | Minimum individual ship opacity, inherited by its trail; range 0–1. |
| `alpha_max` | `--alpha-max` | `1.0` | Maximum individual ship opacity, inherited by its trail; range 0–1. |
| `alpha_type` | `--alpha-type` | `distance` | Opacity behavior: map the normalized lifetime/depth to the configured range (`distance`, nearest = maximum, farthest = minimum), or sample uniformly from the range (`random`). Equal lifetimes use the maximum in distance mode. |

The minimum alpha may not exceed the maximum. The individual alpha is assigned when a ship is created, and each emitted trail particle
captures it. Random alpha does not vary from frame to frame. Explicit ship alpha overrides
the configured range. Changes to the alpha range or mode affect newly created ships.

### `[visual.trails]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `mode` | `-t`, `--trail` | `off` | Trail mode: `off` or `trail` (ship-shaped particles). |
| `alpha` | `-ta`, `--trail-alpha` | `1.0` | Brightness multiplier applied to every emitted trail particle; range 0–1. |
| `attenuation` | `-td`, `--trail-attenuation` | `4.0` | Opacity reduction per second; 0 disables time-based fading, and larger values fade faster. |

### `[visual.stars]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `enabled` | `--stars` | `false` | Enable static background star generation; `--stars` is equivalent to `--stars on`, and `--stars off` disables them. TOML uses a boolean. |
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
are supported for ships (per ship), stars (per render), and background (when the setting changes). The background setting also accepts
`default`. Global color settings use strings; individual socket ship objects may additionally use RGB arrays.

### `[render]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `x` | `-x` | `0` | Viewport left coordinate. |
| `y` | `-y` | `0` | Viewport top coordinate. |
| `width` | `--width` | `"width"` | Viewport width. |
| `height` | `--height` | `"height"` | Viewport height. |
| `fps` | `--fps` | `60` | Target frame rate; range 1–240. |
| `clear_on_resize` | `--clear-on-resize` | `false` | Clear the terminal when its dimensions change. |
| `show_shapes` | `--show-shapes [on\|off]` | `true` | Show ship characters instead of solid blocks; omitting the CLI value means `on`. |
| `show_alpha` | `--show-alpha [on\|off]` | `true` | Apply individual alpha shading to ships and trails; disabled means individual opacity is treated as 1.0, without changing fade, trail attenuation or depth ordering. Enabled by default; omitting the CLI value means `on`. |
| `show_fade` | `--show-fade [on\|off]` | `true` | Apply spatial edge fading to ships and emitted trail particles; omitting the CLI value means `on`. |
| `show_trails` | `--show-trails [on\|off]` | `true` | Render enabled trail particles; `visual.trails.mode` must also be `trail`. Disabling display does not stop simulation. Omitting the CLI value means `on`. |
| `show_color` | `--show-color [on\|off]` | `true` | Use configured ship and background colors; when disabled, the background is black and ships are white. Omitting the CLI value means `on`. |
| `show_stars` | `--show-stars [on\|off]` | `true` | Render enabled stars; `visual.stars.enabled` must also be true. Hiding stars does not regenerate or disable the star field. |

Viewport values may be numeric or expressions. Expressions support `+`,
`-`, `*`, `/`, `//`, `%`, parentheses, and unary signs. Variables:
`rwidth`, `rheight`, `x`, `y`, `width`, and `height`. Expressions are
re-evaluated after terminal resizes. The origin is resolved first; viewport
dimensions are then evaluated relative to the remaining terminal area.
Coordinates cannot be negative and resolved dimensions must be positive. Width and height are clipped to the remaining terminal area.

### `[runtime]`

| Name | CLI name | Default | Description |
| --- | --- | --- | --- |
| `socket` | `--socket` | `disabled` | Enable the Unix-domain JSON control socket at the specified path. |
| `info` | `--info` | `off` | Diagnostic overlay level: `off`, `simple`, or `detailed`; omitting the CLI value means `simple`. |
| `interactive` | `--interactive` | `default` | Application interaction mode: `default`, `screensaver`, or `block`. |

Info levels:

- `off`: no diagnostic overlay.
- `simple`: an overlay showing FPS and active ship count as `FPS: 27, Ships: 527`.
- `detailed`: all simple information plus 1% low FPS, the count of ships
  destroyed in the last 10 seconds, render resolution in terminal cells and
  its cell-count product, the shiptext version, and a bottom-left performance
  breakdown with a rolling frametime graph. The breakdown reports Simulation, Render, and Draw. Render includes UI composition with a nested Masking overlay measurement; Stars and Trails are only listed when their effects and render flags are enabled. The on-screen tree uses the preceding frame's UI measurement (included in Render) and Draw measurement because the current frame cannot display its own completed timings. The copied report contains the current Render, UI, and Masking overlay measurements. The frametime graph appears below the timing breakdown and the current Shapes, Alpha, Fade, Trails, Color, and Stars states. Each frame contributes exactly one column, with no grouping or smoothing; unchanged history reuses the cached graph. Vertical half-blocks (▀ and ▄) provide twelve sub-rows across the six-row plot. The graph uses integer millisecond labels and scales dynamically to the visible history. Its color reflects performance relative to the configured target FPS: green at or above 100%, a smooth green-to-yellow transition from 100% to 75%, yellow-to-red from 75% to 40%, and red below 40%. The Shapes, Alpha, Fade, Trails, Color, and Stars indicators appear on one line above the graph: enabled indicators use bold white text on green, while disabled indicators use italic gray text on black.

The top info panel (simple or detailed) uses the effective scene background and automatically chooses black or white text for maximum contrast; the lower profiler and graph retain a black background within their overlay footprint.

The 1% low FPS value is the reciprocal of the 99th-percentile frame time in a rolling
window of up to 600 frames. The destruction count covers a rolling 10-second window. Render
resolution is shown as dimensions and total cells, for example
`120x40 (4800)`.

Interaction modes:

- `default`: normal keyboard interaction.
- `screensaver`: exit when keyboard input is received.
- `block`: disable keyboard controls; use the control socket instead. If no
  socket path is supplied, use `$XDG_RUNTIME_DIR/shiptext.sock` if available,
  otherwise `shiptext-<uid>.sock` in the system temporary directory (UID 0 if unavailable).

Normal keyboard shortcuts in `default` mode:

- Q: quit.
- P: toggle pause; Ctrl+S pauses and Ctrl+Q resumes.
- 1–5 (number row or numpad with Num Lock enabled): independently toggle Show shapes, Show alpha, Show fade, Show trails, and Show color.
- 6 (number row or numpad with Num Lock enabled): toggle Show stars (visibility, not generation).
- I: cycle diagnostic overlay levels.
- R: restart with an empty scene.
- F: reset and prefill the scene.
- C: write the detailed diagnostics report to standard error (only in detailed info).

### Startup-only options

These options control startup or exceptional runtime behavior rather than
belonging to one of the four persistent configuration namespaces.

| Option | Value | Default | Description |
| --- | --- | --- | --- |
| `-c, --config` | PATH | — | Load startup settings from TOML. |
| `--art` | PATH | built-in art | Load custom left/right ship shapes and optional stars from JSON. |
| `--prefill` | — | `false` | Fill the viewport with ships immediately at startup. |
| `--ignore-runtime-exceptions` | optional `on\|off` | `false` | Continue after recoverable runtime rendering errors; omitting the value means on. |
| `--help` | — | — | Show CLI help. |
| `--version` | — | — | Show the version. |

### Visual flag combinations

All six render flags default to true and only control rendering, not whether an underlying effect is enabled. Each CLI option accepts an optional `on` or `off` value (for example, `--show-alpha off`); omitting the value means `on`. There are no `--no-show-*` aliases. `show_shapes = false` replaces ship
characters with blocks. `show_alpha = true` applies the individual opacity of each ship and its trail; when false, this factor is 1.0. Depth still determines drawing order. Trail-specific brightness, attenuation and edge fade are independent.
Edge fading is evaluated independently for each occupied terminal cell, including
trail particles. `show_fade = false` disables edge fading for both ships and trails.
`show_trails = false` hides trail
particles while their simulation continues. Trails are only rendered when their mode is `trail` and `show_trails = true`. Stars are only rendered when `visual.stars.enabled = true` and `show_stars = true`; toggling visibility preserves star positions. The indicators show the render flags, even when the underlying effect is disabled. `show_color = false` forces a
black background and white ships; alpha and edge fading still apply.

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

[visual.ships]
color = "white"
# art_path = "./art.json"  # Optional; the JSON file must exist.

[visual.fade]
fade_in = 0.15
fade_out = 0.15
fade_type = "default"

[visual.trails]
mode = "trail"
alpha = 0.8
attenuation = 4.0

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
show_shapes = true
show_alpha = true
show_fade = true
show_trails = true
show_color = true
show_stars = true

[runtime]
info = "off"
interactive = "default"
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

CLI options override matching values from a valid TOML file. Unspecified values retain defaults, except for the lifetime-bound shorthand.
Unknown keys and invalid values are reported as configuration errors.
The socket path is restart-only. Configuration files use the four namespaces documented in this reference:
`[simulation]`, the `[visual.*]` subsections, `[render]`, and `[runtime]`.

## JSON control socket

### Transport and framing

The control interface is a Unix-domain stream socket, on platforms supporting
AF_UNIX.

- Each request is one UTF-8 JSON object followed by a newline.
- Each response is one JSON object followed by a newline.
- Multiple requests may be sent over one connection.
- One client is served at a time; another may connect after it disconnects.
- Maximum request line size is 65536 bytes, excluding the LF delimiter (a CR in CRLF counts toward the limit). Blank lines are ignored. Oversized lines are discarded through the next newline; subsequent lines remain valid.
- JSON numbers must be finite. Responses follow request order, including parsing errors.
- The socket path is configured at startup and cannot be changed at runtime.
- The socket file is created with owner-only permissions (0600); an active socket or non-socket file is not replaced.

### Request and response envelope

A request may include a caller-chosen `request_id` (string or integer):

```json
{"request_id":"r1","command":"status"}
```

Successful response:

```json
{"request_id":"r1","status":"ok","data":{"paused":false,"ships":0,"settings":{},"socket":"/tmp/shiptext.sock"}}
```

Error response:

```json
{"request_id":"r1","status":"error","error":{"code":"INVALID_ARGUMENT","message":"..."}}
```

The status example abbreviates the settings object; the real response contains every fully qualified setting, including startup-only settings. The art path is returned as an absolute string or null. If omitted (or explicitly null), `request_id` is returned as null; boolean IDs are not accepted. Error codes include
`INVALID_REQUEST_ID`, `INVALID_REQUEST`, `INVALID_JSON`,
`MESSAGE_TOO_LARGE`, `UNKNOWN_COMMAND`, `NOT_FOUND`,
`INVALID_ARGUMENT`, and `INTERNAL_ERROR`.

### Commands

| Command | Required fields | Behavior |
| --- | --- | --- |
| `status` | — | Return pause state, active ship count, current settings, and socket path. |
| `pause` | — | Pause simulation updates. |
| `resume` | — | Resume simulation updates. |
| `stop` | — | Stop shiptext cleanly; requests following `stop` on the same connection are not processed. |
| `set` | settings object | Validate and atomically apply global settings. |
| `spawn` | optional ship object | Create one ship. |
| `spawn_many` | ships array | Create a batch atomically; maximum 256 ships. |
| `get_ship` | id string | Return one ship by ID. |
| `update_ship` | id string, changes object | Update a ship's properties. |
| `remove` | id string | Remove one ship. |
| `clear` | — | Remove all active ships (emitted trail particles continue fading). |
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
    "render.show_alpha": true,
    "render.show_stars": true,
    "runtime.info": "detailed"
  }
}
```

All settings in one `set` request are validated together. If any value is
invalid, none are applied. Runtime changes affect global configuration; they
do not retroactively change movement, color, individual alpha, or other
properties already stored on existing ships or particles. Global render flags,
edge fade distances, background, star settings, and diagnostic settings apply
to the scene immediately, including while paused. Settings that change the individual alpha mode or range,
fade mode, or movement apply to newly created ships; trail multiplier and
attenuation apply to newly emitted particles. Star generation/density changes
rebuild the star field; a visibility change does not.

The response returns the effective normalized values of the changed settings
(including both lifetime bounds if either was supplied). Startup-only
settings cannot be changed through `set`:
`runtime.socket`, `runtime.interactive`, `visual.ships.art_path`,
`simulation.continue_after_resize`, and `visual.stars.regenerate_on_reset`.

Unknown or unqualified setting names are rejected with a clear
`INVALID_ARGUMENT` response. The runtime-settable keys use the same validation as the TOML and CLI interfaces.

### Ship objects

A `spawn` request accepts an optional ship object; omitting it uses the defaults below. `spawn_many` contains an array of
ship objects.

| Field | Type | Default / behavior |
| --- | --- | --- |
| `x` | number | Spawn position; defaults to −shape width (rightward) or viewport width (leftward); range −1000000 to 1000000. |
| `y` | integer | Vertical row; defaults to vertical center; range −1000000 to 1000000. |
| `shape` | string | Explicit shape (1–128 printable characters including newlines); otherwise a configured shape for the requested direction is selected randomly. |
| `direction` | string | `right` by default (independent of the global probability); may be `left` or `right`. |
| `lifetime` | number | Random value from configured lifetime range; >0 and <=86400 seconds. |
| `color` | color | Configured default ship color; accepts a color string or RGB integer array. |
| `alpha` | number | Generated from the configured alpha mode and range when omitted; explicit value overrides it (range 0–1). |
| `easing` | string | Configured movement curve. |
| `easing_type` | string | Configured curve direction. |
| `target_x` | number | Viewport width (rightward) or −shape width (leftward); range −1000000 to 1000000. |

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
are retained. Changing lifetime recalculates per-ship depth and fade factors, and recomputes distance-generated alpha using the original range unless an explicit alpha is supplied. Existing trail particles retain their stored properties.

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
symbols (printable and non-whitespace) and relative weights from 0.000001 to 1000000; the array contains 1–256 entries, and weights need not sum to a particular value. Each shape may be written as a JSON string containing escaped newlines (`\n`) or as an array of strings, one per line. `--art` takes precedence over `visual.ships.art_path`.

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

The equivalent explicit-line representation is:

```json
{
  "ships": {
    "left": ["<==", ["<==\\", "<==/"]],
    "right": ["==>", ["\\==>", "/==>"]]
  }
}
```

Each shape must contain 1–128 printable characters (newlines are allowed);
each line is limited to 128 characters. Each direction accepts at most
256 shapes. Both representations are normalized to newline-separated strings
before rendering.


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
