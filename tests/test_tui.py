import time
from typing import cast

import pytest
from rich.console import Console
from rich.console import Group
from rich.text import Text

import zazaki_ping.tui as tui_module
from zazaki_ping.config import Config
from zazaki_ping.probe import ProbeResult
from zazaki_ping.tui import (
    CATPPUCCIN_MOCHA,
    _live_chart_gradient_style,
    TuiState,
    build_layout,
    build_live_block,
    classify_result,
    determine_exit_code,
    format_final_summary,
    render_chart_panel,
    render_events_panel,
    render_live_chart,
    render_live_events,
    render_live_summary,
    render_summary_panel,
    run_live,
    run_tui,
)


def table_row_count(panel) -> int:
    return len(getattr(panel.renderable, "rows"))


def table_column_cells(panel, index: int):
    return getattr(panel.renderable.columns[index], "_cells")


def visible_event_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if "host" in line and "ms" in line]


def recent_events_section(text: str) -> str:
    start = text.index("Recent Events")
    end = text.find("Summary", start + 1)
    if end == -1:
        end = len(text)
    return text[start:end]


def live_chart_section(text: str) -> str:
    start = text.index("Live Chart")
    end = text.index("Recent Events") if "Recent Events" in text else len(text)
    return text[start:end]


def latency_chart_section(text: str) -> str:
    start = text.index("Latency Chart")
    end = text.index("Recent Events") if "Recent Events" in text else len(text)
    return text[start:end]


def summary_section(text: str) -> str:
    start = text.index("Summary")
    end = text.index("Live Chart") if "Live Chart" in text else len(text)
    return text[start:end]


def non_empty_line_count(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.strip())


@pytest.mark.parametrize(
    ("max_history", "max_events"),
    [
        (0, 1),
        (1, 0),
        (-1, 1),
        (1, -1),
    ],
)
def test_tui_state_rejects_non_positive_capacities(max_history, max_events):
    with pytest.raises(ValueError):
        TuiState(max_history=max_history, max_events=max_events)


def test_tui_state_keeps_recent_history_only_and_updates_metrics():
    state = TuiState(max_history=3, max_events=2)

    for seq in range(1, 5):
        state.add_result(
            ProbeResult(
                seq=seq,
                latency_ms=float(seq),
                status_code=200,
                error=None if seq < 4 else "TimeoutError",
                content_type="text/plain",
                host="127.0.0.1",
            )
        )

    assert [item.seq for item in state.history] == [2, 3, 4]
    assert [item.seq for item in state.events] == [3, 4]
    assert state.metrics.total == 4
    assert state.metrics.ok == 3
    assert state.metrics.errors == 1


def test_tui_state_add_result_updates_threshold_counts_with_cfg():
    cfg = Config(url="https://example.com", warn_threshold=10.0, crit_threshold=20.0)
    state = TuiState(max_history=10, max_events=10)

    state.add_result(ProbeResult(1, 15.0, 200, None, "text/plain", "host"), cfg=cfg)
    assert state.warn_violations == 1
    assert state.crit_violations == 0

    state.add_result(ProbeResult(2, 25.0, 200, None, "text/plain", "host"), cfg=cfg)
    assert state.warn_violations == 1
    assert state.crit_violations == 1

    state.add_result(ProbeResult(3, 0.0, None, "TimeoutError", None, "host"), cfg=cfg)
    assert state.warn_violations == 1
    assert state.crit_violations == 1
    assert state.metrics.total == 3
    assert state.metrics.errors == 1


def test_classify_result_marks_warn_crit_and_error():
    cfg = Config(url="https://example.com", warn_threshold=10.0, crit_threshold=20.0)

    ok = ProbeResult(1, 5.0, 200, None, "text/plain", "host")
    warn = ProbeResult(2, 15.0, 200, None, "text/plain", "host")
    crit = ProbeResult(3, 25.0, 200, None, "text/plain", "host")
    err = ProbeResult(4, 0.0, None, "TimeoutError", None, "host")

    assert classify_result(ok, cfg) == "ok"
    assert classify_result(warn, cfg) == "warn"
    assert classify_result(crit, cfg) == "crit"
    assert classify_result(err, cfg) == "error"


def test_format_final_summary_includes_threshold_counts():
    cfg = Config(url="https://example.com", interval=1.0, timeout=5.0)
    state = TuiState(max_history=10, max_events=10)

    state.warn_violations = 2
    state.crit_violations = 1
    state.metrics.total = 4
    state.metrics.ok = 3
    state.metrics.errors = 1
    state.metrics.min_latency_ms = 10.0
    state.metrics.max_latency_ms = 30.0
    state.metrics.total_latency_ms = 60.0

    summary = format_final_summary(cfg, state)

    assert "https://example.com" in summary
    assert "4 probes, 3 ok, 1 errors" in summary
    assert "Threshold violations: 2 warnings, 1 critical" in summary


def test_build_layout_contains_expected_section_titles():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)

    layout = build_layout(cfg, state, width=80, height=24)

    console = Console(record=True, width=80)
    console.print(layout)
    text = console.export_text()

    assert "Latency Chart" in text
    assert "Recent Events" in text
    assert "Summary" in text


def test_build_layout_renders_summary_footer_content_without_clipping():
    cfg = Config(url="https://example.com", interval=1.0, timeout=5.0)
    state = TuiState(max_history=10, max_events=10)
    state.warn_violations = 2
    state.crit_violations = 1
    state.metrics.total = 4
    state.metrics.ok = 3
    state.metrics.errors = 1
    state.metrics.min_latency_ms = 10.0
    state.metrics.max_latency_ms = 30.0
    state.metrics.total_latency_ms = 60.0

    layout = build_layout(cfg, state, width=80, height=24)

    console = Console(record=True, width=80, height=24)
    console.print(layout)
    text = console.export_text()

    assert "min 10.000  mean 20.000  max 30.000" in text
    assert "warnings 2  critical 1" in text


def test_build_layout_keeps_multiple_event_rows_visible_on_24_line_terminal():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=20, max_events=20)

    for seq in range(1, 16):
        state.add_result(ProbeResult(seq, float(seq), 200, None, "text/plain", "host"))

    layout = build_layout(cfg, state, width=80, height=24)

    console = Console(record=True, width=80, height=24)
    console.print(layout)
    text = console.export_text()

    assert len(visible_event_lines(text)) == 7


def test_build_layout_height_24_keeps_latency_chart_to_five_plot_rows():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=20, max_events=20)

    for seq in range(1, 10):
        state.add_result(ProbeResult(seq, float(seq), 200, None, "text/plain", "host"))

    layout = build_layout(cfg, state, width=80, height=24)

    console = Console(record=True, width=80, height=24)
    console.print(layout)
    chart = latency_chart_section(console.export_text())

    assert non_empty_line_count(chart) <= 10


def test_build_layout_height_18_keeps_summary_latency_and_threshold_info_visible():
    cfg = Config(url="https://example.com", interval=1.0, timeout=5.0)
    state = TuiState(max_history=10, max_events=10)
    state.warn_violations = 2
    state.crit_violations = 1
    state.metrics.total = 4
    state.metrics.ok = 3
    state.metrics.errors = 1
    state.metrics.min_latency_ms = 10.0
    state.metrics.max_latency_ms = 30.0
    state.metrics.total_latency_ms = 60.0

    layout = build_layout(cfg, state, width=80, height=18)

    console = Console(record=True, width=80, height=18)
    console.print(layout)
    text = console.export_text()

    assert "min 10.000  mean 20.000  max 30.000" in text
    assert "warnings 2  critical 1" in text


def test_build_layout_height_18_keeps_more_recent_event_rows_visible():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=20, max_events=20)

    for seq in range(1, 12):
        state.add_result(ProbeResult(seq, float(seq), 200, None, "text/plain", f"host-{seq}"))

    layout = build_layout(cfg, state, width=80, height=18)

    console = Console(record=True, width=80, height=18)
    console.print(layout)
    text = console.export_text()

    assert len(visible_event_lines(text)) >= 4


def test_render_events_panel_height_7_prefers_compact_mode_for_more_rows():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=20, max_events=20)

    for seq in range(1, 8):
        state.add_result(ProbeResult(seq, float(seq), 200, None, "text/plain", f"host-{seq}"))

    panel = render_events_panel(cfg, state, height=7)

    console = Console(record=True, width=80, height=7)
    console.print(panel)
    text = console.export_text()

    assert "Seq" not in text
    assert len(visible_event_lines(text)) >= 4


def test_render_events_panel_medium_width_prefers_compact_mode_over_table():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=20, max_events=20)

    for seq in range(1, 7):
        state.add_result(ProbeResult(seq, float(seq), 200, None, "text/plain", f"host-{seq}"))

    panel = render_events_panel(cfg, state, height=9, width=68)

    console = Console(record=True, width=68, height=9)
    console.print(panel)
    text = console.export_text()

    assert "Seq" not in text
    assert "host-6" in text


def test_render_events_panel_height_13_shows_seven_rows_with_bottom_border():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=20, max_events=20)

    for seq in range(1, 12):
        state.add_result(ProbeResult(seq, float(seq), 200, None, "text/plain", f"host-{seq}"))

    panel = render_events_panel(cfg, state, height=13, width=120)

    console = Console(record=True, width=120, height=30)
    console.print(panel)
    text = console.export_text()
    lines = text.rstrip("\n").splitlines()

    assert table_row_count(panel) == 7
    assert len([line for line in lines if "host-" in line]) == 7
    assert lines[-1].startswith("╰")


def test_render_events_panel_narrow_width_uses_shorter_event_lines():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=20, max_events=20)
    state.add_result(
        ProbeResult(
            1,
            0.0,
            None,
            "VeryLongErrorStatusThatKeepsWrappingForever",
            None,
            "very-long-hostname.example.internal",
        )
    )

    panel = render_events_panel(cfg, state, height=6, width=36)

    console = Console(record=True, width=36, height=6)
    console.print(panel)
    text = console.export_text()

    assert "very-long-hostname.example.internal" not in text
    assert "VeryLongErrorStatusThatKeepsWrappingForever" not in text
    assert "[1]" in text
    assert "…" in text


def test_build_layout_height_12_keeps_recent_events_useful():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=20, max_events=20)

    for seq in range(1, 6):
        state.add_result(ProbeResult(seq, float(seq), 200, None, "text/plain", "host"))

    layout = build_layout(cfg, state, width=80, height=12)

    console = Console(record=True, width=80, height=12)
    console.print(layout)
    section = recent_events_section(console.export_text())

    assert "Recent Events" in section
    assert "host" in section or "5.000ms" in section or "[5]" in section


def test_build_layout_height_10_keeps_recent_events_useful():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=20, max_events=20)

    for seq in range(1, 4):
        state.add_result(ProbeResult(seq, float(seq), 200, None, "text/plain", "host"))

    layout = build_layout(cfg, state, width=80, height=10)

    console = Console(record=True, width=80, height=10)
    console.print(layout)
    section = recent_events_section(console.export_text())

    assert "Recent Events" in section
    assert "host" in section or "3.000ms" in section or "[3]" in section


def test_render_chart_panel_handles_mixed_success_and_error_results():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(2, 0.0, None, "TimeoutError", None, "host"))

    panel = render_chart_panel(cfg, state, width=60, height=10)

    console = Console(record=True, width=60)
    console.print(panel)
    text = console.export_text()

    assert "Latency Chart" in text


def test_render_chart_panel_all_errors_avoids_fake_latency_labels():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 0.0, None, "TimeoutError", None, "host"))
    state.add_result(ProbeResult(2, 0.0, None, "ConnectionError", None, "host"))

    panel = render_chart_panel(cfg, state, width=60, height=10)

    console = Console(record=True, width=60)
    console.print(panel)
    text = console.export_text()

    assert "Latency Chart" in text
    assert "errors only" in text
    assert "max 1.0ms" not in text
    assert "mid 0.5ms" not in text
    assert "min 0.0ms" not in text


def test_render_chart_panel_height_changes_rendered_shape():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(2, 20.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(3, 30.0, 200, None, "text/plain", "host"))

    short_panel = render_chart_panel(cfg, state, width=60, height=5)
    tall_panel = render_chart_panel(cfg, state, width=60, height=9)

    short_console = Console(record=True, width=60)
    short_console.print(short_panel)
    short_text = short_console.export_text()

    tall_console = Console(record=True, width=60)
    tall_console.print(tall_panel)
    tall_text = tall_console.export_text()

    assert len(short_text.splitlines()) < len(tall_text.splitlines())


def test_render_chart_panel_expands_to_requested_width():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "host"))

    panel = render_chart_panel(cfg, state, width=60, height=9)

    assert panel.width == 60


def test_render_chart_panel_places_axis_labels_on_left_side():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 300.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(2, 150.0, 200, None, "text/plain", "host"))

    panel = render_chart_panel(cfg, state, width=60, height=8)
    rows = list(getattr(panel.renderable, "renderables"))

    assert rows[0].plain.startswith("max 300.0ms |")
    assert rows[len(rows) // 2].plain.startswith("mid 225.0ms |")
    assert rows[-1].plain.startswith("min 150.0ms |")


def test_render_chart_panel_uses_gradient_styles_for_success_levels():
    cfg = Config(url="https://example.com", warn_threshold=15.0, crit_threshold=25.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "ok-host"), cfg=cfg)
    state.add_result(ProbeResult(2, 20.0, 200, None, "text/plain", "warn-host"), cfg=cfg)
    state.add_result(ProbeResult(3, 30.0, 200, None, "text/plain", "crit-host"), cfg=cfg)

    panel = render_chart_panel(cfg, state, width=60, height=10)
    plot_rows = list(getattr(panel.renderable, "renderables"))
    styles = {
        span.style
        for row in plot_rows
        for span in row.spans
        if span.style in CATPPUCCIN_MOCHA.values()
    }

    assert CATPPUCCIN_MOCHA["blue"] in styles
    assert CATPPUCCIN_MOCHA["green"] in styles
    assert CATPPUCCIN_MOCHA["yellow"] in styles or CATPPUCCIN_MOCHA["mauve"] in styles
    assert CATPPUCCIN_MOCHA["red"] in styles


def test_render_chart_panel_no_longer_uses_top_label_rows():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(2, 20.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(3, 30.0, 200, None, "text/plain", "host"))

    panel = render_chart_panel(cfg, state, width=60, height=9)

    assert len(getattr(panel.renderable, "renderables")) == 7


def test_render_events_panel_adapts_to_available_height():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=20, max_events=20)

    for seq in range(1, 16):
        state.add_result(ProbeResult(seq, float(seq), 200, None, "text/plain", "host"))

    tall_panel = render_events_panel(cfg, state, height=20)
    short_panel = render_events_panel(cfg, state, height=13)

    assert table_row_count(tall_panel) == 14
    assert table_row_count(tall_panel) > 10
    assert table_row_count(short_panel) == 7


def test_render_events_panel_shows_time_ip_and_event_markers():
    cfg = Config(url="https://example.com", warn_threshold=15.0)
    state = TuiState(max_history=10, max_events=10)
    results = [
        ProbeResult(
            1,
            20.0,
            200,
            None,
            "text/plain",
            "alpha.example",
            event_time=1713700800.0,
            ip_address="203.0.113.10",
        ),
        ProbeResult(
            2,
            50.0,
            200,
            None,
            "text/plain",
            "beta.example",
            event_time=1713700801.0,
            ip_address="203.0.113.11",
        ),
        ProbeResult(
            3,
            5.0,
            200,
            None,
            "text/plain",
            "gamma.example",
            event_time=1713700802.0,
            ip_address="203.0.113.12",
        ),
        ProbeResult(
            4,
            0.0,
            None,
            "TimeoutError",
            None,
            "delta.example",
            event_time=1713700803.0,
            ip_address="203.0.113.13",
        ),
    ]

    for result in results:
        state.add_result(result, cfg=cfg)

    panel = render_events_panel(cfg, state, height=10)

    console = Console(record=True, width=100)
    console.print(panel)
    text = console.export_text()

    assert "Time" in text
    assert "Host / IP" in text
    assert "Mark" in text
    assert time.strftime("%H:%M:%S", time.localtime(1713700801.0)) in text
    assert "203.0.113.11" in text
    assert "PEAK" in text
    assert "LOW" in text
    assert "JUMP" in text
    assert "ERR" in text


def test_render_events_panel_uses_distinct_marker_colors():
    cfg = Config(url="https://example.com", warn_threshold=15.0)
    state = TuiState(max_history=10, max_events=10)
    results = [
        ProbeResult(
            1,
            20.0,
            200,
            None,
            "text/plain",
            "alpha.example",
            event_time=1713700800.0,
            ip_address="203.0.113.10",
        ),
        ProbeResult(
            2,
            50.0,
            200,
            None,
            "text/plain",
            "beta.example",
            event_time=1713700801.0,
            ip_address="203.0.113.11",
        ),
        ProbeResult(
            3,
            5.0,
            200,
            None,
            "text/plain",
            "gamma.example",
            event_time=1713700802.0,
            ip_address="203.0.113.12",
        ),
        ProbeResult(
            4,
            0.0,
            None,
            "TimeoutError",
            None,
            "delta.example",
            event_time=1713700803.0,
            ip_address="203.0.113.13",
        ),
    ]

    for result in results:
        state.add_result(result, cfg=cfg)

    panel = render_events_panel(cfg, state, height=10)
    mark_cells = table_column_cells(panel, -1)
    marker_styles = {
        span.style
        for cell in mark_cells
        if isinstance(cell, Text)
        for span in cell.spans
        if span.style is not None
    }

    assert CATPPUCCIN_MOCHA["peach"] in marker_styles
    assert CATPPUCCIN_MOCHA["teal"] in marker_styles
    assert CATPPUCCIN_MOCHA["mauve"] in marker_styles
    assert CATPPUCCIN_MOCHA["maroon"] in marker_styles


def test_render_events_panel_uses_distinct_colors_per_data_column():
    cfg = Config(url="https://example.com", warn_threshold=15.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(
        ProbeResult(
            1,
            50.0,
            200,
            None,
            "text/plain",
            "beta.example",
            event_time=1713700801.0,
            ip_address="203.0.113.11",
        ),
        cfg=cfg,
    )

    panel = render_events_panel(cfg, state, height=8)
    console = Console(record=True, width=100, color_system="truecolor")
    console.print(panel)
    styled_text = console.export_text(styles=True)

    def ansi_truecolor(hex_color: str, text: str) -> str:
        red = int(hex_color[1:3], 16)
        green = int(hex_color[3:5], 16)
        blue = int(hex_color[5:7], 16)
        return f"\x1b[38;2;{red};{green};{blue}m{text}\x1b[0m"

    assert ansi_truecolor(CATPPUCCIN_MOCHA["lavender"], "1") in styled_text
    assert ansi_truecolor(CATPPUCCIN_MOCHA["subtext1"], "20:00:01") in styled_text
    assert ansi_truecolor(CATPPUCCIN_MOCHA["blue"], "beta.example / 203.0.113.11") in styled_text
    assert ansi_truecolor(CATPPUCCIN_MOCHA["yellow"], "200") in styled_text
    assert ansi_truecolor(CATPPUCCIN_MOCHA["peach"], "50.000ms") in styled_text


def test_exports_renderers_from_split_modules():
    from zazaki_ping import tui_chart, tui_events

    assert tui_module.render_chart_panel is tui_chart.render_chart_panel
    assert tui_module.render_live_chart is tui_chart.render_live_chart
    assert tui_module._live_chart_gradient_style is tui_chart._live_chart_gradient_style
    assert tui_module.render_events_panel is tui_events.render_events_panel
    assert tui_module.render_live_events is tui_events.render_live_events


def test_event_module_split_keeps_recent_events_behavior():
    from zazaki_ping import tui_events

    cfg = Config(url="https://example.com", warn_threshold=15.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(
        ProbeResult(
            1,
            50.0,
            200,
            None,
            "text/plain",
            "beta.example",
            event_time=1713700801.0,
            ip_address="203.0.113.11",
        ),
        cfg=cfg,
    )

    panel = tui_events.render_events_panel(cfg, state, height=8)
    console = Console(record=True, width=100)
    console.print(panel)
    text = console.export_text()

    assert "Time" in text
    assert "Host / IP" in text
    assert "PEAK" in text


def test_recent_events_uses_shared_field_helpers():
    from zazaki_ping import result_format
    from zazaki_ping import tui_events

    assert tui_events.event_time_text is result_format.format_event_time
    assert tui_events.event_host_ip_text is result_format.format_host_ip


def test_chart_module_split_keeps_chart_exports():
    from zazaki_ping import tui_chart

    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "host"))

    panel = tui_chart.render_live_chart(cfg, state, width=60, height=4)
    assert panel.title == "Live Chart"
    assert tui_chart._live_chart_gradient_style("ok", 0, 12) == CATPPUCCIN_MOCHA["blue"]


def test_summary_module_split_keeps_live_summary_export():
    from zazaki_ping import tui_summary

    assert tui_module.render_live_summary is tui_summary.render_live_summary


def test_render_summary_panel_displays_latency_and_threshold_lines():
    cfg = Config(url="https://example.com", interval=1.0, timeout=5.0)
    state = TuiState(max_history=10, max_events=10)
    state.warn_violations = 2
    state.crit_violations = 1
    state.metrics.total = 4
    state.metrics.ok = 3
    state.metrics.errors = 1
    state.metrics.min_latency_ms = 10.0
    state.metrics.max_latency_ms = 30.0
    state.metrics.total_latency_ms = 60.0

    panel = render_summary_panel(cfg, state)

    console = Console(record=True, width=80)
    console.print(panel)
    text = console.export_text()

    assert "min 10.000  mean 20.000  max 30.000" in text
    assert "warnings 2  critical 1" in text


def test_render_live_summary_compacts_at_small_height():
    cfg = Config(url="https://example.com", interval=1.0, timeout=5.0)
    state = TuiState(max_history=10, max_events=10)
    state.warn_violations = 2
    state.crit_violations = 1
    state.metrics.total = 4
    state.metrics.ok = 3
    state.metrics.errors = 1
    state.metrics.min_latency_ms = 10.0
    state.metrics.max_latency_ms = 30.0
    state.metrics.total_latency_ms = 60.0

    panel = render_live_summary(cfg, state, height=2, width=80)

    console = Console(record=True, width=80)
    console.print(panel)
    text = console.export_text()

    assert "Summary" in text
    assert "warnings 2  critical 1" in text
    assert "min 10.000  mean 20.000  max 30.000" in text
    assert "interval 1.0s  timeout 5.0s" not in text


def test_render_live_chart_all_errors_avoids_fake_latency_labels():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 0.0, None, "TimeoutError", None, "host"))
    state.add_result(ProbeResult(2, 0.0, None, "ConnectionError", None, "host"))

    panel = render_live_chart(cfg, state, width=60, height=2)

    console = Console(record=True, width=60)
    console.print(panel)
    text = console.export_text()

    assert "Live Chart" in text
    assert "errors only" in text
    assert "max 1.0ms" not in text
    assert "mid 0.5ms" not in text
    assert "min 0.0ms" not in text


def test_render_live_chart_uses_mocha_gradient_for_success_bars():
    cfg = Config(url="https://example.com", warn_threshold=15.0, crit_threshold=25.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "ok-host"), cfg=cfg)
    state.add_result(ProbeResult(2, 20.0, 200, None, "text/plain", "warn-host"), cfg=cfg)
    state.add_result(ProbeResult(3, 30.0, 200, None, "text/plain", "crit-host"), cfg=cfg)

    panel = render_live_chart(cfg, state, width=60, height=6)
    plot_rows = list(getattr(panel.renderable, "renderables"))
    styles = {
        span.style
        for row in plot_rows
        for span in row.spans
        if span.style in CATPPUCCIN_MOCHA.values()
    }
    all_styles = {
        span.style
        for row in plot_rows
        for span in row.spans
        if span.style is not None
    }

    assert len(styles) >= 4
    assert CATPPUCCIN_MOCHA["blue"] in styles
    assert CATPPUCCIN_MOCHA["green"] in styles
    assert CATPPUCCIN_MOCHA["yellow"] in styles or CATPPUCCIN_MOCHA["mauve"] in styles
    assert CATPPUCCIN_MOCHA["red"] in styles
    assert any(style not in CATPPUCCIN_MOCHA.values() for style in all_styles)


def test_render_live_chart_uses_three_mocha_shades_per_success_level_on_tall_plot():
    cfg = Config(url="https://example.com", warn_threshold=15.0, crit_threshold=25.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "ok-host"), cfg=cfg)
    state.add_result(ProbeResult(2, 20.0, 200, None, "text/plain", "warn-host"), cfg=cfg)
    state.add_result(ProbeResult(3, 30.0, 200, None, "text/plain", "crit-host"), cfg=cfg)

    panel = render_live_chart(cfg, state, width=60, height=8)
    plot_rows = list(getattr(panel.renderable, "renderables"))
    styles = {
        span.style
        for row in plot_rows
        for span in row.spans
        if span.style in CATPPUCCIN_MOCHA.values()
    }

    assert CATPPUCCIN_MOCHA["blue"] in styles
    assert CATPPUCCIN_MOCHA["teal"] in styles
    assert CATPPUCCIN_MOCHA["green"] in styles
    assert CATPPUCCIN_MOCHA["yellow"] in styles
    assert CATPPUCCIN_MOCHA["peach"] in styles
    assert CATPPUCCIN_MOCHA["maroon"] in styles
    assert CATPPUCCIN_MOCHA["red"] in styles


def test_render_live_chart_uses_twelve_row_gradient_anchors_on_taller_plot():
    assert _live_chart_gradient_style("ok", 0, 12) == CATPPUCCIN_MOCHA["blue"]
    assert _live_chart_gradient_style("ok", 4, 12) == CATPPUCCIN_MOCHA["lavender"]
    assert _live_chart_gradient_style("ok", 8, 12) == CATPPUCCIN_MOCHA["teal"]
    assert _live_chart_gradient_style("ok", 11, 12) == CATPPUCCIN_MOCHA["green"]

    assert _live_chart_gradient_style("warn", 0, 12) == CATPPUCCIN_MOCHA["yellow"]
    assert _live_chart_gradient_style("warn", 4, 12) == CATPPUCCIN_MOCHA["peach"]
    assert _live_chart_gradient_style("warn", 8, 12) == CATPPUCCIN_MOCHA["maroon"]
    assert _live_chart_gradient_style("warn", 11, 12) == CATPPUCCIN_MOCHA["red"]

    assert _live_chart_gradient_style("crit", 0, 12) == CATPPUCCIN_MOCHA["mauve"]
    assert _live_chart_gradient_style("crit", 4, 12) == CATPPUCCIN_MOCHA["lavender"]
    assert _live_chart_gradient_style("crit", 8, 12) == CATPPUCCIN_MOCHA["maroon"]
    assert _live_chart_gradient_style("crit", 11, 12) == CATPPUCCIN_MOCHA["red"]


def test_render_live_chart_uses_requested_tall_plot_height():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(2, 20.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(3, 30.0, 200, None, "text/plain", "host"))

    panel = render_live_chart(cfg, state, width=60, height=10)

    assert len(getattr(panel.renderable, "renderables")) == 10


def test_render_live_chart_makes_each_sample_column_wider_than_one_character():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(2, 20.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(3, 30.0, 200, None, "text/plain", "host"))

    panel = render_live_chart(cfg, state, width=60, height=4)
    rows = list(getattr(panel.renderable, "renderables"))

    assert rows[0].plain.endswith("    █ ")
    assert rows[1].plain.endswith("  █ █ ")
    assert rows[-1].plain.endswith("█ █ █ ")


def test_render_live_chart_scales_success_heights_relative_to_current_maximum():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 300.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(2, 150.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(3, 10.0, 200, None, "text/plain", "host"))

    panel = render_live_chart(cfg, state, width=60, height=6)
    rows = list(getattr(panel.renderable, "renderables"))

    assert rows[0].plain.endswith("█     ")
    assert rows[2].plain.endswith("█     ")
    assert rows[3].plain.endswith("█ █   ")
    assert rows[-1].plain.endswith("█ █ █ ")


def test_render_live_chart_adds_simple_left_axis_labels():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 300.0, 200, None, "text/plain", "host"))
    state.add_result(ProbeResult(2, 150.0, 200, None, "text/plain", "host"))

    panel = render_live_chart(cfg, state, width=60, height=6)
    rows = list(getattr(panel.renderable, "renderables"))

    assert rows[0].plain.startswith("300.0 |")
    assert rows[3].plain.startswith("150.0 |")
    assert rows[-1].plain.startswith("  0.0 |")


def test_render_live_chart_uses_twelve_gradient_steps_for_ok_bars():
    styles = {_live_chart_gradient_style("ok", row_index, 12) for row_index in range(12)}

    assert len(styles) == 12
    assert _live_chart_gradient_style("ok", 0, 12) == CATPPUCCIN_MOCHA["blue"]
    assert _live_chart_gradient_style("ok", 11, 12) == CATPPUCCIN_MOCHA["green"]


def test_render_live_chart_caps_tall_ok_bars_to_twelve_discrete_colors():
    styles = [_live_chart_gradient_style("ok", row_index, 24) for row_index in range(24)]

    assert len(set(styles)) == 12


def test_render_live_events_falls_back_to_compact_text():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=20, max_events=20)
    for seq in range(1, 5):
        state.add_result(ProbeResult(seq, float(seq), 200, None, "text/plain", "host"))

    panel = render_live_events(cfg, state, height=2, width=80)

    console = Console(record=True, width=80)
    console.print(panel)
    text = console.export_text()

    assert "Recent Events" in text
    assert "host" in text
    assert "[4]" in text or "4.000ms" in text


def test_build_live_block_contains_all_sections():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "host"))

    block = build_live_block(cfg, state, width=80, height=12)

    console = Console(record=True, width=80)
    console.print(block)
    text = console.export_text()

    assert "Summary" in text
    assert "Live Chart" in text
    assert "Recent Events" in text


def test_build_live_block_small_height_degrades_without_overflow():
    cfg = Config(url="https://example.com", warn_threshold=10.0, crit_threshold=20.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 25.0, 200, None, "text/plain", "host"), cfg=cfg)
    state.add_result(ProbeResult(2, 0.0, None, "TimeoutError", None, "host"), cfg=cfg)

    block = build_live_block(cfg, state, width=80, height=3)

    console = Console(record=True, width=80, height=3)
    console.print(block)
    text = console.export_text()

    assert non_empty_line_count(text) <= 3
    assert "Summary" in text
    assert "Live Chart" in text
    assert "TimeoutError" in text or "errors 1" in text or "critical 1" in text


def test_build_live_block_narrow_width_keeps_status_compact():
    cfg = Config(url="https://example.com/very/long/path/that/should/not/wrap/forever")
    state = TuiState(max_history=10, max_events=10)
    state.warn_violations = 2
    state.crit_violations = 1
    state.metrics.total = 4
    state.metrics.ok = 3
    state.metrics.errors = 1
    state.metrics.min_latency_ms = 10.0
    state.metrics.max_latency_ms = 30.0
    state.metrics.total_latency_ms = 60.0
    state.add_result(ProbeResult(4, 0.0, None, "TimeoutError", None, "host"))

    block = build_live_block(cfg, state, width=24, height=4)

    console = Console(record=True, width=24, height=4)
    console.print(block)
    text = console.export_text()

    assert non_empty_line_count(text) <= 4
    assert "Summary" in text
    assert "ok 3" in text or "errors 1" in text or "w2" in text or "c1" in text


def test_build_live_block_compact_preserves_alert_styles():
    cfg = Config(url="https://example.com", warn_threshold=10.0, crit_threshold=20.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 15.0, 200, None, "text/plain", "warn-host"), cfg=cfg)
    state.add_result(ProbeResult(2, 25.0, 200, None, "text/plain", "crit-host"), cfg=cfg)
    state.add_result(ProbeResult(3, 0.0, None, "TimeoutError", None, "err-host"), cfg=cfg)

    block = build_live_block(cfg, state, width=80, height=4)
    renderables = list(getattr(block, "renderables"))

    assert all(isinstance(renderable, Text) for renderable in renderables)
    assert any(span.style == CATPPUCCIN_MOCHA["yellow"] for span in renderables[2].spans)
    assert any(span.style == CATPPUCCIN_MOCHA["red"] for span in renderables[2].spans)
    assert any(span.style == CATPPUCCIN_MOCHA["maroon"] for span in renderables[2].spans)
    assert renderables[3].style == CATPPUCCIN_MOCHA["maroon"]


def test_build_live_block_height_6_stays_bounded_and_useful():
    cfg = Config(url="https://example.com", warn_threshold=10.0, crit_threshold=20.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 12.0, 200, None, "text/plain", "host"), cfg=cfg)
    state.add_result(ProbeResult(2, 25.0, 200, None, "text/plain", "host"), cfg=cfg)
    state.add_result(ProbeResult(3, 0.0, None, "TimeoutError", None, "host"), cfg=cfg)

    block = build_live_block(cfg, state, width=60, height=6)

    console = Console(record=True, width=60, height=6)
    console.print(block)
    text = console.export_text()

    assert non_empty_line_count(text) <= 6
    assert "Summary" in text
    assert "Live Chart" in text
    assert "Recent Events" in text
    assert "TimeoutError" in text or "critical 1" in text or "err 1" in text


def test_build_live_block_compact_mode_shows_multiple_recent_events_when_height_allows():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    for seq in range(1, 6):
        state.add_result(ProbeResult(seq, float(seq), 200, None, "text/plain", f"host-{seq}"))

    block = build_live_block(cfg, state, width=80, height=6)

    console = Console(record=True, width=80, height=6)
    console.print(block)
    text = console.export_text()

    assert "Recent Events" in text
    assert "[3]" in text
    assert "[4]" in text
    assert "[5]" in text


def test_build_live_block_height_8_stays_bounded_in_normal_layout():
    cfg = Config(url="https://example.com", warn_threshold=10.0, crit_threshold=20.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 12.0, 200, None, "text/plain", "alpha-host"), cfg=cfg)
    state.add_result(ProbeResult(2, 25.0, 200, None, "text/plain", "beta-host"), cfg=cfg)
    state.add_result(ProbeResult(3, 0.0, None, "TimeoutError", None, "gamma-host"), cfg=cfg)

    block = build_live_block(cfg, state, width=80, height=8)

    console = Console(record=True, width=80, height=8)
    console.print(block)
    text = console.export_text()

    assert non_empty_line_count(text) <= 8
    assert "Summary" in text
    assert "Live Chart" in text
    assert "Recent Events" in text


def test_render_live_events_regular_height_includes_host():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "api-1.example"))
    state.add_result(ProbeResult(2, 12.0, 200, None, "text/plain", "api-2.example"))

    panel = render_live_events(cfg, state, width=80, height=5)

    console = Console(record=True, width=80)
    console.print(panel)
    text = console.export_text()

    assert "Recent Events" in text
    assert "Host" in text
    assert "api-2.example" in text


def test_render_live_events_regular_height_applies_severity_styles():
    cfg = Config(url="https://example.com", warn_threshold=10.0, crit_threshold=20.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 5.0, 200, None, "text/plain", "ok-host"), cfg=cfg)
    state.add_result(ProbeResult(2, 15.0, 200, None, "text/plain", "warn-host"), cfg=cfg)
    state.add_result(ProbeResult(3, 25.0, 200, None, "text/plain", "crit-host"), cfg=cfg)
    state.add_result(ProbeResult(4, 0.0, None, "TimeoutError", None, "err-host"), cfg=cfg)

    panel = render_live_events(cfg, state, width=80, height=7)
    row_styles = [getattr(row, "style", None) for row in getattr(panel.renderable, "rows")]

    assert CATPPUCCIN_MOCHA["green"] in row_styles
    assert CATPPUCCIN_MOCHA["yellow"] in row_styles
    assert CATPPUCCIN_MOCHA["red"] in row_styles
    assert CATPPUCCIN_MOCHA["maroon"] in row_styles


def test_render_live_events_compact_text_applies_severity_styles():
    cfg = Config(url="https://example.com", warn_threshold=10.0, crit_threshold=20.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 15.0, 200, None, "text/plain", "warn-host"), cfg=cfg)
    state.add_result(ProbeResult(2, 25.0, 200, None, "text/plain", "crit-host"), cfg=cfg)
    state.add_result(ProbeResult(3, 0.0, None, "TimeoutError", None, "err-host"), cfg=cfg)

    panel = render_live_events(cfg, state, width=80, height=3)
    line_styles = [getattr(line, "style", None) for line in getattr(panel.renderable, "renderables")]

    assert CATPPUCCIN_MOCHA["yellow"] in line_styles
    assert CATPPUCCIN_MOCHA["red"] in line_styles
    assert CATPPUCCIN_MOCHA["maroon"] in line_styles


def test_render_live_events_compact_text_shows_time_ip_and_markers():
    cfg = Config(url="https://example.com", warn_threshold=15.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(
        ProbeResult(
            1,
            20.0,
            200,
            None,
            "text/plain",
            "alpha.example",
            event_time=1713700800.0,
            ip_address="203.0.113.10",
        ),
        cfg=cfg,
    )
    state.add_result(
        ProbeResult(
            2,
            50.0,
            200,
            None,
            "text/plain",
            "beta.example",
            event_time=1713700801.0,
            ip_address="203.0.113.11",
        ),
        cfg=cfg,
    )
    state.add_result(
        ProbeResult(
            3,
            0.0,
            None,
            "TimeoutError",
            None,
            "gamma.example",
            event_time=1713700802.0,
            ip_address="203.0.113.12",
        ),
        cfg=cfg,
    )

    panel = render_live_events(cfg, state, width=100, height=3)

    console = Console(record=True, width=100)
    console.print(panel)
    text = console.export_text()

    assert time.strftime("%H:%M:%S", time.localtime(1713700801.0)) in text
    assert "203.0.113.11" in text
    assert "PEAK" in text or "JUMP" in text
    assert "ERR" in text


def test_render_live_events_regular_height_narrow_width_stays_useful():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(
        ProbeResult(
            1,
            0.0,
            None,
            "VeryLongErrorStatusThatShouldStillShowSomethingUseful",
            None,
            "very-long-hostname.example.internal",
        )
    )
    state.add_result(
        ProbeResult(
            2,
            12.0,
            200,
            None,
            "text/plain",
            "another-very-long-hostname.example.internal",
        )
    )

    panel = render_live_events(cfg, state, width=36, height=5)

    console = Console(record=True, width=36, height=5)
    console.print(panel)
    text = console.export_text()

    assert non_empty_line_count(text) <= 8
    assert "Recent Events" in text
    assert "Status" in text
    assert "200" in text or "Error" in text or "12.000ms" in text or "VeryLongE" in text


def test_render_live_events_height_3_uses_compact_text_not_header_only_table():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "api-1.example"))
    state.add_result(ProbeResult(2, 0.0, None, "TimeoutError", None, "api-2.example"))

    panel = render_live_events(cfg, state, width=80, height=3)

    console = Console(record=True, width=80)
    console.print(panel)
    text = console.export_text()

    assert "Recent Events" in text
    assert "Seq" not in text
    assert "api-2.example" in text or "TimeoutError" in text


def test_build_live_block_taller_height_renders_richer_live_chart():
    cfg = Config(url="https://example.com", warn_threshold=15.0, crit_threshold=25.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "alpha-host"), cfg=cfg)
    state.add_result(ProbeResult(2, 20.0, 200, None, "text/plain", "beta-host"), cfg=cfg)
    state.add_result(ProbeResult(3, 30.0, 200, None, "text/plain", "gamma-host"), cfg=cfg)

    short_block = build_live_block(cfg, state, width=80, height=9)
    tall_block = build_live_block(cfg, state, width=80, height=14)

    short_console = Console(record=True, width=80, height=9)
    short_console.print(short_block)
    short_chart = live_chart_section(short_console.export_text())

    tall_console = Console(record=True, width=80, height=14)
    tall_console.print(tall_block)
    tall_chart = live_chart_section(tall_console.export_text())

    assert non_empty_line_count(short_chart) < non_empty_line_count(tall_chart)


def test_build_live_block_regular_layout_expands_live_chart_detail_on_tall_terminals():
    cfg = Config(url="https://example.com", warn_threshold=15.0, crit_threshold=25.0)
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "alpha-host"), cfg=cfg)
    state.add_result(ProbeResult(2, 20.0, 200, None, "text/plain", "beta-host"), cfg=cfg)
    state.add_result(ProbeResult(3, 30.0, 200, None, "text/plain", "gamma-host"), cfg=cfg)

    block = build_live_block(cfg, state, width=80, height=30)

    console = Console(record=True, width=80, height=30)
    console.print(block)
    chart = live_chart_section(console.export_text())
    plot_lines = [line for line in chart.splitlines() if "█" in line or "x" in line]

    assert len(plot_lines) >= 8


def test_build_live_block_regular_layout_fits_boundary_high_terminal_height():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=30, max_events=30)
    for seq in range(1, 11):
        state.add_result(ProbeResult(seq, float(seq) * 10, 200, None, "text/plain", f"host-{seq}"))

    block = build_live_block(cfg, state, width=80, height=24)

    console = Console(record=True, width=80, height=24)
    console.print(block)
    text = console.export_text()

    assert len(text.rstrip("\n").splitlines()) <= 24


def test_build_live_block_regular_layout_caps_recent_events_height_to_eight_rows():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=30, max_events=30)
    for seq in range(1, 21):
        state.add_result(ProbeResult(seq, float(seq), 200, None, "text/plain", f"host-{seq}"))

    block = build_live_block(cfg, state, width=80, height=30)

    console = Console(record=True, width=80, height=30)
    console.print(block)
    text = console.export_text()
    recent = recent_events_section(text)

    assert recent.count("host-") <= 8


def test_build_live_block_regular_layout_keeps_recent_events_default_height_when_empty():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=30, max_events=30)

    block = build_live_block(cfg, state, width=80, height=30)

    console = Console(record=True, width=80, height=30)
    console.print(block)
    text = console.export_text()
    recent = recent_events_section(text)

    assert non_empty_line_count(recent) <= 11
    assert "Recent Events" in recent
    assert "waiting for events" in recent


def test_build_live_block_regular_layout_empty_state_avoids_large_blank_tail():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=30, max_events=30)
    height = 30

    block = build_live_block(cfg, state, width=80, height=height)

    console = Console(record=True, width=80, height=height)
    console.print(block)
    text = console.export_text()
    rendered_lines = len(text.rstrip("\n").splitlines())

    assert 0 <= height - rendered_lines <= 1


def test_build_live_block_regular_layout_keeps_summary_compact():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=30, max_events=30)
    for seq in range(1, 6):
        state.add_result(ProbeResult(seq, float(seq) * 10, 200, None, "text/plain", f"host-{seq}"))

    block = build_live_block(cfg, state, width=80, height=30)

    console = Console(record=True, width=80, height=30)
    console.print(block)
    text = console.export_text()
    summary = summary_section(text)

    assert non_empty_line_count(summary) <= 5


def test_build_live_block_regular_layout_does_not_pad_terminal_remainder_with_blank_lines():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=30, max_events=30)
    for seq in range(1, 11):
        state.add_result(ProbeResult(seq, float(seq) * 10, 200, None, "text/plain", f"host-{seq}"))

    height = 40
    block = build_live_block(cfg, state, width=80, height=height)

    console = Console(record=True, width=80, height=height)
    console.print(block)
    text = console.export_text()
    rendered_lines = len(text.rstrip("\n").splitlines())

    assert 0 <= height - rendered_lines <= 1


def test_build_live_block_regular_layout_returns_compact_group_not_full_height_layout():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(ProbeResult(1, 10.0, 200, None, "text/plain", "host-1"))

    block = build_live_block(cfg, state, width=80, height=30)

    assert isinstance(block, Group)


def test_live_block_orchestration_helper():
    assert hasattr(tui_module, "_build_live_sections")


def test_render_live_events_compact_text_truncates_on_narrow_width():
    cfg = Config(url="https://example.com")
    state = TuiState(max_history=10, max_events=10)
    state.add_result(
        ProbeResult(
            1,
            0.0,
            None,
            "VeryLongErrorStatusThatKeepsWrappingForever",
            None,
            "host",
        )
    )

    panel = render_live_events(cfg, state, height=2, width=24)

    console = Console(record=True, width=24)
    console.print(panel)
    text = console.export_text()

    assert non_empty_line_count(text) <= 3
    assert "Recent Events" in text
    assert "…" in text
    assert "VeryLongErrorStatusThatKeepsWrappingForever" not in text


def test_determine_exit_code_prefers_critical_then_warning_then_success():
    state = TuiState(max_history=10, max_events=10)

    assert determine_exit_code(state) == 0

    state.warn_violations = 1
    assert determine_exit_code(state) == 1

    state.crit_violations = 1
    assert determine_exit_code(state) == 2


def test_run_tui_handles_ctrl_c_and_prints_final_summary(monkeypatch, capsys):
    results = [
        ProbeResult(1, 15.0, 200, None, "text/plain", "host"),
    ]

    def fake_probe_stream(cfg):
        yield from results
        raise KeyboardInterrupt

    updates = []

    class FakeLive:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def update(self, renderable):
            updates.append(renderable)

    monkeypatch.setattr("zazaki_ping.tui.Live", FakeLive)

    exit_code = run_tui(
        Config(url="https://example.com", count=1, warn_threshold=10.0, output="tui"),
        probe_stream_fn=fake_probe_stream,
    )

    out = capsys.readouterr().out
    assert exit_code == 1
    assert len(updates) >= 2
    assert "Threshold violations: 1 warnings, 0 critical" in out
    assert "1 probes, 1 ok, 0 errors" in out


def test_run_tui_returns_critical_exit_code(monkeypatch, capsys):
    results = [
        ProbeResult(1, 25.0, 200, None, "text/plain", "host"),
    ]

    def fake_probe_stream(cfg):
        return iter(results)

    updates = []

    class FakeLive:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def update(self, renderable):
            updates.append(renderable)

    monkeypatch.setattr("zazaki_ping.tui.Live", FakeLive)

    exit_code = run_tui(
        Config(
            url="https://example.com",
            count=1,
            warn_threshold=10.0,
            crit_threshold=20.0,
            output="tui",
        ),
        probe_stream_fn=fake_probe_stream,
    )

    out = capsys.readouterr().out
    assert exit_code == 2
    assert len(updates) >= 2
    assert "Threshold violations: 0 warnings, 1 critical" in out


def test_run_tui_returns_warning_exit_code_for_probe_errors(monkeypatch, capsys):
    results = [
        ProbeResult(1, 0.0, None, "TimeoutError", None, "host"),
    ]

    def fake_probe_stream(cfg):
        return iter(results)

    updates = []

    class FakeLive:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def update(self, renderable):
            updates.append(renderable)

    monkeypatch.setattr("zazaki_ping.tui.Live", FakeLive)

    exit_code = run_tui(
        Config(url="https://example.com", count=1, output="tui"),
        probe_stream_fn=fake_probe_stream,
    )

    out = capsys.readouterr().out
    assert exit_code == 1
    assert len(updates) >= 2
    assert "1 probes, 0 ok, 1 errors" in out


def test_run_tui_uses_actual_console_width_and_reserves_two_rows(monkeypatch):
    results = [
        ProbeResult(1, 10.0, 200, None, "text/plain", "host"),
    ]
    seen_dimensions = []

    def fake_probe_stream(cfg):
        return iter(results)

    class FakeConsole:
        def __init__(self):
            self.size = type("Size", (), {"width": 40, "height": 12})()

        def print(self, *args, **kwargs):
            return None

    class FakeLive:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def update(self, renderable, *, refresh=False):
            return None

    def fake_build_layout(cfg, state, width, height):
        seen_dimensions.append((width, height))
        return object()

    monkeypatch.setattr("zazaki_ping.tui.Console", FakeConsole)
    monkeypatch.setattr("zazaki_ping.tui.Live", FakeLive)
    monkeypatch.setattr("zazaki_ping.tui.build_layout", fake_build_layout)

    exit_code = run_tui(
        Config(url="https://example.com", count=1, output="tui"),
        probe_stream_fn=fake_probe_stream,
    )

    assert exit_code == 0
    assert seen_dimensions == [(40, 10), (40, 10)]


def test_screen_layout_dimensions_reserve_two_rows_for_border():
    class FakeConsole:
        def __init__(self, width, height):
            self.size = type("Size", (), {"width": width, "height": height})()

    assert tui_module._screen_layout_dimensions(cast(Console, FakeConsole(80, 24))) == (80, 22)
    assert tui_module._screen_layout_dimensions(cast(Console, FakeConsole(40, 1))) == (40, 1)


def test_run_live_handles_ctrl_c_and_prints_summary_after_live_exit(monkeypatch):
    results = [
        ProbeResult(1, 15.0, 200, None, "text/plain", "host"),
    ]
    events = []
    seen_dimensions = []
    seen_live_kwargs = {}
    seen_refresh_flags = []

    def fake_probe_stream(cfg):
        yield from results
        raise KeyboardInterrupt

    class FakeConsole:
        def __init__(self):
            self.size = type("Size", (), {"width": 33, "height": 7})()

        def print(self, message):
            events.append(("print", message))

    class FakeLive:
        def __init__(self, *args, **kwargs):
            seen_live_kwargs.update(kwargs)

        def __enter__(self):
            events.append(("enter", None))
            return self

        def __exit__(self, exc_type, exc, tb):
            events.append(("exit", exc_type))
            return False

        def update(self, renderable, *, refresh=False):
            seen_refresh_flags.append(refresh)
            events.append(("update", renderable))

    def fake_build_live_block(cfg, state, width, height):
        seen_dimensions.append((width, height))
        return {"width": width, "height": height, "total": state.metrics.total}

    monkeypatch.setattr("zazaki_ping.tui.Console", FakeConsole)
    monkeypatch.setattr("zazaki_ping.tui.Live", FakeLive)
    monkeypatch.setattr("zazaki_ping.tui.build_live_block", fake_build_live_block)

    exit_code = run_live(
        Config(url="https://example.com", count=1, warn_threshold=10.0, output="live"),
        probe_stream_fn=fake_probe_stream,
    )

    assert exit_code == 1
    assert seen_dimensions == [(33, 7), (33, 7)]
    assert seen_live_kwargs["screen"] is False
    assert seen_live_kwargs["auto_refresh"] is False
    assert seen_live_kwargs["refresh_per_second"] == 4.0
    assert seen_refresh_flags == [True, True]
    assert [event[0] for event in events[:4]] == ["enter", "update", "update", "exit"]
    assert events[-1][0] == "print"
    assert "Threshold violations: 1 warnings, 0 critical" in events[-1][1]
    assert "1 probes, 1 ok, 0 errors" in events[-1][1]


def test_run_live_returns_critical_exit_code(monkeypatch):
    results = [
        ProbeResult(1, 25.0, 200, None, "text/plain", "host"),
    ]
    printed = []

    def fake_probe_stream(cfg):
        return iter(results)

    class FakeConsole:
        def __init__(self):
            self.size = type("Size", (), {"width": 40, "height": 8})()

        def print(self, message):
            printed.append(message)

    class FakeLive:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def update(self, renderable, *, refresh=False):
            return None

    monkeypatch.setattr("zazaki_ping.tui.Console", FakeConsole)
    monkeypatch.setattr("zazaki_ping.tui.Live", FakeLive)

    exit_code = run_live(
        Config(
            url="https://example.com",
            count=1,
            warn_threshold=10.0,
            crit_threshold=20.0,
            output="live",
        ),
        probe_stream_fn=fake_probe_stream,
    )

    assert exit_code == 2
    assert printed
    assert "Threshold violations: 0 warnings, 1 critical" in printed[-1]


def test_run_live_returns_warning_exit_code_for_probe_errors(monkeypatch):
    results = [
        ProbeResult(1, 0.0, None, "TimeoutError", None, "host"),
    ]
    printed = []

    def fake_probe_stream(cfg):
        return iter(results)

    class FakeConsole:
        def __init__(self):
            self.size = type("Size", (), {"width": 40, "height": 8})()

        def print(self, message):
            printed.append(message)

    class FakeLive:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def update(self, renderable, *, refresh=False):
            return None

    monkeypatch.setattr("zazaki_ping.tui.Console", FakeConsole)
    monkeypatch.setattr("zazaki_ping.tui.Live", FakeLive)

    exit_code = run_live(
        Config(url="https://example.com", count=1, output="live"),
        probe_stream_fn=fake_probe_stream,
    )

    assert exit_code == 1
    assert printed
    assert "1 probes, 0 ok, 1 errors" in printed[-1]


def test_run_live_returns_success_exit_code_and_prints_final_summary(monkeypatch):
    results = [
        ProbeResult(1, 10.0, 200, None, "text/plain", "host"),
        ProbeResult(2, 12.0, 200, None, "text/plain", "host"),
    ]
    printed = []

    def fake_probe_stream(cfg):
        return iter(results)

    class FakeConsole:
        def __init__(self):
            self.size = type("Size", (), {"width": 40, "height": 8})()

        def print(self, message):
            printed.append(message)

    class FakeLive:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def update(self, renderable, *, refresh=False):
            return None

    monkeypatch.setattr("zazaki_ping.tui.Console", FakeConsole)
    monkeypatch.setattr("zazaki_ping.tui.Live", FakeLive)

    exit_code = run_live(
        Config(url="https://example.com", count=2, output="live"),
        probe_stream_fn=fake_probe_stream,
    )

    assert exit_code == 0
    assert printed
    assert "2 probes, 2 ok, 0 errors" in printed[-1]
    assert "Threshold violations: 0 warnings, 0 critical" in printed[-1]
