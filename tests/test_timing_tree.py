from shiptext.terminal import _performance_color, _timing_tree_lines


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


def test_performance_gradient_includes_purple_and_dark_purple():
    assert _performance_color(0.40) == (255, 0, 0)
    assert _performance_color(0.15) == (180, 0, 220)
    assert _performance_color(0.0) == (35, 0, 55)
