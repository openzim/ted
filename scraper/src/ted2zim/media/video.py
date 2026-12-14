"""Download of a talk's video and its encoding for the ZIM"""

import pathlib
import shutil
from typing import Any

import yt_dlp
from zimscraperlib.video.encoding import reencode
from zimscraperlib.video.presets import (
    VideoMp4High,
    VideoMp4Low,
    VideoWebmHigh,
    VideoWebmLow,
    VideoWebmMedium,
)
from zimscraperlib.video.probing import get_media_info

from ted2zim.constants import get_logger
from ted2zim.media.cache import OptimizationCache
from ted2zim.talks import Talk
from ted2zim.ted.client import TedBlockedError, TedClient, TedError

logger = get_logger()

LOW = "low"
MEDIUM = "medium"
HIGH = "high"

PRESETS = {
    ("webm", LOW): VideoWebmLow,
    ("webm", MEDIUM): VideoWebmMedium,
    ("webm", HIGH): VideoWebmHigh,
    ("mp4", LOW): VideoMp4Low,
    ("mp4", HIGH): VideoMp4High,
}

# Height of the rendition we fetch. This is what TED used to offer for
# download, and is plenty for what the presets make of it.
SOURCE_MAX_HEIGHT = 480

# A downloaded video shorter than this share of the announced duration of the
# talk is considered truncated
MIN_DURATION_RATIO = 0.9

# what yt-dlp leaves next to a download it has not completed
PARTIAL_SUFFIXES = (".part", ".ytdl")


class VideoError(Exception):
    """The video of a talk could not be made available"""


class _YtDlpLogger:
    """Sends what yt-dlp has to say to our debug log, it is very talkative"""

    def debug(self, message: str):
        logger.debug(f"yt-dlp: {message}")

    info = debug
    warning = debug
    error = debug


def is_supported(video_format: str, quality: str) -> bool:
    return (video_format, quality) in PRESETS


class VideoFetcher:
    """Produces the video of a talk, in the wanted format and quality

    Videos are always re-encoded, so that all talks of a ZIM look and weigh alike
    whatever TED has for them. Encoded videos are reused from the optimization
    cache when there is one.
    """

    def __init__(
        self,
        client: TedClient,
        *,
        video_format: str,
        quality: str,
        cache: OptimizationCache | None = None,
    ):
        self.client = client
        self.video_format = video_format
        self.quality = quality
        self.cache = cache
        self.preset = PRESETS[(video_format, quality)]()

    def cache_key(self, talk: Talk) -> str:
        return f"{self.video_format}/{self.quality}/{talk.id}"

    def fetch(self, talk: Talk, work_dir: pathlib.Path) -> pathlib.Path:
        """Path of the encoded video of a talk, created in work_dir"""

        dst_path = work_dir / f"video.{self.video_format}"
        key = self.cache_key(talk)
        if self.cache and self.cache.download(key, dst_path, self.preset.VERSION):
            return dst_path

        src_path = self.download_source(talk, work_dir)
        self.check_duration(talk, src_path)
        logger.debug(f"Encoding video of talk {talk.id}")
        # ffmpeg works next to us rather than in the system temporary folder,
        # which may be small
        encoding_dir = work_dir / "encoding"
        encoding_dir.mkdir(exist_ok=True)
        try:
            success, process = reencode(
                src_path,
                dst_path,
                self.preset.to_ffmpeg_args(),
                delete_src=True,
                failsafe=True,
                existing_tmp_path=encoding_dir,
            )
        finally:
            shutil.rmtree(encoding_dir, ignore_errors=True)
        if not success:
            dst_path.unlink(missing_ok=True)
            output = process.stdout[-2000:] if process and process.stdout else ""
            raise VideoError(f"encoding failed: {output}")
        if self.cache:
            self.cache.upload(key, dst_path, self.preset.VERSION)
        return dst_path

    @staticmethod
    def check_duration(talk: Talk, src_path: pathlib.Path) -> None:
        """Raises if a downloaded video is much shorter than the talk is

        A truncated video would otherwise be encoded, then stored in the
        optimization cache for all later runs to reuse.
        """

        expected = talk.video.duration
        if not expected:
            return
        try:
            actual = float(get_media_info(src_path)["duration"])
        except Exception as exc:
            raise VideoError(f"downloaded video cannot be read: {exc}") from exc
        if actual < expected * MIN_DURATION_RATIO:
            raise VideoError(
                f"downloaded video lasts {actual:.0f}s, the talk lasts {expected}s"
            )

    def download_source(self, talk: Talk, work_dir: pathlib.Path) -> pathlib.Path:
        """Path of the video as downloaded, from the first source which works

        The HLS stream is what TED's own player uses, and the only source of
        recent talks. The MP4 file is what TED offered for download, it is gone
        for many talks. YouTube refuses most automated downloads.
        """

        failures: list[str] = []
        if talk.hls_url:
            try:
                return self._download_with_ytdlp(talk.hls_url, work_dir)
            except Exception as exc:
                failures.append(f"HLS stream: {exc}")
        if talk.mp4_url:
            src_path = work_dir / "source.mp4"
            try:
                self.client.download(talk.mp4_url, src_path)
                return src_path
            except TedBlockedError:
                raise
            except TedError as exc:
                failures.append(f"MP4 file: {exc}")
        if talk.youtube_id:
            try:
                return self._download_with_ytdlp(
                    f"https://www.youtube.com/watch?v={talk.youtube_id}", work_dir
                )
            except Exception as exc:
                failures.append(f"YouTube: {exc}")
        if not failures:
            raise VideoError("TED lists no video source")
        raise VideoError("no source could be downloaded; " + "; ".join(failures))

    def _download_with_ytdlp(self, url: str, work_dir: pathlib.Path) -> pathlib.Path:
        height = SOURCE_MAX_HEIGHT
        options: dict[str, Any] = {
            # best rendition not taller than what we need, whatever there is else
            "format": (f"bv*[height<={height}]+ba/b[height<={height}]/bv*+ba/b"),
            "format_sort": ["res", "br"],
            "merge_output_format": "mp4",
            "outtmpl": str(work_dir / "source.%(ext)s"),
            "retries": 5,
            "fragment_retries": 10,
            # a video with holes is not a video we want
            "skip_unavailable_fragments": False,
            "concurrent_fragment_downloads": 4,
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "logger": _YtDlpLogger(),
        }
        for leftover in work_dir.glob("source.*"):
            leftover.unlink()
        with yt_dlp.YoutubeDL(options) as ydl:  # pyright: ignore[reportArgumentType]
            ydl.download([url])
        candidates = sorted(
            (
                path
                for path in work_dir.glob("source.*")
                if not any(suffix in path.suffixes for suffix in PARTIAL_SUFFIXES)
            ),
            # the merged file, should yt-dlp have left its parts behind
            key=lambda path: (path.suffix != ".mp4", path.name),
        )
        if not candidates:
            raise VideoError("download produced no file")
        return candidates[0]
