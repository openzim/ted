"""Where things are in the ZIM

Mirrored in ui/src/utils/paths.ts: both sides compute paths rather than storing
them in every JSON entry.
"""

CONFIG = "config.json"
TOPICS = "topics.json"
FAVICON = "favicon.png"

# Sets of pages listing all talks, in the orders readers can ask for
ALL_NEWEST = "lists/all/newest"
ALL_POPULAR = "lists/all/popular"


def topic_list(slug: str) -> str:
    """Set of pages listing the talks of a topic, most recent first"""

    return f"lists/topics/{slug}"


def topic_counts(language: str) -> str:
    """Number of talks of each topic in a language"""

    return f"topics/{language}.json"


def speaker_list(key: str) -> str:
    """Set of pages listing the talks of a speaker, most recent first"""

    return f"lists/speakers/{key}"


def speaker(key: str) -> str:
    """Who a speaker is, and how many talks they have"""

    return f"speakers/{key}.json"


def list_page(list_path: str, page: int) -> str:
    return f"{list_path}/{page}.json"


def titles_page(language: str, page: int) -> str:
    """Titles in a language of the talks of a page of the list of all talks"""

    return f"titles/{language}/{page}.json"


def talk(slug: str) -> str:
    return f"talks/{slug}.json"


def video(talk_id: str, video_format: str) -> str:
    return f"videos/{talk_id}/video.{video_format}"


def thumbnail(talk_id: str) -> str:
    return f"videos/{talk_id}/thumbnail.webp"


def subtitle(talk_id: str, language: str) -> str:
    return f"videos/{talk_id}/subs/{language}.vtt"


def speaker_photo(key: str) -> str:
    return f"speakers/{key}.webp"


# Plain HTML pages, for readers in which the user interface cannot run. All of
# them are two folders deep, see plain/__init__.py
PLAIN_CSS = "plain/assets/plain.css"
PLAIN_JS = "plain/assets/plain.js"


def plain_list(page: int) -> str:
    """A page of the list of all talks, most recent first"""

    return f"plain/all/{page}.html"


def plain_talk(slug: str) -> str:
    return f"plain/talks/{slug}.html"


def plain_speaker(key: str) -> str:
    return f"plain/speakers/{key}.html"
