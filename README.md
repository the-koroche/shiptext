# shiptext

Animated ASCII ships for your terminal.

## Requirements

- Python 3.11 or newer
- Linux/macOS: a terminal with curses support
- Windows: install the `windows-curses` package

## Install

Linux and macOS:

```bash
python -m pip install -e .
shiptext
```

Windows:

```powershell
py -m pip install -e ".[windows]"
shiptext
```

You can also run it as a module after installation:

```bash
python -m shiptext
```

Press `q`, `Q`, or `Esc` to quit.

## Options

```text
shiptext --help
shiptext --fps 30 --spawnrate 5 --direction both --color cyan
shiptext --easing cubic --easing-type inout
shiptext --fade-in 0.15 --fade-out 0.15
shiptext --brightness-type distance --brightness-min 0.2 --brightness-max 1.0
shiptext --socket /tmp/shiptext.sock
shiptext --info
```

## Easing

Ships move along a normalized path over their individual lifetime. The easing curve controls how quickly they progress along that path.

Available curves:

- `linear`
- `quad`
- `cubic`
- `exponential`
- `sine`

Available types for non-linear curves:

- `in`
- `out`
- `inout`

The default is `cubic` with `inout`.

## Fading and brightness

`fade_in` and `fade_out` control fading at the edges of the drawing region. Their values are fractions of the region width: `0.15` means 15%. The fade direction follows each ship's direction of travel.

Brightness is multiplied by the edge-fade factor:

- `brightness_type = "distance"`: brightness is derived from the ship's randomized lifetime. Longer-lived ships are dimmer.
- `brightness_type = "random"`: each ship receives a random brightness between the configured bounds.

`brightness_min` and `brightness_max` are multipliers from `0.0` to `1.0`. The minimum cannot exceed the maximum. `lifetime_random` controls the lifetime variation used by the distance mode.

## Runtime control socket

On systems that support Unix-domain sockets, pass a socket path:

```bash
shiptext --socket /tmp/shiptext.sock
```

Send newline-terminated commands using a Unix stream client:

- `status` — report current settings and runtime state
- `pause` / `resume` — pause or resume animation
- `set <key> <value>` — change a supported setting at runtime
- `help` — list commands
- `quit` / `exit` — stop shiptext

For example, with `socat` installed:

```bash
printf 'status\\n' | socat - UNIX-CONNECT:/tmp/shiptext.sock
printf 'set brightness-max 0.7\\n' | socat - UNIX-CONNECT:/tmp/shiptext.sock
```

The socket accepts one client at a time and does not block the animation loop while waiting for commands.

## Configuration

Settings can also be loaded from a TOML file:

```toml
[shiptext]
fps = 60
spawnrate = 10.0
lifetime = 2.5
lifetime_random = 0.5
direction = "both"
color = "randombright"
easing = "cubic"
easing_type = "inout"
fade_in = 0.15
fade_out = 0.15
brightness_type = "distance"
brightness_min = 0.2
brightness_max = 1.0
socket = "/tmp/shiptext.sock"
info = true
```

Load it with `shiptext --config config.toml`.
