# zazaki-ping

A minimal `ping`-like application for `HTTP/HTTPS/TCP` targets.

## Features

- `live` output — default in-place streaming dashboard
- `tui` output — full-screen terminal dashboard with latency chart, event table, summary
- `plain` output — compact one-line-per-probe log with final statistics
- `json` output — machine-readable JSON lines
- Latency chart with left-side axis (`max`/`mid`/`min`) and gradient bars
- Recent Events table with PEAK / JUMP / LOW markers
- Loss rate and percentile statistics (p50 / p95 / p99)
- URL normalization — `bing.com` automatically becomes `https://bing.com`
- Warning / critical latency thresholds with exit codes
- Unlimited probing by default (stop with `Ctrl+C`)

## Requirements

- Python `3.11+`
- `python-setuptools` (Arch: `sudo pacman -S python-setuptools`)

## Install

```bash
./install.sh
```

Afterwards:

```bash
zazaki_ping --help
```

## Quick Start

Default live dashboard:

```bash
zazaki_ping bing.com
```

Plain mode with fixed count:

```bash
zazaki_ping --output plain --count 10 bing.com
```

TCP target:

```bash
zazaki_ping tcp://example.com:80
```

## Output Modes

### Live (default)

In-place streaming dashboard without full-screen takeover:

```bash
zazaki_ping bing.com
zazaki_ping --output live --count 5 bing.com
```

The dashboard shows a latency chart, a Recent Events table, and a Summary panel with loss rate and percentiles. Stop with `Ctrl+C`.

### TUI

Full-screen dashboard (`screen=True`):

```bash
zazaki_ping --output tui bing.com
```

Same panels as live mode, but takes over the terminal. Exiting restores the original terminal content.

### Plain

One line per probe with final statistics:

```bash
zazaki_ping --output plain --count 10 bing.com
```

Final output includes loss rate and p50/p95/p99 when enough probes have succeeded.

### JSON

Machine-readable output:

```bash
zazaki_ping --output json --count 3 bing.com
```

## Common Options

- `--count <n>` — Number of probes (unlimited if omitted)
- `--interval <seconds>` — Delay between probes (default: `1.0`)
- `--timeout <seconds>` — Per-request timeout (default: `5.0`)
- `--method <HTTP_METHOD>` — HTTP method (default: `HEAD`)
- `--output plain|json|live|tui` — Output mode (default: `live`)
- `--warn-threshold <ms>` — Warning latency threshold
- `--crit-threshold <ms>` — Critical latency threshold
- `--refresh-rate <hz>` — Refresh rate for live/tui modes (default: `4.0`)

## Exit Codes

- `0` — No threshold violations and no probe errors
- `1` — Warning threshold violation or probe error
- `2` — Critical threshold violation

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

The core workflow probes HTTP, HTTPS, and TCP targets on a fixed interval using plain sockets or Python's `urllib`. The CLI emits results in the selected output mode and returns appropriate exit codes for scripting.
