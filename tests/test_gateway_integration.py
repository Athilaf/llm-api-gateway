from fastapi.testclient import TestClient

from app.gateway import build_app
from app.rate_limiter import TokenBucketRateLimiter

HEADERS = {"x-api-key": "key-alice"}
BODY = {
    "model": "fast-small",
    "messages": [{"role": "user", "content": "hello gateway"}],
    "temperature": 0.0,
}


def make_client():
    app = build_app(rate_limiter=TokenBucketRateLimiter(capacity=5, refill_rate=0.0))
    return TestClient(app)


def test_rejects_unknown_api_key():
    client = make_client()
    resp = client.post("/v1/chat/completions", json=BODY, headers={"x-api-key": "nope"})
    assert resp.status_code == 401


def test_first_request_is_cache_miss_second_is_hit():
    client = make_client()
    first = client.post("/v1/chat/completions", json=BODY, headers=HEADERS)
    assert first.status_code == 200
    assert first.json()["cache_hit"] is False

    second = client.post("/v1/chat/completions", json=BODY, headers=HEADERS)
    assert second.status_code == 200
    assert second.json()["cache_hit"] is True
    assert second.json()["content"] == first.json()["content"]


def test_different_model_same_prompt_is_not_a_cache_hit():
    client = make_client()
    first = client.post("/v1/chat/completions", json=BODY, headers=HEADERS)
    assert first.json()["cache_hit"] is False

    other_model_body = {**BODY, "model": "fast-large"}
    second = client.post("/v1/chat/completions", json=other_model_body, headers=HEADERS)
    assert second.status_code == 200
    assert second.json()["cache_hit"] is False
    assert second.json()["model"] == "fast-large"


def test_rate_limit_returns_429_after_capacity_exhausted():
    client = make_client()
    for _ in range(5):
        resp = client.post("/v1/chat/completions", json=BODY, headers=HEADERS)
        assert resp.status_code == 200
    blocked = client.post("/v1/chat/completions", json=BODY, headers=HEADERS)
    assert blocked.status_code == 429


def test_usage_endpoint_reports_cost_and_count():
    client = make_client()
    client.post("/v1/chat/completions", json=BODY, headers=HEADERS)
    usage = client.get("/v1/usage", headers=HEADERS)
    assert usage.status_code == 200
    data = usage.json()
    assert data["request_count"] == 1
    assert data["total_usd"] > 0
