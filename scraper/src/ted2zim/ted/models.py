"""What TED's API answers, restricted to what we use

These models are lenient on purpose: TED changes its API without notice, and a
new or missing optional field must not break a scrape.
"""

import datetime as dt
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field
from pydantic.alias_generators import to_camel


def _nodes(value: Any) -> Any:
    """Content of a GraphQL connection, `{"nodes": [...]}`, or of a nullable list"""

    if value is None:
        return []
    if isinstance(value, dict):
        return value.get("nodes") or []
    return value


def _text(value: Any) -> Any:
    return "" if value is None else value


NodeList = BeforeValidator(_nodes)
Text = Annotated[str, BeforeValidator(_text)]


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="ignore"
    )


class Language(ApiModel):
    language_code: str
    language_name: Text = ""
    endonym: Text = ""
    is_rtl: bool = False


class Topic(ApiModel):
    id: str
    name: str
    slug: str


class Speaker(ApiModel):
    slug: Text = ""
    firstname: Text = ""
    middlename: Text = ""
    lastname: Text = ""
    description: Text = ""
    who_they_are: Text = ""
    photo_url: Text = ""

    @property
    def name(self) -> str:
        return " ".join(
            part for part in (self.firstname, self.middlename, self.lastname) if part
        )


class H264File(ApiModel):
    bitrate: int | None = None
    file: str


class HlsStream(ApiModel):
    stream: str | None = None
    metadata: str | None = None


class Resources(ApiModel):
    h264: Annotated[list[H264File], NodeList] = Field(default_factory=list)
    hls: HlsStream | None = None


class External(ApiModel):
    service: Text = ""
    code: Text = ""


class PlayerData(ApiModel):
    native_language: Text = ""
    thumb: Text = ""
    languages: Annotated[list[Language], NodeList] = Field(default_factory=list)
    external: External | None = None
    resources: Resources | None = None


class RelatedVideo(ApiModel):
    slug: str


class Image(ApiModel):
    url: str
    aspect_ratio_name: Text = ""


class Video(ApiModel):
    """A talk, in one language"""

    id: str
    slug: str
    title: Text = ""
    description: Text = ""
    duration: int | None = None
    language: Text = ""
    recorded_on: dt.date | None = None
    published_at: dt.datetime | None = None
    presenter_display_name: Text = ""
    video_context: Text = ""
    viewed_count: int | None = None
    topics: Annotated[list[Topic], NodeList] = Field(default_factory=list)
    speakers: Annotated[list[Speaker], NodeList] = Field(default_factory=list)
    related_videos: Annotated[list[RelatedVideo], NodeList] = Field(
        default_factory=list
    )
    primary_image_set: Annotated[list[Image], NodeList] = Field(default_factory=list)
    video_player_data: PlayerData | None = None


class Translation(ApiModel):
    """Title and description of a talk in one language"""

    language: str
    title: Text = ""
    description: Text = ""


class Cue(ApiModel):
    """A line of the transcript of a talk"""

    text: Text = ""
    # milliseconds from the start of the talk
    time: int
    end_time: int | None = None


class Playlist(ApiModel):
    id: str
    slug: Text = ""
    title: Text = ""
    description: Text = ""
    videos: Annotated[list[RelatedVideo], NodeList] = Field(default_factory=list)


class TopicCount(ApiModel):
    value: str
    count: int = 0


class HlsSubtitle(ApiModel):
    code: str
    name: Text = ""
    webvtt: str


class HlsDomain(ApiModel):
    duration: float = 0.0
    primary_domain: bool = False


class HlsMetadata(ApiModel):
    """Side-car of an HLS stream: its parts and its subtitles

    The stream is made of parts ("domains"): TED's intro, then the talk, which
    is the primary one. Subtitles are WebVTT files timed on the stream as a
    whole, intro included.
    """

    domains: Annotated[list[HlsDomain], NodeList] = Field(default_factory=list)
    subtitles: Annotated[list[HlsSubtitle], NodeList] = Field(default_factory=list)

    @property
    def talk_offset(self) -> int:
        """Milliseconds of video before the talk itself starts"""

        offset = 0.0
        for domain in self.domains:
            if domain.primary_domain:
                break
            offset += domain.duration
        return int(offset * 1000)
