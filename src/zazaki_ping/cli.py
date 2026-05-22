import argparse
import json
import math

from .config import Config
from .metrics import Metrics
from .probe import ProbeResult, probe_stream
from .result_format import format_plain_result, result_json_dict
from .tui import run_live, run_tui


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be > 0")
    return parsed


def positive_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed) or parsed <= 0:
        raise argparse.ArgumentTypeError("must be > 0")
    return parsed


def run(cfg: Config, probe_stream_fn=probe_stream) -> int:
    if cfg.output == "tui":
        return run_tui(cfg, probe_stream_fn=probe_stream_fn)

    if cfg.output == "live":
        try:
            return run_live(cfg, probe_stream_fn=probe_stream_fn)
        except NotImplementedError as exc:
            if str(exc) != "live mode is not implemented yet":
                raise
            print(exc)
            return 1

    metrics = Metrics()
    warn_violations = 0
    crit_violations = 0

    for result in probe_stream_fn(cfg):
        metrics.update(result.latency_ms, is_error=result.error is not None)
        if result.error is None:
            if cfg.crit_threshold is not None and result.latency_ms > cfg.crit_threshold:
                crit_violations += 1
            elif (
                cfg.warn_threshold is not None
                and result.latency_ms > cfg.warn_threshold
            ):
                warn_violations += 1

        if cfg.output == "json":
            print(json.dumps(result_json_dict(result)))
        else:
            print(format_plain_result(result))

    print(f"{metrics.total} probes, {metrics.ok} ok, {metrics.errors} errors")
    print(
        "Latency (ms): min "
        f"{(metrics.min_latency_ms or 0.0):.3f} mean {metrics.mean_latency_ms:.3f} "
        f"max {(metrics.max_latency_ms or 0.0):.3f}"
    )
    if warn_violations or crit_violations:
        print(
            f"Threshold violations: {warn_violations} warnings, {crit_violations} critical"
        )
    if crit_violations:
        return 2
    if warn_violations or metrics.errors:
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zazaki-ping")
    parser.add_argument("url")
    parser.add_argument("--count", type=positive_int, default=4)
    parser.add_argument("--interval", type=positive_float, default=1.0)
    parser.add_argument("--timeout", type=positive_float, default=5.0)
    parser.add_argument("--method", default="HEAD")
    parser.add_argument(
        "--output", choices=["plain", "json", "tui", "live"], default="plain"
    )
    parser.add_argument("--warn-threshold", type=positive_float)
    parser.add_argument("--crit-threshold", type=positive_float)
    parser.add_argument("--refresh-rate", type=positive_float, default=4.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        cfg = Config(
            url=args.url,
            count=args.count,
            interval=args.interval,
            timeout=args.timeout,
            method=args.method,
            output=args.output,
            warn_threshold=args.warn_threshold,
            crit_threshold=args.crit_threshold,
            refresh_rate=args.refresh_rate,
        )
    except ValueError as exc:
        parser.error(str(exc))
    return run(cfg)
