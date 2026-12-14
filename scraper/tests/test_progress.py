import json

import pytest

from ted2zim import progress as progress_module
from ted2zim.progress import Progress, format_duration


@pytest.mark.parametrize(
    "seconds,expected",
    [
        (0, "0s"),
        (45, "45s"),
        (59.9, "59s"),
        (60, "1m"),
        (725, "12m"),
        (3600, "1h00m"),
        (12300, "3h25m"),
    ],
)
def test_format_duration(seconds, expected):
    assert format_duration(seconds) == expected


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


@pytest.fixture
def log_lines(monkeypatch):
    """Lines logged at info level: the scraper logger does not reach caplog"""

    lines = []
    monkeypatch.setattr(progress_module.logger, "info", lines.append)
    return lines


def test_progress_logs_at_most_once_per_interval(log_lines):
    clock = FakeClock()
    progress = Progress(interval=30, clock=clock)
    progress.start_phase("Fetching talks", 10, share=(0.0, 1.0))
    clock.now = 10
    progress.advance()
    assert log_lines == []
    clock.now = 31
    progress.advance()
    assert log_lines == ["Fetching talks: 2/10 (20%), 31s elapsed, ~2m left"]
    clock.now = 40
    progress.advance()
    assert len(log_lines) == 1


def test_progress_report_when_done_has_no_estimate(log_lines):
    clock = FakeClock()
    progress = Progress(interval=0, clock=clock)
    progress.start_phase("Fetching talks", 1, share=(0.0, 1.0))
    clock.now = 5
    progress.advance()
    assert log_lines == ["Fetching talks: 1/1 (100%)"]


def test_progress_without_total(log_lines):
    clock = FakeClock()
    progress = Progress(interval=0, clock=clock)
    progress.start_phase("Listing talks", 0, share=(0.0, 1.0))
    clock.now = 5
    progress.advance()
    assert log_lines == ["Listing talks: 1/0 (100%)"]


def test_progress_overall_combines_phases():
    progress = Progress(clock=FakeClock())
    assert progress.overall == 0.0
    progress.start_phase("Listing talks", 4, share=(0.0, 0.2))
    progress.advance(2)
    assert progress.overall == pytest.approx(0.1)
    progress.start_phase("Fetching talks", 10, share=(0.2, 1.0))
    assert progress.overall == pytest.approx(0.2)
    progress.advance(5)
    assert progress.overall == pytest.approx(0.6)
    # more steps than announced do not overflow
    progress.advance(50)
    assert progress.overall == pytest.approx(1.0)


def test_progress_set_total():
    progress = Progress(clock=FakeClock())
    progress.start_phase("Listing talks", 1, share=(0.0, 1.0))
    progress.set_total(4)
    progress.advance()
    assert progress.overall == pytest.approx(0.25)


def test_progress_writes_stats_file(tmp_path):
    stats_path = tmp_path / "sub" / "stats.json"
    progress = Progress(stats_path, clock=FakeClock())
    assert json.loads(stats_path.read_text()) == {"done": 0, "total": 1000}
    progress.start_phase("Fetching talks", 4, share=(0.5, 1.0))
    progress.advance()
    assert json.loads(stats_path.read_text()) == {"done": 625, "total": 1000}
    progress.finish()
    assert json.loads(stats_path.read_text()) == {"done": 1000, "total": 1000}


def test_progress_survives_unwritable_stats_file(tmp_path):
    stats_path = tmp_path / "stats.json"
    progress = Progress(stats_path, clock=FakeClock())
    stats_path.unlink()
    stats_path.mkdir()
    progress.start_phase("Fetching talks", 4, share=(0.0, 1.0))
    progress.advance()
