"""Talks as the scraper sees them, and which of them and of their languages we keep"""

import dataclasses
import re
from collections.abc import Sequence

from ted2zim.constants import ALL, MATCHING, NONE
from ted2zim.ted import models

# TED also lists TED-Ed and partner content hosted on YouTube
YOUTUBE_SERVICE = "youtube"

WIDE_ASPECT_RATIO = "16x9"

TALK_URL_PATTERN = re.compile(
    r"^(?:https?://)?(?:www\.)?ted\.com/talks/(?P<slug>[^/?#\s]+)", re.IGNORECASE
)


def slug_from_url(url: str) -> str | None:
    """Slug of the talk a ted.com URL is about, None if this is not a talk URL"""

    match = TALK_URL_PATTERN.match(url.strip())
    return match.group("slug") if match else None


@dataclasses.dataclass(frozen=True)
class LanguagePolicy:
    """What the user asked regarding languages

    A talk has one audio language, and is translated (title, description and
    subtitles) in a number of others.

    languages: TED codes of the wanted languages, all of them when empty
    subtitles_enough: whether being translated in a wanted language is enough
        for a talk to be kept, when its audio is in another language
    subtitles: ALL, MATCHING, NONE, or the TED codes of wanted subtitles
    """

    languages: Sequence[str] = ()
    subtitles_enough: bool = False
    subtitles: str | Sequence[str] = MATCHING

    def keeps(self, audio_language: str, translated: Sequence[str]) -> bool:
        """Whether a talk is to be kept"""

        if not self.languages or audio_language in self.languages:
            return True
        return self.subtitles_enough and any(
            language in self.languages for language in translated
        )

    def metadata_languages(
        self, audio_language: str, translated: Sequence[str]
    ) -> list[str]:
        """Languages in which the title and description of a kept talk are wanted

        The audio language comes first, then translations in TED's order.
        """

        available = list(dict.fromkeys([audio_language, *translated]))
        if not self.languages:
            return available
        return [language for language in available if language in self.languages]

    def subtitle_languages(
        self, audio_language: str, available: Sequence[str]
    ) -> list[str]:
        """Languages of the subtitles wanted for a kept talk"""

        if self.subtitles == ALL:
            return list(available)
        if self.subtitles == MATCHING:
            if not self.languages:
                return list(available)
            wanted = set(self.languages)
        elif self.subtitles == NONE:
            # a talk kept thanks to its subtitles is of no use without them
            if not self.subtitles_enough or audio_language in self.languages:
                return []
            wanted = set(self.languages)
        else:
            wanted = set(self.subtitles)
            if self.subtitles_enough:
                wanted |= set(self.languages)
        return [language for language in available if language in wanted]


@dataclasses.dataclass
class Talk:
    """A talk we keep, with everything needed to add it to the ZIM"""

    video: models.Video
    # title and description by language, for the languages we keep
    translations: dict[str, models.Translation]
    # languages of the subtitles we keep
    subtitle_languages: list[str]

    @property
    def id(self) -> str:
        return self.video.id

    @property
    def slug(self) -> str:
        return self.video.slug

    @property
    def player(self) -> models.PlayerData:
        return self.video.video_player_data or models.PlayerData()

    @property
    def audio_language(self) -> str:
        return audio_language_of(self.video)

    @property
    def default_language(self) -> str:
        """Language in which the talk is presented when none is asked for"""

        for language in ("en", self.audio_language):
            if language in self.translations:
                return language
        return next(iter(self.translations))

    @property
    def title(self) -> str:
        return self.translations[self.default_language].title

    @property
    def speaker(self) -> str:
        """Who gives the talk, as a single line"""

        return self.video.presenter_display_name.strip() or ", ".join(
            speaker.name for speaker in self.video.speakers if speaker.name
        )

    @property
    def languages(self) -> dict[str, models.Language]:
        """Details of the languages TED knows for this talk, by code"""

        return {language.language_code: language for language in self.player.languages}

    @property
    def hls_url(self) -> str | None:
        resources = self.player.resources
        return resources.hls.stream if resources and resources.hls else None

    @property
    def hls_metadata_url(self) -> str | None:
        resources = self.player.resources
        return resources.hls.metadata if resources and resources.hls else None

    @property
    def mp4_url(self) -> str | None:
        """Best MP4 file TED offers for download, if any"""

        resources = self.player.resources
        if not resources or not resources.h264:
            return None
        return max(resources.h264, key=lambda item: item.bitrate or 0).file

    @property
    def youtube_id(self) -> str | None:
        external = self.player.external
        if external and external.service.lower() == YOUTUBE_SERVICE and external.code:
            return external.code
        return None

    @property
    def image_url(self) -> str | None:
        """Picture of the talk, wide if TED has one"""

        images = self.video.primary_image_set
        for image in images:
            if image.aspect_ratio_name == WIDE_ASPECT_RATIO:
                return image.url
        if images:
            return images[0].url
        return self.player.thumb or None


def audio_language_of(video: models.Video) -> str:
    """Language spoken in a talk

    TED does not always say: the language it answered in when asked for a
    language the talk is not translated into is then the best guess.
    """

    player = video.video_player_data
    return (player.native_language if player else "") or video.language or "en"


def translated_languages_of(video: models.Video) -> list[str]:
    player = video.video_player_data
    return [language.language_code for language in player.languages] if player else []
