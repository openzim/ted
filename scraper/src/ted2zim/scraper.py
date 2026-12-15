"""The run of the scraper, from the user's wishes to a ZIM file"""

import concurrent.futures
import dataclasses
import datetime as dt
import pathlib
import re
import shutil
import tempfile
import threading
from collections import Counter
from collections.abc import Sequence
from html import escape

from slugify import slugify
from zimscraperlib.i18n import get_language_or_none
from zimscraperlib.inputs import compute_descriptions
from zimscraperlib.zim.metadata import (
    DescriptionMetadata,
    LanguageMetadata,
    LongDescriptionMetadata,
    TagsMetadata,
    TitleMetadata,
)

from ted2zim import languages as tedlang
from ted2zim import listings, paths, plain, schemas
from ted2zim.constants import (
    ALL,
    MATCHING,
    NONE,
    ROOT_DIR,
    SCRAPER,
    UsageError,
    get_logger,
)
from ted2zim.media.cache import OptimizationCache
from ted2zim.media.images import ImageFetcher
from ted2zim.media.subtitles import fetch_subtitles
from ted2zim.media.video import HIGH, LOW, VideoFetcher, is_supported
from ted2zim.output import MAIN_PATH, FolderOutput, Output, ZimOutput
from ted2zim.progress import Progress
from ted2zim.talks import (
    LanguagePolicy,
    Talk,
    audio_language_of,
    slug_from_url,
    translated_languages_of,
)
from ted2zim.ted.api import TedApi
from ted2zim.ted.client import TedBlockedError, TedClient, TedNotFoundError
from ted2zim.ted.models import Speaker, Translation, Video

logger = get_logger()

ZIMUI_DIR = ROOT_DIR / "zimui"

MODE_TOPICS = "topics"
MODE_PLAYLIST = "playlist"
MODE_LINKS = "links"

# Pseudo-topic standing for all topics of TED
ALL_TOPICS = "all"

MANDATORY_TAGS = ["_category:ted", "ted", "_videos:yes"]

# Number of talks failing one after the other at which we stop believing that
# talks are at fault: TED is then most probably refusing to serve us
MAX_CONSECUTIVE_FAILURES = 10
# talks TED has subtitles for, from which all of them lacking theirs means a breakage
MIN_TALKS_TO_JUDGE_SUBTITLES = 5

# Number of talks whose translations are asked for at the same time. Requests
# are paced whatever this number, which only hides the latency of TED.
DESCRIBING_THREADS = 4

# Shares of the run attributed to its phases, as fractions of the whole. A rule
# of thumb: listing and describing talks takes seconds to minutes, fetching them
# minutes to hours.
LISTING_SHARE = (0.0, 0.02)
DESCRIBING_SHARE = (0.02, 0.1)
FETCHING_SHARE = (0.1, 1.0)


def speaker_key(speaker: Speaker) -> str:
    """What the files of a speaker are named after, empty if nothing names them

    The slug TED gives them when they have a profile there, their name else:
    the same person on several talks is one speaker either way.
    """

    return speaker.slug or slugify(speaker.name)


@dataclasses.dataclass
class ProcessedTalk:
    """A talk whose files are in the output"""

    talk: Talk
    has_thumbnail: bool
    # path of the photo of each speaker, None for those who have none
    speaker_photos: list[str | None]
    # languages of the subtitles which are in the output
    subtitle_languages: list[str]


class Ted2Zim:
    def __init__(
        self,
        *,
        topics: str | None,
        playlist: str | None,
        links: str | None,
        name: str,
        languages: str | None = None,
        subtitles_enough: bool = False,
        subtitles_setting: str = MATCHING,
        video_format: str = "webm",
        low_quality: bool = False,
        quality: str | None = None,
        autoplay: bool = False,
        locale_name: str | None = None,
        title: str | None = None,
        description: str | None = None,
        long_description: str | None = None,
        creator: str = "TED",
        publisher: str = "openZIM",
        tags: str | None = None,
        s3_url_with_credentials: str | None = None,
        use_any_optimized_version: bool = False,
        output_dir: str = "/output",
        tmp_dir: str | None = None,
        fname: str | None = None,
        no_zim: bool = False,
        keep_build_dir: bool = False,
        debug: bool = False,
        threads: int = 1,
        disable_metadata_checks: bool = False,
        language_threshold: float = 0.5,
        stats_filename: str | None = None,
    ):
        # what to scrape
        self.topics = [] if not topics else topics.split(",")
        self.playlist = playlist
        self.links = [] if not links else [link.strip() for link in links.split(",")]
        self.mode = (
            MODE_LINKS if self.links else MODE_PLAYLIST if playlist else MODE_TOPICS
        )
        self.playlist_info: schemas.PlaylistInfo | None = None

        # languages
        requested_languages = (
            [] if not languages else [lang.strip() for lang in languages.split(",")]
        )
        # an unknown language is an error: ignoring it would silently turn a
        # filter into no filter at all
        self.policy = LanguagePolicy(
            languages=tedlang.to_ted_langcodes(requested_languages, strict=True),
            subtitles_enough=subtitles_enough,
            subtitles=(
                subtitles_setting
                if subtitles_setting in (ALL, MATCHING, NONE)
                else tedlang.to_ted_langcodes(
                    [lang.strip() for lang in subtitles_setting.split(",")],
                    strict=True,
                )
            ),
        )
        self.language_threshold = language_threshold

        # video encoding
        self.video_format = video_format
        if quality and low_quality and quality != LOW:
            raise ValueError("--low-quality and --quality contradict each other")
        self.quality = quality or (LOW if low_quality else HIGH)
        if not is_supported(self.video_format, self.quality):
            raise ValueError(
                f"There is no {self.quality} quality for {self.video_format} videos"
            )

        # ZIM metadata
        self.name = name
        self.fname = fname
        self.title = title
        self.description = description
        self.long_description = long_description
        self.creator = creator
        self.publisher = publisher
        self.tags = [
            *([] if tags is None else [tag.strip() for tag in tags.split(",")]),
            *MANDATORY_TAGS,
        ]
        self.disable_metadata_checks = disable_metadata_checks
        self.zim_languages: list[str] = []
        if not self.disable_metadata_checks:
            # Validate ZIM metadata early so that we do not waste time doing
            # operations for a run which will fail anyway in the end ; language is
            # not validated here since it depends on the talks found
            # (instantiating a Metadata class validates its value and raises
            # ValueError on any problem)
            TagsMetadata(self.tags)
            if self.title:
                TitleMetadata(self.title)
            if self.description:
                DescriptionMetadata(self.description)
            if self.long_description:
                LongDescriptionMetadata(self.long_description)

        # user interface
        self.autoplay = autoplay
        self.ui_locale = self._ui_locale(locale_name)

        # where things go
        self.output_dir = pathlib.Path(output_dir).expanduser().resolve()
        self.tmp_dir = tmp_dir
        # created when the run starts, see create_build_dir
        self.build_dir = pathlib.Path()
        self.work_dir = pathlib.Path()
        self.no_zim = no_zim
        self.keep_build_dir = keep_build_dir
        self.debug = debug
        self.threads = threads

        # helpers
        self.client = TedClient()
        self.api = TedApi(self.client)
        self.cache = (
            OptimizationCache(
                s3_url_with_credentials, any_version=use_any_optimized_version
            )
            if s3_url_with_credentials
            else None
        )
        self.videos = VideoFetcher(
            self.client,
            video_format=self.video_format,
            quality=self.quality,
            cache=self.cache,
        )
        self.images = ImageFetcher(self.client, cache=self.cache)
        self.progress = Progress(
            pathlib.Path(stats_filename).expanduser() if stats_filename else None
        )
        self.output: Output | None = None

        # state of the run
        self.failures: dict[str, str] = {}
        self._speaker_photos: dict[str, str] = {}
        self._speaker_photos_lock = threading.Lock()
        # talks TED has subtitles for, and those among them we got none for
        self._nb_subtitled_talks = 0
        self._nb_talks_without_subtitles = 0
        self._subtitles_lock = threading.Lock()
        self._aborted = threading.Event()

    @staticmethod
    def _ui_locale(locale_name: str | None) -> str | None:
        """Code of the interface language asked for, None to let the reader choose"""

        if not locale_name:
            return None
        details = get_language_or_none(locale_name)
        if details and details.iso_639_1:
            return details.iso_639_1
        return locale_name.replace("_", "-").lower()

    def create_build_dir(self):
        """Creates the folder the run works in"""

        if self.tmp_dir:
            pathlib.Path(self.tmp_dir).mkdir(parents=True, exist_ok=True)
        self.build_dir = pathlib.Path(tempfile.mkdtemp(dir=self.tmp_dir))
        self.work_dir = self.build_dir / "work"

    # ------------------------------------------------------------------ listing

    def list_slugs(self) -> list[str]:
        """Slugs of all talks the user asked for, without duplicates"""

        if self.mode == MODE_LINKS:
            return self._list_slugs_of_links()
        if self.mode == MODE_PLAYLIST:
            return self._list_slugs_of_playlist()
        return self._list_slugs_of_topics()

    def _list_slugs_of_links(self) -> list[str]:
        slugs = []
        for link in self.links:
            slug = slug_from_url(link)
            if slug:
                slugs.append(slug)
            else:
                logger.warning(f"Skipping invalid TED talk URL: {link}")
        if not slugs:
            raise ValueError("No valid talk URL found in the provided links")
        return list(dict.fromkeys(slugs))

    def _list_slugs_of_playlist(self) -> list[str]:
        try:
            playlist = self.api.get_playlist(str(self.playlist))
        except TedNotFoundError as exc:
            raise ValueError(f"Wrong playlist ID supplied. {exc}") from exc
        self.playlist_info = schemas.PlaylistInfo(
            id=playlist.id,
            title=playlist.title.strip(),
            description=playlist.description.strip(),
        )
        slugs = list(dict.fromkeys(video.slug for video in playlist.videos))
        if not slugs:
            raise ValueError("Wrong playlist ID supplied. No videos found")
        return slugs

    def expand_all_topics(self):
        """Replaces the "all" pseudo-topic by the list of all TED topics"""

        if self.topics != [ALL_TOPICS]:
            return
        self.topics = self.api.get_topic_names()
        logger.info(f"Expanded topic 'all' to {len(self.topics)} topics")

    def _list_slugs_of_topics(self) -> list[str]:
        self.expand_all_topics()
        slugs: dict[str, None] = {}
        found_topics = []
        self.progress.set_total(len(self.topics))
        for index, topic in enumerate(self.topics, start=1):
            # topics contain spaces, which users might have passed URL-encoded
            # as pluses
            query = topic.replace("+", " ")
            nb_before = len(slugs)
            nb_listed = 0
            for slug in self.api.search_topic(query):
                slugs[slug] = None
                nb_listed += 1
            logger.debug(
                f"Topic {index}/{len(self.topics)} {query!r}: {nb_listed} talk(s), "
                f"{len(slugs) - nb_before} new"
            )
            if nb_listed:
                found_topics.append(topic)
            else:
                logger.warning(f"No talk found for topic {query!r}")
            self.progress.advance()
        if not found_topics:
            raise ValueError("No talk found for any topic. Check topic(s) supplied.")
        self.topics = found_topics
        return list(slugs)

    def build_talks(self, slugs: Sequence[str]) -> list[Talk]:
        """Talks we keep among those listed, with their translations"""

        def build(item: tuple[str, Video | None]) -> Talk | None:
            slug, video = item
            try:
                if video is None:
                    logger.warning(f"TED has no talk {slug!r}, skipping it")
                    return None
                return self.build_talk(video)
            finally:
                self.progress.advance()

        # translations of several talks are asked for at once, in listing order
        with concurrent.futures.ThreadPoolExecutor(
            max_workers=DESCRIBING_THREADS, thread_name_prefix="describe"
        ) as executor:
            talks = list(executor.map(build, self.api.get_videos(slugs)))
        return [talk for talk in talks if talk]

    def build_talk(self, video: Video) -> Talk | None:
        audio_language = audio_language_of(video)
        translated = translated_languages_of(video)
        if not self.policy.keeps(audio_language, translated):
            logger.debug(
                f"Ignoring talk {video.slug}: audio is in {audio_language}, "
                f"translated in {len(translated)} language(s), none of them wanted"
            )
            return None

        wanted = self.policy.metadata_languages(audio_language, translated)
        # what we already have needs not be asked again
        # TED does not always say which language it answered in
        language = video.language or audio_language
        translations = {
            language: Translation(
                language=language,
                title=video.title,
                description=video.description,
            )
        }
        missing = [language for language in wanted if language not in translations]
        if missing:
            translations.update(self.api.get_translations(video.slug, missing))
        translations = {
            language: translations[language]
            for language in wanted
            if language in translations
        } or translations
        return Talk(
            video=video,
            translations=translations,
            subtitle_languages=self.policy.subtitle_languages(
                audio_language, translated
            ),
        )

    # ----------------------------------------------------------------- metadata

    def compute_metadata(self):
        """Sets title and descriptions which the user did not provide"""

        if self.mode == MODE_PLAYLIST and self.playlist_info:
            default_title = self.playlist_info.title
            default_description = self.playlist_info.description
        elif self.mode == MODE_LINKS:
            default_title = "TED Talks Selection"
            default_description = "A custom selection of TED talks"
        elif len(self.topics) > 1:
            default_title = "TED Collection"
            default_description = "A selection of TED videos from several topics"
        else:
            topic = self.topics[0].replace("+", " ").strip()
            default_title = f"{topic.capitalize()} from TED"
            default_description = f"A selection of {topic} videos from TED"
        if not self.title:
            self._check_default_title(default_title)
            self.title = default_title
        self.description, self.long_description = compute_descriptions(
            default_description=default_description,
            user_description=self.description,
            user_long_description=self.long_description,
        )

    def _check_default_title(self, title: str):
        """Fails when the title we would give the ZIM is not a valid one

        A title is not shortened on behalf of the user: what is left of it rarely
        makes a good one."""
        if self.disable_metadata_checks:
            return
        try:
            TitleMetadata(title)
        except ValueError as exc:
            origin = (
                "the title of the playlist"
                if self.mode == MODE_PLAYLIST
                else "made from the name of the topic"
            )
            raise UsageError(
                f"No title was given to the ZIM, and the default one, {origin}, "
                f"cannot be used. {exc}. Please set a title with --title"
            ) from None

    def compute_zim_languages(self, talks: Sequence[Talk]) -> list[str]:
        """ISO-639-3 codes of the languages of the ZIM, most important first

        A language scores 10 points per talk spoken in it and 1 point per talk
        subtitled in it. It is kept if at least `language_threshold` of the
        talks are spoken or subtitled in it.
        """

        audio_counts = Counter(talk.audio_language for talk in talks)
        subtitle_counts = Counter(
            language for talk in talks for language in talk.subtitle_languages
        )
        epsilon = 1e-5
        scores = {
            language: 10 * audio_counts[language] + subtitle_counts[language]
            for language in {*audio_counts, *subtitle_counts}
            if max(audio_counts[language], subtitle_counts[language]) / len(talks)
            >= self.language_threshold - epsilon
        }
        ranked = sorted(scores, key=lambda language: (-scores[language], language))

        # several TED codes can map to the same ISO639-3 code (e.g. "zh-cn" and
        # "zh-tw" both map to "chi")
        mapping = tedlang.ted_to_iso639_3_langcodes(ranked)
        zim_languages = list(
            dict.fromkeys(mapping[code] for code in ranked if mapping[code])
        )
        ignored = [code for code in ranked if not mapping[code]]
        if ignored:
            logger.warning(
                "Some languages have not been added to ZIM metadata due to missing "
                f"ISO639-3 code: {ignored}"
            )
        if not zim_languages:
            raise ValueError(
                "No language of the talks reaches --language-threshold "
                f"({self.language_threshold}), lower it"
            )
        if not self.disable_metadata_checks:
            LanguageMetadata(zim_languages)
        return zim_languages

    # ------------------------------------------------------------------- output

    def create_output(self) -> Output:
        if self.no_zim:
            return FolderOutput(self.build_dir / "zim")
        fname = (self.fname or f"{self.name.replace(' ', '-')}_{{period}}.zim").format(
            period=dt.datetime.now(tz=dt.UTC).strftime("%Y-%m")
        )
        fpath = self.output_dir / fname
        logger.info(f"Writing ZIM to {fpath}")
        return ZimOutput(
            fpath,
            name=self.name,
            title=self.title or "",
            description=self.description or "",
            long_description=self.long_description,
            languages=self.zim_languages,
            creator=self.creator,
            publisher=self.publisher,
            tags=self.tags,
            scraper=SCRAPER,
            illustration=(ZIMUI_DIR / paths.FAVICON).read_bytes(),
            disable_metadata_checks=self.disable_metadata_checks,
        )

    def add_user_interface(self, output: Output):
        """Adds the files of the user interface, as built from ui/"""

        nb_files = 0
        for fpath in sorted(ZIMUI_DIR.rglob("*")):
            if fpath.is_dir():
                continue
            path = fpath.relative_to(ZIMUI_DIR).as_posix()
            if path == MAIN_PATH:
                html = re.sub(
                    r"(<title>)(.*?)(</title>)",
                    lambda match: (
                        f"{match.group(1)}{escape(self.title or '')}{match.group(3)}"
                    ),
                    fpath.read_text(encoding="utf-8"),
                    count=1,
                    flags=re.IGNORECASE | re.DOTALL,
                )
                output.add_file(path, content=html, mimetype="text/html", is_front=True)
            else:
                output.add_file(path, fpath=fpath)
            nb_files += 1
        # what plain pages need, see plain/__init__.py
        for path, (fname, mimetype) in plain.ASSETS.items():
            output.add_file(path, fpath=plain.ASSETS_DIR / fname, mimetype=mimetype)
        logger.debug(f"Added {nb_files} user interface files")

    # -------------------------------------------------------------------- talks

    def process_talk(self, talk: Talk, output: Output) -> ProcessedTalk:
        """Fetches the files of a talk and adds them to the output

        The video comes first: a talk without video is not kept, so nothing
        should be added for it. What comes next is optional.

        Files handed to the output are not ours anymore: a ZIM reads them when
        it sees fit, long after they have been added, and deletes them itself.
        """

        work_dir = self.work_dir / talk.id
        work_dir.mkdir(parents=True, exist_ok=True)
        try:
            video_path = self.videos.fetch(talk, work_dir)
        except BaseException:
            shutil.rmtree(work_dir, ignore_errors=True)
            raise
        output.add_file(
            paths.video(talk.id, self.video_format),
            fpath=video_path,
            mimetype=f"video/{self.video_format}",
            delete_fpath=True,
        )
        return ProcessedTalk(
            talk=talk,
            has_thumbnail=self._add_thumbnail(talk, work_dir, output),
            speaker_photos=[
                self._add_speaker_photo(speaker, work_dir, output)
                for speaker in talk.video.speakers
            ],
            subtitle_languages=self._add_subtitles(talk, output),
        )

    def _add_thumbnail(
        self, talk: Talk, work_dir: pathlib.Path, output: Output
    ) -> bool:
        if not talk.image_url:
            return False
        try:
            fpath = self.images.fetch_thumbnail(
                talk.id, talk.image_url, work_dir / "thumbnail.webp"
            )
        except TedBlockedError:
            raise
        except Exception as exc:
            logger.warning(f"Could not get the picture of talk {talk.slug}: {exc}")
            return False
        output.add_file(
            paths.thumbnail(talk.id),
            fpath=fpath,
            mimetype="image/webp",
            delete_fpath=True,
        )
        return True

    def _add_speaker_photo(
        self, speaker: Speaker, work_dir: pathlib.Path, output: Output
    ) -> str | None:
        """Path of the photo of a speaker, which is added once for all their talks"""

        if not speaker.photo_url.startswith("http"):
            return None
        key = speaker_key(speaker)
        if not key:
            return None
        # one photo at a time: they are small, and the same speaker might be
        # asked for by several threads at once
        with self._speaker_photos_lock:
            if key in self._speaker_photos:
                return self._speaker_photos[key]
            path = paths.speaker_photo(key)
            try:
                fpath = self.images.fetch_speaker_photo(
                    key, speaker.photo_url, work_dir / f"speaker-{key}.webp"
                )
            except TedBlockedError:
                raise
            except Exception as exc:
                # not remembered: the next talk of this speaker tries again
                logger.warning(f"Could not get the photo of {speaker.name}: {exc}")
                return None
            output.add_file(path, fpath=fpath, mimetype="image/webp", delete_fpath=True)
            self._speaker_photos[key] = path
            return path

    def _add_subtitles(self, talk: Talk, output: Output) -> list[str]:
        if not talk.subtitle_languages:
            return []
        try:
            documents = fetch_subtitles(
                self.api, talk.id, talk.hls_metadata_url, talk.subtitle_languages
            )
        except TedBlockedError:
            raise
        except Exception as exc:
            logger.warning(f"Could not get the subtitles of talk {talk.slug}: {exc}")
            documents = {}
        with self._subtitles_lock:
            self._nb_subtitled_talks += 1
            if not documents:
                self._nb_talks_without_subtitles += 1
        for language, document in documents.items():
            output.add_file(
                paths.subtitle(talk.id, language),
                content=document,
                mimetype="text/vtt",
            )
        return list(documents)

    def check_subtitles(self):
        """Fails when subtitles are missing to the point that TED must have changed

        A talk does without its subtitles when they cannot be had. All talks
        doing without is another matter: a ZIM nobody would notice is broken.
        """

        expected = self._nb_subtitled_talks
        missing = self._nb_talks_without_subtitles
        if not missing:
            return
        logger.warning(
            f"{missing} talk(s) out of the {expected} TED has subtitles for are "
            "without any in the ZIM"
        )
        if expected >= MIN_TALKS_TO_JUDGE_SUBTITLES and missing == expected:
            raise RuntimeError(
                f"No subtitles could be had for any of the {expected} talks TED "
                "has some for: TED probably changed the way it gives them. "
                "Aborting ZIM creation; use --subtitles none to do without"
            )

    def process_talks(
        self, talks: Sequence[Talk], output: Output
    ) -> list[ProcessedTalk]:
        """Processes all talks, several at a time, and returns those which made it

        A talk which fails, for whatever reason, is reported and left out. The
        run is aborted when TED blocks us, which is either what the client tells
        or what many talks failing in a row means.
        """

        processed: list[ProcessedTalk] = []
        nb_consecutive_failures = 0

        def run(talk: Talk) -> ProcessedTalk | None:
            if self._aborted.is_set():
                return None
            return self.process_talk(talk, output)

        with concurrent.futures.ThreadPoolExecutor(
            max_workers=self.threads, thread_name_prefix="talk"
        ) as executor:
            futures = {executor.submit(run, talk): talk for talk in talks}
            try:
                for future in concurrent.futures.as_completed(futures):
                    talk = futures[future]
                    try:
                        result = future.result()
                    except TedBlockedError:
                        raise
                    except Exception as exc:
                        self.failures[talk.slug] = str(exc)
                        logger.error(f"Talk {talk.slug} failed: {exc}")
                        logger.debug("Details of the failure", exc_info=exc)
                        nb_consecutive_failures += 1
                        if nb_consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                            raise TedBlockedError(
                                f"{nb_consecutive_failures} talks failed in a row, "
                                f"the last one with: {exc}. TED is most probably "
                                "refusing to serve us: try again later."
                            ) from exc
                    else:
                        if result:
                            processed.append(result)
                            nb_consecutive_failures = 0
                    self.progress.advance()
            except BaseException:
                # do not start talks which are still waiting for a thread
                self._aborted.set()
                for future in futures:
                    future.cancel()
                raise

        # back in the order talks were listed
        order = {talk.slug: index for index, talk in enumerate(talks)}
        processed.sort(key=lambda item: order[item.talk.slug])
        return processed

    # ----------------------------------------------------------------- listings

    def add_listings(self, processed: Sequence[ProcessedTalk], output: Output):
        """Adds the JSON files describing the talks which are in the output"""

        # most recently published first, talks without a date last
        ordered = sorted(
            processed,
            key=lambda item: (
                item.talk.video.published_at or dt.datetime.min.replace(tzinfo=dt.UTC)
            ),
            reverse=True,
        )
        previews = [
            schemas.TalkPreview(
                id=item.talk.id,
                rank=rank,
                slug=item.talk.slug,
                title=item.talk.title,
                speaker=item.talk.speaker,
                duration=item.talk.video.duration or 0,
                published_at=_iso_date(item.talk.video.published_at),
                views=item.talk.video.viewed_count,
                audio_language=item.talk.audio_language,
                languages=list(item.talk.translations),
                topics=[topic.slug for topic in item.talk.video.topics],
            )
            for rank, item in enumerate(ordered)
        ]

        zim_title = self.title or ""
        with_thumbnail = {item.talk.id for item in ordered if item.has_thumbnail}

        # lists of talks, in pages
        self._add_list(paths.ALL_NEWEST, previews, output)
        list_pages = listings.paginate(previews)
        for page, page_talks in enumerate(list_pages):
            output.add_page(
                paths.plain_list(page),
                title=zim_title,
                html=plain.render_list(
                    zim_title=zim_title,
                    description=self.description or "",
                    talks=page_talks,
                    with_thumbnail=with_thumbnail,
                    page=page,
                    nb_pages=len(list_pages),
                    nb_talks=len(previews),
                ),
            )
        self._add_list(paths.ALL_POPULAR, listings.by_popularity(previews), output)
        topics: dict[str, schemas.TopicInfo] = {}
        talks_of_topics: dict[str, list[schemas.TalkPreview]] = {}
        for item, preview in zip(ordered, previews, strict=True):
            for topic in item.talk.video.topics:
                if topic.slug not in topics:
                    topics[topic.slug] = schemas.TopicInfo(
                        slug=topic.slug, name=topic.name, talks_count=0
                    )
                    talks_of_topics[topic.slug] = []
                # a talk listing a topic twice is listed once
                if preview not in talks_of_topics[topic.slug][-1:]:
                    topics[topic.slug].talks_count += 1
                    talks_of_topics[topic.slug].append(preview)
        # how many talks topics have in each language: lists of topics follow
        # the language talks are listed in
        topic_counts: dict[str, dict[str, int]] = {}
        for slug, talks in talks_of_topics.items():
            self._add_list(paths.topic_list(slug), talks, output)
            for preview in talks:
                for language in preview.languages:
                    counts = topic_counts.setdefault(language, {})
                    counts[slug] = counts.get(slug, 0) + 1
        for language, counts in topic_counts.items():
            output.add_file(
                paths.topic_counts(language),
                content=schemas.TopicCounts(language=language, counts=counts).to_json(),
                mimetype="application/json",
            )

        # speakers: who they are, and the list of their talks
        speakers: dict[str, schemas.SpeakerPage] = {}
        talks_of_speakers: dict[str, list[schemas.TalkPreview]] = {}
        for item, preview in zip(ordered, previews, strict=True):
            for info in self._speakers_info(item):
                if not info.slug:
                    continue
                known = speakers.get(info.slug)
                if known is None:
                    # talks come most recent first: so does what is said of speakers
                    known = speakers[info.slug] = schemas.SpeakerPage(
                        **info.model_dump(), talks_count=0
                    )
                    talks_of_speakers[info.slug] = []
                # a photo which could not be had for a talk may be there for another
                known.photo_path = known.photo_path or info.photo_path
                if preview not in talks_of_speakers[info.slug][-1:]:
                    known.talks_count += 1
                    talks_of_speakers[info.slug].append(preview)
        for key, speaker in speakers.items():
            self._add_list(paths.speaker_list(key), talks_of_speakers[key], output)
            output.add_file(
                paths.speaker(key),
                content=speaker.to_json(),
                mimetype="application/json",
            )
            # what the search of readers finds for the speaker
            output.add_page(
                paths.plain_speaker(key),
                title=speaker.name,
                html=plain.render_speaker(
                    zim_title=zim_title,
                    speaker=speaker,
                    talks=talks_of_speakers[key],
                    with_thumbnail=with_thumbnail,
                ),
                search_content="\n".join(
                    part for part in (speaker.description, speaker.bio) if part
                ),
            )

        # titles in each language, by page of the list of all talks
        language_details: dict[str, schemas.LanguageInfo] = {}
        nb_pages = len(list_pages)
        titles: dict[str, list[dict[str, str]]] = {}
        for item, preview in zip(ordered, previews, strict=True):
            talk = item.talk
            for language, translation in talk.translations.items():
                if language not in language_details:
                    language_details[language] = self._language_info(talk, language)
                    titles[language] = [{} for _ in range(nb_pages)]
                language_details[language].talks_count += 1
                # the title lists of talks already show is not said again: for
                # most talks, this is the whole of English
                if translation.title != talk.title:
                    page = preview.rank // listings.PAGE_SIZE
                    titles[language][page][talk.id] = translation.title
        for language, pages in titles.items():
            for page, page_titles in enumerate(pages):
                output.add_file(
                    paths.titles_page(language, page),
                    content=schemas.TitlesPage(
                        language=language, titles=page_titles
                    ).to_json(),
                    mimetype="application/json",
                )

        # talks themselves, each with what to watch next
        suggester = listings.Suggester(previews)
        for item, preview in zip(ordered, previews, strict=True):
            talk = item.talk
            suggested = suggester.suggest(
                preview, [related.slug for related in talk.video.related_videos]
            )
            detail = self._talk_detail(item, suggested)
            output.add_file(
                paths.talk(talk.slug),
                content=detail.to_json(),
                mimetype="application/json",
            )
            # what the search of readers finds for the talk
            output.add_page(
                paths.plain_talk(talk.slug),
                title=talk.title,
                html=plain.render_talk(
                    zim_title=zim_title,
                    talk=detail,
                    video_type=f"video/{self.video_format}",
                    with_thumbnail=with_thumbnail,
                ),
                search_content="\n".join(
                    part
                    for part in (
                        talk.speaker,
                        talk.translations[talk.default_language].description,
                    )
                    if part
                ),
            )

        output.add_file(
            paths.TOPICS,
            content=schemas.Topics(
                topics=sorted(
                    topics.values(), key=lambda topic: (-topic.talks_count, topic.name)
                )
            ).to_json(),
            mimetype="application/json",
        )
        output.add_file(
            paths.CONFIG,
            content=schemas.Config(
                title=self.title or "",
                description=self.description or "",
                mode=self.mode,  # pyright: ignore[reportArgumentType]
                playlist=self.playlist_info,
                talks_count=len(previews),
                page_size=listings.PAGE_SIZE,
                languages=sorted(
                    language_details.values(),
                    key=lambda language: (-language.talks_count, language.code),
                ),
                ui_locale=self.ui_locale,
                autoplay=self.autoplay,
                video_format=self.video_format,  # pyright: ignore[reportArgumentType]
                scraper=SCRAPER,
                date=dt.datetime.now(tz=dt.UTC).date().isoformat(),
            ).to_json(),
            mimetype="application/json",
        )

    @staticmethod
    def _speakers_info(item: ProcessedTalk) -> list[schemas.SpeakerInfo]:
        return [
            schemas.SpeakerInfo(
                slug=speaker_key(speaker),
                name=speaker.name,
                description=speaker.description,
                bio=speaker.who_they_are,
                photo_path=photo_path,
            )
            for speaker, photo_path in zip(
                item.talk.video.speakers, item.speaker_photos, strict=True
            )
        ]

    @staticmethod
    def _add_list(
        list_path: str, talks: Sequence[schemas.TalkPreview], output: Output
    ) -> None:
        """Adds the pages of a list of talks"""

        for page, page_talks in enumerate(listings.paginate(talks)):
            output.add_file(
                paths.list_page(list_path, page),
                content=schemas.TalksPage(talks=page_talks).to_json(),
                mimetype="application/json",
            )

    @staticmethod
    def _language_info(
        talk: Talk, language: str, known_languages: dict | None = None
    ) -> schemas.LanguageInfo:
        """Details of a language, from TED if it has them, else from ISO tables

        known_languages: `talk.languages`, when the caller already has it
        """

        known = (known_languages or talk.languages).get(language)
        if known and known.language_name:
            return schemas.LanguageInfo(
                code=language,
                name=known.language_name,
                endonym=known.endonym,
                rtl=known.is_rtl,
                talks_count=0,
            )
        details = get_language_or_none(language)
        return schemas.LanguageInfo(
            code=language,
            name=(details.english if details else None) or language,
            endonym=(details.native if details else None) or "",
            rtl=False,
            talks_count=0,
        )

    def _talk_detail(
        self, item: ProcessedTalk, suggested: list[schemas.TalkPreview]
    ) -> schemas.TalkDetail:
        talk = item.talk
        video = talk.video
        known_languages = talk.languages
        subtitles = []
        for language in item.subtitle_languages:
            info = self._language_info(talk, language, known_languages)
            subtitles.append(
                schemas.SubtitleInfo(
                    code=language,
                    name=info.endonym or info.name,
                    rtl=info.rtl,
                    path=paths.subtitle(talk.id, language),
                )
            )
        return schemas.TalkDetail(
            id=talk.id,
            slug=talk.slug,
            speaker=talk.speaker,
            speakers=self._speakers_info(item),
            duration=video.duration or 0,
            recorded_on=video.recorded_on.isoformat() if video.recorded_on else "",
            published_at=_iso_date(video.published_at),
            event=video.video_context,
            views=video.viewed_count,
            audio_language=talk.audio_language,
            default_language=talk.default_language,
            translations={
                language: schemas.TalkTranslation(
                    title=translation.title, description=translation.description
                )
                for language, translation in talk.translations.items()
            },
            topics=[
                schemas.TopicRef(slug=topic.slug, name=topic.name)
                for topic in video.topics
            ],
            subtitles=subtitles,
            suggested=suggested,
            video_path=paths.video(talk.id, self.video_format),
            thumbnail_path=paths.thumbnail(talk.id) if item.has_thumbnail else None,
        )

    # ---------------------------------------------------------------------- run

    def run(self):
        subtitles = self.policy.subtitles
        logger.info(
            f"Starting scraper with:\n"
            f"  langs: {', '.join(self.policy.languages) or 'all'}\n"
            f"  subtitles: {subtitles if isinstance(subtitles, str) else ', '.join(subtitles)}\n"  # noqa: E501
            f"  video format: {self.video_format}, {self.quality} quality"
        )
        if not (ZIMUI_DIR / MAIN_PATH).is_file():
            raise OSError(
                f"User interface is missing from {ZIMUI_DIR}: build it first "
                "(`npm run build` in ui/)"
            )
        if self.cache and not self.cache.check_credentials():
            raise ValueError("Unable to connect to Optimization Cache. Check its URL.")

        # nothing is left on disk by the checks above failing
        self.create_build_dir()
        success = False
        try:
            self.progress.start_phase("Listing talks", 1, share=LISTING_SHARE)
            slugs = self.list_slugs()
            # before the details of talks are fetched: it fails on a default title
            # which cannot be used, and talks are not needed to tell
            self.compute_metadata()
            logger.info(f"{len(slugs)} talk(s) listed, fetching their details")
            self.progress.start_phase(
                "Describing talks", len(slugs), share=DESCRIBING_SHARE
            )
            talks = self.build_talks(slugs)
            if not talks:
                if self.policy.languages:
                    raise ValueError(
                        "No talk found in the language(s) requested. Check what was "
                        "supplied to --languages, and consider --subtitles-enough"
                    )
                raise ValueError("None of the talks listed could be found on TED")
            logger.info(f"{len(talks)} talk(s) to add to the ZIM")

            self.zim_languages = self.compute_zim_languages(talks)

            self.output = output = self.create_output()
            self.add_user_interface(output)

            self.progress.start_phase(
                "Fetching talks", len(talks), share=FETCHING_SHARE
            )
            processed = self.process_talks(talks, output)
            logger.info(
                f"{len(processed)} talk(s) fetched, {len(self.failures)} failed, "
                f"using {self.client.nb_requests} requests to TED"
            )
            if self.failures:
                logger.warning(
                    "Talks which failed and are not in the ZIM:\n"
                    + "\n".join(
                        f"  {slug}: {reason}" for slug, reason in self.failures.items()
                    )
                )
            if not processed:
                raise RuntimeError("No talk could be fetched, aborting ZIM creation")
            self.check_subtitles()

            self.add_listings(processed, output)
            success = True
        finally:
            if self.output:
                self.output.finish(success=success)
            # the output is done with our files, whatever it was: they can go
            if self.keep_build_dir:
                logger.info(f"Temporary files are kept in {self.build_dir}")
            elif self.no_zim and success:
                shutil.rmtree(self.work_dir, ignore_errors=True)
            else:
                logger.debug("Removing temp folder")
                shutil.rmtree(self.build_dir, ignore_errors=True)

        self.progress.finish()
        logger.info("Done Everything")


def _iso_date(moment: dt.datetime | None) -> str:
    return moment.date().isoformat() if moment else ""
