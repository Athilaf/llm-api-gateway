"""Mock upstream LLM providers.

No real network calls — this is a portfolio demo of gateway *logic*
(routing, fallback, cost accounting), not a wrapper around a specific
vendor SDK. Each provider simulates token usage deterministically from
input length so tests are reproducible without mocking HTTP.
"""
from __future__ import annotations

from dataclasses import dataclass


class ProviderError(Exception):
    pass


@dataclass
class CompletionResult:
    provider: str
    model: str
    content: str
    input_tokens: int
    output_tokens: int


# USD per 1K tokens, (input, output). Illustrative, not real vendor pricing.
PRICING_PER_1K: dict[str, tuple[float, float]] = {
    "fast-small": (0.0001, 0.0002),
    "fast-large": (0.0005, 0.0015),
    "quality-large": (0.003, 0.012),
}


class MockProvider:
    """A single upstream that can be told to fail, to simulate an outage."""

    def __init__(self, name: str, supported_models: set[str], healthy: bool = True):
        self.name = name
        self.supported_models = supported_models
        self.healthy = healthy

    def complete(self, model: str, messages: list[dict[str, str]]) -> CompletionResult:
        if not self.healthy:
            raise ProviderError(f"{self.name} is unavailable")
        if model not in self.supported_models:
            raise ProviderError(f"{self.name} does not serve model {model}")
        prompt = " ".join(m["content"] for m in messages)
        input_tokens = max(1, len(prompt.split()))
        output_tokens = max(1, input_tokens // 2)
        content = f"[{self.name}/{model}] reply to: {prompt[:60]}"
        return CompletionResult(
            provider=self.name,
            model=model,
            content=content,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )


class ProviderRouter:
    """Tries providers in order for a given model; falls back on failure."""

    def __init__(self, providers: list[MockProvider]):
        self._providers = providers

    def route(self, model: str, messages: list[dict[str, str]]) -> CompletionResult:
        last_error: Exception | None = None
        tried = False
        for provider in self._providers:
            if model not in provider.supported_models:
                continue
            tried = True
            try:
                return provider.complete(model, messages)
            except ProviderError as exc:
                last_error = exc
                continue
        if not tried:
            raise ProviderError(f"no provider supports model {model}")
        raise ProviderError(f"all providers failed for model {model}: {last_error}")
