from __future__ import annotations

from rich.console import Group
from rich.panel import Panel
from rich.text import Text

from .tui_theme import CATPPUCCIN_MOCHA


def _default_classify_result(result, cfg):
    from .tui import classify_result

    return classify_result(result, cfg)


def interpolate_color(start: str, end: str, ratio: float) -> str:
    ratio = max(0.0, min(1.0, ratio))
    start_rgb = tuple(int(start[index : index + 2], 16) for index in (1, 3, 5))
    end_rgb = tuple(int(end[index : index + 2], 16) for index in (1, 3, 5))
    channels = [round(start_channel + (end_channel - start_channel) * ratio) for start_channel, end_channel in zip(start_rgb, end_rgb)]
    return f"#{channels[0]:02x}{channels[1]:02x}{channels[2]:02x}"


def _live_chart_gradient_style(level: str, row_index: int, plot_height: int) -> str:
    if level == "error":
        return CATPPUCCIN_MOCHA["red"]

    palettes = {
        "ok": [
            CATPPUCCIN_MOCHA["blue"],
            CATPPUCCIN_MOCHA["lavender"],
            CATPPUCCIN_MOCHA["teal"],
            CATPPUCCIN_MOCHA["green"],
        ],
        "warn": [
            CATPPUCCIN_MOCHA["yellow"],
            CATPPUCCIN_MOCHA["peach"],
            CATPPUCCIN_MOCHA["maroon"],
            CATPPUCCIN_MOCHA["red"],
        ],
        "crit": [
            CATPPUCCIN_MOCHA["mauve"],
            CATPPUCCIN_MOCHA["lavender"],
            CATPPUCCIN_MOCHA["maroon"],
            CATPPUCCIN_MOCHA["red"],
        ],
    }
    palette = palettes[level]
    if plot_height <= 1:
        return palette[-1]

    discrete_steps = min(plot_height, 12)
    if discrete_steps >= 12:
        anchor_positions = [0.0, 4 / 11, 8 / 11, 1.0]
        progress = (row_index * (discrete_steps - 1)) // (plot_height - 1)
        progress /= discrete_steps - 1
    else:
        anchor_positions = [0.0, 2 / 7, 4 / 7, 1.0]
        progress = row_index / (plot_height - 1)
    for anchor_index in range(len(anchor_positions) - 1):
        start_position = anchor_positions[anchor_index]
        end_position = anchor_positions[anchor_index + 1]
        if progress <= end_position:
            local_ratio = (progress - start_position) / (end_position - start_position)
            return interpolate_color(palette[anchor_index], palette[anchor_index + 1], local_ratio)

    return palette[-1]


def render_chart_panel(cfg, state, width: int, height: int, classify_result=None) -> Panel:
    classify_result = classify_result or _default_classify_result
    results = list(state.history)
    body = Group()
    sample_width = 2
    plot_height = max(1, height - 2)
    mid_row_index = plot_height // 2

    def make_axis_labels(min_value: float, max_value: float) -> list[Text]:
        if plot_height <= 1:
            values = {0: f"max {max_value:.1f}ms"}
        else:
            values = {
                0: f"max {max_value:.1f}ms",
                mid_row_index: f"mid {(min_value + max_value) / 2:.1f}ms",
                plot_height - 1: f"min {min_value:.1f}ms",
            }
        label_width = max(len(value) for value in values.values())
        labels = [Text(" " * label_width, style=CATPPUCCIN_MOCHA["subtext1"]) for _ in range(plot_height)]
        styles = {
            0: CATPPUCCIN_MOCHA["mauve"],
            mid_row_index: CATPPUCCIN_MOCHA["lavender"],
            plot_height - 1: CATPPUCCIN_MOCHA["subtext1"],
        }
        for row_index, value in values.items():
            labels[row_index] = Text(value.rjust(label_width), style=styles.get(row_index, CATPPUCCIN_MOCHA["subtext1"]))
        return labels

    successful_history = [result.latency_ms for result in results if result.error is None]
    label_width = 0
    if successful_history:
        label_width = max(
            len(f"max {max(successful_history):.1f}ms"),
            len(f"mid {(min(successful_history) + max(successful_history)) / 2:.1f}ms"),
            len(f"min {min(successful_history):.1f}ms"),
        ) + 2

    chart_width = max(1, width - 6 - label_width)
    visible_results = results[-max(1, chart_width // sample_width) :]

    if not results:
        lines = [Text("waiting for samples", style=CATPPUCCIN_MOCHA["subtext1"])]
        if plot_height > 1:
            lines.extend(Text("") for _ in range(plot_height - 1))
        body = Group(*lines)
    else:
        successful = [result.latency_ms for result in results if result.error is None]
        plot_rows = [Text() for _ in range(plot_height)]
        if successful:
            min_v = min(successful)
            max_v = max(successful)
            axis_labels = make_axis_labels(min_v, max_v)
            for result in visible_results:
                level = classify_result(result, cfg)
                if level == "error":
                    for row_index, row in enumerate(plot_rows):
                        marker = (("x") + (" " * (sample_width - 1))) if row_index == plot_height - 1 else (" " * sample_width)
                        row.append(marker, style=CATPPUCCIN_MOCHA["red"])
                else:
                    if max_v == min_v:
                        bar_height = plot_height
                    else:
                        bar_height = 1 + round(((result.latency_ms - min_v) / (max_v - min_v)) * (plot_height - 1))

                    for row_index, row in enumerate(plot_rows):
                        filled = plot_height - row_index <= bar_height
                        style = _live_chart_gradient_style(level, row_index, plot_height)
                        bar = (("█") + (" " * (sample_width - 1))) if filled else (" " * sample_width)
                        row.append(bar, style=style)

            lines = []
            for row_index, row in enumerate(plot_rows):
                labeled_row = Text()
                labeled_row.append_text(axis_labels[row_index])
                labeled_row.append(" |", style=CATPPUCCIN_MOCHA["subtext1"])
                labeled_row.append_text(row)
                lines.append(labeled_row)
        else:
            prefix = " " * label_width
            for result in visible_results:
                for row_index, row in enumerate(plot_rows):
                    marker = (("x") + (" " * (sample_width - 1))) if row_index == plot_height - 1 else (" " * sample_width)
                    row.append(marker, style=CATPPUCCIN_MOCHA["red"])
            lines = [Text(prefix + "errors only", style=CATPPUCCIN_MOCHA["red"])]
            lines.extend(Text(prefix) + row for row in plot_rows[:-1])
            if plot_rows:
                lines.append(Text(prefix) + plot_rows[-1])
        body = Group(*lines)

    return Panel(body, title="Latency Chart", border_style=CATPPUCCIN_MOCHA["mauve"], width=width)


def render_live_chart(cfg, state, width: int, height: int, classify_result=None) -> Panel:
    classify_result = classify_result or _default_classify_result
    sample_width = 2
    sample_fill = 1
    plot_height = max(1, height)
    max_v = 0.0
    label_width = 0
    mid_row_index = plot_height // 2

    def make_axis_labels(max_value: float) -> list[str]:
        if plot_height <= 1:
            values = {0: max_value}
        else:
            values = {0: max_value, mid_row_index: max_value / 2, plot_height - 1: 0.0}
        width = max(len(f"{value:.1f}") for value in values.values())
        labels = [" " * width for _ in range(plot_height)]
        for row_index, value in values.items():
            labels[row_index] = f"{value:.1f}".rjust(width)
        return labels

    successful_history = [result.latency_ms for result in state.history if result.error is None]
    if successful_history:
        max_v = max(successful_history)
        label_width = max(len(f"{max_v:.1f}"), len(f"{max_v / 2:.1f}"), len("0.0")) + 3

    chart_width = max(1, width - 8 - label_width)
    results = list(state.history)[-max(1, chart_width // sample_width) :]
    if not results:
        prefix = " " * label_width
        lines = [Text(f"{prefix}waiting for samples", style=CATPPUCCIN_MOCHA["subtext1"])]
        if plot_height > 1:
            lines.extend(Text(prefix) for _ in range(plot_height - 1))
        return Panel(Group(*lines), title="Live Chart", border_style=CATPPUCCIN_MOCHA["mauve"])

    successful = [result.latency_ms for result in results if result.error is None]
    if not successful:
        prefix = " " * label_width
        if plot_height == 1:
            line = Text(prefix + "errors only ", style=CATPPUCCIN_MOCHA["red"])
            for _ in results:
                line.append("x" * sample_fill + " " * (sample_width - sample_fill), style=CATPPUCCIN_MOCHA["red"])
            return Panel(line, title="Live Chart", border_style=CATPPUCCIN_MOCHA["mauve"])

        plot_rows = [Text() for _ in range(plot_height - 1)]
        for _ in results:
            for row_index, row in enumerate(plot_rows):
                row.append((("x" * sample_fill) + (" " * (sample_width - sample_fill))) if row_index == len(plot_rows) - 1 else (" " * sample_width), style=CATPPUCCIN_MOCHA["red"])
        body = Group(Text(prefix + "errors only", style=CATPPUCCIN_MOCHA["red"]), *(Text(prefix) + row for row in plot_rows))
        return Panel(body, title="Live Chart", border_style=CATPPUCCIN_MOCHA["mauve"])

    max_v = max(successful)
    axis_labels = make_axis_labels(max_v)
    plot_rows = [Text() for _ in range(plot_height)]
    for result in results:
        level = classify_result(result, cfg)
        if level == "error":
            for row_index, row in enumerate(plot_rows):
                row.append((("x" * sample_fill) + (" " * (sample_width - sample_fill))) if row_index == plot_height - 1 else (" " * sample_width), style=_live_chart_gradient_style(level, row_index, plot_height))
            continue

        if max_v <= 0:
            bar_height = 0
        elif result.latency_ms >= max_v:
            bar_height = plot_height
        else:
            bar_height = round((result.latency_ms / max_v) * plot_height)
            if result.latency_ms > 0:
                bar_height = max(1, bar_height)
            bar_height = min(plot_height, bar_height)

        for row_index, row in enumerate(plot_rows):
            filled = plot_height - row_index <= bar_height
            row.append((("█" * sample_fill) + (" " * (sample_width - sample_fill))) if filled else (" " * sample_width), style=_live_chart_gradient_style(level, row_index, plot_height))

    labeled_rows = []
    for row_index, row in enumerate(plot_rows):
        prefix = Text(f"{axis_labels[row_index]} |", style=CATPPUCCIN_MOCHA["subtext1"])
        prefix.append_text(row)
        labeled_rows.append(prefix)

    body = Group(*labeled_rows)
    return Panel(body, title="Live Chart", border_style=CATPPUCCIN_MOCHA["mauve"])
