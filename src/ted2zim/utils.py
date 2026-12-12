import contextlib
import json
import pathlib
import tempfile
import time
from http import HTTPStatus

import requests

from ted2zim.constants import (
    GRAPHQL_URL,
    PLAYLIST_QUERY,
    PLAYLIST_QUERY_NAME,
    PLAYLIST_TALKS_PER_PAGE,
    PROGRESS_LOG_INTERVAL,
    REQUESTS_TIMEOUT,
    TOPICS_QUERY,
    TOPICS_QUERY_NAME,
    TRANSCRIPT_QUERY,
    TRANSCRIPT_QUERY_NAME,
    get_logger,
)

logger = get_logger()


def has_argument(arg_name, all_args):
    """whether --arg_name is specified in all_args"""
    return list(filter(lambda x: x.startswith(f"--{arg_name}"), all_args))


def request_url(url, json_data=None, *, raise_for_status: bool = True):
    """performs an HTTP request and returns the response, either GET or POST

    - json_data is used as POST body when passed, otherwise a GET request is done
    - request is retried 5 times, with a 30*attemp_no secs pause between retries
    - a pause of 1 sec is done before every request (including first one)
    """

    max_attempts, attempt = 5, 1
    while True:
        req = None
        last_exc = None
        try:
            time.sleep(1)  # delay requests
            if json_data:
                req = requests.post(
                    url,
                    headers={"User-Agent": "Mozilla/5.0"},
                    json=json_data,
                    timeout=REQUESTS_TIMEOUT,
                )
            else:
                req = requests.get(
                    url, headers={"User-Agent": "Mozilla/5.0"}, timeout=REQUESTS_TIMEOUT
                )
            if raise_for_status:
                req.raise_for_status()
            return req
        except Exception as exc:
            if req and req.status_code == HTTPStatus.NOT_FOUND:
                raise exc
            last_exc = exc
            time.sleep(30 * attempt)  # wait upon failure

        if attempt < max_attempts:
            attempt += 1
            continue

        if json_data:
            raise ConnectionRefusedError(
                f"Failed to query {url} after {attempt} attempts (HTTP status "
                f"{req.status_code if req else '<unknown>'}); sent data was: "
                f"{json.dumps(json_data)}"
            ) from last_exc
        else:
            raise ConnectionRefusedError(
                f"Failed to download {url} after {attempt} attempts "
                f"(HTTP status {req.status_code if req else '<unknown>'})"
            ) from last_exc


def get_all_topics():
    """names of all TED topics which have at least one talk"""

    result_json = request_url(
        GRAPHQL_URL,
        {"operationName": TOPICS_QUERY_NAME, "query": TOPICS_QUERY},
    ).json()
    if errors := result_json.get("errors"):
        raise ValueError(f"TED topics list returned error(s): {errors}")
    topics = result_json["data"]["search"]["talkFacets"]["topics"]
    if not topics:
        raise ValueError("TED topics list came back empty")
    # topics are returned by decreasing number of talks ; sort them so that
    # successive runs process them in a predictable order. Values are used
    # as-is since they are matched verbatim by the search API.
    return sorted(topic["value"] for topic in topics)


def get_playlist(playlist_id):
    """title, description and talk slugs, in playlist order, of a TED playlist"""

    slugs = []
    cursor = None
    while True:
        result_json = request_url(
            GRAPHQL_URL,
            {
                "operationName": PLAYLIST_QUERY_NAME,
                "query": PLAYLIST_QUERY,
                "variables": {
                    "id": str(playlist_id),
                    "first": PLAYLIST_TALKS_PER_PAGE,
                    "after": cursor,
                },
            },
        ).json()
        if errors := result_json.get("errors"):
            raise ValueError(f"TED playlist {playlist_id} returned error(s): {errors}")
        playlist = result_json["data"]["playlist"]
        if playlist is None:
            raise ValueError(f"TED playlist {playlist_id} does not exist")
        videos = playlist["videos"]
        slugs += [node["slug"] for node in videos["nodes"]]
        if not videos["pageInfo"]["hasNextPage"] or not videos["nodes"]:
            return playlist["title"], playlist["description"], slugs
        cursor = videos["pageInfo"]["endCursor"]


def format_duration(seconds):
    """human-friendly duration, e.g. 45s, 12m or 3h25m"""

    minutes, seconds = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h{minutes:02}m"
    if minutes:
        return f"{minutes}m"
    return f"{seconds}s"


class ProgressLogger:
    """logs the progress of a long operation, at most once every interval seconds

    Remaining time is estimated from the average pace since the operation started,
    which is good enough to tell whether a scrape is a matter of minutes or hours.
    """

    def __init__(self, what, total, interval=PROGRESS_LOG_INTERVAL):
        self.what = what
        self.total = total
        self.interval = interval
        self.done = 0
        self.started_on = time.monotonic()
        self.last_report_on = self.started_on

    def advance(self, count=1):
        """accounts for `count` more items taken care of, logging progress if due"""

        self.done += count
        now = time.monotonic()
        if now - self.last_report_on < self.interval:
            return
        self.last_report_on = now
        logger.info(self.report())

    def report(self):
        """progress of the operation, as a log-friendly one-liner"""

        percent = 100 * self.done / self.total if self.total else 100
        report = f"{self.what}: {self.done}/{self.total} ({percent:.0f}%)"
        elapsed = time.monotonic() - self.started_on
        if 0 < self.done < self.total:
            remaining = elapsed * (self.total - self.done) / self.done
            report += (
                f", {format_duration(elapsed)} elapsed, "
                f"~{format_duration(remaining)} left"
            )
        return report


class WebVTT:
    """TED talk transcript to WebVTT"""

    def __init__(self, video_id, language_code):
        self.video_id = video_id
        self.language_code = language_code

    def convert(self, offset):
        """fetch the talk transcript and convert it to WebVTT text

        None is returned when TED has no transcript in this language.
        """

        result_json = request_url(
            GRAPHQL_URL,
            {
                "operationName": TRANSCRIPT_QUERY_NAME,
                "query": TRANSCRIPT_QUERY,
                "variables": {
                    "id": str(self.video_id),
                    "language": self.language_code,
                },
            },
        ).json()
        if errors := result_json.get("errors"):
            # a failing query is a systemic problem, not a missing transcript ;
            # log it loudly since it would otherwise look like TED simply has no
            # subtitles for any talk
            logger.error(
                f"TED transcript of video {self.video_id} in {self.language_code} "
                f"returned error(s): {errors}"
            )
            return None

        translation = (result_json.get("data") or {}).get("translation")
        if not translation:
            return None

        return self.json_to_vtt(translation, offset)

    @staticmethod
    def miliseconds_to_human(miliseconds):
        """Human/VTT formatted time code from miliseconds

        ex: 00:00:00.000"""

        hours, remainder = divmod(miliseconds, 3600000)
        minutes, remainder = divmod(remainder, 60000)
        seconds, miliseconds = divmod(remainder, 1000)
        return f"{hours:02}:{minutes:02}:{seconds:02}.{miliseconds:03}"

    @staticmethod
    def json_to_vtt(translation, offset):
        """WebVTT string from a TED talk transcript

        TED format: {"paragraphs": [
            {"cues": [
                {'text': 'And more concretely,',
                 'time': 382083,
                 'endTime': 383809
                },
            ]},
        ]}

        https://en.wikipedia.org/wiki/WebVTT"""

        document = "WEBVTT\n\n"
        for paragraph in translation.get("paragraphs") or []:
            for cue in paragraph.get("cues") or []:
                start_time = int(cue["time"]) + offset
                end_time = int(cue["endTime"]) + offset

                document += (
                    WebVTT.miliseconds_to_human(start_time)
                    + " --> "
                    + WebVTT.miliseconds_to_human(end_time)
                    + "\n"
                )
                document += cue["text"].strip() + "\n\n"
        return document


@contextlib.contextmanager
def get_temp_fpath(**kwargs):
    fpath = None
    try:
        fh = tempfile.NamedTemporaryFile(delete=False, **kwargs)
        fpath = pathlib.Path(fh.name)
        fh.close()
        yield fpath
    finally:
        if fpath:
            fpath.unlink()


def get_main_title(titles, locale_ted_codes: list[str]):
    """main title from list of titles dict based on language pref with fallback"""
    missing = "n/a"
    if not titles:
        return missing

    def get_for(lang: str):
        filtered = [title["text"] for title in titles if title["lang"] == lang]
        if filtered:
            return filtered[0]

    for code in [*locale_ted_codes, "default", "en"]:
        title = get_for(code)
        if title:
            return title

    return missing
