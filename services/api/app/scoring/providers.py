from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Protocol, cast
from urllib.request import Request, urlopen

from app.core.resilience import CircuitBreaker


class ProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class ProviderUsage:
    input_tokens: int
    output_tokens: int
    cached_input_tokens: int = 0


@dataclass(frozen=True)
class ProviderResponse:
    content: str
    usage: ProviderUsage


class ScoringProvider(Protocol):
    name: str
    model: str

    def score(self, prompt: str, schema: dict[str, Any]) -> ProviderResponse: ...


class CircuitProtectedProvider:
    def __init__(self, provider: ScoringProvider, breaker: CircuitBreaker | None = None) -> None:
        self._provider = provider
        self._breaker = breaker or CircuitBreaker()
        self.name, self.model = provider.name, provider.model

    def score(self, prompt: str, schema: dict[str, Any]) -> ProviderResponse:
        if not self._breaker.allow():
            raise ProviderError("provider_circuit_open")
        try:
            response = self._provider.score(prompt, schema)
        except ProviderError:
            self._breaker.failure()
            raise
        self._breaker.success()
        return response


def _post(
    url: str, headers: dict[str, str], body: dict[str, Any], timeout: float
) -> dict[str, Any]:
    request = Request(
        url,
        data=json.dumps(body).encode(),
        headers={**headers, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return cast(dict[str, Any], json.loads(response.read()))
    except Exception as exc:
        raise ProviderError(type(exc).__name__) from exc


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash", timeout: float = 30) -> None:
        self._api_key, self.model, self._timeout = api_key, model, timeout

    def score(self, prompt: str, schema: dict[str, Any]) -> ProviderResponse:
        data = _post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            {"x-goog-api-key": self._api_key},
            {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0,
                    "responseMimeType": "application/json",
                    "responseJsonSchema": schema,
                },
            },
            self._timeout,
        )
        try:
            usage = data.get("usageMetadata", {})
            return ProviderResponse(
                data["candidates"][0]["content"]["parts"][0]["text"],
                ProviderUsage(
                    int(usage.get("promptTokenCount", 0)),
                    int(usage.get("candidatesTokenCount", 0)),
                    int(usage.get("cachedContentTokenCount", 0)),
                ),
            )
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderError("invalid_gemini_response") from exc


class GroqProvider:
    name = "groq"

    def __init__(
        self, api_key: str, model: str = "openai/gpt-oss-20b", timeout: float = 30
    ) -> None:
        self._api_key, self.model, self._timeout = api_key, model, timeout

    def score(self, prompt: str, schema: dict[str, Any]) -> ProviderResponse:
        data = _post(
            "https://api.groq.com/openai/v1/chat/completions",
            {"Authorization": f"Bearer {self._api_key}"},
            {
                "model": self.model,
                "temperature": 0,
                "messages": [{"role": "user", "content": prompt}],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": "opportunity_score", "strict": True, "schema": schema},
                },
            },
            self._timeout,
        )
        try:
            usage = data.get("usage", {})
            cached = usage.get("prompt_tokens_details", {}).get("cached_tokens", 0)
            return ProviderResponse(
                data["choices"][0]["message"]["content"],
                ProviderUsage(
                    int(usage.get("prompt_tokens", 0)),
                    int(usage.get("completion_tokens", 0)),
                    int(cached),
                ),
            )
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderError("invalid_groq_response") from exc


def providers_from_environment() -> tuple[CircuitProtectedProvider, CircuitProtectedProvider]:
    """Load credentials only at scoring time; values are never returned or logged."""
    gemini_key = os.environ.get("GEMINI_API_KEY")
    groq_key = os.environ.get("GROQ_API_KEY")
    if not gemini_key or not groq_key:
        raise RuntimeError("GEMINI_API_KEY and GROQ_API_KEY must be configured locally")
    return (
        CircuitProtectedProvider(GeminiProvider(gemini_key)),
        CircuitProtectedProvider(GroqProvider(groq_key)),
    )
