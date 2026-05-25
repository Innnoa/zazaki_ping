# zazaki-ping

A minimal `ping`-like application for `HTTP/HTTPS/TCP` targets.

## Features

- `plain` output for simple terminal logs
- `json` output for scripts and machine parsing
- `live` output for an in-place streaming dashboard
- `tui` output for a live full-screen terminal dashboard
- warning / critical latency thresholds with exit codes
- finite runs from the CLI

## Requirements

- Python `3.11+`

## Install

From the project root:

```bash
python3 -m pip install -e .
```

This installs the CLI command:

```bash
zazaki_ping --help
```

If you want the command available outside the repo on your machine, install it into a virtual environment and add that environment to your shell workflow, or install it with your preferred user-level Python tool.

If you do not want to install it yet, you can run it directly with:

```bash
PYTHONPATH=src python3 -m zazaki_ping --help
```

## Quick Start

Launch the default TUI dashboard for an HTTP target:

```bash
zazaki_ping https://example.com
```

Explicit plain output:

```bash
zazaki_ping --output plain https://example.com
```

Probe a TCP target:

```bash
zazaki_ping tcp://example.com:80
```

## Output Modes

### Plain

Human-readable one-line-per-probe output:

```bash
PYTHONPATH=src python3 -m zazaki_ping --output plain --count 5 https://example.com
```

Plain mode shows a compact line per probe and a final summary.

If you do not pass `--output`, the CLI now defaults to `tui`.

### JSON

Machine-readable JSON lines plus final summary:

```bash
PYTHONPATH=src python3 -m zazaki_ping --output json --count 3 https://example.com
```

Example JSON line:

```json
{"seq": 1, "latency_ms": 12.5, "status_code": 200, "error": null, "content_type": "text/plain", "host": "example.com", "event_time": 1713700801.0, "ip_address": "203.0.113.10"}
```

JSON output includes the core probe metadata used by the CLI and TUI layers.

### Live

Streaming terminal dashboard without switching into a full-screen TUI:

```bash
PYTHONPATH=src python3 -m zazaki_ping --output live https://example.com
```

The CLI sends `4` probes by default unless you override `--count`.

For a short live run:

```bash
PYTHONPATH=src python3 -m zazaki_ping --output live --count 5 https://example.com
```

Use `live` when you want an in-place updating summary, chart, and recent events block while keeping the terminal in normal scrollback mode.

### TUI

Live full-screen dashboard with:

- top latency chart
- recent events panel
- summary footer
- `Catppuccin Mocha` colors

```bash
PYTHONPATH=src python3 -m zazaki_ping --output tui https://example.com
```

The CLI sends `4` probes by default unless you override `--count`.

For a short demo run:

```bash
PYTHONPATH=src python3 -m zazaki_ping --output tui --count 5 https://example.com
```

For a longer interactive session, increase `--count`; you can still stop early with `Ctrl+C`.

## Common Options

- `--count <n>`
  Number of probes to send. Must be `> 0`.

- `--interval <seconds>`
  Delay between probes. Must be `> 0`.

- `--timeout <seconds>`
  Per-request timeout. Must be `> 0`.

- `--method <HTTP_METHOD>`
  HTTP method used for HTTP/HTTPS probes. Default: `HEAD`.

- `--output plain|json|live|tui`
  Select output mode.

- `--warn-threshold <ms>`
  Warning latency threshold in milliseconds.

- `--crit-threshold <ms>`
  Critical latency threshold in milliseconds.
  If both thresholds are set, `crit-threshold` must be `>= warn-threshold`.

- `--refresh-rate <hz>`
  Refresh rate for `tui` and `live` modes.

## Exit Codes

- `0`
  No threshold violations and no probe errors.

- `1`
  At least one warning threshold violation or probe error.

- `2`
  At least one critical threshold violation.

Examples:

```bash
PYTHONPATH=src python3 -m zazaki_ping --count 1 --warn-threshold 1 https://example.com
echo $?
```

```bash
PYTHONPATH=src python3 -m zazaki_ping --count 1 --crit-threshold 1 https://example.com
echo $?
```

## Development

Run the test suite:

```bash
pytest -q
```

Show CLI help:

```bash
PYTHONPATH=src python3 -m zazaki_ping --help
```

## Git Hygiene

The repository-level `.gitignore` intentionally keeps local-only files out of git status and remote pushes.

Ignored by default:

- AI / agent local state such as `.serena/`, `AI_GUIDE.md`, `CURRENT_TASK.md`, `DECISIONS.md`, and `handoff/`
- AI planning and design scratch files under `docs/superpowers/`
- Python caches such as `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, and `.ruff_cache/`
- local virtual environments, build outputs, and coverage reports

If you want a clean working tree before committing, remove generated caches and then verify with:

```bash
git status --short --ignored
```

## Current Scope

This project currently focuses on a small, working core.

Implemented:

- HTTP / HTTPS probing
- TCP connect probing
- plain / json / live / tui outputs
- threshold-based exit codes
- adaptive TUI layout for common terminal sizes

Not implemented yet:

- DNS / connect / TLS / TTFB phase breakdown
- advanced TUI interaction such as pause, filtering, or paging
- multiple themes or theme switching
