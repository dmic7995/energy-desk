"""Venue adapter protocol and registry for multi-exchange / multi-asset extensibility."""
from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import Awaitable, Callable, Dict, List, Optional, Tuple

import aiohttp

# Canonical raw tick tuple: (trade_id, ts_us, price, size, side)
# side: +1 = taker buy (aggressor lifted offer), -1 = taker sell (aggressor hit bid)
TickRow = Tuple[int, int, float, float, int]


class AsyncTokenBucket:
    """Adaptive async token-bucket rate limiter shared across all REST tasks for a venue."""

    def __init__(self, rate: float = 7.5, burst: float = 10.0, min_rate: float = 1.5):
        self.target_rate = max(0.5, float(rate))
        self.rate = self.target_rate
        self.min_rate = min(self.target_rate, float(min_rate))
        self.burst = max(1.0, float(burst))
        self.tokens = self.burst
        self.updated = 0.0
        self._lock = asyncio.Lock()
        self._clean_streak = 0

    async def acquire(self) -> None:
        while True:
            async with self._lock:
                now = asyncio.get_running_loop().time()
                if self.updated == 0.0:
                    self.updated = now
                elapsed = max(0.0, now - self.updated)
                self.tokens = min(self.burst, self.tokens + elapsed * self.rate)
                self.updated = now
                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    return
                wait = (1.0 - self.tokens) / self.rate
            await asyncio.sleep(wait)

    async def note_rate_limit(self, retry_after: float = 0.0) -> None:
        async with self._lock:
            self._clean_streak = 0
            self.rate = max(self.min_rate, self.rate * 0.65)
            self.tokens = 0.0
        if retry_after > 0:
            await asyncio.sleep(min(60.0, retry_after))

    async def note_success(self) -> None:
        async with self._lock:
            self._clean_streak += 1
            if self._clean_streak >= 40 and self.rate < self.target_rate:
                self.rate = min(self.target_rate, self.rate * 1.1)
                self._clean_streak = 0


class VenueAdapter(ABC):
    """Abstract interface that any exchange / market-data venue implements."""

    name: str

    @abstractmethod
    async def validate_symbol(self, session: aiohttp.ClientSession, symbol: str) -> Tuple[bool, str]:
        """Verify that symbol exists and is tradable on this venue."""

    @abstractmethod
    async def fetch_trades_before(
        self,
        session: aiohttp.ClientSession,
        symbol: str,
        before_id: Optional[int] = None,
        limit: int = 1000,
    ) -> Tuple[List[TickRow], Optional[int]]:
        """Fetch up to `limit` trades strictly older than `before_id` (or latest if None).

        Returns (rows, next_before_id).
        """

    @abstractmethod
    async def find_trade_id_at_time(
        self,
        session: aiohttp.ClientSession,
        symbol: str,
        target_ts_us: int,
        hi_id: int,
    ) -> int:
        """Locate the approximate trade_id at or just before `target_ts_us`."""

    @abstractmethod
    async def stream_trades(
        self,
        session: aiohttp.ClientSession,
        symbol: str,
        on_trade: Callable[[TickRow], Awaitable[None]],
        on_status: Callable[[str], Awaitable[None]],
        stop_event: asyncio.Event,
    ) -> None:
        """Stream live trades continuously until `stop_event` is set."""


_REGISTRY: Dict[str, Callable[..., VenueAdapter]] = {}


def register_venue(name: str, factory: Callable[..., VenueAdapter]) -> None:
    _REGISTRY[name.lower()] = factory


def get_venue(name: str, **kwargs) -> VenueAdapter:
    key = name.lower()
    if key not in _REGISTRY:
        raise ValueError(f"Unknown venue {name!r}; available: {sorted(_REGISTRY)}")
    return _REGISTRY[key](**kwargs)


# Ensure built-in venues register on import
from . import coinbase as _coinbase  # noqa: E402,F401
