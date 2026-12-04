from __future__ import annotations

import hashlib
import hmac
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import PurePosixPath
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen


class R2StorageError(RuntimeError):
    """A redacted R2 operation failure."""

    def __init__(self, status_code: int) -> None:
        self.status_code = status_code
        super().__init__(f"R2 request failed with HTTP {status_code}")


Transport = Callable[[Request, float], tuple[int, bytes]]


def _default_transport(request: Request, timeout: float) -> tuple[int, bytes]:
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except HTTPError as exc:
        raise R2StorageError(exc.code) from exc


def _artifact_key(key: str) -> str:
    logical = PurePosixPath(key)
    if not key or logical.is_absolute() or ".." in logical.parts or "\\" in key:
        raise ValueError("Artifact key must be a relative POSIX path")
    return "/".join(quote(part, safe="-_.~") for part in logical.parts)


def _signing_key(secret: str, date: str) -> bytes:
    date_key = hmac.new(f"AWS4{secret}".encode(), date.encode(), hashlib.sha256).digest()
    region_key = hmac.new(date_key, b"auto", hashlib.sha256).digest()
    service_key = hmac.new(region_key, b"s3", hashlib.sha256).digest()
    return hmac.new(service_key, b"aws4_request", hashlib.sha256).digest()


class R2ArtifactStorage:
    def __init__(
        self,
        *,
        account_id: str,
        bucket: str,
        access_key_id: str,
        secret_access_key: str,
        transport: Transport = _default_transport,
        timeout_seconds: float = 30,
    ) -> None:
        self._host = f"{account_id}.r2.cloudflarestorage.com"
        self._bucket = quote(bucket, safe="-_.~")
        self._access_key_id = access_key_id
        self._secret_access_key = secret_access_key
        self._transport = transport
        self._timeout_seconds = timeout_seconds

    def _url(self, key: str) -> str:
        return f"https://{self._host}/{self._bucket}/{_artifact_key(key)}"

    def _headers(
        self,
        method: str,
        key: str,
        content: bytes,
        *,
        now: datetime | None = None,
    ) -> Mapping[str, str]:
        moment = (now or datetime.now(UTC)).astimezone(UTC)
        amz_date = moment.strftime("%Y%m%dT%H%M%SZ")
        date = moment.strftime("%Y%m%d")
        payload_hash = hashlib.sha256(content).hexdigest()
        canonical_uri = f"/{self._bucket}/{_artifact_key(key)}"
        canonical_headers = (
            f"host:{self._host}\nx-amz-content-sha256:{payload_hash}\nx-amz-date:{amz_date}\n"
        )
        signed_headers = "host;x-amz-content-sha256;x-amz-date"
        canonical_request = "\n".join(
            [method, canonical_uri, "", canonical_headers, signed_headers, payload_hash]
        )
        scope = f"{date}/auto/s3/aws4_request"
        string_to_sign = "\n".join(
            [
                "AWS4-HMAC-SHA256",
                amz_date,
                scope,
                hashlib.sha256(canonical_request.encode()).hexdigest(),
            ]
        )
        signature = hmac.new(
            _signing_key(self._secret_access_key, date),
            string_to_sign.encode(),
            hashlib.sha256,
        ).hexdigest()
        return {
            "Host": self._host,
            "x-amz-content-sha256": payload_hash,
            "x-amz-date": amz_date,
            "Authorization": (
                "AWS4-HMAC-SHA256 "
                f"Credential={self._access_key_id}/{scope},"
                f"SignedHeaders={signed_headers},Signature={signature}"
            ),
        }

    def _request(self, method: str, key: str, content: bytes = b"") -> bytes:
        request = Request(
            self._url(key),
            data=content if method == "PUT" else None,
            method=method,
            headers=dict(self._headers(method, key, content)),
        )
        status, body = self._transport(request, self._timeout_seconds)
        expected = {"PUT": {200}, "GET": {200}, "DELETE": {200, 204}}[method]
        if status not in expected:
            raise R2StorageError(status)
        return body

    def put(self, key: str, content: bytes) -> None:
        self._request("PUT", key, content)

    def get(self, key: str) -> bytes:
        return self._request("GET", key)

    def delete(self, key: str) -> None:
        self._request("DELETE", key)

    def presign(
        self,
        method: str,
        key: str,
        *,
        expires_seconds: int = 300,
        now: datetime | None = None,
    ) -> str:
        if method not in {"GET", "PUT"}:
            raise ValueError("Only scoped GET and PUT presigned URLs are supported")
        if not 1 <= expires_seconds <= 900:
            raise ValueError("Runner artifact URL expiry must be between 1 and 900 seconds")
        moment = (now or datetime.now(UTC)).astimezone(UTC)
        amz_date = moment.strftime("%Y%m%dT%H%M%SZ")
        date = moment.strftime("%Y%m%d")
        scope = f"{date}/auto/s3/aws4_request"
        parameters = {
            "X-Amz-Algorithm": "AWS4-HMAC-SHA256",
            "X-Amz-Credential": f"{self._access_key_id}/{scope}",
            "X-Amz-Date": amz_date,
            "X-Amz-Expires": str(expires_seconds),
            "X-Amz-SignedHeaders": "host",
        }
        canonical_query = urlencode(sorted(parameters.items()), quote_via=quote, safe="-_.~")
        canonical_request = "\n".join(
            [
                method,
                f"/{self._bucket}/{_artifact_key(key)}",
                canonical_query,
                f"host:{self._host}\n",
                "host",
                "UNSIGNED-PAYLOAD",
            ]
        )
        string_to_sign = "\n".join(
            [
                "AWS4-HMAC-SHA256",
                amz_date,
                scope,
                hashlib.sha256(canonical_request.encode()).hexdigest(),
            ]
        )
        signature = hmac.new(
            _signing_key(self._secret_access_key, date),
            string_to_sign.encode(),
            hashlib.sha256,
        ).hexdigest()
        return f"{self._url(key)}?{canonical_query}&X-Amz-Signature={signature}"
