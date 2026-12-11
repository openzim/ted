import pytest
from conftest import make_video

from ted2zim.constants import ALL, MATCHING, NONE
from ted2zim.talks import (
    LanguagePolicy,
    Talk,
    audio_language_of,
    slug_from_url,
    translated_languages_of,
)
from ted2zim.ted.models import Translation


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://www.ted.com/talks/jane_doe_a_talk", "jane_doe_a_talk"),
        ("https://ted.com/talks/jane_doe_a_talk?language=fr", "jane_doe_a_talk"),
        ("http://www.ted.com/talks/jane_doe_a_talk/transcript", "jane_doe_a_talk"),
        ("  https://www.ted.com/talks/jane_doe_a_talk#t-12  ", "jane_doe_a_talk"),
        ("ted.com/talks/jane_doe_a_talk", "jane_doe_a_talk"),
        ("https://www.ted.com/playlists/171/the_most_popular", None),
        ("https://www.ted.com/talks/", None),
        ("https://example.com/talks/jane_doe_a_talk", None),
        ("https://notted.com/talks/jane_doe_a_talk", None),
        ("", None),
    ],
)
def test_slug_from_url(url, expected):
    assert slug_from_url(url) == expected


@pytest.mark.parametrize(
    "languages,subtitles_enough,audio,translated,expected",
    [
        pytest.param([], False, "en", [], True, id="no_filter"),
        pytest.param(["fr"], False, "fr", [], True, id="audio_wanted"),
        pytest.param(["fr"], False, "en", ["en", "fr"], False, id="only_translated"),
        pytest.param(["fr"], True, "en", ["en", "fr"], True, id="subtitles_enough"),
        pytest.param(["fr"], True, "en", ["en", "de"], False, id="not_translated"),
        pytest.param(["fr", "de"], True, "en", ["de"], True, id="one_of_several"),
    ],
)
def test_policy_keeps(languages, subtitles_enough, audio, translated, expected):
    policy = LanguagePolicy(languages=languages, subtitles_enough=subtitles_enough)
    assert policy.keeps(audio, translated) is expected


@pytest.mark.parametrize(
    "languages,audio,translated,expected",
    [
        pytest.param([], "en", ["fr", "en", "de"], ["en", "fr", "de"], id="all"),
        pytest.param([], "es", [], ["es"], id="untranslated"),
        pytest.param(["fr"], "en", ["en", "fr", "de"], ["fr"], id="filtered"),
        pytest.param(["fr", "en"], "en", ["de", "fr"], ["en", "fr"], id="audio_first"),
    ],
)
def test_policy_metadata_languages(languages, audio, translated, expected):
    policy = LanguagePolicy(languages=languages)
    assert policy.metadata_languages(audio, translated) == expected


@pytest.mark.parametrize(
    "languages,subtitles_enough,subtitles,audio,expected",
    [
        pytest.param([], False, ALL, "en", ["en", "fr", "de"], id="all"),
        pytest.param(["fr"], False, ALL, "en", ["en", "fr", "de"], id="all_filtered"),
        pytest.param([], False, MATCHING, "en", ["en", "fr", "de"], id="matching_any"),
        pytest.param(["fr"], False, MATCHING, "fr", ["fr"], id="matching"),
        pytest.param(
            ["fr", "it"], False, MATCHING, "fr", ["fr"], id="matching_missing"
        ),
        pytest.param([], False, NONE, "en", [], id="none"),
        pytest.param(["fr"], False, NONE, "fr", [], id="none_filtered"),
        pytest.param(["fr"], True, NONE, "fr", [], id="none_audio_wanted"),
        pytest.param(["fr"], True, NONE, "en", ["fr"], id="none_but_needed"),
        pytest.param([], False, ["de", "it"], "en", ["de"], id="list"),
        pytest.param(["fr"], False, ["de"], "fr", ["de"], id="list_filtered"),
        pytest.param(["fr"], True, ["de"], "en", ["fr", "de"], id="list_and_needed"),
    ],
)
def test_policy_subtitle_languages(
    languages, subtitles_enough, subtitles, audio, expected
):
    policy = LanguagePolicy(
        languages=languages, subtitles_enough=subtitles_enough, subtitles=subtitles
    )
    assert policy.subtitle_languages(audio, ["en", "fr", "de"]) == expected


def make_talk(translations: list[str] | None = None, **kwargs) -> Talk:
    video = make_video(**kwargs)
    return Talk(
        video=video,
        translations={
            language: Translation(
                language=language, title=f"Title in {language}", description=""
            )
            for language in (translations or ["en"])
        },
        subtitle_languages=[],
    )


def test_audio_language():
    assert audio_language_of(make_video(native_language="es")) == "es"
    # TED does not always tell: fall back on the language it answered in
    assert audio_language_of(make_video(native_language="", language="ja")) == "ja"
    assert audio_language_of(make_video(videoPlayerData=None, language="")) == "en"


def test_translated_languages():
    assert translated_languages_of(make_video(languages=["fr", "de"])) == ["fr", "de"]
    assert translated_languages_of(make_video(videoPlayerData=None)) == []


@pytest.mark.parametrize(
    "translations,native_language,expected",
    [
        pytest.param(["fr", "en", "es"], "es", "en", id="english_first"),
        pytest.param(["fr", "es"], "es", "es", id="then_audio"),
        pytest.param(["fr", "de"], "es", "fr", id="then_whatever"),
    ],
)
def test_default_language(translations, native_language, expected):
    talk = make_talk(translations, native_language=native_language)
    assert talk.default_language == expected
    assert talk.title == f"Title in {expected}"


def test_speaker():
    assert make_talk().speaker == "Jane Doe"
    # no display name: speakers are named
    talk = make_talk(presenterDisplayName="")
    assert talk.speaker == "Jane Doe"
    assert make_talk(presenterDisplayName=None, speakers=None).speaker == ""


def test_speaker_name_skips_empty_parts():
    speaker = make_video().speakers[0]
    assert speaker.name == "Jane Doe"
    speaker.middlename = "Q."
    assert speaker.name == "Jane Q. Doe"


def test_video_sources():
    talk = make_talk()
    assert talk.hls_url == "https://example.com/manifest.m3u8"
    assert talk.hls_metadata_url == "https://example.com/metadata.json"
    # highest bitrate wins
    assert talk.mp4_url == "https://example.com/1200k.mp4"
    assert talk.youtube_id == "yt123"


def test_video_sources_missing():
    talk = make_talk(
        videoPlayerData={
            "external": {"service": "Vimeo", "code": "123"},
            "resources": {"h264": [], "hls": None},
        }
    )
    assert talk.hls_url is None
    assert talk.hls_metadata_url is None
    assert talk.mp4_url is None
    assert talk.youtube_id is None
    assert make_talk(videoPlayerData=None).hls_url is None


def test_image_url():
    assert make_talk().image_url == "https://example.com/16x9.jpg"
    only_tall = [{"url": "https://example.com/4x3.jpg", "aspectRatioName": "4x3"}]
    assert (
        make_talk(primaryImageSet=only_tall).image_url == "https://example.com/4x3.jpg"
    )
    assert make_talk(primaryImageSet=[]).image_url == "https://example.com/thumb.jpg"
    assert make_talk(primaryImageSet=[], videoPlayerData=None).image_url is None


def test_languages_details():
    talk = make_talk(languages=["en", "ar"])
    assert talk.languages["ar"].is_rtl is True
    assert talk.languages["en"].endonym == "Endonym of en"
