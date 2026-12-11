import pytest

from ted2zim.multi.scraper import TedHandler
from ted2zim.ted.models import Playlist


class FakeApi:
    def __init__(self):
        self.playlist_requests = []

    def get_topic_names(self):
        return [" personal branding", "art", "science"]

    def get_playlists(self):
        yield Playlist(id="932", slug="newest", title="Newest")
        yield Playlist(id="171", slug="the_most_popular", title="The most popular")

    def get_playlist(self, playlist_id):
        self.playlist_requests.append(playlist_id)
        return Playlist(id=playlist_id, slug="the_most_popular_ted_talks")


@pytest.fixture
def handler():
    handler = TedHandler(
        {
            "topics": None,
            "playlists": None,
            "indiv_zims": False,
            "name_format": None,
            "zim_file_format": None,
            "title_format": None,
            "description_format": None,
            "metadata_from": None,
            "debug": False,
            "disable_metadata_checks": False,
        },
        extra_args=[],
    )
    handler.api = FakeApi()  # pyright: ignore[reportAttributeAccessIssue]
    return handler


def test_all_topics(handler):
    handler.topics = ["all"]
    handler.preprocess_inputs(mode="topic")
    assert handler.topics == [" personal branding", "art", "science"]


def test_listed_topics_are_left_alone(handler):
    handler.topics = ["art", "all"]
    handler.preprocess_inputs(mode="topic")
    assert handler.topics == ["art", "all"]


def test_all_playlists(handler):
    handler.playlists = ["all"]
    handler.preprocess_inputs(mode="playlist")
    assert handler.playlists == ["932", "171"]
    # several playlists never fit in a single ZIM
    assert handler.indiv_zims is True


def test_single_playlist_stays_a_single_zim(handler):
    handler.playlists = ["171"]
    handler.preprocess_inputs(mode="playlist")
    assert handler.indiv_zims is False


def test_unsupported_mode(handler):
    with pytest.raises(ValueError, match="Unsupported mode"):
        handler.preprocess_inputs(mode="links")


@pytest.mark.parametrize(
    "item,fmt,expected",
    [
        pytest.param("art", "ted_mul_{identity}", "ted_mul_art", id="simple"),
        pytest.param(
            "augmented reality",
            "ted_mul_{identity}_{period}",
            "ted_mul_augmented-reality_{}",
            id="spaces_and_period",
        ),
        pytest.param(
            " personal branding",
            "ted_mul_{identity}",
            "ted_mul_personal-branding",
            id="padded_topic",
        ),
        pytest.param("art", "TED {slug}", "TED art", id="slug_of_topic"),
    ],
)
def test_compute_format_for_topics(handler, item, fmt, expected):
    assert handler.compute_format(item, fmt, "topic") == expected
    assert handler.api.playlist_requests == []


def test_compute_format_for_playlists(handler):
    assert (
        handler.compute_format("171", "ted_mul_playlist-{identity}", "playlist")
        == "ted_mul_playlist-171"
    )
    # TED is only asked for the slug when the format uses it
    assert handler.api.playlist_requests == []
    assert (
        handler.compute_format("171", "ted_mul_{slug}", "playlist")
        == "ted_mul_the-most-popular-ted-talks"
    )
    assert handler.api.playlist_requests == ["171"]


@pytest.fixture
def runs(monkeypatch):
    """Commands the handler runs, instead of running them"""

    import subprocess  # noqa: PLC0415

    commands = []

    def run(args, **kwargs):  # noqa: ARG001
        commands.append(list(args))
        return subprocess.CompletedProcess(args, 0, "")

    monkeypatch.setattr("ted2zim.multi.scraper.subprocess.run", run)
    return commands


def test_topics_in_a_single_zim(handler, runs):
    handler.topics = ["art", "science"]
    handler.extra_args = ["--name", "ted_mul_art-science"]
    assert not handler.run()
    assert [command[1:] for command in runs] == [
        ["--topics", "art,science", "--name", "ted_mul_art-science"]
    ]


def test_one_zim_per_topic(handler, runs):
    handler.topics = ["art", " personal branding"]
    handler.indiv_zims = True
    handler.name_format = "ted_mul_{identity}"
    handler.title_format = "TED {identity}"
    handler.extra_args = ["--format", "webm"]
    handler.debug = True
    assert handler.run() is None
    assert [command[1:] for command in runs] == [
        [
            "--topics",
            "art",
            "--name",
            "ted_mul_art",
            "--title",
            "TED art",
            "--format",
            "webm",
            "--debug",
        ],
        [
            # the topic is passed verbatim, its name is cleaned
            "--topics",
            " personal branding",
            "--name",
            "ted_mul_personal-branding",
            "--title",
            "TED personal-branding",
            "--format",
            "webm",
            "--debug",
        ],
    ]


def test_arguments_of_ted2zim_are_passed_through(handler, runs):
    # neither topics nor playlists for us to split
    handler.extra_args = ["--links", "https://www.ted.com/talks/a_talk", "--name", "x"]
    assert handler.run() == 0
    assert [command[1:] for command in runs] == [
        ["--links", "https://www.ted.com/talks/a_talk", "--name", "x"]
    ]
