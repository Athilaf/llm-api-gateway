"""Per-API-key cost ledger, derived from provider token usage."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field

from app.providers import PRICING_PER_1K


@dataclass
class _Ledger:
    total_usd: float = 0.0
    request_count: int = 0


class CostTracker:
    def __init__(self):
        self._ledgers: dict[str, _Ledger] = {}
        self._lock = threading.Lock()

    def record(self, api_key: str, model: str, input_tokens: int, output_tokens: int) -> float:
        input_price, output_price = PRICING_PER_1K[model]
        cost = (input_tokens / 1000) * input_price + (output_tokens / 1000) * output_price
        with self._lock:
            ledger = self._ledgers.setdefault(api_key, _Ledger())
            ledger.total_usd += cost
            ledger.request_count += 1
        return cost

    def total_for(self, api_key: str) -> float:
        with self._lock:
            ledger = self._ledgers.get(api_key)
            return 0.0 if ledger is None else ledger.total_usd

    def request_count_for(self, api_key: str) -> int:
        with self._lock:
            ledger = self._ledgers.get(api_key)
            return 0 if ledger is None else ledger.request_count
