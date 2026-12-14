"""Subtitles of talks

They are made from the transcripts TED's API gives: all languages of a talk
come in one or two requests, where fetching the WebVTT files TED publishes next
to the HLS stream of a talk takes one request per language, that is some two
hundred thousand requests for the whole of TED.

Both hold the same cues: compared on several talks and languages, the start of
every cue is the same to the millisecond once the offset below is applied, and
texts are identical. The few differences found were cues which TED's WebVTT
files lose, because a blank line in their text ends the cue there.

Transcripts are timed on the talk itself, videos start with TED's intro of a
few seconds: cues are shifted by the duration of what precedes the talk, which
the side-car of the HLS stream tells.
"""

import re

from ted2zim.constants import get_logger
from ted2zim.ted.api import TedApi
from ted2zim.ted.client import TedBlockedError
from ted2zim.ted.models import Cue

logger = get_logger()

BLANK_LINES = re.compile(r"\n\s*\n+")
LINE_ENDS = re.compile(r"\r\n?")


def timestamp(milliseconds: int) -> str:
    """Time as WebVTT writes it: 00:01:02.345"""

    hours, remainder = divmod(max(0, milliseconds), 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    seconds, milliseconds = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{milliseconds:03}"


def cue_text(text: str) -> str:
    """Text of a cue, safe to be written in a WebVTT document"""

    # a blank line would end the cue, "-->" would start another one
    text = BLANK_LINES.sub("\n", LINE_ENDS.sub("\n", text).strip())
    return text.replace("-->", "->")


def to_webvtt(cues: list[Cue], offset: int) -> str | None:
    """WebVTT document for the cues of a transcript, None when it has nothing to show

    offset: milliseconds of video before the talk starts

    A cue lasts until its own end when TED tells it, until the next cue starts
    otherwise, and never beyond the start of the next cue.
    """

    document = ["WEBVTT", ""]
    nb_cues = 0
    for index, cue in enumerate(cues):
        text = cue_text(cue.text)
        if not text:
            continue
        start = cue.time + offset
        following = cues[index + 1].time + offset if index + 1 < len(cues) else None
        end = cue.end_time + offset if cue.end_time is not None else following
        if end is None or end <= start:
            # the last cue of a transcript without end times: long enough to be read
            end = following if following and following > start else start + 3000
        if following is not None and following > start:
            end = min(end, following)
        if end <= 0:
            # over before the video starts
            continue
        document += [f"{timestamp(start)} --> {timestamp(end)}", text, ""]
        nb_cues += 1
    return "\n".join(document) if nb_cues else None


def fetch_subtitles(
    api: TedApi, video_id: str, metadata_url: str | None, languages: list[str]
) -> dict[str, str]:
    """WebVTT documents of a talk for the wanted languages TED has, by language

    A language TED has no transcript for is left out, with a warning: a talk is
    still worth having without one of its subtitles.
    """

    if not languages:
        return {}
    transcripts = api.get_transcripts(video_id, languages)
    if not transcripts:
        logger.warning(f"No subtitles for talk {video_id}, in any language")
        return {}

    offset = 0
    if metadata_url:
        try:
            offset = api.get_hls_metadata(metadata_url).talk_offset
        except TedBlockedError:
            raise
        except Exception as exc:
            logger.warning(
                f"Could not tell when talk {video_id} starts in its video, its "
                f"subtitles may be a few seconds early: {exc}"
            )
    documents: dict[str, str] = {}
    for language, cues in transcripts.items():
        if document := to_webvtt(cues, offset):
            documents[language] = document
    missing = [language for language in languages if language not in documents]
    if missing:
        logger.warning(f"No {', '.join(missing)} subtitles for talk {video_id}")
    return documents
