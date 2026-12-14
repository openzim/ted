"""Plain HTML pages: the talks of the ZIM for readers without JavaScript

The user interface is an application: where scripts do not run, or where it
fails to start, it shows nothing. These pages are what remains then: a list of
all talks, a page per talk with a video the browser plays by itself and can
download, a page per speaker. They are also what the search of readers finds;
where scripts run, they forward to the interface (see plain.js).

Texts are in English, and talks in their default language: without scripts,
nothing can follow the language of the reader.
"""

import pathlib
from collections.abc import Collection, Sequence
from html import escape
from urllib.parse import quote

from ted2zim import paths, schemas

ASSETS_DIR = pathlib.Path(__file__).parent
ASSETS = {
    paths.PLAIN_CSS: ("plain.css", "text/css"),
    paths.PLAIN_JS: ("plain.js", "text/javascript"),
}

# All pages are two folders deep: plain/<kind>/<page>.html
ROOT = "../../"


def _href(path: str) -> str:
    """Link to a file of the ZIM, from a plain page"""

    return escape(ROOT + quote(path))


def _duration(seconds: int) -> str:
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{seconds:02}" if hours else f"{minutes}:{seconds:02}"


def _page(*, title: str, zim_title: str, route: str, body: str) -> str:
    """A whole page; `route` is where the interface shows the same thing"""

    return (
        '<!doctype html>\n<html lang="en"><head><meta charset="UTF-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">'
        f"<title>{escape(title)}</title>"
        f'<link rel="icon" href="{_href(paths.FAVICON)}" type="image/png">'
        f'<link rel="stylesheet" href="{_href(paths.PLAIN_CSS)}">'
        f'<script src="{_href(paths.PLAIN_JS)}" data-root="{ROOT}" '
        f'data-route="{escape(quote(route))}"></script>'
        "</head><body><header><div>"
        f'<a class="home" href="{_href(paths.plain_list(0))}">{escape(zim_title)}</a>'
        '<span class="muted">Plain version</span>'
        '<a class="full muted" href="#" hidden>Full version</a>'
        f"</div></header><main>{body}</main></body></html>\n"
    )


def _talks(
    talks: Sequence[schemas.TalkPreview], with_thumbnail: Collection[str]
) -> str:
    """Cards of talks; `with_thumbnail` holds the IDs of talks which have a picture"""

    items = []
    for talk in talks:
        picture = (
            f'<img src="{_href(paths.thumbnail(talk.id))}" alt="" loading="lazy">'
            if talk.id in with_thumbnail
            else '<span class="no-picture"></span>'
        )
        details = " · ".join(
            part for part in (talk.speaker, _duration(talk.duration)) if part
        )
        items.append(
            f'<li><a href="{_href(paths.plain_talk(talk.slug))}">{picture}'
            f'<strong dir="auto">{escape(talk.title)}</strong>'
            f'<span class="muted" dir="auto">{escape(details)}</span></a></li>'
        )
    return f'<ul class="talks">{"".join(items)}</ul>' if items else ""


def render_list(
    *,
    zim_title: str,
    description: str,
    talks: Sequence[schemas.TalkPreview],
    with_thumbnail: Collection[str],
    page: int,
    nb_pages: int,
    nb_talks: int,
) -> str:
    """A page of the list of all talks, most recent first"""

    count = "1 talk" if nb_talks == 1 else f"{nb_talks} talks"
    links = []
    if page > 0:
        links.append(
            f'<a rel="prev" href="{_href(paths.plain_list(page - 1))}">'
            "← More recent talks</a>"
        )
    if nb_pages > 1:
        links.append(f'<span class="muted">Page {page + 1} of {nb_pages}</span>')
    if page < nb_pages - 1:
        links.append(
            f'<a rel="next" href="{_href(paths.plain_list(page + 1))}">'
            "Older talks →</a>"
        )
    pages = f'<nav class="pages">{"".join(links)}</nav>' if links else ""
    body = (
        f'<h1 dir="auto">{escape(zim_title)}</h1>'
        f'<p dir="auto">{escape(description)}</p>'
        f'<p class="muted">{count}</p>'
        f"{_talks(talks, with_thumbnail)}{pages}"
    )
    title = zim_title if page == 0 else f"{zim_title} · {page + 1}"
    return _page(title=title, zim_title=zim_title, route="", body=body)


def render_talk(
    *,
    zim_title: str,
    talk: schemas.TalkDetail,
    video_type: str,
    with_thumbnail: Collection[str],
) -> str:
    """The page of a talk: a video the browser plays, and what to download"""

    translation = talk.translations[talk.default_language]
    language = escape(talk.default_language)
    tracks = "".join(
        f'<track kind="subtitles" src="{_href(subtitle.path)}" '
        f'srclang="{escape(subtitle.code)}" label="{escape(subtitle.name)}">'
        for subtitle in talk.subtitles
    )
    poster = f' poster="{_href(talk.thumbnail_path)}"' if talk.thumbnail_path else ""
    extension = talk.video_path.rsplit(".", 1)[-1]
    facts = " · ".join(
        part for part in (talk.speaker, talk.event, talk.published_at) if part
    )
    body = (
        '<article class="talk">'
        f'<video controls preload="metadata"{poster}>'
        f'<source src="{_href(talk.video_path)}" type="{escape(video_type)}">'
        f"{tracks}</video>"
        f'<a class="download" href="{_href(talk.video_path)}" '
        f'download="{escape(talk.slug)}.{escape(extension)}">Download the video</a>'
    )
    if talk.subtitles:
        links = "".join(
            f'<li><a href="{_href(subtitle.path)}" '
            f'download="{escape(talk.slug)}.{escape(subtitle.code)}.vtt" '
            f'lang="{escape(subtitle.code)}">{escape(subtitle.name)}</a></li>'
            for subtitle in talk.subtitles
        )
        body += (
            f"<details><summary>Subtitles to download ({len(talk.subtitles)})"
            f'</summary><ul class="links">{links}</ul></details>'
        )
    body += (
        f'<h1 lang="{language}" dir="auto">{escape(translation.title)}</h1>'
        f'<p class="muted" dir="auto">{escape(facts)}</p>'
        f'<p lang="{language}" dir="auto">{escape(translation.description)}</p>'
    )
    if talk.topics:
        body += (
            '<p class="muted">'
            + escape(", ".join(topic.name for topic in talk.topics))
            + "</p>"
        )
    for speaker in talk.speakers:
        photo = (
            f'<img src="{_href(speaker.photo_path)}" alt="">'
            if speaker.photo_path
            else ""
        )
        name = (
            f'<a href="{_href(paths.plain_speaker(speaker.slug))}">'
            f"{escape(speaker.name)}</a>"
            if speaker.slug
            else escape(speaker.name)
        )
        body += (
            f'<div class="speaker">{photo}<p><strong dir="auto">{name}</strong><br>'
            f'<span class="muted" dir="auto">{escape(speaker.description)}</span>'
            "</p></div>"
        )
    body += "</article>"
    if talk.suggested:
        body += f"<h2>Watch next</h2>{_talks(talk.suggested, with_thumbnail)}"
    return _page(
        title=f"{translation.title} · {zim_title}",
        zim_title=zim_title,
        route=f"talks/{talk.slug}",
        body=body,
    )


def render_speaker(
    *,
    zim_title: str,
    speaker: schemas.SpeakerPage,
    talks: Sequence[schemas.TalkPreview],
    with_thumbnail: Collection[str],
) -> str:
    """The page of a speaker, with all their talks"""

    photo = (
        f'<img src="{_href(speaker.photo_path)}" alt="">' if speaker.photo_path else ""
    )
    body = (
        f'<div class="speaker">{photo}<div><h1 dir="auto">{escape(speaker.name)}</h1>'
        f'<span class="muted" dir="auto">{escape(speaker.description)}</span>'
        "</div></div>"
        f'<p dir="auto">{escape(speaker.bio)}</p>'
        f"{_talks(talks, with_thumbnail)}"
    )
    return _page(
        title=f"{speaker.name} · {zim_title}",
        zim_title=zim_title,
        route=f"speakers/{speaker.slug}",
        body=body,
    )
