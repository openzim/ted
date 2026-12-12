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


class PlaylistHolder:
    """minimal stand-in for Ted2Zim in playlist mode"""

    update_zim_metadata = Ted2Zim.update_zim_metadata

    def __init__(self, playlist_title, playlist_description):
        self.playlist = "700"
        self.playlist_title = playlist_title
        self.playlist_description = playlist_description
        self.title = None
        self.description = None
        self.long_description = None

    def compute_zim_languages(self):
        pass


def test_update_zim_metadata_playlist():
    holder = PlaylistHolder(
        " How does my brain work? ", "How exactly does the brain work? "
    )
    holder.update_zim_metadata()
    assert holder.title == "How does my brain work?"
    assert holder.description == "How exactly does the brain work?"


@pytest.mark.parametrize("description", ["", "  ", None])
def test_update_zim_metadata_playlist_without_description(description):
    holder = PlaylistHolder("TED Podcast | Education", description)
    holder.update_zim_metadata()
    assert holder.description == 'TED talks from the "TED Podcast | Education" playlist'
