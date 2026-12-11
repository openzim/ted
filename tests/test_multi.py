import pytest

from ted2zim.multi import scraper as multi_scraper


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


@pytest.fixture
def fake_request_url(monkeypatch):
    """stub ted2zim.multi.scraper.request_url with a canned JSON payload"""

    def _fake_request_url(payload):
        monkeypatch.setattr(
            multi_scraper,
            "request_url",
            lambda *_args, **_kwargs: FakeResponse(payload),
        )

    return _fake_request_url


def topics_payload(topics):
    return {
        "data": {
            "search": {
                "status": "OK",
                "talkFacets": {
                    "topics": [
                        {"value": value, "count": count} for value, count in topics
                    ]
                },
            }
        }
    }


def test_get_all_topics(fake_request_url):
    # TED returns topics by decreasing talk count, we want them sorted by name
    fake_request_url(
        topics_payload([("science", 2886), ("history", 847), ("animation", 438)])
    )
    assert multi_scraper.TedHandler.get_all_topics() == [
        "animation",
        "history",
        "science",
    ]


def test_get_all_topics_keeps_values_verbatim(fake_request_url):
    # the search API matches topics verbatim, e.g. " personal branding" has talks
    # while "personal branding" has none
    fake_request_url(topics_payload([(" personal branding", 2)]))
    assert multi_scraper.TedHandler.get_all_topics() == [" personal branding"]


def test_get_all_topics_errors(fake_request_url):
    fake_request_url({"errors": [{"message": "Cannot query field"}], "data": None})
    with pytest.raises(ValueError, match="returned error"):
        multi_scraper.TedHandler.get_all_topics()


def test_get_all_topics_empty(fake_request_url):
    fake_request_url(topics_payload([]))
    with pytest.raises(ValueError, match="came back empty"):
        multi_scraper.TedHandler.get_all_topics()
