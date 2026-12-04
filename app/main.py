"""Entrypoint: `uvicorn app.main:app`."""
from app.gateway import build_app
from app.rate_limiter import TokenBucketRateLimiter

app = build_app(rate_limiter=TokenBucketRateLimiter(capacity=20, refill_rate=5.0))
