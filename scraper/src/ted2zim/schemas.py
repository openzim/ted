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
    # number of talks per page of a list, see TalksPage
    page_size: int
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


class TopicCounts(ZimModel):
    """topics/<language>.json: how many talks each topic has in one language

    Lists of topics follow the language talks are listed in: a topic without
    any talk in that language is not offered.
    """

    language: str
    # by slug of topic, for the topics having talks in this language: a topic
    # which is not listed has none
    counts: dict[str, int]


class TalkPreview(ZimModel):
    """What lists of talks show about a talk"""

    id: str
    # position of the talk among all talks, most recently published first: tells
    # which page of titles holds its title in a language, see TitlesPage
    rank: int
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


class TalksPage(ZimModel):
    """<list>/<page>.json: a page of a list of talks

    Lists are cut in pages of `Config.page_size` talks, numbered from 0, so
    that the interface never has to load all talks at once:

    - lists/all/newest: all talks, most recently published first
    - lists/all/popular: all talks, most viewed first
    - lists/speakers/<slug>: talks of a speaker, most recently published first
    - lists/topics/<slug>: talks of a topic, most recently published first

    The number of pages of a list follows from its number of talks
    (`Config.talks_count`, `TopicInfo.talks_count`, `SpeakerPage.talks_count`);
    a list without talk has
    one empty page.
    """

    talks: list[TalkPreview]


class TitlesPage(ZimModel):
    """titles/<language>/<page>.json: titles of talks in one language, by talk ID

    Page N holds the titles of the talks of page N of lists/all/newest, that is
    of the talks whose rank is in [N * page_size, (N + 1) * page_size). Only
    for the talks whose title in this language is not their default title: a
    talk which is not listed has its default title.
    """

    language: str
    titles: dict[str, str]


class SpeakerInfo(ZimModel):
    # what the files of the speaker are named after, see SpeakerPage; empty for
    # a speaker without a page of their own
    slug: str
    name: str
    # what they do, in a few words
    description: str
    # a paragraph about them
    bio: str
    # path in the ZIM of their picture, None if they have none
    photo_path: str | None


class SpeakerPage(SpeakerInfo):
    """speakers/<slug>.json: a speaker, as presented on the page of their talks

    Their talks are the list lists/speakers/<slug>, most recent first.
    """

    talks_count: int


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
    # what to watch next: talks of the ZIM which TED relates to this one, then
    # talks sharing its topics
    suggested: list[TalkPreview]
    video_path: str
    # None when TED has no picture for the talk
    thumbnail_path: str | None
