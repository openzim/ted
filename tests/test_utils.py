import pytest

from ted2zim import utils


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


@pytest.fixture
def fake_request_url(monkeypatch):
    """stub ted2zim.utils.request_url with a canned JSON payload"""

    def _fake_request_url(payload):
        monkeypatch.setattr(
            utils,
            "request_url",
            lambda *_args, **_kwargs: FakeResponse(payload),
        )

    return _fake_request_url


def topics_payload(topics):
    return {
        "data": {
            "search": {
                "status": "OK",
                "talkFacets": {
                    "topics": [
                        {"value": value, "count": count} for value, count in topics
                    ]
                },
            }
        }
    }


def test_get_all_topics(fake_request_url):
    # TED returns topics by decreasing talk count, we want them sorted by name
    fake_request_url(
        topics_payload([("science", 2886), ("history", 847), ("animation", 438)])
    )
    assert utils.get_all_topics() == [
        "animation",
        "history",
        "science",
    ]


def test_get_all_topics_keeps_values_verbatim(fake_request_url):
    # the search API matches topics verbatim, e.g. " personal branding" has talks
    # while "personal branding" has none
    fake_request_url(topics_payload([(" personal branding", 2)]))
    assert utils.get_all_topics() == [" personal branding"]


def test_get_all_topics_errors(fake_request_url):
    fake_request_url({"errors": [{"message": "Cannot query field"}], "data": None})
    with pytest.raises(ValueError, match="returned error"):
        utils.get_all_topics()


def test_get_all_topics_empty(fake_request_url):
    fake_request_url(topics_payload([]))
    with pytest.raises(ValueError, match="came back empty"):
        utils.get_all_topics()


@pytest.mark.parametrize(
    "seconds,expected",
    [
        pytest.param(0, "0s", id="zero"),
        pytest.param(45.7, "45s", id="seconds"),
        pytest.param(60, "1m", id="one_minute"),
        pytest.param(750, "12m", id="minutes"),
        pytest.param(3600, "1h00m", id="one_hour"),
        pytest.param(12345, "3h25m", id="hours"),
    ],
)
def test_format_duration(seconds, expected):
    assert utils.format_duration(seconds) == expected


@pytest.fixture
def fake_clock(monkeypatch):
    """stub time.monotonic with a clock we move by hand"""

    now = [1000.0]

    def _elapse(seconds):
        now[0] += seconds

    monkeypatch.setattr(utils.time, "monotonic", lambda: now[0])
    return _elapse


@pytest.fixture
def log_lines(monkeypatch):
    """collect what is logged at info level ; the lib logger does not propagate,
    so caplog does not see it"""

    lines = []
    monkeypatch.setattr(utils.logger, "info", lines.append)
    return lines


def test_progress_logger_reports_at_interval(fake_clock, log_lines):
    progress = utils.ProgressLogger("Topic history", 100, interval=30)

    # nothing reported until the interval has elapsed
    for _ in range(10):
        progress.advance()
    assert log_lines == []

    fake_clock(30)
    progress.advance()
    assert log_lines == ["Topic history: 11/100 (11%), 30s elapsed, ~4m left"]

    # the next report has to wait for another interval
    progress.advance()
    assert len(log_lines) == 1


def test_progress_logger_counts_several_items_at_once(fake_clock, log_lines):
    progress = utils.ProgressLogger("Links", 8, interval=30)
    fake_clock(60)
    progress.advance(count=4)
    assert log_lines == ["Links: 4/8 (50%), 1m elapsed, ~1m left"]


@pytest.mark.parametrize(
    "total,done,expected",
    [
        # no estimate without any item done, there is no pace to extrapolate from
        pytest.param(10, 0, "Topic history: 0/10 (0%)", id="nothing_done"),
        # nor once done, there is nothing left to wait for
        pytest.param(2, 2, "Topic history: 2/2 (100%)", id="all_done"),
        # a topic can come back empty, which must not divide by zero
        pytest.param(0, 0, "Topic history: 0/0 (100%)", id="empty"),
    ],
)
def test_progress_logger_report_without_estimate(fake_clock, total, done, expected):
    progress = utils.ProgressLogger("Topic history", total)
    progress.done = done
    fake_clock(60)
    assert progress.report() == expected
