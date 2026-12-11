import pytest
from conftest import FakeGraphqlClient

from ted2zim.media.subtitles import cue_text, fetch_subtitles, timestamp, to_webvtt
from ted2zim.ted.api import TedApi
from ted2zim.ted.client import TedApiError, TedBlockedError
from ted2zim.ted.models import Cue

METADATA_URL = "https://example.com/metadata.json"


def cue(time: int, text: str, end_time: int | None = None) -> Cue:
    return Cue(text=text, time=time, end_time=end_time)


def transcript(*cues: tuple[int, int, str]) -> dict:
    """A transcript as TED's API answers it"""

    return {
        "paragraphs": [
            {"cues": [{"time": start, "endTime": end, "text": text}]}
            for start, end, text in cues
        ]
    }


def make_api(answers, *, intro: float | None = 3.504) -> TedApi:
    client = FakeGraphqlClient(answers)
    if intro is not None:
        client.jsons[METADATA_URL] = {
            "domains": [
                {"duration": intro, "primaryDomain": False},
                {"duration": 600.0, "primaryDomain": True},
            ]
        }
    return TedApi(client)  # pyright: ignore[reportArgumentType]


@pytest.mark.parametrize(
    "milliseconds,expected",
    [
        (0, "00:00:00.000"),
        (4096, "00:00:04.096"),
        (62_345, "00:01:02.345"),
        (3_723_004, "01:02:03.004"),
        (-5, "00:00:00.000"),
    ],
)
def test_timestamp(milliseconds, expected):
    assert timestamp(milliseconds) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        pytest.param("  Hello \n", "Hello", id="trimmed"),
        pytest.param("two\nlines", "two\nlines", id="line_break_kept"),
        # a blank line would end the cue: TED's own files lose such cues
        pytest.param("first\n\nsecond", "first\nsecond", id="blank_line"),
        pytest.param("first\r\n \r\nsecond", "first\nsecond", id="blank_line_crlf"),
        pytest.param("a --> b", "a -> b", id="arrow"),
    ],
)
def test_cue_text(text, expected):
    assert cue_text(text) == expected


def test_to_webvtt_shifts_cues_by_the_intro():
    document = to_webvtt(
        [cue(592, "People say things", 4584), cue(4584, "(Laughter)", 6578)],
        offset=3504,
    )
    assert document == (
        "WEBVTT\n"
        "\n"
        "00:00:04.096 --> 00:00:08.088\n"
        "People say things\n"
        "\n"
        "00:00:08.088 --> 00:00:10.082\n"
        "(Laughter)\n"
    )


def test_to_webvtt_ends_cues_sensibly():
    document = to_webvtt(
        [
            # no end told: until the next cue
            cue(0, "first"),
            # an end beyond the next cue: cut there
            cue(2000, "second", 9000),
            # the last one, without end: long enough to be read
            cue(5000, "third"),
        ],
        offset=0,
    )
    assert "00:00:00.000 --> 00:00:02.000\nfirst" in document
    assert "00:00:02.000 --> 00:00:05.000\nsecond" in document
    assert "00:00:05.000 --> 00:00:08.000\nthird" in document


def test_to_webvtt_skips_empty_cues():
    document = to_webvtt([cue(0, "  ", 1000), cue(1000, "said", 2000)], offset=0)
    assert document.count("-->") == 1
    assert "said" in document


def test_fetch_subtitles():
    api = make_api(
        [
            {
                "t0": transcript((592, 4584, "Hello")),
                "t1": transcript((592, 4584, "Bonjour")),
                # TED has no German transcript
                "t2": None,
            }
        ]
    )
    documents = fetch_subtitles(api, "2011", METADATA_URL, ["en", "fr", "de"])
    assert list(documents) == ["en", "fr"]
    assert documents["fr"] == "WEBVTT\n\n00:00:04.096 --> 00:00:08.088\nBonjour\n"
    # all languages in a single request
    ((query, variables),) = api.client.calls  # pyright: ignore[reportAttributeAccessIssue]
    assert variables == {"id": "2011", "l0": "en", "l1": "fr", "l2": "de"}
    assert "t1: translation(videoId: $id, language: $l1)" in query


def test_fetch_subtitles_of_a_talk_without_intro():
    api = make_api([{"t0": transcript((1000, 2000, "Hello"))}], intro=None)
    api.client.jsons[METADATA_URL] = {  # pyright: ignore[reportAttributeAccessIssue]
        "domains": [{"duration": 531.3, "primaryDomain": True}]
    }
    documents = fetch_subtitles(api, "192776", METADATA_URL, ["en"])
    assert "00:00:01.000 --> 00:00:02.000" in documents["en"]


def test_fetch_subtitles_without_knowing_when_the_talk_starts():
    # the side-car of the stream cannot be had: subtitles are kept, unshifted
    api = make_api([{"t0": transcript((1000, 2000, "Hello"))}], intro=None)
    documents = fetch_subtitles(api, "1", METADATA_URL, ["en"])
    assert "00:00:01.000 --> 00:00:02.000" in documents["en"]
    # a talk without stream at all
    api = make_api([{"t0": transcript((1000, 2000, "Hello"))}])
    documents = fetch_subtitles(api, "1", None, ["en"])
    assert "00:00:01.000 --> 00:00:02.000" in documents["en"]


def test_fetch_no_subtitles_asks_nothing():
    api = make_api([])
    assert fetch_subtitles(api, "1", METADATA_URL, []) == {}
    assert api.client.calls == []  # pyright: ignore[reportAttributeAccessIssue]


def test_fetch_subtitles_when_ted_has_none():
    api = make_api([{"t0": None, "t1": {"paragraphs": []}}])
    assert fetch_subtitles(api, "1", METADATA_URL, ["en", "fr"]) == {}


def test_transcripts_are_asked_one_by_one_when_a_batch_fails():
    api = make_api(
        [
            TedApiError("TED API returned error(s): Subgraph errors redacted"),
            {"t0": transcript((0, 1000, "Hello"))},
            TedApiError("TED API returned error(s): Subgraph errors redacted"),
        ]
    )
    transcripts = api.get_transcripts("1", ["en", "xx"])
    # the transcript TED chokes on is lost, not the other one
    assert list(transcripts) == ["en"]
    assert transcripts["en"][0].end_time == 1000


def test_transcripts_are_asked_in_batches(monkeypatch):
    from ted2zim.ted import api as ted_api  # noqa: PLC0415

    monkeypatch.setattr(ted_api, "TRANSCRIPTS_PER_REQUEST", 2)
    api = make_api(
        [
            {"t0": transcript((0, 1000, "a")), "t1": transcript((0, 1000, "b"))},
            {"t0": transcript((0, 1000, "c"))},
        ]
    )
    assert list(api.get_transcripts("1", ["en", "fr", "de"])) == ["en", "fr", "de"]
    assert len(api.client.calls) == 2  # pyright: ignore[reportAttributeAccessIssue]


def test_unreadable_transcript_is_left_out():
    api = make_api(
        [
            {
                "t0": {"paragraphs": [{"cues": [{"text": "no time"}]}]},
                "t1": transcript((0, 1000, "fine")),
            }
        ]
    )
    assert list(api.get_transcripts("1", ["en", "fr"])) == ["fr"]


def test_blockage_is_not_swallowed():
    api = make_api([TedBlockedError("TED keeps refusing our requests")])
    with pytest.raises(TedBlockedError):
        fetch_subtitles(api, "1", METADATA_URL, ["en", "fr"])
