"""HTTP client for ted.com: pacing, retries and detection of blockage"""

import datetime as dt
import email.utils
import pathlib
import threading
import time
from collections.abc import Callable
from http import HTTPStatus
from typing import Any

import requests

from ted2zim.constants import get_logger

logger = get_logger()

GRAPHQL_URL = "https://gql.ted.com/graphql"

USER_AGENT = "Mozilla/5.0"

# seconds allowed to connect, then between two chunks of the response
REQUEST_TIMEOUT = (10, 60)

# Minimum number of seconds between two requests when TED does not complain.
# TED's own website fires many more requests than this when browsing.
DEFAULT_MIN_INTERVAL = 0.2

# Pacing is slowed down up to this interval when TED asks us to
MAX_MIN_INTERVAL = 5.0

DEFAULT_MAX_ATTEMPTS = 6

# seconds waited before retrying: 2, 4, 8, 16, 32
BACKOFF_BASE = 2.0
BACKOFF_MAX = 60.0

# Longest wait a server may ask for through Retry-After before we consider that
# it does not want us anymore
RETRY_AFTER_MAX = 300.0

DOWNLOAD_CHUNK_SIZE = 1024 * 1024

# Statuses by which a server asks for another, later, attempt
RETRYABLE_STATUSES = frozenset(
    {
        HTTPStatus.REQUEST_TIMEOUT,
        HTTPStatus.TOO_MANY_REQUESTS,
        HTTPStatus.INTERNAL_SERVER_ERROR,
        HTTPStatus.BAD_GATEWAY,
        HTTPStatus.SERVICE_UNAVAILABLE,
        HTTPStatus.GATEWAY_TIMEOUT,
    }
)

# Status by which a server tells us it does not want to serve us anymore, when it
# keeps answering it. TED's API also says so with a 403, which its CDN uses for
# files which are gone.


class TedError(Exception):
    """A request to TED failed for good"""


class TedNotFoundError(TedError):
    """What was asked does not exist (anymore)"""


class TedApiError(TedError):
    """TED's API understood the request and answered with an error"""


class TedBlockedError(TedError):
    """TED refuses to serve us, most probably because we are rate-limited or banned

    Retrying right away is pointless: the scraper has to be run again later,
    possibly from another IP address.
    """


class TedClient:
    """All HTTP traffic to TED goes through one instance of this class

    - requests are paced: at least `min_interval` seconds between two of them,
      whatever the number of threads using the client, and more when TED answers
      "too many requests"
    - transient failures are retried with an exponential backoff
    - persistent refusals are reported as a `TedBlockedError`
    """

    def __init__(
        self,
        *,
        min_interval: float = DEFAULT_MIN_INTERVAL,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
        session: requests.Session | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.min_interval = min_interval
        self.max_attempts = max_attempts
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})
        self._sleep = sleep
        self._clock = clock
        self._pacing_lock = threading.Lock()
        self._next_request_at = 0.0
        self.nb_requests = 0

    def _wait_for_turn(self):
        """Blocks until this thread is allowed to send a request"""

        with self._pacing_lock:
            now = self._clock()
            wait = self._next_request_at - now
            self._next_request_at = max(now, self._next_request_at) + self.min_interval
            self.nb_requests += 1
        if wait > 0:
            self._sleep(wait)

    def _slow_down(self):
        """Doubles the interval between requests, TED asked for it"""

        with self._pacing_lock:
            previous = self.min_interval
            self.min_interval = min(max(previous, 0.1) * 2, MAX_MIN_INTERVAL)
        if self.min_interval != previous:
            logger.warning(
                "TED asked us to slow down, now waiting "
                f"{self.min_interval:.1f}s between requests"
            )

    @staticmethod
    def _retry_after(response: requests.Response) -> float | None:
        """Seconds the server asked us to wait, if it did"""

        value = response.headers.get("Retry-After")
        if not value:
            return None
        if value.isdigit():
            return float(value)
        try:
            when = email.utils.parsedate_to_datetime(value)
        except TypeError, ValueError:
            return None
        return max(0.0, (when - dt.datetime.now(dt.UTC)).total_seconds())

    def request(
        self,
        method: str,
        url: str,
        *,
        is_api: bool = False,
        **kwargs: Any,
    ) -> requests.Response:
        """Response to an HTTP request, which is retried as needed

        is_api: whether we are talking to TED's API rather than fetching a file.
        A 403 from the API means we are not welcome anymore, while a 403 from the
        CDN is how it says that a file is gone. Being told "too many requests"
        again and again means we are blocked, wherever it comes from.
        """

        last_failure = "no attempt made"
        blocked = False
        for attempt in range(1, self.max_attempts + 1):
            self._wait_for_turn()
            wait = min(BACKOFF_BASE**attempt, BACKOFF_MAX)
            try:
                response = self.session.request(
                    method, url, timeout=REQUEST_TIMEOUT, **kwargs
                )
            except requests.RequestException as exc:
                # includes connections cut while the response was being read
                last_failure = f"{type(exc).__name__}: {exc}"
                blocked = False
            else:
                status = response.status_code
                if status < HTTPStatus.BAD_REQUEST:
                    return response
                last_failure = f"HTTP {status}"
                blocked = status == HTTPStatus.TOO_MANY_REQUESTS or (
                    is_api and status == HTTPStatus.FORBIDDEN
                )
                if status == HTTPStatus.TOO_MANY_REQUESTS:
                    self._slow_down()
                if status in (HTTPStatus.NOT_FOUND, HTTPStatus.GONE) or (
                    status == HTTPStatus.FORBIDDEN and not is_api
                ):
                    response.close()
                    raise TedNotFoundError(f"{url} is not available ({last_failure})")
                if status not in RETRYABLE_STATUSES and not blocked:
                    body = response.text[:500]
                    response.close()
                    raise TedError(f"{method} {url} failed ({last_failure}): {body}")
                retry_after = self._retry_after(response) or 0.0
                response.close()
                if retry_after > RETRY_AFTER_MAX:
                    raise TedBlockedError(
                        f"TED asks us to wait {retry_after:.0f}s before the next "
                        f"request ({last_failure} on {url}): we are rate-limited, "
                        "try again later."
                    )
                wait = max(wait, retry_after)
            if attempt < self.max_attempts:
                logger.debug(
                    f"{method} {url} failed ({last_failure}), attempt {attempt}/"
                    f"{self.max_attempts}, retrying in {wait:.0f}s"
                )
                self._sleep(wait)

        if blocked:
            raise TedBlockedError(
                f"TED keeps refusing our requests ({last_failure} on {url}, "
                f"{self.max_attempts} attempts). We are most probably rate-limited "
                "or banned: try again later, with less scrapers running at the "
                "same time or from another IP address."
            )
        raise TedError(
            f"{method} {url} failed after {self.max_attempts} attempts ({last_failure})"
        )

    def graphql(
        self, query: str, variables: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """`data` of the response to a GraphQL query"""

        response = self.request(
            "POST",
            GRAPHQL_URL,
            is_api=True,
            json={"query": query, "variables": variables or {}},
        )
        try:
            payload = response.json()
        except ValueError as exc:
            raise TedApiError(
                f"TED API did not answer with JSON: {response.text[:200]}"
            ) from exc
        if errors := payload.get("errors"):
            messages = "; ".join(str(error.get("message", error)) for error in errors)
            raise TedApiError(f"TED API returned error(s): {messages}")
        data = payload.get("data")
        if not isinstance(data, dict):
            raise TedApiError(f"TED API returned no data: {str(payload)[:200]}")
        return data

    def get_json(self, url: str) -> Any:
        response = self.request("GET", url)
        try:
            return response.json()
        except ValueError as exc:
            raise TedError(f"{url} is not JSON: {response.text[:200]}") from exc

    def get_text(self, url: str) -> str:
        response = self.request("GET", url)
        response.encoding = "utf-8"
        return response.text

    def download(self, url: str, fpath: pathlib.Path) -> None:
        """Saves what is at url into fpath"""

        response = self.request("GET", url, stream=True)
        try:
            with open(fpath, "wb") as fh:
                for chunk in response.iter_content(chunk_size=DOWNLOAD_CHUNK_SIZE):
                    fh.write(chunk)
        except (requests.RequestException, OSError) as exc:
            fpath.unlink(missing_ok=True)
            raise TedError(f"Download of {url} was interrupted: {exc}") from exc
        finally:
            response.close()
