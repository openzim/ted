"""JSON files of the ZIM: the contract between the scraper and the user interface

Their TypeScript counterparts are in ui/src/types. Paths of all files are
computed in paths.py, and in ui/src/utils/paths.ts on the other side.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ZimModel(BaseModel):
    """Serialized with camelCase keys, as is customary in JSON"""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

    def to_json(self) -> str:
        return self.model_dump_json(by_alias=True)


class LanguageInfo(ZimModel):
    """A language some talks have their title and description in"""

    # TED code, e.g. "en" or "pt-br"
    code: str
    # name of the language in English
    name: str
    # name of the language in the language itself, empty if unknown
    endonym: str
    rtl: bool
    talks_count: int


class PlaylistInfo(ZimModel):
    id: str
    title: str
    description: str


class Config(ZimModel):
    """config.json: what the user interface needs to start"""

    title: str
    description: str
    # what the ZIM was built from
    mode: Literal["topics", "playlist", "links"]
    # set when mode is "playlist"
    playlist: PlaylistInfo | None
    talks_count: int
    # languages of the talks, most used first
    languages: list[LanguageInfo]
    # interface language forced when building the ZIM, None to follow the reader's
    ui_locale: str | None
    autoplay: bool
    video_format: Literal["webm", "mp4"]
    scraper: str
    # ISO date the ZIM was built on
    date: str


class TopicInfo(ZimModel):
    slug: str
    name: str
    talks_count: int


class Topics(ZimModel):
    """topics.json: topics of the talks of the ZIM, most used first"""

    topics: list[TopicInfo]


class TalkPreview(ZimModel):
    """What lists of talks show about a talk"""

    id: str
    slug: str
    # in the talk's default language: English if translated to, audio language else
    title: str
    speaker: str
    # seconds
    duration: int
    # ISO date, empty if unknown
    published_at: str
    views: int | None
    audio_language: str
    # codes of the languages the talk is available in, see titles/<code>.json
    languages: list[str]
    # slugs of the topics
    topics: list[str]


class Talks(ZimModel):
    """talks.json: all talks of the ZIM, most recently published first"""

    talks: list[TalkPreview]


class Titles(ZimModel):
    """titles/<language>.json: titles of talks in one language, by talk ID

    Only for the talks whose title in this language is not the one of
    talks.json: a talk which is not listed has its default title.
    """

    language: str
    titles: dict[str, str]


class SpeakerInfo(ZimModel):
    name: str
    # what they do, in a few words
    description: str
    # a paragraph about them
    bio: str
    # path in the ZIM of their picture, None if they have none
    photo_path: str | None


class SubtitleInfo(ZimModel):
    code: str
    # name to show for the language
    name: str
    rtl: bool
    # path in the ZIM of the WebVTT file
    path: str


class TopicRef(ZimModel):
    slug: str
    name: str


class TalkTranslation(ZimModel):
    title: str
    description: str


class TalkDetail(ZimModel):
    """talks/<slug>.json: all there is to know about a talk"""

    id: str
    slug: str
    speaker: str
    speakers: list[SpeakerInfo]
    # seconds
    duration: int
    # ISO dates, empty if unknown
    recorded_on: str
    published_at: str
    # where the talk was given, e.g. "TED2006"
    event: str
    views: int | None
    audio_language: str
    # language to present the talk in when the reader has no preference
    default_language: str
    # by language code
    translations: dict[str, TalkTranslation]
    topics: list[TopicRef]
    subtitles: list[SubtitleInfo]
    # slugs of related talks which are in the ZIM
    related: list[str]
    video_path: str
    # None when TED has no picture for the talk
    thumbnail_path: str | None
