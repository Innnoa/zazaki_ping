from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from rich.console import Console
from rich.console import Group
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.text import Text

from .config import Config
from .metrics import Metrics
from .probe import ProbeResult, probe_stream
from .tui_chart import _live_chart_gradient_style, render_chart_panel
from .tui_events import render_events_panel
from .tui_theme import CATPPUCCIN_MOCHA, live_level_style


@dataclass(slots=True)
class TuiState:
    max_history: int
    max_events: int
    metrics: Metrics = field(default_factory=Metrics)
    history: deque[ProbeResult] = field(init=False)
    events: deque[ProbeResult] = field(init=False)
    warn_violations: int = 0
    crit_violations: int = 0

    def __post_init__(self) -> None:
        if self.max_history <= 0:
            raise ValueError("max_history must be > 0")
        if self.max_events <= 0:
            raise ValueError("max_events must be > 0")
        self.history = deque(maxlen=self.max_history)
        self.events = deque(maxlen=self.max_events)

    def add_result(self, result: ProbeResult, cfg: Config | None = None) -> None:
        self.history.append(result)
        self.events.append(result)
        self.metrics.update(result.latency_ms, is_error=result.error is not None)
        if cfg is not None:
            update_threshold_counts(self, result, cfg)


def classify_result(result: ProbeResult, cfg: Config) -> str:
    if result.error is not None:
        return "error"
    if cfg.crit_threshold is not None and result.latency_ms > cfg.crit_threshold:
        return "crit"
    if cfg.warn_threshold is not None and result.latency_ms > cfg.warn_threshold:
        return "warn"
    return "ok"


def update_threshold_counts(state: TuiState, result: ProbeResult, cfg: Config) -> None:
    level = classify_result(result, cfg)
    if level == "warn":
        state.warn_violations += 1
    elif level == "crit":
        state.crit_violations += 1


def format_final_summary(cfg: Config, state: TuiState) -> str:
    loss = _loss_rate(state)
    p50, p95, p99 = _compute_percentiles(state)
    return (
        f"{cfg.url}\n"
        f"{state.metrics.total} probes, {state.metrics.ok} ok, {state.metrics.errors} errors"
        + f", loss {loss:.1f}%"
        + "\n"
        f"Latency (ms): min {(state.metrics.min_latency_ms or 0.0):.3f} "
        f"mean {state.metrics.mean_latency_ms:.3f} max {(state.metrics.max_latency_ms or 0.0):.3f}"
        + (
            f"\np50 {p50:.1f}  p95 {p95:.1f}  p99 {p99:.1f}"
            if state.metrics.ok >= 4
            else ""
        )
        + f"\nThreshold violations: {state.warn_violations} warnings, {state.crit_violations} critical"
    )


def _loss_rate(state: TuiState) -> float:
    if state.metrics.total == 0:
        return 0.0
    return (state.metrics.errors / state.metrics.total) * 100.0


def _compute_percentiles(state: TuiState) -> tuple[float, float, float]:
    latencies = sorted(
        r.latency_ms for r in state.history if r.error is None
    )
    if not latencies:
        return 0.0, 0.0, 0.0

    def pct(p: float) -> float:
        idx = p * (len(latencies) - 1)
        lo = int(idx)
        hi = min(lo + 1, len(latencies) - 1)
        frac = idx - lo
        return latencies[lo] + frac * (latencies[hi] - latencies[lo])

    return pct(0.50), pct(0.95), pct(0.99)


def build_layout(cfg: Config, state: TuiState, width: int, height: int) -> Layout:
    height = max(1, height)
    if height >= 22:
        summary_height = 5
        events_height = 11
        events_render_height = 11
    elif height >= 18:
        summary_height = 4
        events_height = 10
        events_render_height = 10
    elif height >= 12:
        summary_height = 3
        events_height = 4
        events_render_height = events_height
    elif height >= 10:
        summary_height = 3
        events_height = 3
        events_render_height = events_height
    elif height >= 6:
        summary_height = 3
        events_height = 2
        events_render_height = events_height
    else:
        summary_height = max(1, height // 3)
        events_height = 1
        events_render_height = events_height

    max_summary_height = max(1, height - 2)
    summary_height = min(summary_height, max_summary_height)
    max_events_height = max(1, height - summary_height - 1)
    events_height = min(events_height, max_events_height)
    chart_height = max(1, height - summary_height - events_height)

    layout = Layout(name="root")
    layout.split_column(
        Layout(render_chart_panel(cfg, state, width=width, height=chart_height, classify_result=classify_result), name="chart", size=chart_height),
        Layout(
            render_events_panel(
                cfg,
                state,
                height=events_render_height,
                width=width,
                classify_result=classify_result,
                truncate_line=_truncate_line,
            ),
            name="events",
            size=events_height,
        ),
        Layout(render_summary_panel(cfg, state, height=summary_height), name="summary", size=summary_height),
    )
    return layout


def render_summary_panel(cfg: Config, state: TuiState, height: int = 7) -> Panel:
    loss_text = f", loss {_loss_rate(state):.1f}%"
    p50, p95, p99 = _compute_percentiles(state)
    percentile_text = (
        f"p50 {p50:.1f}  p95 {p95:.1f}  p99 {p99:.1f}"
        if state.metrics.ok >= 4
        else ""
    )

    lines = [
        (f"target {cfg.url}", CATPPUCCIN_MOCHA["text"]),
        (f"interval {cfg.interval}s  timeout {cfg.timeout}s", CATPPUCCIN_MOCHA["subtext1"]),
        (f"count {state.metrics.total}  ok {state.metrics.ok}  errors {state.metrics.errors}{loss_text}", CATPPUCCIN_MOCHA["text"]),
        (
            f"min {(state.metrics.min_latency_ms or 0.0):.3f}  mean {state.metrics.mean_latency_ms:.3f}  max {(state.metrics.max_latency_ms or 0.0):.3f}",
            CATPPUCCIN_MOCHA["text"],
        ),
        (percentile_text, CATPPUCCIN_MOCHA["lavender"]) if percentile_text else None,
        (f"warnings {state.warn_violations}  critical {state.crit_violations}", CATPPUCCIN_MOCHA["lavender"]),
    ]
    lines = [item for item in lines if item is not None]

    body_line_budget = max(1, height - 2)
    if body_line_budget >= len(lines):
        visible_lines = lines
    elif body_line_budget >= 4:
        visible_lines = [lines[0], lines[2], lines[3], lines[-1]]
    elif body_line_budget >= 3:
        if percentile_text:
            visible_lines = [lines[2], lines[3], lines[4]]
        else:
            visible_lines = [lines[2], lines[3], lines[-1]]
    elif body_line_budget >= 2:
        visible_lines = [lines[2], lines[3]]
    else:
        visible_lines = [lines[-1]]

    text = Text()
    for index, (line, style) in enumerate(visible_lines):
        text.append(line, style=style)
        if index != len(visible_lines) - 1:
            text.append("\n")

    return Panel(text, title="Summary", border_style=CATPPUCCIN_MOCHA["teal"])


def _truncate_line(line: str, width: int) -> str:
    width = max(1, width)
    if len(line) <= width:
        return line
    if width == 1:
        return "…"
    return f"{line[: width - 1]}…"


def _build_compact_live_block(cfg: Config, state: TuiState, width: int, height: int) -> Group:
    rows: list[Text] = [
        Text(
            _truncate_line(
                f"Summary: ok {state.metrics.ok}/{state.metrics.total} err {state.metrics.errors}",
                width,
            ),
            style=CATPPUCCIN_MOCHA["text"],
        )
    ]
    if height >= 4:
        stats_style = CATPPUCCIN_MOCHA["lavender"]
        if state.crit_violations:
            stats_style = CATPPUCCIN_MOCHA["red"]
        elif state.metrics.errors:
            stats_style = CATPPUCCIN_MOCHA["maroon"]
        elif state.warn_violations:
            stats_style = CATPPUCCIN_MOCHA["yellow"]
        rows.append(
            Text(
                _truncate_line(
                    f"Stats: {state.metrics.mean_latency_ms:.1f}ms w{state.warn_violations} c{state.crit_violations}",
                    width,
                ),
                style=stats_style,
            )
        )
    if height >= 2:
        chart = Text("Live Chart: ", style=CATPPUCCIN_MOCHA["text"])
        visible_results = list(state.history)[-max(1, width // 2) :]
        if visible_results:
            for result in visible_results:
                level = classify_result(result, cfg)
                chart.append("x" if level == "error" else "█", style=live_level_style(level))
        else:
            chart.append("waiting", style=CATPPUCCIN_MOCHA["subtext1"])
        chart.truncate(width)
        rows.append(chart)

    event_line_budget = max(0, height - len(rows))
    recent_events = list(state.events)[-event_line_budget:] if event_line_budget else []
    if recent_events:
        for index, _result in enumerate(recent_events):
            prefix = "Recent Events: " if index == 0 else ""
            event_line = Text(style=live_level_style(classify_result(recent_events[index], cfg)))
            if prefix:
                event_line.append(prefix, style=CATPPUCCIN_MOCHA["text"])
            from .tui_events import event_compact_text

            event_line.append_text(
                event_compact_text(
                    recent_events,
                    index,
                    cfg,
                    max(1, width - len(prefix)),
                    classify_result,
                    _truncate_line,
                )
            )
            event_line.truncate(width)
            rows.append(event_line)
    elif height >= 3:
        rows.append(Text("Recent Events: waiting", style=CATPPUCCIN_MOCHA["subtext1"]))

    return Group(*rows[:height])




def build_live_block(cfg: Config, state: TuiState, width: int, height: int):
    if height <= 8:
        return _build_compact_live_block(cfg, state, width=width, height=height)

    return build_layout(cfg, state, width=width, height=height)


def determine_exit_code(state: TuiState) -> int:
    if state.crit_violations:
        return 2
    if state.warn_violations or state.metrics.errors:
        return 1
    return 0


def _screen_layout_dimensions(console: Console) -> tuple[int, int]:
    width = max(1, console.size.width)
    # Keep two safety rows for screen-mode terminals that clip the final border.
    height = max(1, console.size.height - 2)
    return width, height


def run_tui(cfg: Config, probe_stream_fn=probe_stream) -> int:
    console = Console()
    state = TuiState(max_history=120, max_events=200)

    try:
        with Live(console=console, screen=True, refresh_per_second=cfg.refresh_rate) as live:
            width, height = _screen_layout_dimensions(console)
            live.update(build_layout(cfg, state, width=width, height=height))

            for result in probe_stream_fn(cfg):
                state.add_result(result, cfg=cfg)

                width, height = _screen_layout_dimensions(console)
                live.update(build_layout(cfg, state, width=width, height=height))
    except KeyboardInterrupt:
        pass

    console.print(format_final_summary(cfg, state))
    return determine_exit_code(state)


def run_live(cfg: Config, probe_stream_fn=probe_stream) -> int:
    console = Console()
    state = TuiState(max_history=120, max_events=200)

    try:
        with Live(
            console=console,
            screen=False,
            auto_refresh=False,
            refresh_per_second=cfg.refresh_rate,
        ) as live:
            width = console.size.width
            height = console.size.height
            live.update(build_live_block(cfg, state, width=width, height=height), refresh=True)

            for result in probe_stream_fn(cfg):
                state.add_result(result, cfg=cfg)

                width = console.size.width
                height = console.size.height
                live.update(build_live_block(cfg, state, width=width, height=height), refresh=True)
    except KeyboardInterrupt:
        pass

    return determine_exit_code(state)
