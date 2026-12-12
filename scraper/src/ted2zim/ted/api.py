"""Questions we ask to TED, and their answers as models"""

from collections.abc import Iterable, Iterator, Sequence
from itertools import batched

from pydantic import ValidationError

from ted2zim.constants import get_logger
from ted2zim.ted import queries
from ted2zim.ted.client import (
    TedApiError,
    TedBlockedError,
    TedClient,
    TedError,
    TedNotFoundError,
)
from ted2zim.ted.models import (
    Cue,
    HlsMetadata,
    Playlist,
    TopicCount,
    Translation,
    Video,
)

logger = get_logger()

# Number of talks asked in a single request. A talk with all its fields is
# about 6 kB, a translation about 1 kB.
VIDEOS_PER_REQUEST = 25
TRANSLATIONS_PER_REQUEST = 50

# The transcript of a talk in one language is about 50 kB
TRANSCRIPTS_PER_REQUEST = 20
# requests spent, for one talk, on asking again the transcripts of a failed request
MAX_TRANSCRIPT_RETRIES = 12

# Language in which talks are first asked. TED answers in the talk's own
# language when it has not been translated to this one.
DEFAULT_LANGUAGE = "en"


class TedApi:
    def __init__(self, client: TedClient):
        self.client = client

    def get_topics(self) -> list[TopicCount]:
        """All topics which have at least one talk, with their number of talks"""

        data = self.client.graphql(queries.TOPICS_QUERY)
        search = data.get("search") or {}
        topics = (search.get("talkFacets") or {}).get("topics") or []
        if not topics:
            raise TedApiError("TED topics list came back empty")
        return [TopicCount.model_validate(topic) for topic in topics]

    def get_topic_names(self) -> list[str]:
        """Names of all topics, sorted so that successive runs behave the same

        Names are returned verbatim (one of them starts with a space): this is
        how the search API matches them.
        """

        return sorted(topic.value for topic in self.get_topics())

    def search_topic(self, topic: str) -> Iterator[str]:
        """Slug of every talk of a topic, newest first"""

        page = 1
        while True:
            data = self.client.graphql(
                queries.SEARCH_QUERY,
                {
                    # empty search query, we only filter on the topic
                    "q": "",
                    # sort by publication date, this is stable while paginating
                    "sort": "NEWEST",
                    # topic names are matched case-insensitively
                    "filters": {"topicGroups": [[topic]]},
                    "page": page,
                    "perPage": queries.SEARCH_RESULTS_PER_PAGE,
                },
            )
            search = data.get("search") or {}
            if search.get("status") != "OK":
                raise TedApiError(
                    f"TED search returned unexpected status: {search.get('status')}"
                )
            page_info = search.get("pageInfo") or {}
            for result in search.get("results") or []:
                # results without slug are not talks ; should not happen since
                # we ask for videos only
                if slug := result.get("slug"):
                    yield slug
            if page >= int(page_info.get("pageCount") or 0):
                return
            page += 1

    def get_playlist(self, playlist_id: str) -> Playlist:
        data = self.client.graphql(queries.PLAYLIST_QUERY, {"id": str(playlist_id)})
        if not data.get("playlist"):
            raise TedNotFoundError(f"TED has no playlist with ID {playlist_id}")
        return Playlist.model_validate(data["playlist"])

    def get_playlists(self) -> Iterator[Playlist]:
        """All playlists, without their talks"""

        after = None
        while True:
            data = self.client.graphql(
                queries.PLAYLISTS_QUERY,
                {"first": queries.PLAYLISTS_PER_PAGE, "after": after},
            )
            playlists = data.get("playlists") or {}
            for node in playlists.get("nodes") or []:
                yield Playlist.model_validate(node)
            page_info = playlists.get("pageInfo") or {}
            after = page_info.get("endCursor")
            if not page_info.get("hasNextPage") or not after:
                return

    def get_videos(
        self, slugs: Iterable[str], language: str = DEFAULT_LANGUAGE
    ) -> Iterator[tuple[str, Video | None]]:
        """(slug, talk) for every slug, None when TED does not know the talk"""

        for batch in batched(slugs, VIDEOS_PER_REQUEST, strict=False):
            try:
                data = self._get_raw_videos(batch, language)
            except TedBlockedError:
                raise
            except TedApiError as exc:
                if len(batch) == 1:
                    logger.warning(f"TED fails to describe talk {batch[0]}: {exc}")
                    yield batch[0], None
                    continue
                # one talk TED chokes on must not cost us the others of its batch
                logger.debug(f"Batch of {len(batch)} talks failed, asking one by one")
                for slug in batch:
                    yield from self.get_videos([slug], language)
                continue
            for index, slug in enumerate(batch):
                raw = data.get(f"v{index}")
                if not raw:
                    yield slug, None
                    continue
                try:
                    yield slug, Video.model_validate(raw)
                except ValidationError as exc:
                    logger.warning(f"Unexpected data from TED for talk {slug}: {exc}")
                    yield slug, None

    def _get_raw_videos(self, slugs: Sequence[str], language: str) -> dict:
        query, variables = queries.aliased_query(
            "Videos",
            queries.VIDEO_FIELDS,
            "VideoFields",
            [(slug, language) for slug in slugs],
        )
        return self.client.graphql(query, variables)

    def get_translations(
        self, slug: str, languages: Sequence[str]
    ) -> dict[str, Translation]:
        """Title and description of a talk in the languages TED has them

        TED answers in another language when a talk is not translated in the one
        we ask for: such answers are dropped.
        """

        translations: dict[str, Translation] = {}
        for batch in batched(languages, TRANSLATIONS_PER_REQUEST, strict=False):
            query, variables = queries.aliased_query(
                "Translations",
                queries.TRANSLATION_FIELDS,
                "TranslationFields",
                [(slug, language) for language in batch],
            )
            data = self.client.graphql(query, variables)
            for index, language in enumerate(batch):
                raw = data.get(f"v{index}")
                if not raw:
                    continue
                try:
                    translation = Translation.model_validate(raw)
                except ValidationError as exc:
                    logger.warning(
                        f"Unexpected data from TED for talk {slug} in {language}: {exc}"
                    )
                    continue
                if translation.language == language:
                    translations[language] = translation
        return translations

    def get_transcripts(
        self, video_id: str, languages: Sequence[str]
    ) -> dict[str, list[Cue]]:
        """Cues of the transcripts of a talk in the languages TED has them

        A language whose transcript is missing, empty or unreadable is left out.
        """

        transcripts: dict[str, list[Cue]] = {}
        pending = [
            list(batch)
            for batch in batched(languages, TRANSCRIPTS_PER_REQUEST, strict=False)
        ]
        retries_left = MAX_TRANSCRIPT_RETRIES
        while pending:
            batch = pending.pop(0)
            try:
                data = self._get_raw_transcripts(video_id, batch)
            except TedBlockedError:
                raise
            except TedError as exc:
                # One transcript TED chokes on must not cost us the others: ask
                # again by halves, which finds it in few requests. Not forever
                # though: when TED fails on everything, asking more is no help.
                if len(batch) == 1 or retries_left < 2:  # noqa: PLR2004
                    logger.warning(
                        f"TED fails to give the {', '.join(batch)} transcript(s) of "
                        f"talk {video_id}: {exc}"
                    )
                    continue
                retries_left -= 2
                middle = len(batch) // 2
                pending[:0] = [batch[:middle], batch[middle:]]
                continue
            for index, language in enumerate(batch):
                try:
                    raw = data.get(f"t{index}") or {}
                    cues = [
                        Cue.model_validate(cue)
                        for paragraph in raw.get("paragraphs") or []
                        for cue in paragraph.get("cues") or []
                    ]
                except (ValidationError, AttributeError, TypeError) as exc:
                    logger.warning(
                        f"Unexpected {language} transcript from TED for talk "
                        f"{video_id}: {exc}"
                    )
                    continue
                if cues:
                    transcripts[language] = cues
        return transcripts

    def _get_raw_transcripts(self, video_id: str, languages: Sequence[str]) -> dict:
        query, variables = queries.transcripts_query(list(languages))
        return self.client.graphql(query, {"id": str(video_id), **variables})

    def get_hls_metadata(self, url: str) -> HlsMetadata:
        return HlsMetadata.model_validate(self.client.get_json(url))
