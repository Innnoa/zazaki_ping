from dataclasses import dataclass


@dataclass(slots=True)
class Metrics:
    total: int = 0
    ok: int = 0
    errors: int = 0
    total_latency_ms: float = 0.0
    min_latency_ms: float | None = None
    max_latency_ms: float | None = None

    def update(self, latency_ms: float, is_error: bool) -> None:
        self.total += 1
        if is_error:
            self.errors += 1
            return

        self.ok += 1
        self.total_latency_ms += latency_ms
        if self.min_latency_ms is None or latency_ms < self.min_latency_ms:
            self.min_latency_ms = latency_ms
        if self.max_latency_ms is None or latency_ms > self.max_latency_ms:
            self.max_latency_ms = latency_ms

    @property
    def mean_latency_ms(self) -> float:
        if self.ok == 0:
            return 0.0
        return self.total_latency_ms / self.ok
