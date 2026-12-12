import pytest

from ted2zim import schemas
from ted2zim.listings import Suggester, by_popularity, paginate


def preview(rank: int, topics: list[str], views: int | None = 0) -> schemas.TalkPreview:
    return schemas.TalkPreview(
        id=str(rank),
        rank=rank,
        slug=f"talk_{rank}",
        title=f"Talk {rank}",
        speaker="Jane Doe",
        duration=600,
        published_at="2020-01-01",
        views=views,
        audio_language="en",
        languages=["en"],
        topics=topics,
    )


def slugs(talks: list[schemas.TalkPreview]) -> list[str]:
    return [talk.slug for talk in talks]


@pytest.mark.parametrize(
    "nb_items,size,expected",
    [
        (0, 3, [0]),
        (1, 3, [1]),
        (3, 3, [3]),
        (4, 3, [3, 1]),
        (7, 3, [3, 3, 1]),
    ],
)
def test_paginate(nb_items, size, expected):
    pages = paginate(list(range(nb_items)), size)
    assert [len(page) for page in pages] == expected
    assert [item for page in pages for item in page] == list(range(nb_items))


def test_by_popularity():
    talks = [
        preview(0, [], views=10),
        preview(1, [], views=None),
        preview(2, [], views=500),
        preview(3, [], views=10),
    ]
    # most viewed first, unknown last, ties in the order of the ZIM
    assert slugs(by_popularity(talks)) == ["talk_2", "talk_0", "talk_3", "talk_1"]
    assert slugs(talks) == ["talk_0", "talk_1", "talk_2", "talk_3"]


TALKS = [
    preview(0, ["technology", "origami"]),
    preview(1, ["technology"]),
    preview(2, ["technology", "origami", "art"]),
    preview(3, ["cooking"]),
    preview(4, ["technology", "art"]),
    preview(5, []),
]


def test_suggestions_start_with_the_picks_of_ted():
    suggester = Suggester(TALKS)
    assert slugs(suggester.suggest(TALKS[0], ["talk_3", "talk_1"], 2)) == [
        "talk_3",
        "talk_1",
    ]


def test_suggestions_never_hold_the_talk_itself_nor_a_talk_twice():
    suggester = Suggester(TALKS)
    suggestions = suggester.suggest(TALKS[0], ["talk_0", "talk_2", "talk_2"], 10)
    assert slugs(suggestions) == ["talk_2", "talk_1", "talk_4"]


def test_suggestions_ignore_picks_which_are_not_in_the_zim():
    assert slugs(Suggester(TALKS).suggest(TALKS[0], ["gone"], 1)) == ["talk_2"]


def test_suggestions_are_completed_with_talks_sharing_rare_topics_first():
    # talk 2 shares origami, which only two talks have; 1 and 4 only technology
    assert slugs(Suggester(TALKS).suggest(TALKS[0], [], 3)) == [
        "talk_2",
        "talk_1",
        "talk_4",
    ]


def test_suggestions_have_something_in_common_with_the_talk():
    suggestions = slugs(Suggester(TALKS).suggest(TALKS[0], [], 10))
    assert "talk_3" not in suggestions
    assert "talk_5" not in suggestions


def test_suggestions_are_as_many_as_asked_at_most():
    suggester = Suggester(TALKS)
    assert len(suggester.suggest(TALKS[0], ["talk_1", "talk_2", "talk_3"], 2)) == 2
    assert suggester.suggest(TALKS[0], [], 0) == []


def test_talk_without_topic_only_gets_the_picks_of_ted():
    suggester = Suggester(TALKS)
    assert slugs(suggester.suggest(TALKS[5], ["talk_1"], 5)) == ["talk_1"]
    assert suggester.suggest(TALKS[5], [], 5) == []


def test_suggestions_do_not_look_at_everything_for_common_topics(monkeypatch):
    from ted2zim import listings  # noqa: PLC0415

    monkeypatch.setattr(listings, "MAX_CANDIDATES", 3)
    # origami (2 talks) is looked at, technology (4 talks) would be too many
    assert slugs(Suggester(TALKS).suggest(TALKS[0], [], 5)) == ["talk_2"]
    # a talk with common topics only still gets suggestions from the rarest one
    assert slugs(Suggester(TALKS).suggest(TALKS[1], [], 5)) == [
        "talk_0",
        "talk_2",
        "talk_4",
    ]


def test_a_topic_of_its_own_does_not_leave_a_talk_without_suggestions(monkeypatch):
    from ted2zim import listings  # noqa: PLC0415

    monkeypatch.setattr(listings, "MAX_CANDIDATES", 3)
    talks = [
        preview(0, ["unique", "huge"]),
        *(preview(rank, ["huge"]) for rank in range(1, 8)),
    ]
    # nobody shares the rarest topic: the next one is looked at, however common
    assert slugs(Suggester(talks).suggest(talks[0], [], 3)) == [
        "talk_1",
        "talk_2",
        "talk_3",
    ]


def test_suggestions_scale():
    import time  # noqa: PLC0415

    topics = [f"topic_{index}" for index in range(375)]
    talks = [
        preview(rank, [topics[(rank * step) % 375] for step in (1, 7, 13, 31, 97)])
        for rank in range(8000)
    ]
    suggester = Suggester(talks)
    started = time.monotonic()
    for talk in talks[:2000]:
        assert len(suggester.suggest(talk, [])) == 8
    # the whole of TED in well under a minute, even on a slow machine
    assert time.monotonic() - started < 60
