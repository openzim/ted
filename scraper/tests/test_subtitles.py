from conftest import FakeGraphqlClient

from ted2zim.media.subtitles import fetch_subtitles
from ted2zim.ted.api import TedApi
from ted2zim.ted.client import TedNotFoundError

METADATA_URL = "https://example.com/metadata.json"


def make_api(texts) -> TedApi:
    client = FakeGraphqlClient()
    client.jsons[METADATA_URL] = {
        "subtitles": [
            {"code": code, "name": code, "webvtt": f"https://example.com/{code}.vtt"}
            for code in ("en", "fr", "de", "it")
        ]
    }
    client.texts = {
        f"https://example.com/{code}.vtt": text for code, text in texts.items()
    }
    return TedApi(client)  # pyright: ignore[reportArgumentType]


def test_fetch_subtitles():
    api = make_api(
        {
            "en": "WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHello\n",
            "fr": "﻿WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nBonjour\n",
        }
    )
    documents = fetch_subtitles(api, METADATA_URL, ["en", "fr"])
    assert list(documents) == ["en", "fr"]
    assert documents["en"].startswith("WEBVTT")
    # byte-order mark is removed
    assert documents["fr"].startswith("WEBVTT")


def test_fetch_subtitles_leaves_out_what_fails():
    api = make_api(
        {
            "en": "WEBVTT\n",
            "de": "<html>not a subtitle</html>",
            "it": TedNotFoundError("gone"),
        }
    )
    # es is not listed by TED, de is not WebVTT, it cannot be fetched
    assert list(fetch_subtitles(api, METADATA_URL, ["es", "de", "it", "en"])) == ["en"]


def test_fetch_no_subtitles_asks_nothing():
    api = TedApi(FakeGraphqlClient())  # pyright: ignore[reportArgumentType]
    assert fetch_subtitles(api, METADATA_URL, []) == {}
