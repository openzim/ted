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
