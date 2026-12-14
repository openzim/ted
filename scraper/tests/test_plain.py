import re

import pytest

from ted2zim import paths, plain, schemas


def preview(talk_id: str, slug: str, **kwargs) -> schemas.TalkPreview:
    return schemas.TalkPreview(
        id=talk_id,
        rank=0,
        slug=slug,
        title=kwargs.get("title", f"Talk {talk_id}"),
        speaker=kwargs.get("speaker", "Jane Doe"),
        duration=kwargs.get("duration", 754),
        published_at="2020-02-03",
        views=10,
        audio_language="en",
        languages=["en"],
        topics=[],
    )


def detail(**kwargs) -> schemas.TalkDetail:
    values = {
        "id": "42",
        "slug": "a_talk",
        "speaker": "Jane Doe",
        "speakers": [
            schemas.SpeakerInfo(
                slug="jane_doe",
                name="Jane Doe",
                description="Scientist",
                bio="Studies.",
                photo_path="speakers/jane_doe.webp",
            ),
            schemas.SpeakerInfo(
                slug="", name="Someone", description="", bio="", photo_path=None
            ),
        ],
        "duration": 754,
        "recorded_on": "2020-01-01",
        "published_at": "2020-02-03",
        "event": "TED2020",
        "views": 10,
        "audio_language": "fr",
        "default_language": "en",
        "translations": {
            "en": schemas.TalkTranslation(
                title='A <b>"talk"</b> & more', description="About <things>"
            ),
            "fr": schemas.TalkTranslation(title="Un exposé", description="Sur tout"),
        },
        "topics": [schemas.TopicRef(slug="science", name="science")],
        "subtitles": [
            schemas.SubtitleInfo(
                code="en", name="English", rtl=False, path="videos/42/subs/en.vtt"
            ),
            schemas.SubtitleInfo(
                code="ar", name="العربية", rtl=True, path="videos/42/subs/ar.vtt"
            ),
        ],
        "suggested": [preview("7", "next_talk")],
        "video_path": "videos/42/video.webm",
        "thumbnail_path": "videos/42/thumbnail.webp",
    }
    values.update(kwargs)
    return schemas.TalkDetail(**values)


def render_talk(**kwargs) -> str:
    return plain.render_talk(
        zim_title="TED & co",
        talk=detail(**kwargs),
        video_type="video/webm",
        with_thumbnail={"7"},
    )


def test_assets_exist():
    for fname, _ in plain.ASSETS.values():
        assert (plain.ASSETS_DIR / fname).is_file()


@pytest.mark.parametrize(
    "path",
    [
        paths.plain_list(3),
        paths.plain_talk("a_talk"),
        paths.plain_speaker("jane"),
        *plain.ASSETS,
    ],
)
def test_pages_are_all_as_deep_as_their_links_assume(path):
    assert path.count("/") == plain.ROOT.count("../")


def test_talk_is_played_by_the_browser_alone():
    html = render_talk()
    # a video with the controls of the browser, its picture and its subtitles
    assert '<video controls preload="metadata"' in html
    assert 'poster="../../videos/42/thumbnail.webp"' in html
    assert '<source src="../../videos/42/video.webm" type="video/webm">' in html
    assert (
        '<track kind="subtitles" src="../../videos/42/subs/ar.vtt" srclang="ar" '
        'label="العربية">' in html
    )
    # no script but the one which forwards to the interface where scripts run
    script = (
        '<script src="../../plain/assets/plain.js" data-root="../../" '
        'data-route="talks/a_talk">'
    )
    assert re.findall(r"<script[^>]*>", html) == [script]
    assert '<link rel="stylesheet" href="../../plain/assets/plain.css">' in html


def test_talk_can_be_downloaded_with_its_subtitles():
    html = render_talk()
    assert 'href="../../videos/42/video.webm" download="a_talk.webm"' in html
    assert 'href="../../videos/42/subs/en.vtt" download="a_talk.en.vtt"' in html
    assert "Subtitles to download (2)" in html
    assert "Subtitles to download" not in render_talk(subtitles=[])


def test_talk_is_presented_in_its_default_language_and_escaped():
    html = render_talk()
    assert (
        "<title>A &lt;b&gt;&quot;talk&quot;&lt;/b&gt; &amp; more · TED &amp; co" in html
    )
    assert (
        '<h1 lang="en" dir="auto">A &lt;b&gt;&quot;talk&quot;&lt;/b&gt; &amp; more'
        in html
    )
    assert "About &lt;things&gt;" in html
    assert "Un exposé" not in html
    assert "Jane Doe · TED2020 · 2020-02-03" in html


def test_talk_links_to_speakers_who_have_a_page_and_to_what_is_next():
    html = render_talk()
    assert '<a href="../../plain/speakers/jane_doe.html">Jane Doe</a>' in html
    assert '<img src="../../speakers/jane_doe.webp" alt="">' in html
    assert '<strong dir="auto">Someone</strong>' in html
    assert "Watch next" in html
    assert '<a href="../../plain/talks/next_talk.html">' in html
    assert '<img src="../../videos/7/thumbnail.webp" alt="" loading="lazy">' in html
    assert "Jane Doe · 12:34" in html


def test_talk_with_little():
    html = render_talk(
        speakers=[], topics=[], subtitles=[], suggested=[], thumbnail_path=None
    )
    assert "poster=" not in html
    assert "<track" not in html
    assert "Watch next" not in html


def render_list(**kwargs) -> str:
    values = {
        "zim_title": "TED & co",
        "description": "Talks about <things>",
        "talks": [preview("1", "first"), preview("2", "second", duration=3725)],
        "with_thumbnail": {"1"},
        "page": 0,
        "nb_pages": 1,
        "nb_talks": 2,
    }
    values.update(kwargs)
    return plain.render_list(**values)


def test_list_shows_talks_with_or_without_picture():
    html = render_list()
    assert "<title>TED &amp; co</title>" in html
    assert "Talks about &lt;things&gt;" in html
    assert "2 talks" in html
    assert 'data-route=""' in html
    assert '<img src="../../videos/1/thumbnail.webp" alt="" loading="lazy">' in html
    assert "videos/2/thumbnail.webp" not in html
    assert '<span class="no-picture"></span>' in html
    assert "Jane Doe · 1:02:05" in html
    # one page: nowhere else to go
    assert '<nav class="pages">' not in html


def test_list_pages_lead_to_each_other():
    first = render_list(page=0, nb_pages=3, nb_talks=300)
    assert 'rel="prev"' not in first
    assert '<a rel="next" href="../../plain/all/1.html">' in first
    assert "Page 1 of 3" in first

    middle = render_list(page=1, nb_pages=3, nb_talks=300)
    assert "<title>TED &amp; co · 2</title>" in middle
    assert '<a rel="prev" href="../../plain/all/0.html">' in middle
    assert '<a rel="next" href="../../plain/all/2.html">' in middle

    last = render_list(page=2, nb_pages=3, nb_talks=300)
    assert 'rel="next"' not in last


def test_list_without_talk():
    html = render_list(talks=[], nb_talks=0)
    assert "0 talks" in html
    assert '<ul class="talks">' not in html
    assert "1 talk<" in render_list(talks=[preview("1", "first")], nb_talks=1)


def test_speaker_page():
    html = plain.render_speaker(
        zim_title="TED",
        speaker=schemas.SpeakerPage(
            slug="jane doe",
            name="Jane <Doe>",
            description="Scientist",
            bio="Studies & more.",
            photo_path="speakers/jane doe.webp",
            talks_count=1,
        ),
        talks=[preview("1", "first")],
        with_thumbnail=set(),
    )
    assert "<title>Jane &lt;Doe&gt; · TED</title>" in html
    assert '<h1 dir="auto">Jane &lt;Doe&gt;</h1>' in html
    assert "Studies &amp; more." in html
    # paths are made URLs
    assert '<img src="../../speakers/jane%20doe.webp" alt="">' in html
    assert 'data-route="speakers/jane%20doe"' in html
    assert '<a href="../../plain/talks/first.html">' in html
