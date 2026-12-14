import io

import pytest
from PIL import Image

from ted2zim.media.images import SPEAKER_PHOTO_SIZE, THUMBNAIL_SIZE, ImageFetcher
from ted2zim.ted.client import TedNotFoundError


class FakeClient:
    """Stands for TedClient: serves a picture, or fails"""

    def __init__(self, size=(1200, 900), *, fails=False):
        self.size = size
        self.fails = fails
        self.downloads = []

    def download(self, url, fpath):
        self.downloads.append(url)
        if self.fails:
            raise TedNotFoundError(f"{url} is not available")
        picture = io.BytesIO()
        Image.new("RGB", self.size, (200, 30, 30)).save(picture, format="JPEG")
        fpath.write_bytes(picture.getvalue())


class FakeCache:
    def __init__(self, *, hit=False):
        self.hit = hit
        self.downloads = []
        self.uploads = []

    def download(self, key, fpath, version):  # noqa: ARG002
        self.downloads.append(key)
        if self.hit:
            fpath.write_bytes(b"cached")
        return self.hit

    def upload(self, key, fpath, version):  # noqa: ARG002
        self.uploads.append(key)
        return True


def make_fetcher(client=None, cache=None) -> ImageFetcher:
    return ImageFetcher(
        client or FakeClient(),  # pyright: ignore[reportArgumentType]
        cache=cache,  # pyright: ignore[reportArgumentType]
    )


def test_thumbnail_is_a_wide_webp(tmp_path):
    cache = FakeCache()
    path = make_fetcher(cache=cache).fetch_thumbnail(
        "42", "https://example.com/picture.jpg", tmp_path / "videos" / "thumbnail.webp"
    )
    with Image.open(path) as image:
        assert image.format == "WEBP"
        # a 4:3 picture is cropped, not squeezed
        assert image.size == THUMBNAIL_SIZE
    assert cache.downloads == cache.uploads == ["thumbnail/640x360/42"]
    # the downloaded picture is not left behind
    assert [item.name for item in path.parent.iterdir()] == ["thumbnail.webp"]


def test_speaker_photo_is_a_small_square(tmp_path):
    cache = FakeCache()
    path = make_fetcher(FakeClient((254, 191)), cache).fetch_speaker_photo(
        "jane_doe", "https://example.com/jane.jpg", tmp_path / "jane.webp"
    )
    with Image.open(path) as image:
        assert image.format == "WEBP"
        assert image.size == SPEAKER_PHOTO_SIZE
    assert cache.uploads == ["speaker/192x192/jane_doe"]


def test_picture_from_cache_is_not_downloaded(tmp_path):
    client = FakeClient()
    cache = FakeCache(hit=True)
    path = make_fetcher(client, cache).fetch_thumbnail(
        "42", "https://example.com/picture.jpg", tmp_path / "thumbnail.webp"
    )
    assert path.read_bytes() == b"cached"
    assert client.downloads == []
    assert cache.uploads == []


def test_failed_download_leaves_nothing(tmp_path):
    cache = FakeCache()
    with pytest.raises(TedNotFoundError):
        make_fetcher(FakeClient(fails=True), cache).fetch_thumbnail(
            "42", "https://example.com/picture.jpg", tmp_path / "thumbnail.webp"
        )
    assert list(tmp_path.iterdir()) == []
    assert cache.uploads == []
