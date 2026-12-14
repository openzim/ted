"""Checks on the ZIM built from the reference selection (see README.md)

TED keeps publishing: assertions are on structure and lower bounds, never on
exact totals.
"""

import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import unquote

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


def read_plain_page(zim: Archive, path: str) -> str:
    """A plain HTML page, checked for links to what is not in the ZIM"""

    item = zim.get_item(path)
    assert item.mimetype.startswith("text/html"), path
    html = bytes(item.content).decode()
    references = re.findall(r"""(?:src|href)=["']\.\./\.\./([^"'#]+)""", html)
    assert references, path
    for reference in references:
        assert zim.has_entry_by_path(unquote(reference)), f"{reference} in {path}"
    # no script but the one which forwards to the interface where scripts run
    assert html.count("<script") == 1, path
    return html


def read_json(zim: Archive, path: str) -> Any:
    item = zim.get_item(path)
    assert item.mimetype == "application/json", path
    return json.loads(bytes(item.content))


@pytest.fixture(scope="module")
def config(zim: Archive) -> schemas.Config:
    return schemas.Config.model_validate(read_json(zim, "config.json"))


def read_list(
    zim: Archive, config: schemas.Config, path: str, count: int
) -> list[schemas.TalkPreview]:
    """Talks of a list, read from all its pages"""

    nb_pages = max(1, -(-count // config.page_size))
    talks = []
    for page in range(nb_pages):
        page_talks = schemas.TalksPage.model_validate(
            read_json(zim, f"{path}/{page}.json")
        ).talks
        # all pages are full, but the last one
        if page < nb_pages - 1:
            assert len(page_talks) == config.page_size
        talks += page_talks
    assert len(talks) == count
    # and there is no page after the last one
    assert not zim.has_entry_by_path(f"{path}/{nb_pages}.json")
    return talks


@pytest.fixture(scope="module")
def talks(zim: Archive, config: schemas.Config) -> list[schemas.TalkPreview]:
    return read_list(zim, config, "lists/all/newest", config.talks_count)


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
    # readers without scripts are sent to plain pages
    assert '<noscript><meta http-equiv="refresh"' in html
    assert zim.has_entry_by_path("plain/all/0.html")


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
    assert "lists/all/newest" in code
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
    # most recently published first, each talk knowing its position
    dates = [talk.published_at for talk in talks if talk.published_at]
    assert dates == sorted(dates, reverse=True)
    assert [talk.rank for talk in talks] == list(range(len(talks)))
    for talk in talks:
        assert talk.title
        assert talk.speaker
        assert talk.duration > 0
        assert talk.languages
        assert talk.topics


def test_most_viewed_talks(
    zim: Archive, config: schemas.Config, talks: list[schemas.TalkPreview]
):
    popular = read_list(zim, config, "lists/all/popular", config.talks_count)
    # the same talks, in another order
    assert sorted(talk.id for talk in popular) == sorted(talk.id for talk in talks)
    views = [talk.views for talk in popular if talk.views is not None]
    assert views == sorted(views, reverse=True)


def test_topics(zim: Archive, config: schemas.Config, talks: list[schemas.TalkPreview]):
    topics = schemas.Topics.model_validate(read_json(zim, "topics.json")).topics
    # topics tell how many talks they have in each language
    for language in config.languages:
        counts = schemas.TopicCounts.model_validate(
            read_json(zim, f"topics/{language.code}.json")
        ).counts
        expected = Counter(
            slug
            for talk in talks
            if language.code in talk.languages
            for slug in set(talk.topics)
        )
        assert counts == dict(expected), language.code
    assert len(topics) >= MIN_TOPICS
    slugs = {topic.slug for topic in topics}
    # topics the selection was built from, and nothing the talks do not have
    assert {"drawing", "hinduism"} <= slugs
    assert slugs == {slug for talk in talks for slug in talk.topics}
    counts = [topic.talks_count for topic in topics]
    assert counts == sorted(counts, reverse=True)
    # each topic lists its talks, most recent first, as the list of all talks does
    for topic in topics:
        of_topic = read_list(
            zim, config, f"lists/topics/{topic.slug}", topic.talks_count
        )
        assert of_topic == [talk for talk in talks if topic.slug in talk.topics]


def test_titles(zim: Archive, config: schemas.Config, talks: list[schemas.TalkPreview]):
    nb_pages = max(1, -(-len(talks) // config.page_size))
    titles: dict[str, dict[str, str]] = {}
    for language in config.languages:
        titles[language.code] = {}
        for page in range(nb_pages):
            titles_page = schemas.TitlesPage.model_validate(
                read_json(zim, f"titles/{language.code}/{page}.json")
            )
            assert titles_page.language == language.code
            # a page of titles is about the talks of the same page of all talks
            on_page = {
                talk.id
                for talk in talks[
                    page * config.page_size : (page + 1) * config.page_size
                ]
            }
            assert set(titles_page.titles) <= on_page
            titles[language.code].update(titles_page.titles)
        # only titles which differ from the default one of their talk are there
        in_language = {
            talk.id: talk for talk in talks if language.code in talk.languages
        }
        assert set(titles[language.code]) <= set(in_language)
        for talk_id, title in titles[language.code].items():
            assert title
            assert title != in_language[talk_id].title
    assert STABLE_TALK_ID in titles["fr"]
    assert STABLE_TALK_ID not in titles["en"]


def test_every_talk_is_complete(
    zim: Archive, config: schemas.Config, talks: list[schemas.TalkPreview]
):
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
            # speakers have a page of their own, listing their talks
            assert speaker.slug
            page = schemas.SpeakerPage.model_validate(
                read_json(zim, f"speakers/{speaker.slug}.json")
            )
            assert page.name == speaker.name
            their_talks = read_list(
                zim, config, f"lists/speakers/{speaker.slug}", page.talks_count
            )
            assert len(their_talks) == page.talks_count
            assert preview in their_talks
            # which readers find through their search, as a plain page
            plain_page = zim.get_item(f"plain/speakers/{speaker.slug}.html")
            assert plain_page.title == speaker.name
            html = read_plain_page(zim, plain_page.path)
            assert f'data-route="speakers/{speaker.slug}"' in html
            assert f"../../plain/talks/{talk.slug}.html" in html

        for subtitle in talk.subtitles:
            content = bytes(zim.get_item(subtitle.path).content)
            assert content.startswith(b"WEBVTT"), subtitle.path
            assert b"-->" in content, subtitle.path

        # what to watch next: other talks of the ZIM, as lists show them
        assert preview not in talk.suggested
        assert all(other in talks for other in talk.suggested)
        assert len({other.id for other in talk.suggested}) == len(talk.suggested)

        # readers find the talk through their search, as a plain page whose
        # video is played by the browser alone
        plain_page = zim.get_item(f"plain/talks/{talk.slug}.html")
        assert plain_page.title == preview.title
        html = read_plain_page(zim, plain_page.path)
        assert f'data-route="talks/{talk.slug}"' in html
        assert "<video controls" in html
        assert f'<source src="../../{talk.video_path}" type="video/webm">' in html
        assert html.count("<track ") == len(talk.subtitles)


def test_plain_list_has_all_talks(zim: Archive, talks: list[schemas.TalkPreview]):
    """Without scripts, talks are reached from a plain list"""

    html = read_plain_page(zim, "plain/all/0.html")
    for talk in talks:
        assert f'href="../../plain/talks/{talk.slug}.html"' in html
    # the reference selection fits in one page
    assert not zim.has_entry_by_path("plain/all/1.html")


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
