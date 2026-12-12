from typing import Any

import pytest
from zimscraperlib.zim import metadata

from ted2zim.ted.models import Video


@pytest.fixture(autouse=True)
def metadata_checks():
    """Metadata checks are a global switch, which tests must not leave off"""

    yield
    metadata.APPLY_RECOMMENDATIONS = True


def make_video_payload(
    video_id: str = "1",
    slug: str = "jane_doe_a_talk",
    *,
    language: str = "en",
    native_language: str = "en",
    languages: list[str] | None = None,
    title: str = "A talk",
    topics: list[str] | None = None,
    related: list[str] | None = None,
    published_at: str | None = "2020-05-04T15:00:00Z",
    **overrides: Any,
) -> dict[str, Any]:
    """A talk as TED's API answers it"""

    payload: dict[str, Any] = {
        "id": video_id,
        "slug": slug,
        "title": title,
        "description": f"About {title}",
        "duration": 600,
        "language": language,
        "recordedOn": "2020-02-03",
        "publishedAt": published_at,
        "presenterDisplayName": "Jane Doe",
        "videoContext": "TED2020",
        "viewedCount": 1234,
        "topics": {
            "nodes": [
                {"id": str(index), "name": name, "slug": name.replace(" ", "-")}
                for index, name in enumerate(topics or ["science"])
            ]
        },
        "speakers": {
            "nodes": [
                {
                    "slug": "jane_doe",
                    "firstname": "Jane",
                    "middlename": "",
                    "lastname": "Doe",
                    "description": "Scientist",
                    "whoTheyAre": "Jane Doe studies things.",
                    "photoUrl": "https://example.com/jane.jpg",
                }
            ]
        },
        "relatedVideos": [{"slug": related_slug} for related_slug in related or []],
        "primaryImageSet": [
            {"url": "https://example.com/4x3.jpg", "aspectRatioName": "4x3"},
            {"url": "https://example.com/16x9.jpg", "aspectRatioName": "16x9"},
        ],
        "videoPlayerData": {
            "nativeLanguage": native_language,
            "thumb": "https://example.com/thumb.jpg",
            "languages": [
                {
                    "languageCode": code,
                    "languageName": f"Name of {code}",
                    "endonym": f"Endonym of {code}",
                    "isRtl": code in ("ar", "he"),
                }
                for code in (languages if languages is not None else ["en", "fr"])
            ],
            "external": {"service": "YouTube", "code": "yt123"},
            "resources": {
                "h264": [
                    {"bitrate": 600, "file": "https://example.com/600k.mp4"},
                    {"bitrate": 1200, "file": "https://example.com/1200k.mp4"},
                ],
                "hls": {
                    "stream": "https://example.com/manifest.m3u8",
                    "metadata": "https://example.com/metadata.json",
                },
            },
        },
    }
    payload.update(overrides)
    return payload


def make_video(*args: Any, **kwargs: Any) -> Video:
    return Video.model_validate(make_video_payload(*args, **kwargs))


class FakeGraphqlClient:
    """Stands for TedClient: answers GraphQL queries with canned data

    answers: callables taking (query, variables) and returning `data`, or the
    data itself, consumed in order.
    """

    def __init__(self, answers: list[Any] | None = None):
        self.answers = list(answers or [])
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.texts: dict[str, str] = {}
        self.jsons: dict[str, Any] = {}
        self.nb_requests = 0

    def graphql(self, query: str, variables: dict[str, Any] | None = None):
        self.calls.append((query, variables or {}))
        self.nb_requests += 1
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer(query, variables or {}) if callable(answer) else answer

    def get_json(self, url: str):
        return self.jsons[url]

    def get_text(self, url: str):
        answer = self.texts[url]
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture
def fake_client() -> FakeGraphqlClient:
    return FakeGraphqlClient()
