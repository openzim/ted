"""GraphQL documents sent to TED's API

TED has no public API: these are the queries its own website sends to
https://gql.ted.com/graphql. Introspection is disabled there, so the fields
below are the ones we have seen the website use, plus a few found by trial.
"""

# Talks of a topic, as listed on https://www.ted.com/talks. Only slugs are
# returned: details are fetched separately, many talks at a time.
SEARCH_QUERY = """\
query TalkIndexSearch(
  $q: String!
  $filters: SearchTalkFilters!
  $sort: SearchTalkSort!
  $page: Int!
  $perPage: Int!
) {
  search(
    q: $q
    category: VIDEOS
    talkFilters: $filters
    talkSort: $sort
    page: $page
    perPage: $perPage
  ) {
    status
    results {
      __typename
      ... on SearchTalk {
        slug
      }
    }
    pageInfo {
      page
      pageCount
      totalCount
    }
  }
}
"""

# server-side maximum, larger values are silently capped to this one
SEARCH_RESULTS_PER_PAGE = 30

# Topics of https://www.ted.com/talks, as the facets of an unfiltered talks
# search. Only topics which have at least one talk are listed, which is what we
# want when scraping "all" topics.
TOPICS_QUERY = """\
query TalkIndexTopics {
  search(
    q: ""
    category: VIDEOS
    talkFilters: {}
    talkSort: NEWEST
    page: 1
    perPage: 1
  ) {
    status
    talkFacets {
      topics {
        value
        count
      }
    }
  }
}
"""

# Everything we keep about a talk which does not depend on the language
VIDEO_FIELDS = """\
fragment VideoFields on Video {
  id
  slug
  title
  description
  duration
  language
  recordedOn
  publishedAt
  presenterDisplayName
  videoContext
  viewedCount
  topics {
    nodes {
      id
      name
      slug
    }
  }
  speakers {
    nodes {
      slug
      firstname
      middlename
      lastname
      description
      whoTheyAre
      photoUrl
    }
  }
  relatedVideos {
    slug
  }
  primaryImageSet {
    url
    aspectRatioName
  }
  videoPlayerData {
    nativeLanguage
    thumb
    languages {
      languageCode
      languageName
      endonym
      isRtl
    }
    external {
      service
      code
    }
    resources {
      h264 {
        bitrate
        file
      }
      hls {
        stream
        metadata
      }
    }
  }
}
"""

# What changes from one language to another for a talk
TRANSLATION_FIELDS = """\
fragment TranslationFields on Video {
  language
  title
  description
}
"""

PLAYLIST_QUERY = """\
query Playlist($id: ID!) {
  playlist(id: $id) {
    id
    slug
    title
    description
    videos {
      nodes {
        slug
      }
    }
  }
}
"""

# All playlists of https://www.ted.com/playlists, newest first
PLAYLISTS_QUERY = """\
query Playlists($first: Int!, $after: String) {
  playlists(first: $first, after: $after) {
    nodes {
      id
      slug
      title
    }
    pageInfo {
      endCursor
      hasNextPage
    }
  }
}
"""

PLAYLISTS_PER_PAGE = 100


def aliased_query(
    name: str, fragment: str, fragment_name: str, selections: list[tuple[str, str]]
) -> tuple[str, dict[str, str]]:
    """One query fetching `video` several times, and its variables

    GraphQL lets a query ask for the same field several times under different
    aliases, which turns many small requests into a single one.

    selections: (slug, language) of every video wanted. They are aliased `v0`,
    `v1`, ... in the response, in the same order.
    """

    declarations = []
    fields = []
    variables: dict[str, str] = {}
    for index, (slug, language) in enumerate(selections):
        declarations.append(f"$s{index}: String!, $l{index}: String!")
        fields.append(
            f"  v{index}: video(slug: $s{index}, language: $l{index}) "
            f"{{ ...{fragment_name} }}"
        )
        variables[f"s{index}"] = slug
        variables[f"l{index}"] = language
    query = (
        f"query {name}({', '.join(declarations)}) {{\n"
        + "\n".join(fields)
        + "\n}\n"
        + fragment
    )
    return query, variables
