"""Pictures of talks and of their speakers"""

import pathlib

from zimscraperlib.image.optimization import OptimizeOptions, optimize_image
from zimscraperlib.image.presets import WebpMedium
from zimscraperlib.image.transformation import resize_image

from ted2zim.constants import get_logger
from ted2zim.media.cache import OptimizationCache
from ted2zim.ted.client import TedClient

logger = get_logger()

# Talks are shown as wide cards, and their picture is the poster of the video
THUMBNAIL_SIZE = (640, 360)

# Speakers are shown as small round portraits
SPEAKER_PHOTO_SIZE = (192, 192)


class ImageFetcher:
    """Downloads pictures and turns them into small WebP files"""

    def __init__(self, client: TedClient, cache: OptimizationCache | None = None):
        self.client = client
        self.cache = cache
        self.preset = WebpMedium()

    def fetch(
        self,
        url: str,
        dst_path: pathlib.Path,
        *,
        size: tuple[int, int],
        cache_key: str,
    ) -> pathlib.Path:
        """dst_path, once the picture at url is there, resized and optimized"""

        if self.cache and self.cache.download(cache_key, dst_path, self.preset.VERSION):
            return dst_path
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        src_path = dst_path.with_name(f"{dst_path.stem}.source")
        try:
            self.client.download(url, src_path)
            resize_image(src_path, width=size[0], height=size[1], method="cover")
            optimize_image(
                src_path,
                dst_path,
                OptimizeOptions.of(webp=self.preset.options),
            )
        finally:
            src_path.unlink(missing_ok=True)
        if self.cache:
            self.cache.upload(cache_key, dst_path, self.preset.VERSION)
        return dst_path

    def fetch_thumbnail(
        self, talk_id: str, url: str, dst_path: pathlib.Path
    ) -> pathlib.Path:
        width, height = THUMBNAIL_SIZE
        return self.fetch(
            url,
            dst_path,
            size=THUMBNAIL_SIZE,
            cache_key=f"thumbnail/{width}x{height}/{talk_id}",
        )

    def fetch_speaker_photo(
        self, speaker_key: str, url: str, dst_path: pathlib.Path
    ) -> pathlib.Path:
        width, height = SPEAKER_PHOTO_SIZE
        return self.fetch(
            url,
            dst_path,
            size=SPEAKER_PHOTO_SIZE,
            cache_key=f"speaker/{width}x{height}/{speaker_key}",
        )
