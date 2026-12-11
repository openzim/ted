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

MATCHING = "matching"
ALL = "all"
NONE = "none"

TEDLANGS = {
    "locales": ["zh-cn", "zh-tw", "pt-br", "fr-ca"],
    "mappings": {"zh": ["zh-cn", "zh-tw"], "pt": ["pt-br"], "fr": ["fr-ca"]},
}

REQUESTS_TIMEOUT = 30


class Global:
    debug = False


def set_debug(debug):
    """toggle constants global DEBUG flag (used by getLogger)"""
    Global.debug = bool(debug)


def get_logger():
    """configured logger respecting DEBUG flag"""
    return lib_getLogger(NAME, level=logging.DEBUG if Global.debug else logging.INFO)
