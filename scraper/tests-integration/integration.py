"""Checks on the ZIM built from the reference selection (see README.md)

TED keeps publishing: assertions are on structure and lower bounds, never on
exact totals.
"""

import json
import os
import re
from pathlib import Path
from typing import Any

import pytest
from zimscraperlib.zim import Archive

from ted2zim import schemas

ZIM_FILE_PATH = Path(os.getenv("ZIM_FILE_PATH") or "/output/ted_tests.zim")

# A talk of the reference selection which is not expected to ever go away:
# "Is religion good or bad? (This is a trick question)", in the hinduism topic
STABLE_TALK_ID = "2011"
STABLE_TALK_SLUG = (
    "kwame_anthony_appiah_is_religion_good_or_bad_this_is_a_trick_question"
)

# the selection holds five talks, one may come and go
MIN_TALKS = 4
MIN_TOPICS = 10
MIN_SUBTITLES_OF_STABLE_TALK = 20


@pytest.fixture(scope="module")
def zim() -> Archive:
    return Archive(ZIM_FILE_PATH)


def read_json(zim: Archive, path: str) -> Any:
    item = zim.get_item(path)
    assert item.mimetype == "application/json", path
    return json.loads(bytes(item.content))


@pytest.fixture(scope="module")
def config(zim: Archive) -> schemas.Config:
    return schemas.Config.model_validate(read_json(zim, "config.json"))


@pytest.fixture(scope="module")
def talks(zim: Archive) -> list[schemas.TalkPreview]:
    return schemas.Talks.model_validate(read_json(zim, "talks.json")).talks


def test_zim_file_exists():
    assert ZIM_FILE_PATH.is_file()


def test_zim_metadata(zim: Archive):
    assert zim.get_text_metadata("Name") == "ted_mul_tests"
    assert zim.get_text_metadata("Title") == "TED tests"
    assert zim.get_text_metadata("Description") == "TED talks for integration tests"
    assert zim.get_text_metadata("Creator") == "TED"
    assert zim.get_text_metadata("Publisher") == "openZIM"
    assert zim.get_text_metadata("Scraper").startswith("ted2zim ")
    assert "eng" in zim.get_text_metadata("Language").split(",")
    tags = zim.get_text_metadata("Tags").split(";")
    assert "ted" in tags
    assert "_videos:yes" in tags


def test_zim_illustration(zim: Archive):
    assert zim.has_illustration(48)


def test_main_page_is_the_user_interface(zim: Archive):
    main_entry = zim.main_entry
    if main_entry.is_redirect:
        main_entry = main_entry.get_redirect_entry()
    item = main_entry.get_item()
    assert item.path == "index.html"
    assert item.mimetype.startswith("text/html")
    html = bytes(item.content).decode()
    assert "<title>TED tests</title>" in html
    assert '<div id="app">' in html


def test_user_interface_assets(zim: Archive):
    """What the main page loads is in the ZIM, and is the interface for talks"""

    html = bytes(zim.get_item("index.html").content).decode()
    references = re.findall(r"""(?:src|href)=["']\./(assets/[^"']+)["']""", html)
    scripts = [path for path in references if path.endswith(".js")]
    styles = [path for path in references if path.endswith(".css")]
    assert scripts
    assert styles
    for path in references:
        assert zim.has_entry_by_path(path), path
    # an interface which does not know about talks would be of little use
    code = "".join(bytes(zim.get_item(path).content).decode() for path in scripts)
    assert "talks.json" in code
    assert "config.json" in code


def test_config(config: schemas.Config, talks: list[schemas.TalkPreview]):
    assert config.title == "TED tests"
    assert config.mode == "topics"
    assert config.playlist is None
    assert config.video_format == "webm"
    assert config.talks_count == len(talks)
    codes = [language.code for language in config.languages]
    assert codes[0] == "en"
    assert len(codes) >= 20
    assert all(language.talks_count >= 1 for language in config.languages)


def test_talks(talks: list[schemas.TalkPreview]):
    assert len(talks) >= MIN_TALKS
    assert len({talk.id for talk in talks}) == len(talks)
    assert STABLE_TALK_ID in {talk.id for talk in talks}
    # most recently published first
    dates = [talk.published_at for talk in talks if talk.published_at]
    assert dates == sorted(dates, reverse=True)
    for talk in talks:
        assert talk.title
        assert talk.speaker
        assert talk.duration > 0
        assert talk.languages
        assert talk.topics


def test_topics(zim: Archive, talks: list[schemas.TalkPreview]):
    topics = schemas.Topics.model_validate(read_json(zim, "topics.json")).topics
    assert len(topics) >= MIN_TOPICS
    slugs = {topic.slug for topic in topics}
    # topics the selection was built from, and nothing the talks do not have
    assert {"drawing", "hinduism"} <= slugs
    assert slugs == {slug for talk in talks for slug in talk.topics}
    counts = [topic.talks_count for topic in topics]
    assert counts == sorted(counts, reverse=True)
    by_slug = {topic.slug: topic for topic in topics}
    assert by_slug["drawing"].talks_count == sum(
        1 for talk in talks if "drawing" in talk.topics
    )


def test_titles(zim: Archive, config: schemas.Config, talks: list[schemas.TalkPreview]):
    for language in config.languages:
        titles = schemas.Titles.model_validate(
            read_json(zim, f"titles/{language.code}.json")
        )
        assert titles.language == language.code
        # only titles which differ from the default one of their talk are there
        in_language = {
            talk.id: talk for talk in talks if language.code in talk.languages
        }
        assert set(titles.titles) <= set(in_language)
        for talk_id, title in titles.titles.items():
            assert title
            assert title != in_language[talk_id].title
    french = schemas.Titles.model_validate(read_json(zim, "titles/fr.json"))
    assert STABLE_TALK_ID in french.titles
    english = schemas.Titles.model_validate(read_json(zim, "titles/en.json"))
    assert STABLE_TALK_ID not in english.titles


def test_every_talk_is_complete(zim: Archive, talks: list[schemas.TalkPreview]):
    for preview in talks:
        talk = schemas.TalkDetail.model_validate(
            read_json(zim, f"talks/{preview.slug}.json")
        )
        assert talk.id == preview.id
        assert set(talk.translations) == set(preview.languages)
        assert talk.translations[talk.default_language].title == preview.title

        video = zim.get_item(talk.video_path)
        assert video.mimetype == "video/webm"
        assert video.size > 100_000

        # a talk may have no picture
        if talk.thumbnail_path:
            assert zim.get_item(talk.thumbnail_path).mimetype == "image/webp"

        assert talk.speakers
        for speaker in talk.speakers:
            assert speaker.name
            if speaker.photo_path:
                assert zim.get_item(speaker.photo_path).mimetype == "image/webp"

        for subtitle in talk.subtitles:
            content = bytes(zim.get_item(subtitle.path).content)
            assert content.startswith(b"WEBVTT"), subtitle.path
            assert b"-->" in content, subtitle.path

        # related talks are only listed when they are in the ZIM
        assert set(talk.related) <= {other.slug for other in talks}

        # readers find the talk through their search
        search_entry = zim.get_item(f"index/{talk.slug}")
        assert search_entry.mimetype == "text/html"
        assert f"#/talks/{talk.slug}" in bytes(search_entry.content).decode()


def test_stable_talk(zim: Archive):
    talk = schemas.TalkDetail.model_validate(
        read_json(zim, f"talks/{STABLE_TALK_SLUG}.json")
    )
    assert talk.id == STABLE_TALK_ID
    assert talk.speaker == "Kwame Anthony Appiah"
    assert talk.audio_language == "en"
    assert talk.default_language == "en"
    assert "religion" in talk.translations["en"].title.lower()
    assert talk.translations["fr"].title != talk.translations["en"].title
    assert "hinduism" in {topic.slug for topic in talk.topics}
    assert len(talk.subtitles) >= MIN_SUBTITLES_OF_STABLE_TALK
    codes = {subtitle.code for subtitle in talk.subtitles}
    assert {"en", "fr", "ar"} <= codes
    arabic = next(subtitle for subtitle in talk.subtitles if subtitle.code == "ar")
    assert arabic.rtl is True


def test_talk_without_subtitles_is_kept(zim: Archive, talks: list[schemas.TalkPreview]):
    """The selection holds a talk TED has no transcript for"""

    untranslated = [talk for talk in talks if talk.languages == [talk.audio_language]]
    if not untranslated:
        pytest.skip("no untranslated talk in the selection anymore")
    talk = schemas.TalkDetail.model_validate(
        read_json(zim, f"talks/{untranslated[0].slug}.json")
    )
    assert talk.subtitles == []
    assert zim.get_item(talk.video_path).size > 100_000
