import pytest

from app.cost_tracker import CostTracker


def test_record_computes_cost_from_pricing_table():
    tracker = CostTracker()
    cost = tracker.record("key-a", "fast-small", input_tokens=1000, output_tokens=1000)
    assert cost == pytest.approx(0.0001 + 0.0002)


def test_total_accumulates_across_requests():
    tracker = CostTracker()
    tracker.record("key-a", "fast-small", input_tokens=1000, output_tokens=0)
    tracker.record("key-a", "fast-small", input_tokens=1000, output_tokens=0)
    assert tracker.total_for("key-a") == pytest.approx(0.0002)
    assert tracker.request_count_for("key-a") == 2


def test_ledgers_are_isolated_per_key():
    tracker = CostTracker()
    tracker.record("key-a", "fast-small", input_tokens=1000, output_tokens=0)
    assert tracker.total_for("key-b") == 0.0
    assert tracker.request_count_for("key-b") == 0
