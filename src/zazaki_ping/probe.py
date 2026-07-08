from dataclasses import dataclass
import socket
import time
from urllib.parse import urlparse

from .config import Config


@dataclass(slots=True)
class ProbeResult:
    seq: int
    latency_ms: float
    status_code: int | None
    error: str | None
    content_type: str | None
    host: str | None
    event_time: float | None = None
    ip_address: str | None = None


def _resolve_ip_address(host: str | None) -> str | None:
    if not host:
        return None
    try:
        return socket.gethostbyname(host)
    except OSError:
        return None


def probe_once(cfg: Config, seq: int) -> ProbeResult:
    parsed = urlparse(cfg.url)
    if parsed.scheme == "tcp":
        return _probe_tcp(cfg, seq, parsed.hostname, parsed.port)
    return _probe_http(cfg, seq)


def probe_stream(cfg: Config):
    seq = 1
    while cfg.count is None or seq <= cfg.count:
        yield probe_once(cfg, seq)
        seq += 1
        if cfg.count is None or seq <= cfg.count:
            time.sleep(cfg.interval)


def _probe_http(cfg: Config, seq: int) -> ProbeResult:
    from urllib.request import Request
    from urllib.error import HTTPError

    parsed = urlparse(cfg.url)
    host = parsed.hostname
    if not host:
        return ProbeResult(
            seq=seq,
            latency_ms=0.0,
            status_code=None,
            error="InvalidHTTPUrl",
            content_type=None,
            host=None,
        )
    request = Request(cfg.url, method=cfg.method)
    event_time = time.time()
    ip_address = _resolve_ip_address(host)
    started = time.perf_counter()
    try:
        opener = _no_redirect_opener()
        with opener.open(request, timeout=cfg.timeout) as response:
            latency_ms = (time.perf_counter() - started) * 1000
            content_type = response.headers.get_content_type()
            return ProbeResult(
                seq=seq,
                latency_ms=latency_ms,
                status_code=response.status,
                error=None,
                content_type=content_type,
                host=host,
                event_time=event_time,
                ip_address=ip_address,
            )
    except HTTPError as exc:
        latency_ms = (time.perf_counter() - started) * 1000
        content_type = exc.headers.get_content_type()
        return ProbeResult(
            seq=seq,
            latency_ms=latency_ms,
            status_code=exc.code,
            error=None,
            content_type=content_type,
            host=host,
            event_time=event_time,
            ip_address=ip_address,
        )
    except OSError as exc:
        latency_ms = (time.perf_counter() - started) * 1000
        return ProbeResult(
            seq=seq,
            latency_ms=latency_ms,
            status_code=None,
            error=exc.__class__.__name__,
            content_type=None,
            host=host,
            event_time=event_time,
            ip_address=ip_address,
        )


def _probe_tcp(
    cfg: Config, seq: int, host: str | None, port: int | None
) -> ProbeResult:
    event_time = time.time()
    ip_address = _resolve_ip_address(host)
    if not host or not port:
        return ProbeResult(
            seq=seq,
            latency_ms=0.0,
            status_code=None,
            error="InvalidTCPUrl",
            content_type=None,
            host=None,
            event_time=event_time,
            ip_address=None,
        )
    started = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=cfg.timeout):
            latency_ms = (time.perf_counter() - started) * 1000
            return ProbeResult(
                seq=seq,
                latency_ms=latency_ms,
                status_code=0,
                error=None,
                content_type="tcp/connection",
                host=host,
                event_time=event_time,
                ip_address=ip_address,
            )
    except OSError as exc:
        latency_ms = (time.perf_counter() - started) * 1000
        return ProbeResult(
            seq=seq,
            latency_ms=latency_ms,
            status_code=None,
            error=exc.__class__.__name__,
            content_type=None,
            host=host,
            event_time=event_time,
            ip_address=ip_address,
        )


_no_redirect_opener_cache = None


def _no_redirect_opener():
    global _no_redirect_opener_cache
    if _no_redirect_opener_cache is None:
        from urllib.request import HTTPRedirectHandler, build_opener

        class _NoRedirectHandler(HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        _no_redirect_opener_cache = build_opener(_NoRedirectHandler)
    return _no_redirect_opener_cache
