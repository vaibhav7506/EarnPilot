from __future__ import annotations

import base64
import json
import re
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from app.core.errors import ConflictError, DomainError

API_ROOT = "https://api.github.com"
API_VERSION = "2026-03-10"
REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
BRANCH = re.compile(r"^(?!/)(?!.*\.\.)(?!.*//)[A-Za-z0-9._/-]{1,180}$")


@dataclass(frozen=True)
class GitHubResult:
    login: str
    repository: str
    branch: str
    commit_sha: str
    pull_number: int
    pull_url: str


class GitHubApiClient:
    """Narrow GitHub REST client. It deliberately exposes no merge operation."""

    def __init__(self, token: str) -> None:
        self._token = token

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        if not path.startswith("/") or "//" in path:
            raise ValueError("invalid GitHub API path")
        request = Request(
            f"{API_ROOT}{path}",
            data=None if payload is None else json.dumps(payload).encode(),
            method=method,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self._token}",
                "X-GitHub-Api-Version": API_VERSION,
                "User-Agent": "EarnPilot-approval-control-plane",
                "Content-Type": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=20) as response:
                return json.loads(response.read())
        except HTTPError as exc:
            # Never include the provider response, request headers or token in errors/audit data.
            raise DomainError(
                "github_api_failed",
                "GitHub rejected the approved operation",
                502,
                {"status_code": exc.code},
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise DomainError("github_unavailable", "GitHub API is unavailable", 503) from exc

    def authenticated_login(self) -> str:
        result = self._request("GET", "/user")
        login = result.get("login")
        if not isinstance(login, str):
            raise DomainError("github_identity_invalid", "GitHub identity response is invalid", 502)
        return login

    def repository(self, full_name: str) -> dict[str, Any]:
        _validate_repository(full_name)
        result = self._request("GET", f"/repos/{full_name}")
        return result if isinstance(result, dict) else {}

    def create_fork(self, full_name: str) -> str:
        _validate_repository(full_name)
        result = self._request("POST", f"/repos/{full_name}/forks", {})
        fork = result.get("full_name")
        if not isinstance(fork, str):
            raise DomainError("github_fork_invalid", "GitHub fork response is invalid", 502)
        return fork

    def put_file(
        self,
        repository: str,
        path: str,
        *,
        branch: str,
        content: bytes,
        message: str,
        existing_sha: str | None,
    ) -> str:
        _validate_repository(repository)
        _validate_branch(branch)
        if not path or path.startswith("/") or ".." in path.split("/"):
            raise ConflictError("unsafe_artifact_path", "artifact contains an unsafe path")
        payload: dict[str, Any] = {
            "message": message,
            "content": base64.b64encode(content).decode(),
            "branch": branch,
        }
        if existing_sha:
            payload["sha"] = existing_sha
        result = self._request("PUT", f"/repos/{repository}/contents/{quote(path)}", payload)
        commit = result.get("commit", {})
        sha = commit.get("sha")
        if not isinstance(sha, str):
            raise DomainError("github_commit_invalid", "GitHub commit response is invalid", 502)
        return sha

    def create_branch(self, repository: str, *, branch: str, base_sha: str) -> None:
        _validate_repository(repository)
        _validate_branch(branch)
        if not re.fullmatch(r"[0-9a-f]{40}", base_sha):
            raise ConflictError("invalid_base_sha", "approved base commit is invalid")
        self._request(
            "POST",
            f"/repos/{repository}/git/refs",
            {"ref": f"refs/heads/{branch}", "sha": base_sha},
        )

    def get_content(self, repository: str, path: str, ref: str) -> tuple[bytes, str | None]:
        _validate_repository(repository)
        result = self._request(
            "GET", f"/repos/{repository}/contents/{quote(path)}?ref={quote(ref)}"
        )
        encoded = result.get("content", "")
        return base64.b64decode(encoded), result.get("sha")

    def create_pull_request(
        self,
        repository: str,
        *,
        title: str,
        body: str,
        head: str,
        base: str,
    ) -> tuple[int, str]:
        _validate_repository(repository)
        result = self._request(
            "POST",
            f"/repos/{repository}/pulls",
            {"title": title, "body": body, "head": head, "base": base, "draft": True},
        )
        number, url = result.get("number"), result.get("html_url")
        if not isinstance(number, int) or not isinstance(url, str):
            raise DomainError("github_pull_invalid", "GitHub pull request response is invalid", 502)
        return number, url


def _validate_repository(value: str) -> None:
    if not REPOSITORY.fullmatch(value):
        raise ConflictError("invalid_repository", "approved GitHub repository is invalid")


def _validate_branch(value: str) -> None:
    if not BRANCH.fullmatch(value):
        raise ConflictError("invalid_branch", "approved GitHub branch is invalid")
