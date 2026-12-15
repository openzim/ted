import logging
import pathlib

from zimscraperlib.logging import getLogger as lib_getLogger

from ted2zim.__about__ import __version__

ROOT_DIR = pathlib.Path(__file__).parent
NAME = ROOT_DIR.name

SCRAPER = f"{NAME} {__version__}"

# values of --subtitles, besides a list of languages
MATCHING = "matching"
ALL = "all"
NONE = "none"

TEDLANGS = {
    "locales": ["zh-cn", "zh-tw", "pt-br", "fr-ca"],
    "mappings": {"zh": ["zh-cn", "zh-tw"], "pt": ["pt-br"], "fr": ["fr-ca"]},
}

# seconds, for the few requests which are not sent to TED
REQUESTS_TIMEOUT = 30

# What the scraper exits with when TED blocks it: the run is not at fault, and
# is worth trying again later
EXIT_CODE_BLOCKED = 3


class Global:
    debug = False


def set_debug(debug):
    """toggle constants global DEBUG flag (used by getLogger)"""
    Global.debug = bool(debug)


def get_logger():
    """configured logger respecting DEBUG flag"""
    return lib_getLogger(NAME, level=logging.DEBUG if Global.debug else logging.INFO)


class UsageError(Exception):
    """A run which cannot succeed with the options it was given

    Its message tells the user what to change: it is reported as is, without the
    traceback other errors come with."""
