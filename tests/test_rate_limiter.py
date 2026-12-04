import threading

from app.rate_limiter import TokenBucketRateLimiter


def test_allows_up_to_capacity_then_blocks():
    limiter = TokenBucketRateLimiter(capacity=3, refill_rate=0.0)
    key = "key-x"
    assert [limiter.allow(key) for _ in range(3)] == [True, True, True]
    assert limiter.allow(key) is False


def test_separate_keys_have_separate_buckets():
    limiter = TokenBucketRateLimiter(capacity=1, refill_rate=0.0)
    assert limiter.allow("key-a") is True
    assert limiter.allow("key-b") is True
    assert limiter.allow("key-a") is False


def test_concurrent_requests_never_exceed_capacity():
    """50 threads hammering one key with capacity 10 must admit exactly 10.

    This is the test that actually proves the lock around check-and-decrement
    works: a naive "read tokens, then decrement" split (without holding the
    lock across both steps) lets multiple threads read the same token count
    before any of them writes back, over-admitting requests.
    """
    limiter = TokenBucketRateLimiter(capacity=10, refill_rate=0.0)
    key = "key-concurrent"
    results: list[bool] = []
    results_lock = threading.Lock()

    def worker():
        allowed = limiter.allow(key)
        with results_lock:
            results.append(allowed)

    threads = [threading.Thread(target=worker) for _ in range(50)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert results.count(True) == 10
    assert results.count(False) == 40
