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
