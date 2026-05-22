from __future__ import annotations

import time

from .probe import ProbeResult


def result_core_fields(result: ProbeResult) -> dict[str, object]:
    return {
        "seq": result.seq,
        "latency_ms": result.latency_ms,
        "status_code": result.status_code,
        "error": result.error,
        "content_type": result.content_type,
        "host": result.host,
        "event_time": result.event_time,
        "ip_address": result.ip_address,
    }


def format_event_time(timestamp: float | None) -> str:
    if timestamp is None:
        return "--:--:--"
    return time.strftime("%H:%M:%S", time.localtime(timestamp))


def format_host_ip(result: ProbeResult) -> str:
    host = result.host or "-"
    ip_address = result.ip_address or "-"
    if ip_address == "-":
        return host
    if host == "-":
        return ip_address
    return f"{host} / {ip_address}"


def result_display_fields(result: ProbeResult) -> dict[str, str]:
    status = result.error or str(result.status_code or "-")
    latency = "-" if result.error else f"{result.latency_ms:.3f}ms"
    return {
        "time": format_event_time(result.event_time),
        "host": result.host or "-",
        "ip_address": result.ip_address or "-",
        "host_ip": format_host_ip(result),
        "status": status,
        "latency": latency,
    }


def format_plain_result(result: ProbeResult) -> str:
    fields = result_display_fields(result)
    host_value = fields["ip_address"] if fields["ip_address"] != "-" else fields["host"]
    if result.error:
        return f"[{result.seq}] {fields['time']} error: {result.error} {host_value}"
    return f"[{result.seq}] {fields['time']} {fields['latency']} {fields['status']} {host_value}"


def result_json_dict(result: ProbeResult) -> dict[str, object]:
    return result_core_fields(result)
