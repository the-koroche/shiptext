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

The default is `cubic` with `inout).

## Configuration

Settings can also be loaded from a TOML file:

```toml
[shiptext]
fps = 60
spawnrate = 10.0
lifetime = 2.5
direction = "both"
color = "randombright"
easing = "cubic"
easing_type = "inout"
info = true
```

Load it with `shiptext --config config.toml`.
