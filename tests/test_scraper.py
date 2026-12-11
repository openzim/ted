import pytest

from ted2zim import scraper as ted_scraper
from ted2zim.scraper import Ted2Zim


class TopicsHolder:
    """minimal stand-in for Ted2Zim, which needs a lot of setup to instantiate"""

    expand_all_topics = Ted2Zim.expand_all_topics

    def __init__(self, topics):
        self.topics = topics


@pytest.fixture
def all_topics(monkeypatch):
    def _all_topics(topics):
        monkeypatch.setattr(ted_scraper, "get_all_topics", lambda: topics)

    return _all_topics


def test_expand_all_topics(all_topics):
    all_topics(["activism", "history", "science"])
    holder = TopicsHolder(["all"])
    holder.expand_all_topics()
    assert holder.topics == ["activism", "history", "science"]


@pytest.mark.parametrize(
    "topics",
    [
        pytest.param(["history"], id="single_topic"),
        pytest.param(["history", "all"], id="all_among_others"),
        pytest.param(["all", "all"], id="all_twice"),
        pytest.param([], id="no_topic"),
    ],
)
def test_expand_all_topics_noop(all_topics, topics):
    # only a sole "all" is a request for all topics, otherwise it is a topic name
    all_topics(["activism", "history", "science"])
    holder = TopicsHolder(list(topics))
    holder.expand_all_topics()
    assert holder.topics == topics


class ParallelDownloadsHolder:
    """minimal stand-in for Ted2Zim parallel download phases"""

    _run_parallel_video_tasks = Ted2Zim._run_parallel_video_tasks
    download_video_files_parallel = Ted2Zim.download_video_files_parallel
    download_subtitles_parallel = Ted2Zim.download_subtitles_parallel

    def __init__(self, videos, threads=2):
        self.videos = videos
        self.threads = threads
        self.yt_downloader = None

    def download_video_files(self, video):
        if video.get("raise_error"):
            raise RuntimeError("boom video")

    def download_subtitles(self, index, video):
        video["subtitles_index"] = index
        if video.get("raise_subs"):
            raise RuntimeError("boom subtitles")


class DummyYoutubeDownloader:
    def __init__(self, threads):
        self.threads = threads
        self.shutdown_called = False

    def shutdown(self):
        self.shutdown_called = True


def test_download_video_files_parallel_marks_exceptions_failed(monkeypatch):
    created = []
    errors = []

    def fake_downloader(threads):
        inst = DummyYoutubeDownloader(threads)
        created.append(inst)
        return inst

    monkeypatch.setattr(ted_scraper, "YoutubeDownloader", fake_downloader)
    monkeypatch.setattr(ted_scraper.logger, "error", errors.append)
    videos = [
        {"id": 1, "raise_error": True},
        {"id": 2},
        {"id": 3, "failed": True, "raise_error": True},
    ]
    holder = ParallelDownloadsHolder(videos)

    holder.download_video_files_parallel()

    assert videos[0].get("failed") is True
    assert "failed" not in videos[1]
    assert videos[2]["failed"] is True
    assert len(created) == 1
    assert created[0].shutdown_called is True
    assert any("boom video" in msg for msg in errors)


def test_download_subtitles_parallel_marks_exceptions_failed(monkeypatch):
    errors = []
    monkeypatch.setattr(ted_scraper.logger, "error", errors.append)
    videos = [
        {"id": 10, "failed": True, "raise_subs": True},
        {"id": 11, "raise_subs": True},
        {"id": 12},
    ]
    holder = ParallelDownloadsHolder(videos)

    holder.download_subtitles_parallel()

    assert "subtitles_index" not in videos[0]
    assert videos[1].get("failed") is True
    assert videos[1]["subtitles_index"] == 1
    assert "failed" not in videos[2]
    assert videos[2]["subtitles_index"] == 2
    assert any("boom subtitles" in msg for msg in errors)
