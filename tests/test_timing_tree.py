from shiptext.terminal import (
    _copy_to_clipboard,
    _interpolate_palette,
    _performance_color,
    _timing_color,
    _timing_tree_lines,
)


def test_timing_tree_preserves_order_and_uses_branch_connectors():
    sections = [
        ("Simulation", 2.0, [("Ships update", 1.0, []), ("Trails update", 1.0, [])]),
        ("Render", 8.0, [("Trails", 6.0, [
            ("Sort", 1.0, []), ("Composite", 5.0, []),
        ])]),
        ("Draw", 1.0, []),
    ]

    lines = _timing_tree_lines(16.0, 60.0, sections)
    rendered = [line for line, _ in lines]

    assert rendered[0].startswith("Frame:")
    assert rendered[1].startswith("├─ Simulation:")
    assert rendered[2].startswith("│  ├─ Ships update:")
    assert rendered[3].startswith("│  └─ Trails update:")
    assert rendered[4].startswith("├─ Render:")
    assert rendered[5].startswith("│  └─ Trails:")
    assert rendered[6].startswith("│     ├─ Sort:")
    assert rendered[7].startswith("│     └─ Composite:")
    assert rendered[8].startswith("└─ Draw:")


def test_performance_palette_matches_requested_hex_stops():
    assert _interpolate_palette(1.0) == (6, 182, 212)
    assert _interpolate_palette(0.9) == (16, 185, 129)
    assert _interpolate_palette(0.6) == (250, 204, 21)
    assert _interpolate_palette(0.3) == (239, 68, 68)
    assert _interpolate_palette(0.0) == (147, 51, 234)
    assert _performance_color(0.0) == (147, 51, 234)
    assert _performance_color(1.0) == (6, 182, 212)


def test_timing_color_uses_purple_at_or_beyond_full_frame_budget():
    assert _timing_color(0.0) == (6, 182, 212)
    assert _timing_color(1.0) == (147, 51, 234)
    assert _timing_color(1.5) == (147, 51, 234)


def test_copy_to_clipboard_uses_osc52(monkeypatch):
    output = []
    monkeypatch.setattr("sys.stdout.write", output.append)
    monkeypatch.setattr("sys.stdout.flush", lambda: None)

    _copy_to_clipboard("shiptext debug")

    assert output[0].startswith(chr(27) + "]52;c;")
    assert output[0].endswith(chr(7))
