import pathlib
import subprocess
from typing import ClassVar

import pytest
from conftest import make_video
from zimscraperlib.video.presets import VideoMp4High, VideoWebmLow, VideoWebmMedium

from ted2zim.media import video as video_module
from ted2zim.media.video import VideoError, VideoFetcher, is_supported
from ted2zim.talks import Talk
from ted2zim.ted.client import TedNotFoundError


def make_talk(*args, **kwargs) -> Talk:
    return Talk(
        video=make_video(*args, **kwargs), translations={}, subtitle_languages=[]
    )


class FakeClient:
    def __init__(self, *, fails=False):
        self.fails = fails
        self.downloads = []

    def download(self, url, fpath):
        self.downloads.append(url)
        if self.fails:
            raise TedNotFoundError(f"{url} is not available")
        fpath.write_bytes(b"mp4")


class FakeCache:
    def __init__(self, *, hit=False):
        self.hit = hit
        self.downloads = []
        self.uploads = []

    def download(self, key, fpath, version):
        self.downloads.append((key, version))
        if self.hit:
            fpath.write_bytes(b"cached")
        return self.hit

    def upload(self, key, fpath, version):  # noqa: ARG002
        self.uploads.append((key, version))
        return True


def make_fetcher(
    client=None, *, video_format="webm", quality="low", cache=None
) -> VideoFetcher:
    return VideoFetcher(
        client or FakeClient(),  # pyright: ignore[reportArgumentType]
        video_format=video_format,
        quality=quality,
        cache=cache,  # pyright: ignore[reportArgumentType]
    )


@pytest.fixture
def ytdlp(monkeypatch):
    """Replaces downloads by yt-dlp: urls it is asked, and those it fails on"""

    state = {"urls": [], "failing": set()}

    def download(self, url, work_dir):  # noqa: ARG001
        state["urls"].append(url)
        if any(marker in url for marker in state["failing"]):
            raise RuntimeError("yt-dlp failed")
        path = work_dir / "source.mp4"
        path.write_bytes(b"hls")
        return path

    monkeypatch.setattr(VideoFetcher, "_download_with_ytdlp", download)
    return state


@pytest.fixture(autouse=True)
def media_info(monkeypatch):
    """Replaces ffprobe: downloads last as long as talks do, unless told otherwise"""

    state: dict = {"duration": 600.0}

    def get_media_info(src_path):  # noqa: ARG001
        if state["duration"] is None:
            raise ValueError("not a media file")
        return {"duration": state["duration"]}

    monkeypatch.setattr(video_module, "get_media_info", get_media_info)
    return state


@pytest.fixture
def encoder(monkeypatch):
    """Replaces ffmpeg: records calls, succeeds unless told otherwise"""

    state = {"calls": [], "success": True}

    def reencode(src_path, dst_path, ffmpeg_args, **kwargs):
        state["calls"].append((src_path, dst_path, ffmpeg_args, kwargs))
        # ffmpeg is given an existing folder to work in, which it does not clean
        assert kwargs["existing_tmp_path"].is_dir()
        (kwargs["existing_tmp_path"] / f"video.tmp{dst_path.suffix}").write_bytes(b"x")
        if state["success"]:
            dst_path.write_bytes(b"encoded")
        process = subprocess.CompletedProcess([], 0 if state["success"] else 1, "oops")
        return state["success"], process

    monkeypatch.setattr(video_module, "reencode", reencode)
    return state


@pytest.mark.parametrize(
    "video_format,quality,expected",
    [
        ("webm", "low", True),
        ("webm", "medium", True),
        ("webm", "high", True),
        ("mp4", "low", True),
        ("mp4", "medium", False),
        ("mp4", "high", True),
        ("avi", "low", False),
    ],
)
def test_is_supported(video_format, quality, expected):
    assert is_supported(video_format, quality) is expected


@pytest.mark.parametrize(
    "video_format,quality,preset",
    [
        ("webm", "low", VideoWebmLow),
        ("webm", "medium", VideoWebmMedium),
        ("mp4", "high", VideoMp4High),
    ],
)
def test_preset_follows_format_and_quality(video_format, quality, preset):
    fetcher = make_fetcher(video_format=video_format, quality=quality)
    assert isinstance(fetcher.preset, preset)
    assert fetcher.cache_key(make_talk("42")) == f"{video_format}/{quality}/42"


def test_fetch_downloads_from_hls_then_encodes(tmp_path, ytdlp, encoder):
    client = FakeClient()
    cache = FakeCache()
    fetcher = make_fetcher(client, cache=cache)
    path = fetcher.fetch(make_talk("42"), tmp_path)

    assert path == tmp_path / "video.webm"
    assert path.read_bytes() == b"encoded"
    assert ytdlp["urls"] == ["https://example.com/manifest.m3u8"]
    assert client.downloads == []
    src_path, dst_path, ffmpeg_args, kwargs = encoder["calls"][0]
    assert src_path == tmp_path / "source.mp4"
    assert dst_path == path
    assert ffmpeg_args == VideoWebmLow().to_ffmpeg_args()
    assert kwargs["delete_src"] is True
    # what ffmpeg left in its working folder is gone
    assert sorted(item.name for item in tmp_path.iterdir()) == [
        "source.mp4",
        "video.webm",
    ]
    # looked up in the cache, then stored there
    assert cache.downloads == [("webm/low/42", VideoWebmLow.VERSION)]
    assert cache.uploads == [("webm/low/42", VideoWebmLow.VERSION)]


def test_fetch_from_cache_does_nothing_else(tmp_path, ytdlp, encoder):
    cache = FakeCache(hit=True)
    fetcher = make_fetcher(cache=cache)
    path = fetcher.fetch(make_talk("42"), tmp_path)
    assert path.read_bytes() == b"cached"
    assert ytdlp["urls"] == []
    assert encoder["calls"] == []
    assert cache.uploads == []


def test_even_matching_format_is_encoded(tmp_path, ytdlp, encoder):
    # TED's MP4 is not used as it is when MP4 is asked for (#160)
    fetcher = make_fetcher(video_format="mp4", quality="high")
    path = fetcher.fetch(make_talk(), tmp_path)
    assert path == tmp_path / "video.mp4"
    assert len(encoder["calls"]) == 1
    assert ytdlp["urls"]


def test_source_falls_back_on_mp4_file(tmp_path, ytdlp):
    ytdlp["failing"].add("manifest.m3u8")
    client = FakeClient()
    fetcher = make_fetcher(client)
    path = fetcher.download_source(make_talk(), tmp_path)
    assert path.read_bytes() == b"mp4"
    assert client.downloads == ["https://example.com/1200k.mp4"]
    # YouTube was not needed
    assert ytdlp["urls"] == ["https://example.com/manifest.m3u8"]


def test_source_falls_back_on_youtube_last(tmp_path, ytdlp):
    ytdlp["failing"].add("manifest.m3u8")
    fetcher = make_fetcher(FakeClient(fails=True))
    fetcher.download_source(make_talk(), tmp_path)
    assert ytdlp["urls"] == [
        "https://example.com/manifest.m3u8",
        "https://www.youtube.com/watch?v=yt123",
    ]


def test_all_sources_failing_names_them(tmp_path, ytdlp):
    ytdlp["failing"].update({"manifest.m3u8", "youtube.com"})
    fetcher = make_fetcher(FakeClient(fails=True))
    with pytest.raises(VideoError) as excinfo:
        fetcher.download_source(make_talk(), tmp_path)
    message = str(excinfo.value)
    assert "HLS stream" in message
    assert "MP4 file" in message
    assert "YouTube" in message


def test_no_source_at_all(tmp_path, ytdlp):
    fetcher = make_fetcher()
    with pytest.raises(VideoError, match="no video source"):
        fetcher.download_source(make_talk(videoPlayerData=None), tmp_path)
    assert ytdlp["urls"] == []


def test_failed_encoding_is_an_error_and_is_not_cached(tmp_path, ytdlp, encoder):
    encoder["success"] = False
    cache = FakeCache()
    fetcher = make_fetcher(cache=cache)
    with pytest.raises(VideoError, match="encoding failed: oops"):
        fetcher.fetch(make_talk(), tmp_path)
    assert cache.uploads == []
    assert not (tmp_path / "video.webm").exists()
    assert ytdlp["urls"]


def test_truncated_download_is_rejected_before_encoding(
    tmp_path, ytdlp, encoder, media_info
):
    # the talk lasts 600s
    media_info["duration"] = 300.0
    cache = FakeCache()
    fetcher = make_fetcher(cache=cache)
    with pytest.raises(VideoError, match="lasts 300s, the talk lasts 600s"):
        fetcher.fetch(make_talk(), tmp_path)
    assert ytdlp["urls"]
    assert encoder["calls"] == []
    assert cache.uploads == []


def test_download_a_bit_shorter_than_announced_is_fine(
    tmp_path, ytdlp, encoder, media_info
):
    media_info["duration"] = 560.0
    make_fetcher().fetch(make_talk(), tmp_path)
    assert ytdlp["urls"]
    assert len(encoder["calls"]) == 1


def test_unreadable_download_is_rejected(tmp_path, ytdlp, encoder, media_info):
    media_info["duration"] = None
    with pytest.raises(VideoError, match="cannot be read"):
        make_fetcher().fetch(make_talk(), tmp_path)
    assert ytdlp["urls"]
    assert encoder["calls"] == []


def test_duration_is_not_checked_when_ted_does_not_tell_it(
    tmp_path, ytdlp, encoder, media_info
):
    media_info["duration"] = 1.0
    make_fetcher().fetch(make_talk(duration=None), tmp_path)
    assert ytdlp["urls"]
    assert len(encoder["calls"]) == 1


def test_blockage_is_not_mistaken_for_a_missing_file(tmp_path, ytdlp):
    from ted2zim.ted.client import TedBlockedError  # noqa: PLC0415

    class BlockedClient(FakeClient):
        def download(self, url, fpath):  # noqa: ARG002
            raise TedBlockedError("TED keeps refusing our requests")

    ytdlp["failing"].add("manifest.m3u8")
    with pytest.raises(TedBlockedError):
        make_fetcher(BlockedClient()).download_source(make_talk(), tmp_path)
    # YouTube was not tried: the run is over
    assert ytdlp["urls"] == ["https://example.com/manifest.m3u8"]


class FakeYoutubeDL:
    """Stands for yt_dlp.YoutubeDL: writes the files it is told to"""

    instances: ClassVar[list] = []
    files: ClassVar[tuple] = ("source.mp4",)

    def __init__(self, options):
        self.options = options
        self.urls = []
        FakeYoutubeDL.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def download(self, urls):
        self.urls += urls
        folder = pathlib.Path(self.options["outtmpl"]).parent
        for name in self.files:
            (folder / name).write_bytes(b"data")


@pytest.fixture
def youtube_dl(monkeypatch):
    FakeYoutubeDL.instances = []
    FakeYoutubeDL.files = ("source.mp4",)
    monkeypatch.setattr(video_module.yt_dlp, "YoutubeDL", FakeYoutubeDL)
    return FakeYoutubeDL


def test_ytdlp_is_asked_for_a_complete_480p_video(tmp_path, youtube_dl):
    leftover = tmp_path / "source.webm"
    leftover.write_bytes(b"from a previous attempt")
    path = make_fetcher()._download_with_ytdlp("https://example.com/m.m3u8", tmp_path)

    assert path == tmp_path / "source.mp4"
    assert not leftover.exists()
    (ydl,) = youtube_dl.instances
    assert ydl.urls == ["https://example.com/m.m3u8"]
    assert "height<=480" in ydl.options["format"]
    assert ydl.options["merge_output_format"] == "mp4"
    # a video with holes must be a failure, not a success
    assert ydl.options["skip_unavailable_fragments"] is False
    assert ydl.options["quiet"] is True


def test_ytdlp_leftovers_are_not_taken_for_the_video(tmp_path, youtube_dl):
    youtube_dl.files = (
        "source.f1.mp4.part",
        "source.mp4.ytdl",
        "source.mkv",
        "source.mp4",
    )
    path = make_fetcher()._download_with_ytdlp("https://example.com/m.m3u8", tmp_path)
    assert path == tmp_path / "source.mp4"


def test_ytdlp_producing_nothing_is_an_error(tmp_path, youtube_dl):
    youtube_dl.files = ("source.mp4.part",)
    with pytest.raises(VideoError, match="produced no file"):
        make_fetcher()._download_with_ytdlp("https://example.com/m.m3u8", tmp_path)
