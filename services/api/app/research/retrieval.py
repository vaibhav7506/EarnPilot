from __future__ import annotations

import ipaddress
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Protocol


class RetrievalError(RuntimeError):
    pass


@dataclass(frozen=True)
class RetrievedDocument:
    url: str
    title: str | None
    publisher: str
    retrieved_at: datetime
    media_type: str
    status_code: int
    content: str
    byte_size: int


class ResearchRetriever(Protocol):
    def retrieve(self, url: str) -> RetrievedDocument: ...


def validate_public_url(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username:
        raise RetrievalError("research sources must be public HTTP(S) URLs")
    if parsed.port not in {None, 80, 443}:
        raise RetrievalError("non-standard source ports are forbidden")
    try:
        addresses = {
            ipaddress.ip_address(item[4][0])
            for item in socket.getaddrinfo(parsed.hostname, parsed.port or 443)
        }
    except socket.gaierror as exc:
        raise RetrievalError("source hostname could not be resolved") from exc
    if not addresses or any(
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
        or address.is_multicast
        or address.is_unspecified
        for address in addresses
    ):
        raise RetrievalError("source resolved to a non-public address")
    path = parsed.path or "/"
    return urllib.parse.urlunsplit(
        (parsed.scheme.lower(), parsed.netloc.lower(), path, parsed.query, "")
    )


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hidden = 0
        self.parts: list[str] = []
        self.title_parts: list[str] = []
        self.in_title = False

    def handle_starttag(self, tag: str, _attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript"}:
            self.hidden += 1
        if tag == "title":
            self.in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self.hidden:
            self.hidden -= 1
        if tag == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.hidden:
            return
        text = " ".join(data.split())
        if text:
            self.parts.append(text)
            if self.in_title:
                self.title_parts.append(text)


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        validate_public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class PublicWebRetriever:
    def __init__(self, *, timeout: float = 20, max_bytes: int = 1_000_000) -> None:
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.opener = urllib.request.build_opener(_SafeRedirectHandler())

    def retrieve(self, url: str) -> RetrievedDocument:
        safe_url = validate_public_url(url)
        request = urllib.request.Request(
            safe_url,
            headers={"User-Agent": "EarnPilot-Research/1.0", "Accept": "text/html,text/plain"},
            method="GET",
        )
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                final_url = validate_public_url(response.geturl())
                media_type = response.headers.get_content_type()
                if media_type not in {"text/html", "text/plain", "application/json"}:
                    raise RetrievalError("source content type is not extractable text")
                raw = response.read(self.max_bytes + 1)
                if len(raw) > self.max_bytes:
                    raise RetrievalError("source exceeds retrieval size limit")
                text = raw.decode(
                    response.headers.get_content_charset() or "utf-8", errors="replace"
                )
                if response.status in {401, 403}:
                    raise RetrievalError("login-walled source is not permitted")
        except urllib.error.HTTPError as exc:
            if exc.code in {401, 403}:
                raise RetrievalError("login-walled source is not permitted") from exc
            raise RetrievalError(f"source returned HTTP {exc.code}") from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            raise RetrievalError("public source retrieval failed") from exc
        title: str | None = None
        if media_type == "text/html":
            parser = _TextExtractor()
            parser.feed(text)
            content = "\n".join(parser.parts)
            title = " ".join(parser.title_parts) or None
        else:
            content = "\n".join(line.strip() for line in text.splitlines() if line.strip())
        lowered = content[:4000].lower()
        if "sign in to continue" in lowered or "log in to continue" in lowered:
            raise RetrievalError("login-walled source is not permitted")
        host = urllib.parse.urlsplit(final_url).hostname or "unknown"
        return RetrievedDocument(
            final_url,
            title,
            host,
            datetime.now(UTC),
            media_type,
            200,
            content,
            len(raw),
        )
