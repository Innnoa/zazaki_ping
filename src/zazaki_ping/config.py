from dataclasses import dataclass
import math


@dataclass(slots=True)
class Config:
    url: str
    interval: float = 1.0
    count: int | None = None
    timeout: float = 5.0
    method: str = "HEAD"
    output: str = "plain"
    warn_threshold: float | None = None
    crit_threshold: float | None = None
    refresh_rate: float = 4.0

    def __post_init__(self) -> None:
        if self.count is not None and self.count <= 0:
            raise ValueError("count must be > 0")

        self._require_positive_finite("interval", self.interval)
        self._require_positive_finite("timeout", self.timeout)
        self._require_positive_finite("refresh_rate", self.refresh_rate)

        if self.warn_threshold is not None:
            self._require_positive_finite("warn_threshold", self.warn_threshold)

        if self.crit_threshold is not None:
            self._require_positive_finite("crit_threshold", self.crit_threshold)

        if (
            self.warn_threshold is not None
            and self.crit_threshold is not None
            and self.crit_threshold < self.warn_threshold
        ):
            raise ValueError("crit_threshold must be >= warn_threshold")

    @staticmethod
    def _require_positive_finite(name: str, value: float) -> None:
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be finite and > 0")
