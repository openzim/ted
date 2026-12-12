"""Lists of talks of the ZIM, cut in pages

The user interface never loads all talks at once: a ZIM may hold thousands of
them. Every list it shows is a set of pages of `PAGE_SIZE` talks, of which it
fetches the first, then more as the reader scrolls, searches or filters.
"""

import heapq
from collections import defaultdict
from collections.abc import Sequence
from itertools import batched

from ted2zim import schemas

# Talks per page of a list: five screens of cards, about 50 kB
PAGE_SIZE = 120

# Talks suggested after a talk
NB_SUGGESTIONS = 8

# Suggestions are looked for among the talks sharing the rarest topics of a talk,
# up to this number of talks: beyond, topics are too common to tell anything
MAX_CANDIDATES = 2000


def paginate[T](items: Sequence[T], size: int = PAGE_SIZE) -> list[list[T]]:
    """Items cut in pages; a single empty page when there is none"""

    return [list(page) for page in batched(items, size, strict=False)] or [[]]


def by_popularity(talks: Sequence[schemas.TalkPreview]) -> list[schemas.TalkPreview]:
    """Most viewed talks first, those whose views are unknown last"""

    return sorted(
        talks, key=lambda talk: -(talk.views if talk.views is not None else -1)
    )


class Suggester:
    """Finds what to watch after a talk, among the talks of the ZIM

    TED's own picks come first, when they are in the ZIM. The list is then
    completed with the talks which share the most topics with the talk, a topic
    weighing the less the more talks have it: two talks about origami have more
    in common than two talks about technology.
    """

    def __init__(self, talks: Sequence[schemas.TalkPreview]):
        # in the order of the ZIM: most recent first
        self.talks = talks
        self.by_slug = {talk.slug: talk for talk in talks}
        self.by_topic: dict[str, list[int]] = defaultdict(list)
        for index, talk in enumerate(talks):
            for topic in talk.topics:
                self.by_topic[topic].append(index)

    def suggest(
        self,
        talk: schemas.TalkPreview,
        related: Sequence[str],
        count: int = NB_SUGGESTIONS,
    ) -> list[schemas.TalkPreview]:
        suggestions: list[schemas.TalkPreview] = []
        taken = {talk.slug}
        for slug in related:
            other = self.by_slug.get(slug)
            if other and slug not in taken:
                suggestions.append(other)
                taken.add(slug)
        if len(suggestions) >= count:
            return suggestions[:count]

        scores: dict[int, float] = defaultdict(float)
        nb_candidates = 0
        # rarest topics first: they are the ones which tell talks apart
        for topic in sorted(talk.topics, key=lambda topic: len(self.by_topic[topic])):
            sharing = self.by_topic[topic]
            # the talk itself is no candidate: a topic it is alone in must not
            # stand for the rarest one
            nb_others = len(sharing) - 1
            if nb_candidates and nb_candidates + nb_others > MAX_CANDIDATES:
                break
            nb_candidates += nb_others
            weight = 1 / len(sharing)
            for index in sharing:
                scores[index] += weight
        # on equal terms, the order of the ZIM
        best = heapq.nsmallest(
            count + len(taken),
            scores.items(),
            key=lambda item: (-item[1], item[0]),
        )
        for index, _ in best:
            other = self.talks[index]
            if other.slug in taken:
                continue
            suggestions.append(other)
            if len(suggestions) >= count:
                break
        return suggestions
