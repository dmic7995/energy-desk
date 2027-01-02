"""Coinbase Exchange public REST & WebSocket adapter (no API key required).

Endpoints:
- REST: https://api.exchange.coinbase.com/products/{symbol}/trades?limit=1000[&after={trade_id}]
- WS:   wss://ws-feed.exchange.coinbase.com  (channels: matches, heartbeat)

Aggressor convention (matches site/src/tracker/btc_tape.js):
Coinbase reports the MAKER's side on both REST /trades and WS matches:
  maker "buy"  -> aggressor/taker SOLD -> side = -1
  maker "sell" -> aggressor/taker BOUGHT -> side = +1
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Awaitable, Callable, List, Optional, Tuple

import aiohttp

from ..schema import parse_iso_us
from . import AsyncTokenBucket, TickRow, VenueAdapter, register_venue

log = logging.getLogger("tradebot.coinbase")

REST_BASE = "https://api.exchange.coinbase.com"
WS_URL = "wss://ws-feed.exchange.coinbase.com"
USER_AGENT = "energy-desk tradebot (github.com/dmic7995/energy-desk)"


def parse_coinbase_side(maker_side: str) -> int:
    """Convert Coinbase maker side ('buy'|'sell') to taker/aggressor sign (+1 buy, -1 sell)."""
    return -1 if str(maker_side).lower() == "buy" else 1


def parse_rest_trade(item: dict) -> Optional[TickRow]:
    try:
        tid = int(item["trade_id"])
        ts_us = parse_iso_us(item["time"])
        price = float(item["price"])
        size = float(item["size"])
        if price <= 0 or size <= 0:
            return None
        side = parse_coinbase_side(item.get("side", ""))
        return (tid, ts_us, price, size, side)
    except Exception:
        return None


def parse_ws_match(msg: dict, symbol: str) -> Optional[TickRow]:
    if msg.get("type") not in ("match", "last_match"):
        return None
    if msg.get("product_id") != symbol:
        return None
    return parse_rest_trade(msg)


class CoinbaseAdapter(VenueAdapter):
    name = "coinbase"

    def __init__(
        self,
        limiter: Optional[AsyncTokenBucket] = None,
        rest_base: str = REST_BASE,
        ws_url: str = WS_URL,
        on_rate_limit: Optional[Callable[[], None]] = None,
    ):
        self.limiter = limiter or AsyncTokenBucket(rate=7.5, burst=10.0)
        self.rest_base = rest_base.rstrip("/")
        self.ws_url = ws_url
        self.on_rate_limit = on_rate_limit

    async def _get_json(self, session: aiohttp.ClientSession, url: str) -> Tuple[object, aiohttp.CIMultiDictProxy]:
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        for attempt in range(7):
            await self.limiter.acquire()
            try:
                async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=25)) as resp:
                    if resp.status == 429:
                        retry_after = float(resp.headers.get("Retry-After", "2") or 2)
                        if self.on_rate_limit:
                            self.on_rate_limit()
                        log.warning("Coinbase 429 rate-limited; backing off %.1fs", retry_after)
                        await self.limiter.note_rate_limit(retry_after=max(1.5, retry_after))
                        continue
                    if resp.status >= 500:
                        wait = min(30.0, 1.5 * (2 ** attempt))
                        log.warning("Coinbase HTTP %d on %s; retry in %.1fs", resp.status, url, wait)
                        await asyncio.sleep(wait)
                        continue
                    if resp.status == 404:
                        raise FileNotFoundError(f"Coinbase 404 for {url}")
                    resp.raise_for_status()
                    data = await resp.json()
                    await self.limiter.note_success()
                    return data, resp.headers
            except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                if attempt == 6:
                    raise
                wait = min(30.0, 1.5 * (2 ** attempt))
                log.warning("Coinbase network error (%s); retry in %.1fs", type(exc).__name__, wait)
                await asyncio.sleep(wait)
        raise RuntimeError(f"Exhausted retries for {url}")

    async def validate_symbol(self, session: aiohttp.ClientSession, symbol: str) -> Tuple[bool, str]:
        sym = symbol.strip().upper()
        url = f"{self.rest_base}/products/{sym}"
        try:
            data, _ = await self._get_json(session, url)
            if isinstance(data, dict) and data.get("id") == sym:
                status = data.get("status", "unknown")
                return (status == "online", f"{sym} ({status})")
            return (False, f"Unexpected response for {sym}")
        except FileNotFoundError:
            return (False, f"{sym} not found on Coinbase Exchange")
        except Exception as exc:
            return (False, f"Could not verify {sym}: {exc}")

    async def fetch_trades_before(
        self,
        session: aiohttp.ClientSession,
        symbol: str,
        before_id: Optional[int] = None,
        limit: int = 1000,
    ) -> Tuple[List[TickRow], Optional[int]]:
        """Fetch up to `limit` trades strictly older than `before_id` (Coinbase `after` param)."""
        lim = max(1, min(1000, int(limit)))
        url = f"{self.rest_base}/products/{symbol}/trades?limit={lim}"
        if before_id is not None:
            url += f"&after={int(before_id)}"
        data, headers = await self._get_json(session, url)
        if not isinstance(data, list) or not data:
            return [], None
        rows: List[TickRow] = []
        for item in data:
            parsed = parse_rest_trade(item)
            if parsed is not None:
                rows.append(parsed)
        if not rows:
            return [], None
        min_id = min(r[0] for r in rows)
        cb_after = headers.get("cb-after")
        next_cursor = int(cb_after) if cb_after and str(cb_after).isdigit() else min_id
        next_cursor = min(next_cursor, min_id)
        return rows, next_cursor

    async def find_trade_id_at_time(
        self,
        session: aiohttp.ClientSession,
        symbol: str,
        target_ts_us: int,
        hi_id: int,
    ) -> int:
        """Bracket + binary search trade_id whose timestamp is at or just before target_ts_us."""
        async def probe(tid: int) -> Optional[Tuple[int, int]]:
            rows, _ = await self.fetch_trades_before(session, symbol, before_id=tid, limit=1)
            if not rows:
                return None
            return rows[0][0], rows[0][1]

        hi = int(hi_id)
        step = max(500_000, hi // 10)
        lo = max(2, hi - step)
        p = await probe(lo)

        # Expand lower bracket exponentially until lo is older than target_ts_us (or hits id=2)
        while p is not None and p[1] > target_ts_us and lo > 2:
            hi = lo
            step = min(step * 2, 500_000_000)
            lo = max(2, lo - step)
            p = await probe(lo)

        if p is None or lo <= 2:
            return 1

        # Binary search down to ~2,000 trade_id resolution (2 REST pages of safety margin)
        for _ in range(32):
            if hi - lo <= 2000:
                break
            mid = (lo + hi) // 2
            pm = await probe(mid)
            if pm is None or pm[1] < target_ts_us:
                lo = mid
            else:
                hi = mid
        return max(1, lo)

    async def stream_trades(
        self,
        session: aiohttp.ClientSession,
        symbol: str,
        on_trade: Callable[[TickRow], Awaitable[None]],
        on_status: Callable[[str], Awaitable[None]],
        stop_event: asyncio.Event,
    ) -> None:
        retry = 0
        headers = {"User-Agent": USER_AGENT}
        sub_msg = {"type": "subscribe", "product_ids": [symbol], "channels": ["matches", "heartbeat"]}

        while not stop_event.is_set():
            try:
                await on_status("connecting")
                async with session.ws_connect(
                    self.ws_url,
                    headers=headers,
                    heartbeat=20.0,
                    receive_timeout=35.0,
                ) as ws:
                    await ws.send_json(sub_msg)
                    retry = 0
                    await on_status("live")
                    last_wall = time.time()

                    while not stop_event.is_set():
                        try:
                            msg = await asyncio.wait_for(ws.receive(), timeout=20.0)
                        except asyncio.TimeoutError:
                            # Heartbeat channel emits every ~1s; 20s silence indicates dead socket / sleep wake
                            log.warning("%s WS silent for 20s; reconnecting", symbol)
                            break

                        # Detect Mac sleep/wake wall-clock jump
                        now_wall = time.time()
                        if now_wall - last_wall > 25.0:
                            log.info("%s detected %.0fs clock jump (sleep/wake); reconnecting", symbol, now_wall - last_wall)
                            break
                        last_wall = now_wall

                        if msg.type == aiohttp.WSMsgType.TEXT:
                            try:
                                data = json.loads(msg.data)
                            except json.JSONDecodeError:
                                continue
                            if data.get("type") == "error":
                                log.error("%s WS error: %s", symbol, data.get("message"))
                                await on_status(f"error: {str(data.get('message', ''))[:60]}")
                                continue
                            row = parse_ws_match(data, symbol)
                            if row is not None:
                                await on_trade(row)
                        elif msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                            break
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.warning("%s WS disconnected (%s: %s)", symbol, type(exc).__name__, exc)

            if stop_event.is_set():
                break
            wait = min(30.0, 1.0 * (2 ** min(retry, 5)))
            retry += 1
            await on_status(f"reconnecting ({wait:.0f}s)")
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=wait)
            except asyncio.TimeoutError:
                pass
        await on_status("stopped")


register_venue("coinbase", CoinbaseAdapter)
