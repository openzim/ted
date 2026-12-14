import pytest

from ted2zim.media import cache as cache_module
from ted2zim.media.cache import OptimizationCache


class FakeStorage:
    """Stands for KiwixStorage, holding objects in memory"""

    def __init__(self, url):  # noqa: ARG002
        self.url = type("Url", (), {"netloc": "s3.example.com"})()
        self.bucket_name = "bucket"
        self.params = {"keyid": "key"}
        self.objects: dict[str, tuple[bytes, dict]] = {}
        self.credentials_ok = True
        self.failing = False

    def check_credentials(self, **kwargs):  # noqa: ARG002
        return self.credentials_ok

    def has_object(self, key, bucket_name):  # noqa: ARG002
        return key in self.objects

    def has_object_matching_meta(self, key, tag, value):
        return key in self.objects and self.objects[key][1].get(tag) == value

    def download_file(self, key, fpath):
        if self.failing:
            raise OSError("connection lost")
        fpath.write_bytes(self.objects[key][0])

    def upload_file(self, fpath, key, meta):
        if self.failing:
            raise OSError("connection lost")
        self.objects[key] = (fpath.read_bytes(), meta)


@pytest.fixture
def make_cache(monkeypatch):
    monkeypatch.setattr(cache_module, "KiwixStorage", FakeStorage)
    monkeypatch.setattr(cache_module, "get_public_ip", lambda: "203.0.113.1")

    def _make_cache(**kwargs) -> tuple[OptimizationCache, FakeStorage]:
        cache = OptimizationCache(
            "https://s3.example.com/?keyId=a&secretAccessKey=b", **kwargs
        )
        return cache, cache.storage  # pyright: ignore[reportReturnType]

    return _make_cache


def test_upload_then_download(make_cache, tmp_path):
    cache, storage = make_cache()
    source = tmp_path / "video.webm"
    source.write_bytes(b"encoded")
    assert cache.upload("webm/low/42", source, 4) is True
    assert storage.objects["webm/low/42"][1] == {"encoder_version": "v4"}

    target = tmp_path / "sub" / "video.webm"
    assert cache.download("webm/low/42", target, 4) is True
    assert target.read_bytes() == b"encoded"


def test_entry_of_another_version_is_not_reused(make_cache, tmp_path):
    cache, storage = make_cache()
    storage.objects["webm/high/42"] = (b"old", {"encoder_version": "v4"})
    target = tmp_path / "video.webm"
    assert cache.download("webm/high/42", target, 3) is False
    assert not target.exists()


def test_any_version_can_be_asked_for(make_cache, tmp_path):
    cache, storage = make_cache(any_version=True)
    storage.objects["webm/high/42"] = (b"old", {"encoder_version": "v4"})
    target = tmp_path / "video.webm"
    assert cache.download("webm/high/42", target, 3) is True
    assert cache.download("webm/high/43", target, 3) is False


def test_failures_are_not_fatal(make_cache, tmp_path):
    cache, storage = make_cache()
    source = tmp_path / "video.webm"
    source.write_bytes(b"encoded")
    storage.objects["webm/low/42"] = (b"encoded", {"encoder_version": "v4"})
    storage.failing = True
    assert cache.upload("webm/low/43", source, 4) is False
    target = tmp_path / "other.webm"
    assert cache.download("webm/low/42", target, 4) is False
    # nothing half-written is left for the caller to use
    assert not target.exists()


def test_check_credentials(make_cache):
    cache, storage = make_cache()
    assert cache.check_credentials() is True
    storage.credentials_ok = False
    assert cache.check_credentials() is False
