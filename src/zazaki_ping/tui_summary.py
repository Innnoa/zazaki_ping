from __future__ import annotations

from rich.panel import Panel
from rich.text import Text

from .tui_theme import CATPPUCCIN_MOCHA


def _default_truncate_line(line: str, width: int) -> str:
    from .tui import _truncate_line

    return _truncate_line(line, width)


def live_summary_variants(cfg, state) -> list[tuple[str, str, str]]:
    return [
        (
            f"target {cfg.url}  count {state.metrics.total}  ok {state.metrics.ok}  errors {state.metrics.errors}",
            (
                f"min {(state.metrics.min_latency_ms or 0.0):.3f}  mean {state.metrics.mean_latency_ms:.3f}  "
                f"max {(state.metrics.max_latency_ms or 0.0):.3f}  warnings {state.warn_violations}  critical {state.crit_violations}"
            ),
            f"interval {cfg.interval}s  timeout {cfg.timeout}s",
        ),
        (
            f"{cfg.url}  ok {state.metrics.ok}/{state.metrics.total}  err {state.metrics.errors}",
            (
                f"mean {state.metrics.mean_latency_ms:.1f}ms  min {(state.metrics.min_latency_ms or 0.0):.1f}  "
                f"max {(state.metrics.max_latency_ms or 0.0):.1f}  w{state.warn_violations} c{state.crit_violations}"
            ),
            f"int {cfg.interval}s  to {cfg.timeout}s",
        ),
        (
            f"ok {state.metrics.ok}/{state.metrics.total}  err {state.metrics.errors}",
            f"{state.metrics.mean_latency_ms:.1f}ms  w{state.warn_violations} c{state.crit_violations}",
            f"i {cfg.interval}s  t {cfg.timeout}s",
        ),
    ]


def fit_live_summary_lines(cfg, state, width: int, truncate_line) -> list[str]:
    variants = live_summary_variants(cfg, state)
    for lines in variants:
        if all(len(line) <= width for line in lines):
            return list(lines)
    return [truncate_line(line, width) for line in variants[-1]]


def render_live_summary(cfg, state, width: int, height: int, truncate_line=None) -> Panel:
    truncate_line = truncate_line or _default_truncate_line
    lines = fit_live_summary_lines(cfg, state, max(1, width - 4), truncate_line)

    summary_text = Text()
    if height >= 3:
        lines = [
            (lines[0], CATPPUCCIN_MOCHA["text"]),
            (lines[1], CATPPUCCIN_MOCHA["lavender"]),
            (lines[2], CATPPUCCIN_MOCHA["subtext1"]),
        ]
    elif height == 2:
        lines = [
            (lines[0], CATPPUCCIN_MOCHA["text"]),
            (lines[1], CATPPUCCIN_MOCHA["lavender"]),
        ]
    else:
        lines = [(lines[1], CATPPUCCIN_MOCHA["lavender"])]

    for index, (line, style) in enumerate(lines):
        summary_text.append(line, style=style)
        if index != len(lines) - 1:
            summary_text.append("\n")

    return Panel(summary_text, title="Summary", border_style=CATPPUCCIN_MOCHA["teal"])
