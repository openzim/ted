import json

import pytest
from conftest import make_video

from ted2zim import schemas
from ted2zim import scraper as scraper_module
from ted2zim.constants import UsageError
from ted2zim.media.video import VideoError
from ted2zim.output import FolderOutput
from ted2zim.scraper import ProcessedTalk, Ted2Zim
from ted2zim.talks import Talk
from ted2zim.ted.client import TedBlockedError, TedNotFoundError
from ted2zim.ted.models import Playlist, Translation


class FakeApi:
    """Stands for TedApi, answering from what tests put in it"""

    def __init__(self):
        self.topic_names = ["art", "science"]
        self.topics: dict[str, list[str]] = {}
        self.playlists: dict[str, Playlist] = {}
        self.videos: dict[str, object] = {}
        self.translations: dict[str, dict[str, str]] = {}
        self.translation_requests: list[tuple[str, list[str]]] = []
        self.searches: list[str] = []
        self.client = None

    def get_topic_names(self):
        return self.topic_names

    def search_topic(self, topic):
        self.searches.append(topic)
        yield from self.topics.get(topic, [])

    def get_playlist(self, playlist_id):
        if playlist_id not in self.playlists:
            raise TedNotFoundError(f"TED has no playlist with ID {playlist_id}")
        return self.playlists[playlist_id]

    def get_videos(self, slugs):
        for slug in slugs:
            yield slug, self.videos.get(slug)

    def get_translations(self, slug, languages):
        self.translation_requests.append((slug, list(languages)))
        known = self.translations.get(slug, {})
        return {
            language: Translation(
                language=language, title=known[language], description=""
            )
            for language in languages
            if language in known
        }


@pytest.fixture
def zimui(tmp_path, monkeypatch):
    """A built user interface, as tiny as can be"""

    folder = tmp_path / "zimui"
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text(
        "<html><head><title>TED</title></head><body></body></html>"
    )
    (folder / "assets" / "index.js").write_text("console.log('ui')")
    # the illustration of the ZIM, which has to be a real 48x48 PNG
    (folder / "favicon.png").write_bytes(
        (scraper_module.ROOT_DIR.parents[2] / "ui/public/favicon.png").read_bytes()
    )
    monkeypatch.setattr(scraper_module, "ZIMUI_DIR", folder)
    return folder


@pytest.fixture
def make_scraper(tmp_path):
    def _make_scraper(**kwargs) -> tuple[Ted2Zim, FakeApi]:
        options = {
            "topics": None,
            "playlist": None,
            "links": None,
            "name": "ted_mul_tests",
            "output_dir": str(tmp_path / "output"),
            "tmp_dir": str(tmp_path / "tmp"),
            **kwargs,
        }
        scraper = Ted2Zim(**options)
        # tests work on parts of a run, which all expect its folder to be there
        scraper.create_build_dir()
        api = FakeApi()
        scraper.api = api  # pyright: ignore[reportAttributeAccessIssue]
        return scraper, api

    return _make_scraper


def make_talk(
    video_id="1", slug="jane_doe_a_talk", translations=None, subtitles=None, **kwargs
) -> Talk:
    return Talk(
        video=make_video(video_id, slug, **kwargs),
        translations={
            language: Translation(
                language=language,
                title=f"{slug} in {language}",
                description=f"About {slug} in {language}",
            )
            for language in (translations or ["en"])
        },
        subtitle_languages=subtitles or [],
    )


# ----------------------------------------------------------------------- options


@pytest.mark.parametrize(
    "options,expected",
    [
        pytest.param({}, "high", id="default"),
        pytest.param({"low_quality": True}, "low", id="low_quality_flag"),
        pytest.param({"quality": "medium"}, "medium", id="quality"),
        pytest.param({"quality": "low", "low_quality": True}, "low", id="both_agree"),
    ],
)
def test_quality(make_scraper, options, expected):
    scraper, _ = make_scraper(topics="science", **options)
    assert scraper.quality == expected
    assert scraper.videos.quality == expected


def test_quality_contradiction(make_scraper):
    with pytest.raises(ValueError, match="contradict"):
        make_scraper(topics="science", low_quality=True, quality="high")


def test_quality_not_available_for_format(make_scraper):
    with pytest.raises(ValueError, match="no medium quality for mp4"):
        make_scraper(topics="science", video_format="mp4", quality="medium")


@pytest.mark.parametrize(
    "locale_name,expected",
    [
        (None, None),
        ("", None),
        ("fr", "fr"),
        ("fra", "fr"),
        ("hin", "hi"),
        ("xx_YY", "xx-yy"),
    ],
)
def test_ui_locale(make_scraper, locale_name, expected):
    scraper, _ = make_scraper(topics="science", locale_name=locale_name)
    assert scraper.ui_locale == expected


def test_mode(make_scraper):
    assert make_scraper(topics="science")[0].mode == "topics"
    assert make_scraper(playlist="171")[0].mode == "playlist"
    assert make_scraper(links="https://ted.com/talks/a")[0].mode == "links"


def test_tags_and_languages_are_parsed(make_scraper):
    scraper, _ = make_scraper(
        topics="science",
        tags="one, two",
        languages="fra, eng",
        subtitles_setting="deu,ita",
    )
    assert scraper.tags == ["one", "two", "_category:ted", "ted", "_videos:yes"]
    # a language comes with its regional variants
    assert sorted(scraper.policy.languages) == ["en", "fr", "fr-ca"]
    assert sorted(scraper.policy.subtitles) == ["de", "it"]


def test_invalid_metadata_fails_early(make_scraper):
    with pytest.raises(ValueError):
        make_scraper(topics="science", description="x" * 100)
    make_scraper(topics="science", description="x" * 100, disable_metadata_checks=True)


# ----------------------------------------------------------------------- listing


def test_list_slugs_of_links(make_scraper):
    scraper, _ = make_scraper(
        links="https://www.ted.com/talks/a_talk?language=fr, "
        "https://example.com/nope,https://ted.com/talks/b_talk,"
        "https://www.ted.com/talks/a_talk"
    )
    assert scraper.list_slugs() == ["a_talk", "b_talk"]


def test_list_slugs_of_links_all_invalid(make_scraper):
    scraper, _ = make_scraper(links="https://example.com/nope")
    with pytest.raises(ValueError, match="No valid talk URL"):
        scraper.list_slugs()


def test_list_slugs_of_playlist(make_scraper):
    scraper, api = make_scraper(playlist="171")
    api.playlists["171"] = Playlist.model_validate(
        {
            "id": "171",
            "title": " The most popular ",
            "description": "Popular talks\n",
            "videos": {"nodes": [{"slug": "a"}, {"slug": "b"}, {"slug": "a"}]},
        }
    )
    assert scraper.list_slugs() == ["a", "b"]
    assert scraper.playlist_info == schemas.PlaylistInfo(
        id="171", title="The most popular", description="Popular talks"
    )


def test_list_slugs_of_unknown_playlist(make_scraper):
    scraper, _ = make_scraper(playlist="999")
    with pytest.raises(ValueError, match="Wrong playlist ID"):
        scraper.list_slugs()


def test_list_slugs_of_empty_playlist(make_scraper):
    scraper, api = make_scraper(playlist="171")
    api.playlists["171"] = Playlist.model_validate({"id": "171", "videos": None})
    with pytest.raises(ValueError, match="No videos found"):
        scraper.list_slugs()


def test_list_slugs_of_topics(make_scraper):
    scraper, api = make_scraper(topics="science,augmented+reality,nothing")
    api.topics = {"science": ["a", "b"], "augmented reality": ["b", "c"]}
    assert scraper.list_slugs() == ["a", "b", "c"]
    # pluses stand for spaces
    assert api.searches == ["science", "augmented reality", "nothing"]
    # topics without talk are forgotten
    assert scraper.topics == ["science", "augmented+reality"]


def test_list_slugs_of_no_topic_with_talks(make_scraper):
    scraper, _ = make_scraper(topics="nothing")
    with pytest.raises(ValueError, match="No talk found for any topic"):
        scraper.list_slugs()


def test_all_topics_are_expanded(make_scraper):
    scraper, api = make_scraper(topics="all")
    api.topics = {"art": ["a"], "science": ["b"]}
    assert scraper.list_slugs() == ["a", "b"]
    assert scraper.topics == ["art", "science"]


@pytest.mark.parametrize("topics", ["history", "history,all", "all,all"])
def test_all_is_only_special_alone(make_scraper, topics):
    scraper, _ = make_scraper(topics=topics)
    scraper.expand_all_topics()
    assert scraper.topics == topics.split(",")


# ------------------------------------------------------------------------- talks


def test_build_talk_reuses_what_it_has(make_scraper):
    scraper, api = make_scraper(topics="science")
    talk = scraper.build_talk(make_video(languages=[], title="A talk"))
    assert talk is not None
    assert list(talk.translations) == ["en"]
    assert talk.title == "A talk"
    # nothing more to ask
    assert api.translation_requests == []


def test_build_talk_asks_for_other_languages(make_scraper):
    scraper, api = make_scraper(topics="science", subtitles_setting="all")
    api.translations["jane_doe_a_talk"] = {"fr": "Un exposé", "de": "Ein Vortrag"}
    talk = scraper.build_talk(make_video(languages=["en", "fr", "de", "it"]))
    assert talk is not None
    assert api.translation_requests == [("jane_doe_a_talk", ["fr", "de", "it"])]
    # Italian is announced by TED but could not be had
    assert list(talk.translations) == ["en", "fr", "de"]
    assert talk.translations["fr"].title == "Un exposé"
    assert talk.subtitle_languages == ["en", "fr", "de", "it"]


def test_build_talk_keeps_wanted_languages_only(make_scraper):
    scraper, api = make_scraper(topics="science", languages="fr", subtitles_enough=True)
    api.translations["jane_doe_a_talk"] = {"fr": "Un exposé"}
    talk = scraper.build_talk(make_video(languages=["en", "fr", "de"]))
    assert talk is not None
    assert api.translation_requests == [("jane_doe_a_talk", ["fr"])]
    assert list(talk.translations) == ["fr"]
    assert talk.default_language == "fr"
    assert talk.subtitle_languages == ["fr"]


def test_build_talk_drops_unwanted_talks(make_scraper):
    scraper, api = make_scraper(topics="science", languages="fr")
    assert scraper.build_talk(make_video(languages=["en", "fr"])) is None
    assert api.translation_requests == []


def test_build_talks_skips_unknown_talks(make_scraper):
    scraper, api = make_scraper(topics="science")
    api.videos = {"a": make_video("1", "a", languages=[])}
    talks = scraper.build_talks(["a", "gone"])
    assert [talk.slug for talk in talks] == ["a"]


# ---------------------------------------------------------------------- metadata


@pytest.mark.parametrize(
    "options,title,description",
    [
        pytest.param(
            {"topics": "augmented+reality"},
            "Augmented reality from TED",
            "A selection of augmented reality videos from TED",
            id="one_topic",
        ),
        pytest.param(
            {"topics": " personal branding"},
            "Personal branding from TED",
            "A selection of personal branding videos from TED",
            id="padded_topic",
        ),
        pytest.param(
            {"topics": "art,science"},
            "TED Collection",
            "A selection of TED videos from several topics",
            id="several_topics",
        ),
        pytest.param(
            {"links": "https://ted.com/talks/a"},
            "TED Talks Selection",
            "A custom selection of TED talks",
            id="links",
        ),
        pytest.param(
            {"topics": "art", "title": "Mine", "description": "My own"},
            "Mine",
            "My own",
            id="user_provided",
        ),
    ],
)
def test_compute_metadata(make_scraper, options, title, description):
    scraper, _ = make_scraper(**options)
    scraper.compute_metadata()
    assert scraper.title == title
    assert scraper.description == description


def test_compute_metadata_of_playlist(make_scraper):
    scraper, _ = make_scraper(playlist="171")
    scraper.playlist_info = schemas.PlaylistInfo(
        id="171", title="The most popular", description="Popular talks. " * 20
    )
    scraper.compute_metadata()
    assert scraper.title == "The most popular"
    # too long for a description: shortened, and kept whole as long description
    assert len(scraper.description) <= 80
    assert scraper.long_description.startswith("Popular talks. Popular talks.")


def test_too_long_title_of_playlist_is_refused(make_scraper):
    scraper, _ = make_scraper(playlist="570")
    scraper.playlist_info = schemas.PlaylistInfo(
        id="570",
        title="When you need to feel awe about the world again",
        description="Talks",
    )
    with pytest.raises(UsageError, match=r"title of the playlist.*47/30.*--title"):
        scraper.compute_metadata()


def test_too_long_title_from_topic_is_refused(make_scraper):
    scraper, _ = make_scraper(topics="artificial intelligence")
    with pytest.raises(UsageError, match=r"name of the topic.*--title"):
        scraper.compute_metadata()


def test_too_long_default_title_is_replaced_by_the_one_given(make_scraper):
    scraper, _ = make_scraper(topics="artificial intelligence", title="AI from TED")
    scraper.compute_metadata()
    assert scraper.title == "AI from TED"


def test_too_long_default_title_passes_without_metadata_checks(make_scraper):
    scraper, _ = make_scraper(
        topics="artificial intelligence", disable_metadata_checks=True
    )
    scraper.compute_metadata()
    assert scraper.title == "Artificial intelligence from TED"


def test_compute_zim_languages(make_scraper):
    scraper, _ = make_scraper(topics="science", language_threshold=0.5)
    talks = [
        make_talk("1", "a", native_language="en", subtitles=["en", "fr", "zh-cn"]),
        make_talk("2", "b", native_language="en", subtitles=["en", "fr", "zh-tw"]),
        make_talk("3", "c", native_language="es", subtitles=["es", "fr", "de"]),
        make_talk("4", "d", native_language="en", subtitles=["fr"]),
    ]
    # en: 3 audio + 2 subtitles = 32 ; fr: 4 subtitles = 4 ; es, de and each
    # Chinese variant are in less than half of the talks
    assert scraper.compute_zim_languages(talks) == ["eng", "fra"]


def test_compute_zim_languages_merges_variants(make_scraper):
    scraper, _ = make_scraper(topics="science", language_threshold=0.5)
    talks = [
        make_talk("1", "a", native_language="en", subtitles=["zh-cn", "zh-tw"]),
        make_talk("2", "b", native_language="en", subtitles=["zh-cn", "zh-tw"]),
    ]
    assert scraper.compute_zim_languages(talks) == ["eng", "zho"]


def test_compute_zim_languages_threshold_is_inclusive(make_scraper):
    scraper, _ = make_scraper(topics="science", language_threshold=0.5)
    talks = [
        make_talk("1", "a", native_language="en", subtitles=["fr"]),
        make_talk("2", "b", native_language="en"),
    ]
    assert scraper.compute_zim_languages(talks) == ["eng", "fra"]


def test_compute_zim_languages_none_left(make_scraper):
    scraper, _ = make_scraper(topics="science", language_threshold=1)
    talks = [
        make_talk("1", "a", native_language="en"),
        make_talk("2", "b", native_language="fr"),
    ]
    with pytest.raises(ValueError, match="language-threshold"):
        scraper.compute_zim_languages(talks)


# ------------------------------------------------------------------------ output


def test_add_user_interface(make_scraper, zimui, tmp_path):
    scraper, _ = make_scraper(topics="science", title="Science & <more>")
    output = FolderOutput(tmp_path / "zim")
    scraper.add_user_interface(output)
    html = (tmp_path / "zim" / "index.html").read_text()
    assert "<title>Science &amp; &lt;more&gt;</title>" in html
    assert (tmp_path / "zim" / "assets" / "index.js").exists()
    assert (tmp_path / "zim" / "favicon.png").exists()
    # source files are left alone
    assert "<title>TED</title>" in (zimui / "index.html").read_text()


def processed(talk: Talk, **kwargs) -> ProcessedTalk:
    return ProcessedTalk(
        talk=talk,
        has_thumbnail=kwargs.get("has_thumbnail", True),
        speaker_photos=kwargs.get("speaker_photos", ["speakers/jane_doe.webp"]),
        subtitle_languages=kwargs.get("subtitle_languages", []),
    )


def test_add_listings(make_scraper, tmp_path):
    scraper, _ = make_scraper(
        topics="science", title="Tests", description="A ZIM", autoplay=True
    )
    older = make_talk(
        "1",
        "older",
        translations=["en", "fr"],
        languages=["en", "fr", "ar"],
        topics=["science", "art"],
        related=["newer", "not_in_zim"],
        published_at="2019-01-01T00:00:00Z",
        viewedCount=500,
    )
    newer = make_talk(
        "2",
        "newer",
        translations=["es"],
        native_language="es",
        languages=[],
        topics=["science"],
        published_at="2021-06-01T00:00:00Z",
        viewedCount=10,
    )
    undated = make_talk(
        "3", "undated", published_at=None, topics=["art"], viewedCount=9000
    )
    folder = tmp_path / "zim"
    scraper.add_listings(
        [
            processed(older, subtitle_languages=["fr", "ar"]),
            processed(undated, has_thumbnail=False, speaker_photos=[None]),
            processed(newer),
        ],
        FolderOutput(folder),
    )

    config = schemas.Config.model_validate_json((folder / "config.json").read_text())
    assert config.title == "Tests"
    assert config.mode == "topics"
    assert config.playlist is None
    assert config.talks_count == 3
    assert config.autoplay is True
    assert config.video_format == "webm"
    assert config.ui_locale is None
    # most used first
    assert [(lang.code, lang.talks_count) for lang in config.languages] == [
        ("en", 2),
        ("es", 1),
        ("fr", 1),
    ]
    french = config.languages[2]
    # TED's own naming when it has it, ISO tables otherwise
    assert (french.name, french.endonym) == ("Name of fr", "Endonym of fr")
    assert config.languages[1].name == "Spanish"

    assert config.page_size == 120

    def read_list(path: str) -> list[schemas.TalkPreview]:
        return schemas.TalksPage.model_validate_json(
            (folder / path / "0.json").read_text()
        ).talks

    talks = read_list("lists/all/newest")
    # most recent first, undated last
    assert [talk.slug for talk in talks] == ["newer", "older", "undated"]
    assert [talk.rank for talk in talks] == [0, 1, 2]
    # a few talks make a single page
    assert not (folder / "lists/all/newest/1.json").exists()
    # most viewed first
    assert [talk.slug for talk in read_list("lists/all/popular")] == [
        "undated",
        "older",
        "newer",
    ]
    # talks of a topic, most recent first, with their rank among all talks
    art = read_list("lists/topics/art")
    assert [(talk.slug, talk.rank) for talk in art] == [("older", 1), ("undated", 2)]
    assert [talk.slug for talk in read_list("lists/topics/science")] == [
        "newer",
        "older",
    ]
    preview = talks[1]
    assert preview.title == "older in en"
    assert preview.speaker == "Jane Doe"
    assert preview.published_at == "2019-01-01"
    assert preview.languages == ["en", "fr"]
    assert preview.topics == ["science", "art"]
    assert talks[2].published_at == ""

    topics = schemas.Topics.model_validate_json((folder / "topics.json").read_text())
    assert [(topic.slug, topic.talks_count) for topic in topics.topics] == [
        ("art", 2),
        ("science", 2),
    ]

    # topics in each language: only those having talks in it
    counts = {
        path.stem: schemas.TopicCounts.model_validate_json(path.read_text())
        for path in (folder / "topics").iterdir()
    }
    assert {language: found.counts for language, found in counts.items()} == {
        "en": {"science": 1, "art": 2},
        "es": {"science": 1},
        "fr": {"science": 1, "art": 1},
    }
    assert counts["es"].language == "es"

    titles = schemas.TitlesPage.model_validate_json(
        (folder / "titles" / "fr" / "0.json").read_text()
    )
    assert titles == schemas.TitlesPage(language="fr", titles={"1": "older in fr"})
    # titles which lists already show are not said again
    english = schemas.TitlesPage.model_validate_json(
        (folder / "titles" / "en" / "0.json").read_text()
    )
    assert english == schemas.TitlesPage(language="en", titles={})
    assert {path.name for path in (folder / "titles").iterdir()} == {"en", "es", "fr"}

    detail = schemas.TalkDetail.model_validate_json(
        (folder / "talks" / "older.json").read_text()
    )
    assert detail.default_language == "en"
    assert detail.translations["fr"].title == "older in fr"
    assert detail.video_path == "videos/1/video.webm"
    assert detail.thumbnail_path == "videos/1/thumbnail.webp"
    # TED's pick which is in the ZIM, then the talk sharing a topic
    assert [talk.slug for talk in detail.suggested] == ["newer", "undated"]
    assert detail.suggested[0].title == "newer in es"
    assert detail.event == "TED2020"
    assert detail.recorded_on == "2020-02-03"
    assert [topic.name for topic in detail.topics] == ["science", "art"]
    assert detail.speakers == [
        schemas.SpeakerInfo(
            slug="jane_doe",
            name="Jane Doe",
            description="Scientist",
            bio="Jane Doe studies things.",
            photo_path="speakers/jane_doe.webp",
        )
    ]
    assert [
        (subtitle.code, subtitle.name, subtitle.rtl, subtitle.path)
        for subtitle in detail.subtitles
    ] == [
        ("fr", "Endonym of fr", False, "videos/1/subs/fr.vtt"),
        ("ar", "Endonym of ar", True, "videos/1/subs/ar.vtt"),
    ]

    bare = schemas.TalkDetail.model_validate_json(
        (folder / "talks" / "undated.json").read_text()
    )
    assert bare.thumbnail_path is None
    assert bare.speakers[0].photo_path is None

    # the speaker of the three talks: who they are, and their talks
    speaker = schemas.SpeakerPage.model_validate_json(
        (folder / "speakers" / "jane_doe.json").read_text()
    )
    assert (speaker.name, speaker.description, speaker.talks_count) == (
        "Jane Doe",
        "Scientist",
        3,
    )
    # one of their talks came without their photo: it is there all the same
    assert speaker.photo_path == "speakers/jane_doe.webp"
    assert [talk.slug for talk in read_list("lists/speakers/jane_doe")] == [
        "newer",
        "older",
        "undated",
    ]

    # keys are camelCase in files
    raw = json.loads((folder / "talks" / "older.json").read_text())
    assert "defaultLanguage" in raw
    assert "photoPath" in raw["speakers"][0]


# ------------------------------------------------------------------ processing


class FakeVideos:
    """Stands for VideoFetcher: fails for the talks it is told to"""

    def __init__(self, failing=None, blocked=None):
        self.failing = failing or set()
        self.blocked = blocked or set()
        self.fetched = []

    def fetch(self, talk, work_dir):
        self.fetched.append(talk.slug)
        if talk.slug in self.blocked:
            raise TedBlockedError("TED keeps refusing our requests")
        if talk.slug in self.failing:
            raise VideoError("no source could be downloaded")
        path = work_dir / "video.webm"
        path.write_bytes(b"video")
        return path


class FakeImages:
    def __init__(self):
        self.speakers = []

    def fetch_thumbnail(self, talk_id, url, dst_path):  # noqa: ARG002
        if talk_id == "666":
            raise OSError("not an image")
        dst_path.write_bytes(b"thumbnail")
        return dst_path

    def fetch_speaker_photo(self, speaker_key, url, dst_path):  # noqa: ARG002
        self.speakers.append(speaker_key)
        dst_path.write_bytes(b"photo")
        return dst_path


def test_process_talks(make_scraper, tmp_path):
    scraper, _ = make_scraper(topics="science", threads=2)
    scraper.videos = FakeVideos(failing={"broken"})  # pyright: ignore[reportAttributeAccessIssue]
    images = FakeImages()
    scraper.images = images  # pyright: ignore[reportAttributeAccessIssue]
    talks = [
        make_talk("1", "first"),
        make_talk("2", "broken"),
        make_talk("666", "no_picture"),
        make_talk("4", "last"),
    ]
    folder = tmp_path / "zim"
    result = scraper.process_talks(talks, FolderOutput(folder))

    # in listing order, without the one which failed
    assert [item.talk.slug for item in result] == ["first", "no_picture", "last"]
    assert scraper.failures == {"broken": "no source could be downloaded"}
    assert (folder / "videos/1/video.webm").read_bytes() == b"video"
    assert (folder / "videos/1/thumbnail.webp").exists()
    assert not (folder / "videos/2").exists()
    # a talk is kept without its picture
    assert result[1].has_thumbnail is False
    assert not (folder / "videos/666/thumbnail.webp").exists()
    # the same speaker gave all talks: one photo, fetched once
    assert images.speakers == ["jane_doe"]
    assert {tuple(item.speaker_photos) for item in result} == {
        ("speakers/jane_doe.webp",)
    }
    assert (folder / "speakers/jane_doe.webp").exists()
    # no file is left behind
    assert not [path for path in scraper.work_dir.rglob("*") if path.is_file()]


def test_process_talks_stops_when_blocked(make_scraper, tmp_path):
    scraper, _ = make_scraper(topics="science", threads=1)
    videos = FakeVideos(blocked={"second"})
    scraper.videos = videos  # pyright: ignore[reportAttributeAccessIssue]
    scraper.images = FakeImages()  # pyright: ignore[reportAttributeAccessIssue]
    talks = [
        make_talk(str(index), slug)
        for index, slug in enumerate(["first", "second", "third", "fourth"], start=1)
    ]
    with pytest.raises(TedBlockedError):
        scraper.process_talks(talks, FolderOutput(tmp_path / "zim"))
    # talks waiting for their turn were not started
    assert "fourth" not in videos.fetched


def test_speaker_without_photo(make_scraper, tmp_path):
    scraper, _ = make_scraper(topics="science")
    images = FakeImages()
    scraper.images = images  # pyright: ignore[reportAttributeAccessIssue]
    speaker = make_video().speakers[0]
    speaker.photo_url = "-"
    output = FolderOutput(tmp_path / "zim")
    assert scraper._add_speaker_photo(speaker, tmp_path, output) is None
    assert images.speakers == []


# --------------------------------------------------------------------------- run


def prepare_run(scraper, api):
    api.topics = {"science": ["first", "second"]}
    api.videos = {
        "first": make_video("1", "first", languages=[]),
        "second": make_video("2", "second", languages=[]),
    }
    scraper.videos = FakeVideos(failing={"second"})
    scraper.images = FakeImages()


@pytest.mark.usefixtures("zimui")
def test_run_without_zim(make_scraper, tmp_path):
    scraper, api = make_scraper(
        topics="science", no_zim=True, stats_filename=str(tmp_path / "stats.json")
    )
    prepare_run(scraper, api)
    scraper.run()

    folder = scraper.build_dir / "zim"
    assert (folder / "index.html").exists()
    assert (folder / "videos/1/video.webm").exists()
    config = schemas.Config.model_validate_json((folder / "config.json").read_text())
    assert config.talks_count == 1
    assert config.title == "Science from TED"
    assert scraper.failures == {"second": "no source could be downloaded"}
    assert scraper.zim_languages == ["eng"]
    assert json.loads((tmp_path / "stats.json").read_text()) == {
        "done": 1000,
        "total": 1000,
    }


@pytest.mark.usefixtures("zimui")
def test_run_makes_a_zim(make_scraper, tmp_path):
    from zimscraperlib.zim import Archive  # noqa: PLC0415

    scraper, api = make_scraper(topics="science", fname="tests_{period}.zim")
    prepare_run(scraper, api)
    scraper.run()

    (fpath,) = (tmp_path / "output").glob("tests_20*.zim")
    zim = Archive(fpath)
    assert zim.get_text_metadata("Title") == "Science from TED"
    assert zim.get_text_metadata("Language") == "eng"
    assert zim.main_entry.get_item().path == "index.html"
    assert zim.get_item("talks/first.json").mimetype == "application/json"
    assert zim.get_item("videos/1/video.webm").mimetype == "video/webm"
    assert zim.get_item("plain/talks/first.html").mimetype == "text/html"
    assert zim.get_item("plain/all/0.html").mimetype == "text/html"
    assert zim.get_item("plain/assets/plain.css").mimetype == "text/css"
    assert zim.get_item("plain/assets/plain.js").mimetype == "text/javascript"
    # temporary files are gone
    assert not scraper.build_dir.exists()


@pytest.mark.usefixtures("zimui")
def test_run_fails_when_no_talk_makes_it(make_scraper, tmp_path):
    scraper, api = make_scraper(topics="science")
    prepare_run(scraper, api)
    scraper.videos = FakeVideos(failing={"first", "second"})  # pyright: ignore[reportAttributeAccessIssue]
    with pytest.raises(RuntimeError, match="No talk could be fetched"):
        scraper.run()
    # no half-baked ZIM is left
    assert not list((tmp_path / "output").glob("*.zim"))


@pytest.mark.usefixtures("zimui")
def test_run_fails_when_no_talk_matches_languages(make_scraper):
    scraper, api = make_scraper(topics="science", languages="fr")
    prepare_run(scraper, api)
    with pytest.raises(ValueError, match="language"):
        scraper.run()


def test_run_needs_the_user_interface(make_scraper, tmp_path, monkeypatch):
    monkeypatch.setattr(scraper_module, "ZIMUI_DIR", tmp_path / "missing")
    scraper, _ = make_scraper(topics="science")
    with pytest.raises(OSError, match="User interface is missing"):
        scraper.run()


# ------------------------------------------------------- found by code review


def test_unknown_language_is_an_error(make_scraper):
    # ignoring it would turn "only Klingon" into "everything"
    with pytest.raises(ValueError, match="Unknown language: 'xyz'"):
        make_scraper(topics="science", languages="fra,xyz")
    with pytest.raises(ValueError, match="Unknown language: 'xyz'"):
        make_scraper(topics="science", subtitles_setting="xyz")


def test_nothing_is_left_on_disk_when_the_run_cannot_start(tmp_path, monkeypatch):
    monkeypatch.setattr(scraper_module, "ZIMUI_DIR", tmp_path / "missing")
    scraper = Ted2Zim(
        topics="science",
        playlist=None,
        links=None,
        name="ted_mul_tests",
        output_dir=str(tmp_path / "output"),
        tmp_dir=str(tmp_path / "tmp"),
    )
    with pytest.raises(OSError, match="User interface is missing"):
        scraper.run()
    assert not (tmp_path / "tmp").exists()


@pytest.mark.usefixtures("zimui")
def test_keep_keeps_the_temporary_folder(make_scraper):
    scraper, api = make_scraper(topics="science", keep_build_dir=True)
    prepare_run(scraper, api)
    scraper.run()
    assert scraper.build_dir.is_dir()


def test_build_talk_without_told_language(make_scraper):
    scraper, _ = make_scraper(topics="science")
    talk = scraper.build_talk(
        make_video(language="", native_language="es", languages=[])
    )
    assert talk is not None
    # no nameless language in the ZIM
    assert list(talk.translations) == ["es"]


def test_describing_talks_is_a_phase_of_its_own(make_scraper):
    scraper, api = make_scraper(topics="science")
    api.videos = {
        "a": make_video("1", "a", languages=[]),
        "b": make_video("2", "b", languages=[]),
    }
    scraper.progress.start_phase("Describing talks", 3, share=(0.0, 1.0))
    talks = scraper.build_talks(["a", "gone", "b"])
    # in listing order, whatever the order answers came in
    assert [talk.slug for talk in talks] == ["a", "b"]
    # every talk listed counts, kept or not
    assert scraper.progress.done == 3


def test_many_failures_in_a_row_mean_we_are_blocked(
    make_scraper, tmp_path, monkeypatch
):
    monkeypatch.setattr(scraper_module, "MAX_CONSECUTIVE_FAILURES", 3)
    scraper, _ = make_scraper(topics="science", threads=1)
    slugs = ["ok", "bad1", "bad2", "bad3", "never"]
    videos = FakeVideos(failing={"bad1", "bad2", "bad3"})
    scraper.videos = videos  # pyright: ignore[reportAttributeAccessIssue]
    scraper.images = FakeImages()  # pyright: ignore[reportAttributeAccessIssue]
    talks = [make_talk(str(index), slug) for index, slug in enumerate(slugs)]
    with pytest.raises(TedBlockedError, match="3 talks failed in a row"):
        scraper.process_talks(talks, FolderOutput(tmp_path / "zim"))


def test_scattered_failures_do_not_stop_the_run(make_scraper, tmp_path, monkeypatch):
    monkeypatch.setattr(scraper_module, "MAX_CONSECUTIVE_FAILURES", 2)
    scraper, _ = make_scraper(topics="science", threads=1)
    slugs = ["bad1", "ok1", "bad2", "ok2", "bad3"]
    scraper.videos = FakeVideos(failing={"bad1", "bad2", "bad3"})  # pyright: ignore[reportAttributeAccessIssue]
    scraper.images = FakeImages()  # pyright: ignore[reportAttributeAccessIssue]
    talks = [make_talk(str(index), slug) for index, slug in enumerate(slugs)]
    result = scraper.process_talks(talks, FolderOutput(tmp_path / "zim"))
    assert [item.talk.slug for item in result] == ["ok1", "ok2"]
    assert len(scraper.failures) == 3


def test_speaker_photo_is_tried_again_after_a_failure(make_scraper, tmp_path):
    scraper, _ = make_scraper(topics="science")

    class FlakyImages(FakeImages):
        def fetch_speaker_photo(self, speaker_key, url, dst_path):
            if not self.speakers:
                self.speakers.append(speaker_key)
                raise OSError("connection reset")
            return super().fetch_speaker_photo(speaker_key, url, dst_path)

    images = FlakyImages()
    scraper.images = images  # pyright: ignore[reportAttributeAccessIssue]
    speaker = make_video().speakers[0]
    output = FolderOutput(tmp_path / "zim")
    assert scraper._add_speaker_photo(speaker, tmp_path, output) is None
    assert (
        scraper._add_speaker_photo(speaker, tmp_path, output)
        == "speakers/jane_doe.webp"
    )
    # and is not fetched a third time
    assert (
        scraper._add_speaker_photo(speaker, tmp_path, output)
        == "speakers/jane_doe.webp"
    )
    assert images.speakers == ["jane_doe", "jane_doe"]


def test_blockage_while_fetching_pictures_stops_the_run(make_scraper, tmp_path):
    scraper, _ = make_scraper(topics="science")

    class BlockedImages(FakeImages):
        def fetch_thumbnail(self, talk_id, url, dst_path):  # noqa: ARG002
            raise TedBlockedError("TED keeps refusing our requests")

    scraper.images = BlockedImages()  # pyright: ignore[reportAttributeAccessIssue]
    with pytest.raises(TedBlockedError):
        scraper._add_thumbnail(make_talk(), tmp_path, FolderOutput(tmp_path / "zim"))


class SubtitlesApi(FakeApi):
    """Answers with the transcripts it is given, by language"""

    def __init__(self, texts):
        super().__init__()
        self.texts = texts

    def get_transcripts(self, video_id, languages):  # noqa: ARG002
        from ted2zim.ted.models import Cue  # noqa: PLC0415

        return {
            language: [Cue(text=self.texts[language], time=0, end_time=1000)]
            for language in languages
            if self.texts.get(language)
        }

    def get_hls_metadata(self, url):  # noqa: ARG002
        from ted2zim.ted.models import HlsMetadata  # noqa: PLC0415

        return HlsMetadata.model_validate({"domains": []})


def test_add_subtitles(make_scraper, tmp_path):
    scraper, _ = make_scraper(topics="science")
    scraper.api = SubtitlesApi({"en": "Hello", "fr": ""})  # pyright: ignore[reportAttributeAccessIssue]
    folder = tmp_path / "zim"
    talk = make_talk("42", subtitles=["en", "fr", "de"])
    # only what could be had is announced to the interface
    assert scraper._add_subtitles(talk, FolderOutput(folder)) == ["en"]
    assert (folder / "videos/42/subs/en.vtt").read_text() == (
        "WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nHello\n"
    )
    assert not (folder / "videos/42/subs/fr.vtt").exists()


def test_add_subtitles_without_any_wanted(make_scraper, tmp_path):
    scraper, _ = make_scraper(topics="science")
    output = FolderOutput(tmp_path / "zim")
    assert scraper._add_subtitles(make_talk(subtitles=[]), output) == []


def test_talk_without_stream_still_gets_subtitles(make_scraper, tmp_path):
    scraper, _ = make_scraper(topics="science")
    scraper.api = SubtitlesApi({"en": "Hello"})  # pyright: ignore[reportAttributeAccessIssue]
    no_stream = make_talk("7", subtitles=["en"], videoPlayerData={"resources": None})
    assert scraper._add_subtitles(no_stream, FolderOutput(tmp_path / "zim")) == ["en"]


def test_add_subtitles_failure_keeps_the_talk(make_scraper, tmp_path):
    scraper, _ = make_scraper(topics="science")

    class BrokenApi(FakeApi):
        def get_transcripts(self, video_id, languages):  # noqa: ARG002
            raise OSError("connection reset")

    scraper.api = BrokenApi()  # pyright: ignore[reportAttributeAccessIssue]
    talk = make_talk(subtitles=["en"])
    assert scraper._add_subtitles(talk, FolderOutput(tmp_path / "zim")) == []


def test_a_talk_does_without_subtitles_which_cannot_be_had(make_scraper):
    scraper, _ = make_scraper(topics="science", subtitles_setting="all")
    scraper._nb_subtitled_talks = 8
    scraper._nb_talks_without_subtitles = 3
    # some talks lack theirs: told, and the run goes on
    scraper.check_subtitles()


def test_no_subtitles_at_all_is_a_failure(make_scraper):
    scraper, _ = make_scraper(topics="science", subtitles_setting="all")
    scraper._nb_subtitled_talks = 8
    scraper._nb_talks_without_subtitles = 8
    with pytest.raises(RuntimeError, match="No subtitles could be had"):
        scraper.check_subtitles()
    # too few talks to tell a breakage from bad luck
    scraper._nb_subtitled_talks = scraper._nb_talks_without_subtitles = 2
    scraper.check_subtitles()


def test_talks_without_their_subtitles_are_counted(make_scraper):
    scraper, api = make_scraper(topics="science", subtitles_setting="all")

    class Output:
        def __init__(self):
            self.paths = []

        def add_file(self, path, **_kwargs):
            self.paths.append(path)

    def failing(*_args, **_kwargs):
        raise RuntimeError("TED is not well")

    output = Output()
    api.get_transcripts = failing
    assert scraper._add_subtitles(make_talk(subtitles=["en", "fr"]), output) == []
    # a talk TED has no subtitles for is not one which lacks them
    assert scraper._add_subtitles(make_talk(subtitles=[]), output) == []
    assert (scraper._nb_subtitled_talks, scraper._nb_talks_without_subtitles) == (1, 1)
    assert output.paths == []


class RecordingOutput(FolderOutput):
    """A folder which remembers what was made findable by readers"""

    def __init__(self, folder):
        super().__init__(folder)
        self.searched: dict[str, tuple[str, str]] = {}

    def add_page(self, path, *, title, html, search_content=None):
        super().add_page(path, title=title, html=html, search_content=search_content)
        if search_content is not None:
            self.searched[path] = (title, search_content)


def speaker_payload(slug: str, firstname: str, lastname: str = "", **kwargs):
    return {
        "slug": slug,
        "firstname": firstname,
        "middlename": "",
        "lastname": lastname,
        "description": kwargs.get("description", ""),
        "whoTheyAre": kwargs.get("bio", ""),
        "photoUrl": "",
    }


def test_speakers_get_a_page_a_list_and_a_search_entry(make_scraper, tmp_path):
    scraper, _ = make_scraper(topics="science")
    jane = speaker_payload("", "Jane", "Doe", description="Scientist", bio="Studies.")
    duo = make_talk(
        "1",
        "duo",
        published_at="2021-01-01T00:00:00Z",
        speakers={
            "nodes": [
                jane,
                # named twice on a talk: it is still one talk of theirs
                jane,
                speaker_payload("john_roe_tedx", "John", "Roe"),
                # nothing names this one: no page
                speaker_payload("", ""),
            ]
        },
    )
    solo = make_talk(
        "2",
        "solo",
        published_at="2019-01-01T00:00:00Z",
        speakers={"nodes": [jane]},
    )
    output = RecordingOutput(tmp_path / "zim")
    scraper.add_listings(
        [
            # her photo could not be had with her most recent talk
            processed(duo, speaker_photos=[None, None, None, None]),
            processed(solo, speaker_photos=["speakers/jane-doe.webp"]),
        ],
        output,
    )
    folder = tmp_path / "zim"

    # without a slug from TED, a speaker is named after their name
    page = schemas.SpeakerPage.model_validate_json(
        (folder / "speakers" / "jane-doe.json").read_text()
    )
    assert (page.slug, page.name, page.talks_count) == ("jane-doe", "Jane Doe", 2)
    # the photo of another of her talks stands for the missing one
    assert page.photo_path == "speakers/jane-doe.webp"
    talks = schemas.TalksPage.model_validate_json(
        (folder / "lists/speakers/jane-doe/0.json").read_text()
    ).talks
    assert [talk.slug for talk in talks] == ["duo", "solo"]
    assert sorted(path.stem for path in (folder / "speakers").glob("*.json")) == [
        "jane-doe",
        "john_roe_tedx",
    ]

    # talks tell who has a page
    detail = schemas.TalkDetail.model_validate_json(
        (folder / "talks" / "duo.json").read_text()
    )
    assert [speaker.slug for speaker in detail.speakers] == [
        "jane-doe",
        "jane-doe",
        "john_roe_tedx",
        "",
    ]

    # readers find speakers by name, apart from talks: their plain pages, which
    # forward to the interface where it runs
    assert output.searched["plain/speakers/jane-doe.html"] == (
        "Jane Doe",
        "Scientist\nStudies.",
    )
    assert sorted(output.searched) == [
        "plain/speakers/jane-doe.html",
        "plain/speakers/john_roe_tedx.html",
        "plain/talks/duo.html",
        "plain/talks/solo.html",
    ]
    html = (folder / "plain/speakers/jane-doe.html").read_text()
    assert 'data-route="speakers/jane-doe"' in html
    assert html.index("../../plain/talks/duo.html") < html.index(
        "../../plain/talks/solo.html"
    )
    # the list of all talks is a page nobody searches for
    assert (folder / "plain/all/0.html").is_file()
