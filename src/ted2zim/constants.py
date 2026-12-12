import logging
import pathlib

from zimscraperlib.logging import getLogger as lib_getLogger

from ted2zim.__about__ import __version__

ROOT_DIR = pathlib.Path(__file__).parent
NAME = ROOT_DIR.name

SCRAPER = f"{NAME} {__version__}"

BASE_URL = "https://ted.com/"

GRAPHQL_URL = "https://gql.ted.com/graphql"

# GraphQL operation used by https://www.ted.com/talks to list the talks of a topic.
# Only the talk slug is of interest to us, all other details are fetched from the
# talk page itself.
SEARCH_QUERY_NAME = "TalkIndexSearch"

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

# GraphQL operation listing the topics of https://www.ted.com/talks, as the facets
# of an unfiltered talks search. Only topics which have at least one talk are
# listed, which is what we want when scraping "all" topics.
TOPICS_QUERY_NAME = "TalkIndexTopics"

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

# GraphQL operation returning a playlist with its talks, in playlist order, as
# rendered on https://www.ted.com/playlists/<id>. Only the talk slug is of interest
# to us, all other details are fetched from the talk page itself.
PLAYLIST_QUERY_NAME = "PlaylistTalks"

PLAYLIST_QUERY = """\
query PlaylistTalks($id: ID!, $first: Int!, $after: String) {
  playlist(id: $id) {
    title
    description
    videos(first: $first, after: $after) {
      pageInfo {
        hasNextPage
        endCursor
      }
      nodes {
        slug
      }
    }
  }
}
"""

# server-side maximum, larger values are silently capped to this one
PLAYLIST_TALKS_PER_PAGE = 50

MATCHING = "matching"
ALL = "all"
NONE = "none"

TEDLANGS = {
    "locales": ["zh-cn", "zh-tw", "pt-br", "fr-ca"],
    "mappings": {"zh": ["zh-cn", "zh-tw"], "pt": ["pt-br"], "fr": ["fr-ca"]},
}

REQUESTS_TIMEOUT = 30

# GraphQL operation returning the transcript of a talk in a given language, used
# by the transcript tab of a talk page. Cue times are in milliseconds, relative to
# the talk video.
TRANSCRIPT_QUERY_NAME = "Transcript"

TRANSCRIPT_QUERY = """\
query Transcript($id: ID!, $language: String!) {
  translation(videoId: $id, language: $language) {
    paragraphs {
      cues {
        text
        time
        endTime
      }
    }
  }
}
"""

# minimum number of seconds between two progress log lines of a long operation
PROGRESS_LOG_INTERVAL = 30


class Global:
    debug = False


def set_debug(debug):
    """toggle constants global DEBUG flag (used by getLogger)"""
    Global.debug = bool(debug)


def get_logger():
    """configured logger respecting DEBUG flag"""
    return lib_getLogger(NAME, level=logging.DEBUG if Global.debug else logging.INFO)
