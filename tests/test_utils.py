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


@pytest.fixture
def fake_playlist_pages(monkeypatch):
    """stub ted2zim.utils.request_url with successive playlist pages

    returns the list of GraphQL variables of each request made
    """

    def _fake_playlist_pages(*pages):
        payloads = list(pages)
        requested = []

        def _request_url(_url, json_data=None, **_kwargs):
            requested.append(json_data["variables"])  # pyright: ignore
            return FakeResponse(payloads.pop(0))

        monkeypatch.setattr(utils, "request_url", _request_url)
        return requested

    return _fake_playlist_pages


def playlist_payload(slugs, end_cursor, *, has_next_page=False):
    return {
        "data": {
            "playlist": {
                "title": "How does my brain work?",
                "description": "How exactly does the brain create inspired inventions?",
                "videos": {
                    "pageInfo": {
                        "hasNextPage": has_next_page,
                        "endCursor": end_cursor,
                    },
                    "nodes": [{"slug": slug} for slug in slugs],
                },
            }
        }
    }


def test_get_playlist(fake_playlist_pages):
    requested = fake_playlist_pages(
        playlist_payload(["paul_bloom_the_origins_of_pleasure"], "1")
    )
    assert utils.get_playlist(1) == (
        "How does my brain work?",
        "How exactly does the brain create inspired inventions?",
        ["paul_bloom_the_origins_of_pleasure"],
    )
    assert requested == [{"id": "1", "first": 50, "after": None}]


def test_get_playlist_paginates(fake_playlist_pages):
    # the playlist page itself only lists the first 50 talks of a playlist
    requested = fake_playlist_pages(
        playlist_payload(["talk_a", "talk_b"], "2", has_next_page=True),
        playlist_payload(["talk_c"], "3"),
    )
    _, _, slugs = utils.get_playlist(700)
    assert slugs == ["talk_a", "talk_b", "talk_c"]
    assert [variables["after"] for variables in requested] == [None, "2"]


def test_get_playlist_stops_on_empty_page(fake_playlist_pages):
    requested = fake_playlist_pages(
        playlist_payload(["talk_a"], "1", has_next_page=True),
        playlist_payload([], None, has_next_page=True),
    )
    _, _, slugs = utils.get_playlist(700)
    assert slugs == ["talk_a"]
    assert len(requested) == 2


def test_get_playlist_does_not_exist(fake_playlist_pages):
    fake_playlist_pages({"data": {"playlist": None}})
    with pytest.raises(ValueError, match="does not exist"):
        utils.get_playlist(9999999)


def test_get_playlist_errors(fake_playlist_pages):
    fake_playlist_pages({"errors": [{"message": "Cannot query field"}], "data": None})
    with pytest.raises(ValueError, match="returned error"):
        utils.get_playlist(1)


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


def transcript_payload(translation):
    return {"data": {"translation": translation}}


TRANSCRIPT = {
    "paragraphs": [
        {
            "cues": [
                {
                    "text": "In 1606, a large trading ship struck",
                    "time": 6919,
                    "endTime": 9000,
                },
                {
                    "text": "  a rock off the coast of Lisbon.  ",
                    "time": 9000,
                    "endTime": 12925,
                },
            ]
        },
        {
            "cues": [
                {"text": "It was black peppercorns.", "time": 23686, "endTime": 26314}
            ]
        },
    ]
}


def test_json_to_vtt():
    assert utils.WebVTT.json_to_vtt(TRANSCRIPT, offset=0) == (
        "WEBVTT\n\n"
        "00:00:06.919 --> 00:00:09.000\n"
        "In 1606, a large trading ship struck\n\n"
        "00:00:09.000 --> 00:00:12.925\n"
        "a rock off the coast of Lisbon.\n\n"
        "00:00:23.686 --> 00:00:26.314\n"
        "It was black peppercorns.\n\n"
    )


def test_json_to_vtt_offset():
    # the offset accounts for the intro domains of the talk video
    vtt = utils.WebVTT.json_to_vtt(TRANSCRIPT, offset=3600000)
    assert "01:00:06.919 --> 01:00:09.000" in vtt


@pytest.mark.parametrize(
    "translation",
    [
        pytest.param({"paragraphs": []}, id="no_paragraph"),
        pytest.param({"paragraphs": [{"cues": []}]}, id="no_cue"),
        pytest.param({"paragraphs": None}, id="null_paragraphs"),
    ],
)
def test_json_to_vtt_without_cue(translation):
    assert utils.WebVTT.json_to_vtt(translation, offset=0) == "WEBVTT\n\n"


def test_webvtt_convert(fake_request_url):
    fake_request_url(transcript_payload(TRANSCRIPT))
    vtt = utils.WebVTT(158826, "fr").convert(offset=0)
    assert vtt is not None
    assert vtt.startswith("WEBVTT\n\n00:00:06.919 --> 00:00:09.000\n")


@pytest.mark.parametrize(
    "payload",
    [
        # TED has no transcript in that language for that talk
        pytest.param({"data": {"translation": None}}, id="no_translation"),
        pytest.param({"data": None}, id="no_data"),
    ],
)
def test_webvtt_convert_without_transcript(fake_request_url, payload):
    fake_request_url(payload)
    assert utils.WebVTT(158826, "xx").convert(offset=0) is None


def test_webvtt_convert_logs_graphql_errors(fake_request_url, monkeypatch):
    # a failing query means every subtitle of every talk is missing, so it must
    # not be mistaken for TED simply having no transcript
    errors = []
    monkeypatch.setattr(utils.logger, "error", errors.append)
    fake_request_url(
        {"errors": [{"message": 'Cannot query field "endTime"'}], "data": None}
    )

    assert utils.WebVTT(158826, "fr").convert(offset=0) is None
    assert len(errors) == 1
    assert "Cannot query field" in errors[0]
