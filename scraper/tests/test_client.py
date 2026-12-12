import pytest
import requests

from ted2zim.ted import client as ted_client
from ted2zim.ted.client import (
    GRAPHQL_URL,
    MAX_MIN_INTERVAL,
    TedApiError,
    TedBlockedError,
    TedClient,
    TedError,
    TedNotFoundError,
)


class FakeResponse:
    def __init__(self, status=200, json_data=None, text="", headers=None, chunks=None):
        self.status_code = status
        self._json = json_data
        self.text = text
        self.headers = headers or {}
        self.encoding = None
        self._chunks = chunks or []
        self.closed = False

    def json(self):
        if self._json is None:
            raise ValueError("not JSON")
        return self._json

    def iter_content(self, chunk_size):  # noqa: ARG002
        for chunk in self._chunks:
            if isinstance(chunk, Exception):
                raise chunk
            yield chunk

    def close(self):
        self.closed = True


class FakeSession:
    """Answers requests with canned responses, or raises canned exceptions"""

    def __init__(self, answers):
        self.answers = list(answers)
        self.requests = []
        self.headers = {}

    def request(self, method, url, **kwargs):
        self.requests.append((method, url, kwargs))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


class FakeTime:
    """A clock which only moves when someone sleeps"""

    def __init__(self):
        self.now = 1000.0
        self.sleeps = []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def make_client(answers, **kwargs):
    fake_time = FakeTime()
    session = FakeSession(answers)
    client = TedClient(
        session=session,  # pyright: ignore[reportArgumentType]
        sleep=fake_time.sleep,
        clock=fake_time.clock,
        **kwargs,
    )
    return client, session, fake_time


def test_user_agent_is_set():
    _, session, _ = make_client([])
    assert session.headers["User-Agent"]


def test_requests_are_paced():
    client, _, fake_time = make_client(
        [FakeResponse(), FakeResponse(), FakeResponse()], min_interval=0.5
    )
    for _ in range(3):
        client.request("GET", "https://example.com")
    # first request goes right away, next ones wait for their turn
    assert fake_time.sleeps == [0.5, 0.5]
    assert client.nb_requests == 3


def test_no_wait_when_requests_are_far_apart():
    client, _, fake_time = make_client(
        [FakeResponse(), FakeResponse()], min_interval=0.5
    )
    client.request("GET", "https://example.com")
    fake_time.now += 10
    client.request("GET", "https://example.com")
    assert fake_time.sleeps == []


@pytest.mark.parametrize(
    "failure",
    [
        pytest.param(FakeResponse(status=503), id="server_error"),
        pytest.param(requests.ConnectionError("reset"), id="connection_error"),
        pytest.param(requests.Timeout("too slow"), id="timeout"),
        pytest.param(
            requests.exceptions.ChunkedEncodingError("cut"), id="cut_while_reading"
        ),
    ],
)
def test_transient_failure_is_retried(failure):
    client, session, fake_time = make_client(
        [failure, FakeResponse(text="ok")], min_interval=0
    )
    assert client.request("GET", "https://example.com").text == "ok"
    assert len(session.requests) == 2
    # backed off before the second attempt
    assert fake_time.sleeps == [2.0]


def test_backoff_grows_and_gives_up():
    client, session, fake_time = make_client(
        [FakeResponse(status=502)] * 4, min_interval=0, max_attempts=4
    )
    with pytest.raises(TedError, match="after 4 attempts"):
        client.request("GET", "https://example.com")
    assert len(session.requests) == 4
    assert fake_time.sleeps == [2.0, 4.0, 8.0]


def test_retry_after_is_honoured():
    client, _, fake_time = make_client(
        [FakeResponse(status=503, headers={"Retry-After": "42"}), FakeResponse()],
        min_interval=0,
    )
    client.request("GET", "https://example.com")
    assert fake_time.sleeps == [42.0]


def test_too_many_requests_slows_down():
    client, _, _ = make_client(
        [FakeResponse(status=429), FakeResponse()], min_interval=0.2
    )
    client.request("GET", GRAPHQL_URL, is_api=True)
    assert client.min_interval == pytest.approx(0.4)


def test_slow_down_is_capped():
    client, _, _ = make_client([], min_interval=4.0)
    client._slow_down()
    client._slow_down()
    assert client.min_interval == MAX_MIN_INTERVAL


@pytest.mark.parametrize("status", [403, 429])
def test_api_refusing_us_is_a_blockage(status):
    client, session, _ = make_client(
        [FakeResponse(status=status)] * 3, min_interval=0, max_attempts=3
    )
    with pytest.raises(TedBlockedError, match="rate-limited or banned"):
        client.request("POST", GRAPHQL_URL, is_api=True)
    # we insisted before concluding
    assert len(session.requests) == 3


def test_cdn_keeping_saying_too_many_requests_is_a_blockage():
    client, _, _ = make_client(
        [FakeResponse(status=429)] * 3, min_interval=0, max_attempts=3
    )
    with pytest.raises(TedBlockedError):
        client.request("GET", "https://cdn.example.com/video.mp4")


def test_being_asked_to_wait_for_long_is_a_blockage():
    client, session, fake_time = make_client(
        [FakeResponse(status=429, headers={"Retry-After": "86400"}), FakeResponse()],
        min_interval=0,
    )
    with pytest.raises(TedBlockedError, match="wait 86400s"):
        client.request("GET", "https://cdn.example.com/video.mp4")
    # we did not sleep for a day to find out
    assert fake_time.sleeps == []
    assert len(session.requests) == 1


def test_blockage_which_clears_is_not_reported():
    client, _, _ = make_client(
        [FakeResponse(status=429), FakeResponse(status=429), FakeResponse(text="ok")],
        min_interval=0,
    )
    assert client.request("POST", GRAPHQL_URL, is_api=True).text == "ok"


@pytest.mark.parametrize("status", [403, 404, 410])
def test_missing_file_is_not_retried(status):
    client, session, fake_time = make_client(
        [FakeResponse(status=status)], min_interval=0
    )
    with pytest.raises(TedNotFoundError):
        client.request("GET", "https://cdn.example.com/video.mp4")
    assert len(session.requests) == 1
    assert fake_time.sleeps == []


def test_client_error_is_not_retried():
    client, session, _ = make_client(
        [FakeResponse(status=400, text="bad query")], min_interval=0
    )
    with pytest.raises(TedError, match="bad query"):
        client.request("POST", GRAPHQL_URL, is_api=True)
    assert len(session.requests) == 1


def test_graphql_returns_data():
    client, session, _ = make_client([FakeResponse(json_data={"data": {"a": 1}})])
    assert client.graphql("query { a }", {"x": "y"}) == {"a": 1}
    method, url, kwargs = session.requests[0]
    assert (method, url) == ("POST", GRAPHQL_URL)
    assert kwargs["json"] == {"query": "query { a }", "variables": {"x": "y"}}


@pytest.mark.parametrize(
    "response,message",
    [
        pytest.param(
            FakeResponse(json_data={"errors": [{"message": "boom"}], "data": None}),
            "boom",
            id="errors",
        ),
        pytest.param(FakeResponse(json_data={"data": None}), "no data", id="no_data"),
        pytest.param(FakeResponse(text="<html>"), "JSON", id="not_json"),
    ],
)
def test_graphql_failures(response, message):
    client, _, _ = make_client([response])
    with pytest.raises(TedApiError, match=message):
        client.graphql("query { a }")


def test_get_json_and_text():
    client, _, _ = make_client(
        [FakeResponse(json_data={"a": 1}), FakeResponse(text="hello")]
    )
    assert client.get_json("https://example.com/a.json") == {"a": 1}
    assert client.get_text("https://example.com/a.txt") == "hello"


def test_get_json_not_json():
    client, _, _ = make_client([FakeResponse(text="nope")])
    with pytest.raises(TedError, match="not JSON"):
        client.get_json("https://example.com/a.json")


def test_download(tmp_path):
    client, _, _ = make_client([FakeResponse(chunks=[b"abc", b"def"])])
    fpath = tmp_path / "file.bin"
    client.download("https://example.com/file.bin", fpath)
    assert fpath.read_bytes() == b"abcdef"


def test_interrupted_download_leaves_no_file(tmp_path):
    client, _, _ = make_client(
        [FakeResponse(chunks=[b"abc", requests.ConnectionError("cut")])]
    )
    fpath = tmp_path / "file.bin"
    with pytest.raises(TedError, match="interrupted"):
        client.download("https://example.com/file.bin", fpath)
    assert not fpath.exists()


def test_retry_after_as_date(monkeypatch):
    import datetime as dt  # noqa: PLC0415

    class FixedDatetime(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 1, 1, 12, 0, 0, tzinfo=tz)

    monkeypatch.setattr(ted_client.dt, "datetime", FixedDatetime)
    response = FakeResponse(headers={"Retry-After": "Thu, 01 Jan 2026 12:00:30 GMT"})
    assert TedClient._retry_after(response) == 30.0  # pyright: ignore[reportArgumentType]
    assert TedClient._retry_after(FakeResponse(headers={"Retry-After": "soon"})) is None  # pyright: ignore[reportArgumentType]
    assert TedClient._retry_after(FakeResponse()) is None  # pyright: ignore[reportArgumentType]
