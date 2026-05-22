import http.server
import socket
import socketserver
import threading
from itertools import islice

from zazaki_ping.config import Config
from zazaki_ping.probe import ProbeResult, probe_once, probe_stream


class QuietHandler(http.server.BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()

    def log_message(self, format, *args):
        pass


def run_http_server():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), QuietHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def run_tcp_server():
    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            self.request.close()

    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def test_probe_once_http_head_success():
    server, thread = run_http_server()
    try:
        cfg = Config(url=f"http://127.0.0.1:{server.server_port}", count=1)
        result = probe_once(cfg, seq=1)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=1)

    assert result.error is None
    assert result.status_code == 200
    assert result.content_type == "text/plain"
    assert result.latency_ms >= 0
    assert result.event_time is not None
    assert result.ip_address == "127.0.0.1"


def test_probe_once_tcp_success():
    server, thread = run_tcp_server()
    try:
        port = server.server_address[1]
        cfg = Config(url=f"tcp://127.0.0.1:{port}", count=1)
        result = probe_once(cfg, seq=1)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=1)

    assert result.error is None
    assert result.status_code == 0
    assert result.content_type == "tcp/connection"
    assert result.latency_ms >= 0
    assert result.event_time is not None
    assert result.ip_address == "127.0.0.1"


def test_probe_stream_honors_interval_between_probes(monkeypatch):
    calls = []
    slept = []

    def fake_probe_once(cfg, seq):
        calls.append(seq)
        return ProbeResult(
            seq=seq,
            latency_ms=1.0,
            status_code=200,
            error=None,
            content_type="text/plain",
            host="127.0.0.1",
        )

    def fake_sleep(value):
        slept.append(value)

    monkeypatch.setattr("zazaki_ping.probe.probe_once", fake_probe_once)
    monkeypatch.setattr("zazaki_ping.probe.time.sleep", fake_sleep)

    cfg = Config(url="http://127.0.0.1", count=3, interval=0.25)
    results = list(probe_stream(cfg))

    assert [result.seq for result in results] == [1, 2, 3]
    assert calls == [1, 2, 3]
    assert slept == [0.25, 0.25]


def test_probe_stream_without_count_is_unbounded(monkeypatch):
    def fake_probe_once(cfg, seq):
        return ProbeResult(
            seq=seq,
            latency_ms=1.0,
            status_code=200,
            error=None,
            content_type="text/plain",
            host="127.0.0.1",
        )

    monkeypatch.setattr("zazaki_ping.probe.probe_once", fake_probe_once)
    monkeypatch.setattr("zazaki_ping.probe.time.sleep", lambda _: None)

    cfg = Config(url="http://127.0.0.1", count=None, interval=0.1)
    results = list(islice(probe_stream(cfg), 3))

    assert [result.seq for result in results] == [1, 2, 3]
