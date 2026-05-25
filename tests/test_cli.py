import pytest

from zazaki_ping import cli
import zazaki_ping.cli as cli_module
from zazaki_ping.cli import run
from zazaki_ping.config import Config
from zazaki_ping.probe import ProbeResult


def test_run_plain_outputs_probe_lines_and_summary(capsys):
    results = [
        ProbeResult(
            seq=1,
            latency_ms=12.5,
            status_code=200,
            error=None,
            content_type="text/plain",
            host="127.0.0.1",
            event_time=1713700801.0,
            ip_address="127.0.0.1",
        ),
        ProbeResult(
            seq=2,
            latency_ms=20.0,
            status_code=200,
            error=None,
            content_type="text/plain",
            host="127.0.0.1",
            event_time=1713700802.0,
            ip_address="127.0.0.1",
        ),
    ]

    def fake_probe_stream(cfg):
        return iter(results)

    exit_code = run(
        Config(url="http://127.0.0.1", count=2, output="plain"),
        probe_stream_fn=fake_probe_stream,
    )

    out = capsys.readouterr().out
    assert exit_code == 0
    assert "[1] 20:00:01 12.500ms 200 127.0.0.1" in out
    assert "[2] 20:00:02 20.000ms 200 127.0.0.1" in out
    assert "2 probes, 2 ok, 0 errors" in out
    assert "Latency (ms): min 12.500 mean 16.250 max 20.000" in out


def test_plain_output_uses_shared_fields():
    from zazaki_ping import result_format

    assert cli_module.format_plain_result is result_format.format_plain_result


def test_run_returns_warning_exit_code_when_warn_threshold_exceeded(capsys):
    results = [
        ProbeResult(
            seq=1,
            latency_ms=15.0,
            status_code=200,
            error=None,
            content_type="text/plain",
            host="127.0.0.1",
        )
    ]

    def fake_probe_stream(cfg):
        return iter(results)

    exit_code = run(
        Config(
            url="http://127.0.0.1",
            count=1,
            output="plain",
            warn_threshold=10.0,
        ),
        probe_stream_fn=fake_probe_stream,
    )

    out = capsys.readouterr().out
    assert exit_code == 1
    assert "Threshold violations: 1 warnings, 0 critical" in out


def test_run_returns_critical_exit_code_when_crit_threshold_exceeded(capsys):
    results = [
        ProbeResult(
            seq=1,
            latency_ms=25.0,
            status_code=200,
            error=None,
            content_type="text/plain",
            host="127.0.0.1",
        )
    ]

    def fake_probe_stream(cfg):
        return iter(results)

    exit_code = run(
        Config(
            url="http://127.0.0.1",
            count=1,
            output="plain",
            warn_threshold=10.0,
            crit_threshold=20.0,
        ),
        probe_stream_fn=fake_probe_stream,
    )

    out = capsys.readouterr().out
    assert exit_code == 2
    assert "Threshold violations: 0 warnings, 1 critical" in out


def test_run_json_outputs_json_lines_and_summary_unchanged(capsys):
    results = [
        ProbeResult(
            seq=1,
            latency_ms=12.5,
            status_code=200,
            error=None,
            content_type="text/plain",
            host="127.0.0.1",
            event_time=1713700801.0,
            ip_address="127.0.0.1",
        ),
        ProbeResult(
            seq=2,
            latency_ms=0.0,
            status_code=None,
            error="TimeoutError",
            content_type=None,
            host="127.0.0.1",
            event_time=1713700802.0,
            ip_address="127.0.0.1",
        ),
    ]

    def fake_probe_stream(cfg):
        return iter(results)

    exit_code = run(
        Config(url="http://127.0.0.1", count=2, output="json"),
        probe_stream_fn=fake_probe_stream,
    )

    out_lines = capsys.readouterr().out.strip().splitlines()
    assert exit_code == 1
    assert out_lines == [
        '{"seq": 1, "latency_ms": 12.5, "status_code": 200, "error": null, "host": "127.0.0.1", "event_time": 1713700801.0, "ip_address": "127.0.0.1"}',
        '{"seq": 2, "latency_ms": 0.0, "status_code": null, "error": "TimeoutError", "host": "127.0.0.1", "event_time": 1713700802.0, "ip_address": "127.0.0.1"}',
            "2 probes, 1 ok, 1 errors, loss 50.0%",
        "Latency (ms): min 12.500 mean 12.500 max 12.500",
    ]


def test_json_output_uses_shared_fields():
    from zazaki_ping import result_format

    result = ProbeResult(
        seq=1,
        latency_ms=12.5,
        status_code=200,
        error=None,
        content_type="text/plain",
        host="example.com",
        event_time=1713700801.0,
        ip_address="203.0.113.10",
    )

    assert result_format.result_json_dict(result) == {
        "seq": 1,
        "latency_ms": 12.5,
        "status_code": 200,
        "error": None,
        "host": "example.com",
        "event_time": 1713700801.0,
        "ip_address": "203.0.113.10",
    }


def test_build_parser_accepts_tui_output():
    parser = cli.build_parser()

    args = parser.parse_args(
        ["http://127.0.0.1", "--output", "tui", "--refresh-rate", "8"]
    )

    assert args.output == "tui"
    assert args.refresh_rate == 8.0


def test_build_parser_defaults_to_live_output():
    parser = cli.build_parser()

    args = parser.parse_args(["http://127.0.0.1"])

    assert args.output == "live"


def test_build_parser_accepts_live_output():
    parser = cli.build_parser()

    args = parser.parse_args(["http://127.0.0.1", "--output", "live"])

    assert args.output == "live"


def test_run_dispatches_tui_mode(monkeypatch):
    cfg = Config(url="http://127.0.0.1", output="tui", refresh_rate=8.0)
    seen = {}

    def fake_run_tui(passed_cfg, probe_stream_fn=None):
        seen["cfg"] = passed_cfg
        seen["probe_stream_fn"] = probe_stream_fn
        return 7

    monkeypatch.setattr(cli, "run_tui", fake_run_tui, raising=False)

    exit_code = cli.run(cfg)

    assert exit_code == 7
    assert seen["cfg"] == cfg
    assert seen["probe_stream_fn"] is cli.probe_stream


def test_run_dispatches_live_mode(monkeypatch):
    cfg = Config(url="http://127.0.0.1", output="live", refresh_rate=8.0)
    seen = {}

    def fake_probe_stream(_cfg):
        raise AssertionError("probe stream should not be used in live dispatch test")

    def fake_run_live(passed_cfg, probe_stream_fn=None):
        seen["cfg"] = passed_cfg
        seen["probe_stream_fn"] = probe_stream_fn
        return 9

    monkeypatch.setattr(cli, "run_live", fake_run_live, raising=False)

    exit_code = cli.run(cfg, probe_stream_fn=fake_probe_stream)

    assert exit_code == 9
    assert seen["cfg"] == cfg
    assert seen["probe_stream_fn"] is fake_probe_stream


def test_main_builds_tui_config(monkeypatch):
    captured = {}

    def fake_run(cfg, probe_stream_fn=None):
        captured["cfg"] = cfg
        captured["probe_stream_fn"] = probe_stream_fn
        return 0

    monkeypatch.setattr(cli, "run", fake_run)

    exit_code = cli.main(["--output", "tui", "--refresh-rate", "5", "https://example.com"])

    assert exit_code == 0
    assert captured["cfg"].output == "tui"
    assert captured["cfg"].refresh_rate == 5.0


def test_main_tui_mode_defaults_to_unlimited_count(monkeypatch):
    captured = {}

    def fake_run(cfg, probe_stream_fn=None):
        captured["cfg"] = cfg
        return 0

    monkeypatch.setattr(cli, "run", fake_run)

    exit_code = cli.main(["--output", "tui", "https://example.com"])

    assert exit_code == 0
    assert captured["cfg"].output == "tui"
    assert captured["cfg"].count is None


def test_main_defaults_to_live_mode(monkeypatch):
    captured = {}

    def fake_run(cfg, probe_stream_fn=None):
        captured["cfg"] = cfg
        return 0

    monkeypatch.setattr(cli, "run", fake_run)

    exit_code = cli.main(["https://example.com"])

    assert exit_code == 0
    assert captured["cfg"].output == "live"


def test_main_builds_live_config(monkeypatch):
    captured = {}

    def fake_run(cfg, probe_stream_fn=None):
        captured["cfg"] = cfg
        captured["probe_stream_fn"] = probe_stream_fn
        return 0

    monkeypatch.setattr(cli, "run", fake_run)

    exit_code = cli.main(
        ["--output", "live", "--refresh-rate", "6", "https://example.com"]
    )

    assert exit_code == 0
    assert captured["cfg"].output == "live"
    assert captured["cfg"].refresh_rate == 6.0
    assert captured["probe_stream_fn"] is None


def test_main_live_mode_defaults_to_unlimited_count(monkeypatch):
    captured = {}

    def fake_run(cfg, probe_stream_fn=None):
        captured["cfg"] = cfg
        return 0

    monkeypatch.setattr(cli, "run", fake_run)

    exit_code = cli.main(["--output", "live", "https://example.com"])

    assert exit_code == 0
    assert captured["cfg"].output == "live"
    assert captured["cfg"].count is None


def test_run_live_does_not_swallow_unrelated_not_implemented_error(monkeypatch):
    cfg = Config(url="http://127.0.0.1", output="live")

    def fake_run_live(passed_cfg, probe_stream_fn=None):
        raise NotImplementedError("unexpected live bug")

    monkeypatch.setattr(cli, "run_live", fake_run_live, raising=False)

    with pytest.raises(NotImplementedError, match="unexpected live bug"):
        cli.run(cfg)


def test_main_rejects_non_positive_numeric_args():
    invalid_argv_cases = [
        ["http://127.0.0.1", "--count", "0"],
        ["http://127.0.0.1", "--count", "-1"],
        ["http://127.0.0.1", "--interval", "0"],
        ["http://127.0.0.1", "--interval", "-0.5"],
        ["http://127.0.0.1", "--timeout", "0"],
        ["http://127.0.0.1", "--timeout", "-2"],
        ["http://127.0.0.1", "--refresh-rate", "0"],
        ["http://127.0.0.1", "--refresh-rate", "-3"],
    ]

    for argv in invalid_argv_cases:
        try:
            cli.main(argv)
        except SystemExit as exc:
            assert exc.code == 2
        else:
            raise AssertionError(f"Expected SystemExit for argv={argv!r}")


def test_main_rejects_non_finite_numeric_args():
    invalid_argv_cases = [
        ["http://127.0.0.1", "--interval", "nan"],
        ["http://127.0.0.1", "--interval", "inf"],
        ["http://127.0.0.1", "--interval", "-inf"],
        ["http://127.0.0.1", "--timeout", "nan"],
        ["http://127.0.0.1", "--timeout", "inf"],
        ["http://127.0.0.1", "--timeout", "-inf"],
        ["http://127.0.0.1", "--refresh-rate", "nan"],
        ["http://127.0.0.1", "--refresh-rate", "inf"],
        ["http://127.0.0.1", "--refresh-rate", "-inf"],
    ]

    for argv in invalid_argv_cases:
        with pytest.raises(SystemExit) as exc_info:
            cli.main(argv)

        assert exc_info.value.code == 2


def test_main_rejects_invalid_thresholds():
    invalid_argv_cases = [
        ["http://127.0.0.1", "--warn-threshold", "nan"],
        ["http://127.0.0.1", "--warn-threshold", "inf"],
        ["http://127.0.0.1", "--warn-threshold", "-inf"],
        ["http://127.0.0.1", "--warn-threshold", "-1"],
        ["http://127.0.0.1", "--warn-threshold", "0"],
        ["http://127.0.0.1", "--crit-threshold", "nan"],
        ["http://127.0.0.1", "--crit-threshold", "inf"],
        ["http://127.0.0.1", "--crit-threshold", "-inf"],
        ["http://127.0.0.1", "--crit-threshold", "-1"],
        ["http://127.0.0.1", "--crit-threshold", "0"],
        [
            "http://127.0.0.1",
            "--warn-threshold",
            "20",
            "--crit-threshold",
            "10",
        ],
    ]

    for argv in invalid_argv_cases:
        with pytest.raises(SystemExit) as exc_info:
            cli.main(argv)

        assert exc_info.value.code == 2


def test_config_rejects_invalid_numeric_values():
    invalid_config_kwargs = [
        {"count": 0},
        {"interval": float("nan")},
        {"timeout": float("inf")},
        {"refresh_rate": float("-inf")},
        {"warn_threshold": -1.0},
        {"warn_threshold": float("nan")},
        {"crit_threshold": 0.0},
        {"crit_threshold": float("inf")},
        {"warn_threshold": 20.0, "crit_threshold": 10.0},
    ]

    for kwargs in invalid_config_kwargs:
        with pytest.raises(ValueError):
            Config(url="http://127.0.0.1", **kwargs)


def test_config_normalizes_url_without_scheme():
    cfg = Config(url="bing.com")
    assert cfg.url == "https://bing.com"


def test_config_preserves_explicit_https_url():
    cfg = Config(url="https://example.com")
    assert cfg.url == "https://example.com"


def test_config_preserves_explicit_http_url():
    cfg = Config(url="http://127.0.0.1")
    assert cfg.url == "http://127.0.0.1"


def test_config_preserves_tcp_scheme():
    cfg = Config(url="tcp://127.0.0.1:80")
    assert cfg.url == "tcp://127.0.0.1:80"
