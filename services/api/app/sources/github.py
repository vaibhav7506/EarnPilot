from __future__ import annotations

import json
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol

API_ROOT = "https://api.github.com"
API_VERSION = "2022-11-28"
DEFAULT_QUERY = "is:issue label:bounty"


class GitHubSourceError(Exception):
    code = "github_source_error"


class GitHubProtocolError(GitHubSourceError):
    code = "github_protocol_error"


class GitHubTransportError(GitHubSourceError):
    code = "github_transport_error"


class GitHubRateLimitError(GitHubSourceError):
    code = "github_rate_limited"

    def __init__(self, retry_after_seconds: float) -> None:
        super().__init__("GitHub rate limit requires deferred retry")
        self.retry_after_seconds = retry_after_seconds


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    headers: Mapping[str, str]
    body: bytes


class Transport(Protocol):
    def __call__(self, url: str, headers: Mapping[str, str], timeout: float) -> HttpResponse: ...


@dataclass(frozen=True)
class RateLimit:
    limit: int | None = None
    remaining: int | None = None
    reset_at: datetime | None = None
    resource: str | None = None


@dataclass(frozen=True)
class GitHubPage:
    url: str
    payload: dict[str, Any]
    rate_limit: RateLimit
    next_url: str | None


def urllib_transport(url: str, headers: Mapping[str, str], timeout: float) -> HttpResponse:
    request = urllib.request.Request(url, headers=dict(headers), method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return HttpResponse(response.status, dict(response.headers.items()), response.read())
    except urllib.error.HTTPError as exc:
        return HttpResponse(exc.code, dict(exc.headers.items()), exc.read())
    except (TimeoutError, urllib.error.URLError) as exc:
        raise GitHubTransportError("GitHub request failed") from exc


def _header(headers: Mapping[str, str], name: str) -> str | None:
    expected = name.lower()
    for key, value in headers.items():
        if key.lower() == expected:
            return value
    return None


def _integer_header(headers: Mapping[str, str], name: str) -> int | None:
    value = _header(headers, name)
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None


def parse_rate_limit(headers: Mapping[str, str]) -> RateLimit:
    reset = _integer_header(headers, "x-ratelimit-reset")
    return RateLimit(
        limit=_integer_header(headers, "x-ratelimit-limit"),
        remaining=_integer_header(headers, "x-ratelimit-remaining"),
        reset_at=datetime.fromtimestamp(reset, UTC) if reset is not None else None,
        resource=_header(headers, "x-ratelimit-resource"),
    )


def parse_next_link(value: str | None) -> str | None:
    if not value:
        return None
    for part in value.split(","):
        pieces = [piece.strip() for piece in part.split(";")]
        if len(pieces) < 2 or 'rel="next"' not in pieces[1:]:
            continue
        candidate = pieces[0]
        if not (candidate.startswith("<") and candidate.endswith(">")):
            raise GitHubProtocolError("GitHub pagination link is malformed")
        url = candidate[1:-1]
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or parsed.netloc != "api.github.com":
            raise GitHubProtocolError("GitHub pagination link left the official API host")
        return url
    return None


class GitHubIssuesClient:
    def __init__(
        self,
        *,
        transport: Transport = urllib_transport,
        sleeper: Callable[[float], None] = time.sleep,
        jitter: Callable[[float, float], float] = random.uniform,
        timeout: float = 20.0,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_inline_delay: float = 30.0,
    ) -> None:
        self.transport = transport
        self.sleeper = sleeper
        self.jitter = jitter
        self.timeout = timeout
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_inline_delay = max_inline_delay
        self.last_rate_limit = RateLimit()

    @property
    def headers(self) -> dict[str, str]:
        return {
            "Accept": "application/vnd.github+json",
            "User-Agent": "EarnPilot-Discovery/1.0",
            "X-GitHub-Api-Version": API_VERSION,
        }

    def _delay(self, response: HttpResponse, attempt: int) -> float:
        exponential = float(self.base_delay * (2**attempt))
        jitter = float(self.jitter(0.0, self.base_delay))
        retry_after = _header(response.headers, "retry-after")
        if retry_after is not None:
            try:
                return max(float(retry_after), exponential + jitter)
            except ValueError:
                pass
        if self.last_rate_limit.remaining == 0 and self.last_rate_limit.reset_at is not None:
            until_reset = (self.last_rate_limit.reset_at - datetime.now(UTC)).total_seconds()
            return max(0.0, until_reset, exponential + jitter)
        return exponential + jitter

    def _json(self, url: str) -> tuple[dict[str, Any], HttpResponse]:
        for attempt in range(self.max_retries + 1):
            response = self.transport(url, self.headers, self.timeout)
            self.last_rate_limit = parse_rate_limit(response.headers)
            if 200 <= response.status_code < 300:
                try:
                    payload = json.loads(response.body)
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise GitHubProtocolError("GitHub returned malformed JSON") from exc
                if not isinstance(payload, dict):
                    raise GitHubProtocolError("GitHub response must be a JSON object")
                return payload, response

            retryable = response.status_code in {403, 429} or response.status_code >= 500
            if not retryable or attempt >= self.max_retries:
                raise GitHubTransportError(f"GitHub returned HTTP {response.status_code}")
            delay = self._delay(response, attempt)
            if delay > self.max_inline_delay:
                raise GitHubRateLimitError(delay)
            self.sleeper(delay)
        raise AssertionError("retry loop exhausted unexpectedly")

    def search_pages(
        self, *, query: str = DEFAULT_QUERY, per_page: int = 100, max_pages: int = 10
    ) -> Iterator[GitHubPage]:
        if not 1 <= per_page <= 100 or max_pages < 1:
            raise ValueError("invalid GitHub pagination bounds")
        params = urllib.parse.urlencode(
            {"q": query, "sort": "updated", "order": "desc", "per_page": per_page}
        )
        url: str | None = f"{API_ROOT}/search/issues?{params}"
        page_count = 0
        while url is not None and page_count < max_pages:
            payload, response = self._json(url)
            items = payload.get("items")
            if not isinstance(items, list):
                raise GitHubProtocolError("GitHub search response has no items array")
            next_url = parse_next_link(_header(response.headers, "link"))
            yield GitHubPage(url, payload, self.last_rate_limit, next_url)
            url = next_url
            page_count += 1

    def get_issue(self, organization: str, repository: str, number: int) -> GitHubPage:
        quoted_organization = urllib.parse.quote(organization, safe="")
        quoted_repository = urllib.parse.quote(repository, safe="")
        url = f"{API_ROOT}/repos/{quoted_organization}/{quoted_repository}/issues/{number}"
        payload, _response = self._json(url)
        return GitHubPage(url, payload, self.last_rate_limit, None)

    def get_pull_request(self, repository: str, number: int) -> GitHubPage:
        """Read a public pull request through GitHub's official REST API."""
        if "/" not in repository or number < 1:
            raise ValueError(
                "repository must be owner/name and pull request number must be positive"
            )
        owner, name = repository.split("/", maxsplit=1)
        quoted_owner = urllib.parse.quote(owner, safe="")
        quoted_name = urllib.parse.quote(name, safe="")
        url = f"{API_ROOT}/repos/{quoted_owner}/{quoted_name}/pulls/{number}"
        payload, _response = self._json(url)
        return GitHubPage(url, payload, self.last_rate_limit, None)
