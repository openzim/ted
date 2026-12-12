import pytest
from conftest import FakeGraphqlClient, make_video_payload

from ted2zim.ted import api as ted_api
from ted2zim.ted import queries
from ted2zim.ted.api import TedApi
from ted2zim.ted.client import TedApiError, TedBlockedError, TedNotFoundError
from ted2zim.ted.models import HlsMetadata


def make_api(answers) -> tuple[TedApi, FakeGraphqlClient]:
    client = FakeGraphqlClient(answers)
    return TedApi(client), client  # pyright: ignore[reportArgumentType]


def test_aliased_query():
    query, variables = queries.aliased_query(
        "Videos",
        "fragment F on Video { id }",
        "F",
        [("first_talk", "en"), ("second_talk", "fr")],
    )
    assert variables == {
        "s0": "first_talk",
        "l0": "en",
        "s1": "second_talk",
        "l1": "fr",
    }
    assert (
        "query Videos($s0: String!, $l0: String!, $s1: String!, $l1: String!)" in query
    )
    assert "v0: video(slug: $s0, language: $l0) { ...F }" in query
    assert "v1: video(slug: $s1, language: $l1) { ...F }" in query
    assert query.endswith("fragment F on Video { id }")


def search_page(slugs, page, page_count, total):
    return {
        "search": {
            "status": "OK",
            "results": [{"__typename": "SearchTalk", "slug": slug} for slug in slugs],
            "pageInfo": {"page": page, "pageCount": page_count, "totalCount": total},
        }
    }


def test_get_topic_names_are_sorted_and_verbatim():
    api, _ = make_api(
        [
            {
                "search": {
                    "talkFacets": {
                        "topics": [
                            {"value": "science", "count": 9},
                            {"value": " personal branding", "count": 2},
                            {"value": "art", "count": 5},
                        ]
                    }
                }
            }
        ]
    )
    assert api.get_topic_names() == [" personal branding", "art", "science"]


@pytest.mark.parametrize(
    "data",
    [
        pytest.param({"search": {"talkFacets": {"topics": []}}}, id="empty"),
        pytest.param({"search": {"talkFacets": None}}, id="no_facets"),
        pytest.param({"search": None}, id="no_search"),
    ],
)
def test_get_topics_empty_is_an_error(data):
    api, _ = make_api([data])
    with pytest.raises(TedApiError, match="empty"):
        api.get_topics()


def test_search_topic_follows_pages():
    api, client = make_api(
        [search_page(["a", "b"], 1, 2, 3), search_page(["c"], 2, 2, 3)]
    )
    assert list(api.search_topic("science")) == ["a", "b", "c"]
    assert [variables["page"] for _, variables in client.calls] == [1, 2]
    assert client.calls[0][1]["filters"] == {"topicGroups": [["science"]]}


def test_search_topic_without_result():
    api, client = make_api([search_page([], 1, 0, 0)])
    assert list(api.search_topic("nothing")) == []
    assert len(client.calls) == 1


def test_search_topic_ignores_results_without_slug():
    page = search_page(["a"], 1, 1, 2)
    page["search"]["results"].append({"__typename": "SearchPlaylist"})
    api, _ = make_api([page])
    assert list(api.search_topic("science")) == ["a"]


def test_search_topic_unexpected_status():
    page = search_page([], 1, 1, 0)
    page["search"]["status"] = "ERROR"
    api, _ = make_api([page])
    with pytest.raises(TedApiError, match="unexpected status"):
        list(api.search_topic("science"))


def test_get_playlist():
    api, client = make_api(
        [
            {
                "playlist": {
                    "id": "171",
                    "slug": "the_most_popular",
                    "title": "The most popular",
                    "description": "Popular talks",
                    "videos": {"nodes": [{"slug": "a"}, {"slug": "b"}]},
                }
            }
        ]
    )
    playlist = api.get_playlist("171")
    assert playlist.title == "The most popular"
    assert [video.slug for video in playlist.videos] == ["a", "b"]
    assert client.calls[0][1] == {"id": "171"}


def test_get_playlist_unknown():
    api, _ = make_api([{"playlist": None}])
    with pytest.raises(TedNotFoundError, match="no playlist with ID 999"):
        api.get_playlist("999")


def test_get_playlists_follows_cursors():
    api, client = make_api(
        [
            {
                "playlists": {
                    "nodes": [{"id": "2", "slug": "b", "title": "B"}],
                    "pageInfo": {"endCursor": "abc", "hasNextPage": True},
                }
            },
            {
                "playlists": {
                    "nodes": [{"id": "1", "slug": "a", "title": "A"}],
                    "pageInfo": {"endCursor": "def", "hasNextPage": False},
                }
            },
        ]
    )
    assert [playlist.id for playlist in api.get_playlists()] == ["2", "1"]
    assert [variables["after"] for _, variables in client.calls] == [None, "abc"]


def test_get_videos_batches_and_reports_missing(monkeypatch):
    monkeypatch.setattr(ted_api, "VIDEOS_PER_REQUEST", 2)
    api, client = make_api(
        [
            {
                "v0": make_video_payload("1", "first"),
                "v1": None,
            },
            {"v0": make_video_payload("3", "third")},
        ]
    )
    videos = dict(api.get_videos(["first", "second", "third"]))
    assert list(videos) == ["first", "second", "third"]
    assert videos["first"].id == "1"  # pyright: ignore[reportOptionalMemberAccess]
    assert videos["second"] is None
    assert videos["third"].id == "3"  # pyright: ignore[reportOptionalMemberAccess]
    assert len(client.calls) == 2
    assert client.calls[0][1] == {"s0": "first", "l0": "en", "s1": "second", "l1": "en"}


def test_get_videos_asks_one_by_one_when_a_batch_fails():
    api, client = make_api(
        [
            TedApiError("TED API returned error(s): Subgraph errors redacted"),
            {"v0": make_video_payload("1", "first")},
            TedApiError("TED API returned error(s): Subgraph errors redacted"),
        ]
    )
    videos = dict(api.get_videos(["first", "cursed"]))
    # the talk TED chokes on is lost, not the other one of its batch
    assert videos["first"].id == "1"  # pyright: ignore[reportOptionalMemberAccess]
    assert videos["cursed"] is None
    assert [list(variables.values()) for _, variables in client.calls] == [
        ["first", "en", "cursed", "en"],
        ["first", "en"],
        ["cursed", "en"],
    ]


def test_get_videos_does_not_insist_when_blocked():
    api, client = make_api([TedBlockedError("TED keeps refusing our requests")])
    with pytest.raises(TedBlockedError):
        list(api.get_videos(["first", "second"]))
    assert len(client.calls) == 1


def test_get_videos_survives_unexpected_data():
    api, _ = make_api([{"v0": {"slug": "no_id"}}])
    assert dict(api.get_videos(["no_id"])) == {"no_id": None}


def test_get_translations_drops_fallback_answers():
    api, client = make_api(
        [
            {
                "v0": {
                    "language": "fr",
                    "title": "Un exposé",
                    "description": "À propos",
                },
                # TED answers in English when there is no Breton translation
                "v1": {"language": "en", "title": "A talk", "description": "About"},
                "v2": None,
            }
        ]
    )
    translations = api.get_translations("a_talk", ["fr", "br", "xx"])
    assert list(translations) == ["fr"]
    assert translations["fr"].title == "Un exposé"
    assert client.calls[0][1]["l1"] == "br"


def test_get_translations_survives_unexpected_data():
    api, _ = make_api(
        [
            {
                "v0": {"title": "No language told"},
                "v1": {"language": "de", "title": "Ein Vortrag"},
            }
        ]
    )
    assert list(api.get_translations("a_talk", ["fr", "de"])) == ["de"]


def test_get_hls_metadata():
    api, client = make_api([])
    client.jsons["https://example.com/metadata.json"] = {
        "domains": [
            {"duration": 3.5, "primaryDomain": False},
            {"duration": 600.0, "primaryDomain": True},
        ],
        # not read: whatever it holds must not matter
        "subtitles": [{"code": "en", "name": "English", "webvtt": None}],
    }
    metadata = api.get_hls_metadata("https://example.com/metadata.json")
    assert [domain.primary_domain for domain in metadata.domains] == [False, True]
    assert metadata.talk_offset == 3500


@pytest.mark.parametrize(
    "domains,expected",
    [
        # the talk comes first: nothing precedes it
        ([{"duration": 600.0, "primaryDomain": True}], 0),
        # several parts before the talk
        (
            [
                {"duration": 3.504, "primaryDomain": False},
                {"duration": 1.2, "primaryDomain": False},
                {"duration": 600.0, "primaryDomain": True},
            ],
            4704,
        ),
        # binary floats: 1.001 s is 1001 ms, not 1000
        (
            [
                {"duration": 1.001, "primaryDomain": False},
                {"duration": 9, "primaryDomain": True},
            ],
            1001,
        ),
        # no part is said to be the talk: do not shift by the whole video
        ([{"duration": 3.504}, {"duration": 600.0}], 0),
        ([{"duration": None, "primaryDomain": None}], 0),
        (
            [
                {"duration": None, "primaryDomain": False},
                {"duration": 2.0, "primaryDomain": False},
                {"duration": 600.0, "primaryDomain": True},
            ],
            2000,
        ),
        ([], 0),
    ],
)
def test_talk_offset(domains, expected):
    assert HlsMetadata.model_validate({"domains": domains}).talk_offset == expected


def test_video_model_tolerates_nulls():
    payload = make_video_payload(
        topics=None,
        speakers=None,
        relatedVideos=None,
        primaryImageSet=None,
        description=None,
        publishedAt=None,
        recordedOn=None,
        videoPlayerData={
            "nativeLanguage": None,
            "languages": None,
            "external": None,
            "resources": {"h264": None, "hls": None},
        },
    )
    payload["topics"] = None
    video = ted_api.Video.model_validate(payload)
    assert video.topics == []
    assert video.speakers == []
    assert video.description == ""
    assert video.published_at is None
    assert video.video_player_data.languages == []  # pyright: ignore[reportOptionalMemberAccess]
    assert video.video_player_data.resources.h264 == []  # pyright: ignore[reportOptionalMemberAccess]
