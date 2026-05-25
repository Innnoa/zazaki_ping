from __future__ import annotations

from rich.console import Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from .config import Config
from .probe import ProbeResult
from .result_format import format_event_time, format_host_ip, result_display_fields
from .tui_theme import CATPPUCCIN_MOCHA, live_level_style


def _default_classify_result(result, cfg):
    from .tui import classify_result

    return classify_result(result, cfg)


def _default_truncate_line(line: str, width: int) -> str:
    from .tui import _truncate_line

    return _truncate_line(line, width)


event_time_text = format_event_time


event_host_ip_text = format_host_ip


def event_jump_threshold(cfg: Config) -> float:
    if cfg.warn_threshold is not None:
        return cfg.warn_threshold
    return 20.0


def event_markers(events: list[ProbeResult], index: int, cfg: Config) -> list[tuple[str, str]]:
    result = events[index]
    if result.error is not None:
        return [("ERR", CATPPUCCIN_MOCHA["maroon"])]

    successful = [event for event in events if event.error is None]
    markers: list[tuple[str, str]] = []
    if successful:
        peak_latency = max(event.latency_ms for event in successful)
        low_latency = min(event.latency_ms for event in successful)
        if result.latency_ms == peak_latency:
            markers.append(("PEAK", CATPPUCCIN_MOCHA["peach"]))
        if result.latency_ms == low_latency:
            markers.append(("LOW", CATPPUCCIN_MOCHA["teal"]))

    previous_success: ProbeResult | None = None
    for previous in reversed(events[:index]):
        if previous.error is None:
            previous_success = previous
            break
    if previous_success is not None and abs(result.latency_ms - previous_success.latency_ms) >= event_jump_threshold(cfg):
        markers.append(("JUMP", CATPPUCCIN_MOCHA["mauve"]))

    return markers


def event_marker_text(events: list[ProbeResult], index: int, cfg: Config) -> Text:
    text = Text()
    for marker_index, (label, style) in enumerate(event_markers(events, index, cfg)):
        if marker_index:
            text.append(" ")
        text.append(label, style=style)
    if not text.plain:
        text.append("-", style=CATPPUCCIN_MOCHA["subtext1"])
    return text


def event_table_cells(result: ProbeResult, events: list[ProbeResult], index: int, cfg: Config) -> tuple[Text, Text, Text, Text, Text, Text]:
    fields = result_display_fields(result)

    seq_text = Text()
    seq_text.append(str(result.seq), style=CATPPUCCIN_MOCHA["lavender"])
    time_text = Text()
    time_text.append(fields["time"], style=CATPPUCCIN_MOCHA["subtext1"])
    host_ip_text = Text()
    host_ip_text.append(fields["host_ip"], style=CATPPUCCIN_MOCHA["blue"])
    status_text = Text()
    status_text.append(fields["status"], style=CATPPUCCIN_MOCHA["yellow"])
    latency_text = Text()
    latency_text.append(fields["latency"], style=CATPPUCCIN_MOCHA["peach"])

    return (
        seq_text,
        time_text,
        host_ip_text,
        status_text,
        latency_text,
        event_marker_text(events, index, cfg),
    )


def event_compact_text(
    events: list[ProbeResult],
    index: int,
    cfg: Config,
    width: int,
    classify_result,
    truncate_line,
) -> Text:
    result = events[index]
    level = classify_result(result, cfg)
    fields = result_display_fields(result)
    parts = [
        f"[{result.seq}]",
        fields["time"],
        fields["status"],
        fields["latency"],
        fields["host_ip"],
    ]
    marker_labels = [label for label, _ in event_markers(events, index, cfg)]
    if marker_labels:
        parts.append(" ".join(marker_labels))
    return Text(truncate_line(" ".join(parts), width), style=live_level_style(level))


def event_narrow_text(
    events: list[ProbeResult],
    index: int,
    cfg: Config,
    width: int,
    classify_result,
    truncate_line,
) -> Text:
    result = events[index]
    level = classify_result(result, cfg)
    fields = result_display_fields(result)
    parts = [f"[{result.seq}]", fields["status"], fields["latency"]]
    marker_labels = [label for label, _ in event_markers(events, index, cfg)]
    if marker_labels:
        parts.append("/".join(marker_labels))
    return Text(truncate_line(" ".join(parts), width), style=live_level_style(level))


def _render_event_lines_panel(
    events: list[ProbeResult],
    cfg: Config,
    height: int,
    width: int,
    classify_result,
    truncate_line,
    line_builder,
) -> Panel:
    lines: list[Text] = []
    line_width = max(1, width - 4)
    visible_events = events[-max(1, height - 2) :]
    for index, _result in enumerate(visible_events):
        lines.append(line_builder(visible_events, index, cfg, line_width, classify_result, truncate_line))
    if not lines:
        lines = [Text("waiting for events", style=CATPPUCCIN_MOCHA["subtext1"])]
    return Panel(Group(*lines), title="Recent Events", border_style=CATPPUCCIN_MOCHA["blue"])


def render_events_panel(cfg: Config, state, height: int, width: int = 80, classify_result=None, truncate_line=None) -> Panel:
    classify_result = classify_result or _default_classify_result
    truncate_line = truncate_line or _default_truncate_line
    recent_events = list(state.events)

    if width < 48:
        return _render_event_lines_panel(
            recent_events,
            cfg,
            height,
            width,
            classify_result,
            truncate_line,
            event_narrow_text,
        )

    if height <= 7 or width < 72:
        return _render_event_lines_panel(
            recent_events,
            cfg,
            height,
            width,
            classify_result,
            truncate_line,
            event_compact_text,
        )

    table = Table(expand=True)
    table.add_column("Seq", width=4, no_wrap=True)
    table.add_column("Time", width=8, no_wrap=True)
    table.add_column("Host / IP", overflow="ellipsis", no_wrap=True)
    table.add_column("Status", width=12, overflow="ellipsis", no_wrap=True)
    table.add_column("Latency", justify="right", width=10, no_wrap=True)
    table.add_column("Mark", width=14, overflow="ellipsis", no_wrap=True)

    # Table mode needs 6 total rows for outer border, header, divider, and table footer.
    row_budget = max(1, height - 6)
    visible_events = recent_events[-row_budget:]
    for index, result in enumerate(visible_events):
        table.add_row(*event_table_cells(result, visible_events, index, cfg))

    return Panel(table, title="Recent Events", border_style=CATPPUCCIN_MOCHA["blue"])


def render_live_events(cfg: Config, state, width: int, height: int, classify_result=None, truncate_line=None) -> Panel:
    classify_result = classify_result or _default_classify_result
    truncate_line = truncate_line or _default_truncate_line
    events = list(state.events)
    if height <= 3:
        lines: list[Text] = []
        line_width = max(1, width - 4)
        visible_events = events[-max(1, height) :]
        for index, _result in enumerate(visible_events):
            lines.append(event_compact_text(visible_events, index, cfg, line_width, classify_result, truncate_line))
        if not lines:
            lines = [Text("waiting for events", style=CATPPUCCIN_MOCHA["subtext1"])]
        return Panel(Group(*lines), title="Recent Events", border_style=CATPPUCCIN_MOCHA["blue"])

    if not events:
        lines = [Text("waiting for events", style=CATPPUCCIN_MOCHA["subtext1"])]
        if height > 1:
            lines.extend(Text("") for _ in range(height - 1))
        return Panel(Group(*lines), title="Recent Events", border_style=CATPPUCCIN_MOCHA["blue"])

    if width < 48:
        table = Table(expand=True)
        table.add_column("Seq", width=4, no_wrap=True)
        table.add_column("Time", width=8, no_wrap=True)
        table.add_column("Status", width=12, overflow="ellipsis", no_wrap=True)
        table.add_column("Latency", justify="right", width=8, no_wrap=True)
        table.add_column("Mark", width=5, overflow="ellipsis", no_wrap=True)

        row_budget = max(1, height - 3)
        visible_events = events[-row_budget:]
        for index, result in enumerate(visible_events):
            level = classify_result(result, cfg)
            style = live_level_style(level)
            status = result.error or str(result.status_code)
            latency = "-" if result.error else f"{result.latency_ms:.3f}ms"
            marker_text = event_marker_text(visible_events, index, cfg)
            marker_label = marker_text.plain.split()[0] if marker_text.plain else "-"
            table.add_row(
                str(result.seq),
                event_time_text(result.event_time),
                status,
                latency,
                Text(marker_label, style=marker_text.spans[0].style if marker_text.spans else CATPPUCCIN_MOCHA["subtext1"]),
                style=style,
            )
        return Panel(table, title="Recent Events", border_style=CATPPUCCIN_MOCHA["blue"])

    table = Table(expand=True)
    table.add_column("Seq", width=4, no_wrap=True)
    table.add_column("Time", width=8, no_wrap=True)
    table.add_column("Host / IP", overflow="ellipsis", no_wrap=True)
    table.add_column("Status", width=12, overflow="ellipsis", no_wrap=True)
    table.add_column("Latency", justify="right", width=10, no_wrap=True)
    table.add_column("Mark", width=14, overflow="ellipsis", no_wrap=True)

    row_budget = max(1, height - 3)
    visible_events = events[-row_budget:]
    for index, result in enumerate(visible_events):
        level = classify_result(result, cfg)
        style = live_level_style(level)
        table.add_row(*event_table_cells(result, visible_events, index, cfg), style=style)

    return Panel(table, title="Recent Events", border_style=CATPPUCCIN_MOCHA["blue"])
