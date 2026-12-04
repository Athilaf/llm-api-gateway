"""FastAPI gateway: auth -> rate limit -> cache -> provider routing -> cost tracking."""
from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from app.cache import ResponseCache, make_cache_key
from app.cost_tracker import CostTracker
from app.providers import MockProvider, ProviderError, ProviderRouter

VALID_API_KEYS = {"key-alice", "key-bob"}


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str
    messages: list[ChatMessage]
    temperature: float = 0.0


def build_app(
    rate_limiter,
    cache: ResponseCache | None = None,
    cost_tracker: CostTracker | None = None,
    router: ProviderRouter | None = None,
) -> FastAPI:
    app = FastAPI(title="LLM API Gateway")
    cache = cache or ResponseCache()
    cost_tracker = cost_tracker or CostTracker()
    router = router or ProviderRouter(
        [
            MockProvider("provider-a", {"fast-small", "fast-large"}),
            MockProvider("provider-b", {"fast-large", "quality-large"}),
        ]
    )

    @app.post("/v1/chat/completions")
    def chat_completions(body: ChatRequest, x_api_key: str = Header(...)):
        if x_api_key not in VALID_API_KEYS:
            raise HTTPException(status_code=401, detail="invalid API key")

        if not rate_limiter.allow(x_api_key):
            raise HTTPException(status_code=429, detail="rate limit exceeded")

        messages = [m.model_dump() for m in body.messages]
        cache_key = make_cache_key(body.model, messages, body.temperature)
        cached = cache.get(cache_key)
        if cached is not None:
            return {**cached, "cache_hit": True}

        try:
            result = router.route(body.model, messages)
        except ProviderError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        cost = cost_tracker.record(
            x_api_key, result.model, result.input_tokens, result.output_tokens
        )
        response = {
            "provider": result.provider,
            "model": result.model,
            "content": result.content,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "cost_usd": round(cost, 8),
            "cache_hit": False,
        }
        cache.set(cache_key, {k: v for k, v in response.items() if k != "cache_hit"})
        return response

    @app.get("/v1/usage")
    def usage(x_api_key: str = Header(...)):
        if x_api_key not in VALID_API_KEYS:
            raise HTTPException(status_code=401, detail="invalid API key")
        return {
            "total_usd": round(cost_tracker.total_for(x_api_key), 8),
            "request_count": cost_tracker.request_count_for(x_api_key),
            "tokens_remaining": rate_limiter.tokens_remaining(x_api_key),
        }

    return app
