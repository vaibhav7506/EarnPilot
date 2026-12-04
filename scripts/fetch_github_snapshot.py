from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.error
import urllib.request
from http.client import HTTPMessage
from pathlib import Path
from typing import IO
from urllib.parse import urlparse

ALLOWED_HOSTS = frozenset({"api.github.com", "codeload.github.com"})
REPOSITORY_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
MAX_ARCHIVE_BYTES = 128 * 1024 * 1024


class AllowlistedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        request: urllib.request.Request,
        file_pointer: IO[bytes],
        code: int,
        message: str,
        headers: HTTPMessage,
        new_url: str,
    ) -> urllib.request.Request | None:
        parsed = urlparse(new_url)
        if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
            raise RuntimeError("GitHub redirected the snapshot request to a non-allowlisted host")
        return super().redirect_request(request, file_pointer, code, message, headers, new_url)


def _request(url: str) -> urllib.request.Request:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise RuntimeError("public GitHub request host is not allowlisted")
    return urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "EarnPilot-Phase9-Public-Snapshot",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method="GET",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch an immutable public GitHub repository snapshot through official endpoints"
        )
    )
    parser.add_argument("repository", help="owner/repository")
    parser.add_argument("--ref", default="HEAD", help="public ref resolved once through GitHub")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    args = parser.parse_args()
    if not REPOSITORY_PATTERN.fullmatch(args.repository):
        raise SystemExit("repository must be owner/name")
    opener = urllib.request.build_opener(AllowlistedRedirect())
    commit_url = f"https://api.github.com/repos/{args.repository}/commits/{args.ref}"
    try:
        with opener.open(_request(commit_url), timeout=30) as response:
            commit_payload = json.load(response)
    except (urllib.error.URLError, json.JSONDecodeError) as exc:
        raise SystemExit(f"GitHub commit resolution failed: {type(exc).__name__}") from exc
    commit = str(commit_payload.get("sha", ""))
    if not COMMIT_PATTERN.fullmatch(commit):
        raise SystemExit("GitHub did not return an immutable commit SHA")
    archive_url = f"https://api.github.com/repos/{args.repository}/tarball/{commit}"
    digest = hashlib.sha256()
    total = 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with (
            opener.open(_request(archive_url), timeout=60) as response,
            args.output.open("wb") as output,
        ):
            final_host = urlparse(response.geturl()).hostname
            if final_host not in ALLOWED_HOSTS:
                raise RuntimeError("snapshot response came from a non-allowlisted host")
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_ARCHIVE_BYTES:
                    raise RuntimeError("snapshot exceeds the 128 MB compressed limit")
                digest.update(chunk)
                output.write(chunk)
    except (urllib.error.URLError, OSError, RuntimeError) as exc:
        args.output.unlink(missing_ok=True)
        raise SystemExit(f"GitHub snapshot download failed: {type(exc).__name__}") from exc
    metadata = {
        "repository": args.repository,
        "requested_ref": args.ref,
        "commit_sha": commit,
        "snapshot_sha256": digest.hexdigest(),
        "bytes": total,
        "api_url": commit_url,
        "archive_url": archive_url,
        "contacted_hosts": sorted(ALLOWED_HOSTS),
        "authentication": "none",
    }
    args.metadata.parent.mkdir(parents=True, exist_ok=True)
    args.metadata.write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        f"PASS snapshot repository={args.repository} commit={commit} "
        f"sha256={digest.hexdigest()} bytes={total}"
    )


if __name__ == "__main__":
    main()
