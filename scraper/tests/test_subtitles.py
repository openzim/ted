import pytest
from conftest import FakeGraphqlClient

from ted2zim.media.subtitles import cue_text, fetch_subtitles, timestamp, to_webvtt
from ted2zim.ted.api import TedApi
from ted2zim.ted.client import TedApiError, TedBlockedError, TedError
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
        # a lone carriage return ends a line too
        pytest.param("first\r\rsecond\rthird", "first\nsecond\nthird", id="cr"),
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
    assert document is not None
    assert "00:00:00.000 --> 00:00:02.000\nfirst" in document
    assert "00:00:02.000 --> 00:00:05.000\nsecond" in document
    assert "00:00:05.000 --> 00:00:08.000\nthird" in document


def test_to_webvtt_skips_empty_cues():
    document = to_webvtt([cue(0, "  ", 1000), cue(1000, "said", 2000)], offset=0)
    assert document is not None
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


def test_to_webvtt_of_nothing_to_show():
    assert to_webvtt([cue(0, "  ", 1000), cue(1000, "\n", 2000)], offset=0) is None
    assert to_webvtt([], offset=0) is None


def test_to_webvtt_leaves_out_what_ends_before_the_video_starts():
    document = to_webvtt(
        [cue(-5000, "early", -3000), cue(-500, "cut", 1000), cue(1000, "fine", 2000)],
        offset=0,
    )
    assert document == (
        "WEBVTT\n\n00:00:00.000 --> 00:00:01.000\ncut\n\n"
        "00:00:01.000 --> 00:00:02.000\nfine\n"
    )


def test_fetch_subtitles_leaves_out_a_language_with_nothing_to_show():
    api = make_api(
        [{"t0": transcript((0, 1000, "  ")), "t1": transcript((0, 1000, "Bonjour"))}]
    )
    assert list(fetch_subtitles(api, "1", METADATA_URL, ["en", "fr"])) == ["fr"]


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


def test_one_failing_transcript_is_found_by_halves():
    languages = [f"l{index}" for index in range(20)]
    bad = "l13"

    def answer(_query, variables):
        asked = [variables[f"l{index}"] for index in range(len(variables) - 1)]
        if bad in asked:
            raise TedApiError("TED API returned error(s): Subgraph errors redacted")
        return {
            f"t{index}": transcript((0, 1000, language))
            for index, language in enumerate(asked)
        }

    api = make_api([answer] * 30)
    transcripts = api.get_transcripts("1", languages)
    # all but the one TED chokes on, in the order asked
    assert list(transcripts) == [language for language in languages if language != bad]
    assert transcripts["l14"][0].text == "l14"
    # in far fewer requests than one per language
    assert len(api.client.calls) <= 11  # pyright: ignore[reportAttributeAccessIssue]


def test_ted_failing_on_everything_is_not_asked_forever():
    from ted2zim.ted import api as ted_api  # noqa: PLC0415

    languages = [f"l{index}" for index in range(45)]
    api = make_api([TedError("HTTP 503 from TED")] * 100)
    assert api.get_transcripts("1", languages) == {}
    # three requests for 45 languages, and a bounded number of second chances
    nb_requests = len(api.client.calls)  # pyright: ignore[reportAttributeAccessIssue]
    assert nb_requests == 3 + ted_api.MAX_TRANSCRIPT_RETRIES


def test_a_request_which_cannot_be_made_only_costs_its_languages(monkeypatch):
    from ted2zim.ted import api as ted_api  # noqa: PLC0415

    monkeypatch.setattr(ted_api, "TRANSCRIPTS_PER_REQUEST", 2)
    monkeypatch.setattr(ted_api, "MAX_TRANSCRIPT_RETRIES", 0)
    api = make_api(
        [
            {"t0": transcript((0, 1000, "a")), "t1": transcript((0, 1000, "b"))},
            # not an error of the API: a timeout, a server error
            TedError("HTTP 503 from TED"),
            {"t0": transcript((0, 1000, "e"))},
        ]
    )
    transcripts = api.get_transcripts("1", ["en", "fr", "de", "it", "es"])
    assert list(transcripts) == ["en", "fr", "es"]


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


@pytest.mark.parametrize(
    "broken",
    [
        {"paragraphs": [None]},
        {"paragraphs": "not a list"},
        {"paragraphs": [{"cues": [None]}]},
        "not a transcript",
        ["not", "a", "transcript"],
    ],
)
def test_transcript_of_an_unexpected_shape_only_costs_its_language(broken):
    api = make_api([{"t0": broken, "t1": transcript((0, 1000, "fine"))}])
    assert list(api.get_transcripts("1", ["en", "fr"])) == ["fr"]


def test_blockage_while_asking_when_the_talk_starts_is_not_swallowed():
    api = make_api([{"t0": transcript((0, 1000, "Hello"))}], intro=None)

    def blocked(_url):
        raise TedBlockedError("TED keeps refusing our requests")

    api.get_hls_metadata = blocked  # pyright: ignore[reportAttributeAccessIssue]
    with pytest.raises(TedBlockedError):
        fetch_subtitles(api, "1", METADATA_URL, ["en"])


def test_blockage_is_not_swallowed():
    api = make_api([TedBlockedError("TED keeps refusing our requests")])
    with pytest.raises(TedBlockedError):
        fetch_subtitles(api, "1", METADATA_URL, ["en", "fr"])
