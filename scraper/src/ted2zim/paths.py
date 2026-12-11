"""Where things are in the ZIM

Mirrored in ui/src/utils/paths.ts: both sides compute paths rather than storing
them in every JSON entry.
"""

CONFIG = "config.json"
TALKS = "talks.json"
TOPICS = "topics.json"
FAVICON = "favicon.png"


def titles(language: str) -> str:
    return f"titles/{language}.json"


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
