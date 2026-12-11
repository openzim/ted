"""Subtitles of talks

TED publishes them as WebVTT files next to the HLS stream of a talk. They are
timed on the stream as a whole, with its intro, which is also what the videos
we download are: they can be used as they are.
"""

from ted2zim.constants import get_logger
from ted2zim.ted.api import TedApi
from ted2zim.ted.client import TedError

logger = get_logger()

WEBVTT_MAGIC = "WEBVTT"


def fetch_subtitles(
    api: TedApi, metadata_url: str, languages: list[str]
) -> dict[str, str]:
    """WebVTT documents of a talk for the wanted languages TED has, by language

    A language whose file cannot be fetched or is not WebVTT is left out, with
    a warning: a talk is still worth having without one of its subtitles.
    """

    if not languages:
        return {}
    metadata = api.get_hls_metadata(metadata_url)
    urls = {subtitle.code: subtitle.webvtt for subtitle in metadata.subtitles}
    documents: dict[str, str] = {}
    for language in languages:
        url = urls.get(language)
        if not url:
            logger.warning(f"TED lists no {language} subtitles at {metadata_url}")
            continue
        try:
            document = api.client.get_text(url)
        except TedError as exc:
            logger.warning(f"Could not fetch {language} subtitles: {exc}")
            continue
        # some files start with a byte-order mark, which players do not expect
        document = document.lstrip("﻿")
        if not document.startswith(WEBVTT_MAGIC):
            logger.warning(f"{url} is not a WebVTT file, ignoring it")
            continue
        documents[language] = document
    return documents
