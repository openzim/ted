"""Progress of the run, for humans (log) and for the Zimfarm (JSON file)"""

import json
import pathlib
import threading
import time

from ted2zim.constants import get_logger

logger = get_logger()

# minimum number of seconds between two progress log lines
LOG_INTERVAL = 30


def format_duration(seconds: float) -> str:
    """Human-friendly duration, e.g. 45s, 12m or 3h25m"""

    minutes, seconds = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h{minutes:02}m"
    if minutes:
        return f"{minutes}m"
    return f"{seconds}s"


class Progress:
    """Tracks one phase of the run at a time

    Progress is logged at most once every `interval` seconds, and written to the
    stats file, if any, in the format the Zimfarm expects: `{"done": n,
    "total": m}`. Safe to use from several threads.
    """

    def __init__(
        self,
        stats_path: pathlib.Path | None = None,
        *,
        interval: float = LOG_INTERVAL,
        clock=time.monotonic,
    ):
        self.stats_path = stats_path
        self.interval = interval
        self._clock = clock
        self._lock = threading.Lock()
        self.what = ""
        self.done = 0
        self.total = 0
        self._share_start = 0.0
        self._share_end = 0.0
        self._started_on = clock()
        self._last_log_on = self._started_on
        if stats_path:
            stats_path.parent.mkdir(parents=True, exist_ok=True)
        self._write_stats()

    def start_phase(self, what: str, total: int, *, share: tuple[float, float]):
        """Begins a phase of `total` steps, covering a share of the whole run

        share: fractions of the run at which the phase begins and ends
        """

        with self._lock:
            self.what = what
            self.done = 0
            self.total = total
            self._share_start, self._share_end = share
            self._started_on = self._clock()
            self._last_log_on = self._started_on
            self._write_stats()

    def set_total(self, total: int):
        with self._lock:
            self.total = total

    def advance(self, count: int = 1):
        """Accounts for `count` more steps done"""

        with self._lock:
            self.done += count
            self._write_stats()
            now = self._clock()
            if now - self._last_log_on < self.interval:
                return
            self._last_log_on = now
            report = self._report(now)
        logger.info(report)

    def finish(self):
        """Marks the whole run as done"""

        with self._lock:
            self._share_start = self._share_end = 1.0
            self._write_stats()

    def _report(self, now: float) -> str:
        percent = 100 * self.done / self.total if self.total else 100
        report = f"{self.what}: {self.done}/{self.total} ({percent:.0f}%)"
        elapsed = now - self._started_on
        if 0 < self.done < self.total:
            remaining = elapsed * (self.total - self.done) / self.done
            report += (
                f", {format_duration(elapsed)} elapsed, "
                f"~{format_duration(remaining)} left"
            )
        return report

    @property
    def overall(self) -> float:
        """Fraction of the whole run which is done"""

        phase = min(self.done / self.total, 1.0) if self.total else 0.0
        return self._share_start + (self._share_end - self._share_start) * phase

    def _write_stats(self):
        if not self.stats_path:
            return
        payload = {"done": round(self.overall * 1000), "total": 1000}
        try:
            self.stats_path.write_text(json.dumps(payload))
        except OSError as exc:
            logger.debug(f"Could not write progress to {self.stats_path}: {exc}")
