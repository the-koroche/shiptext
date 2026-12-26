# shiptext

Animated ASCII ships for your terminal.

## Requirements

- Python 3.11 or newer
- Linux/macOS: a terminal with curses support
- Windows: install the `windows-curses` package

## Run from a checkout

```bash
python -m shiptext
```

Or install the project:

```bash
python -m pip install .
shiptext
```

Press `q`, `Q`, or `Esc` to quit.

## Options

```text
shiptext --help
shiptext --fps 30 --spawnrate 5 --direction both --color cyan
shiptext --info
```

## Configuration

Settings can also be loaded from a TOML file:

```toml
[shiptext]
fps = 60
spawnrate = 10.0
lifetime = 2.5
direction = "both"
color = "randombright"
info = true
```

Load it with `shiptext --config config.toml`.
