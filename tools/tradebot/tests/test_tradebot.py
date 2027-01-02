"""Unit and integration tests for tools/tradebot."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Awaitable, Callable, List, Optional, Tuple

import aiohttp
import polars as pl
import pytest

from tools.tradebot.bars import build_activity_bars, build_bars, build_time_bars, verify_archive
from tools.tradebot.config import BotConfig, TickerSpec, load_config, remove_ticker, upsert_ticker
from tools.tradebot.daemon import SingleInstanceLock, TickerWorker
from tools.tradebot.schema import (
    audit_gaps,
    merge_day_partition,
    parse_iso_us,
    rows_to_df,
    scan_ticks,
    utc_day_from_us,
    write_live_segment,
)
from tools.tradebot.state import StateStore
from tools.tradebot.venues import TickRow, VenueAdapter
from tools.tradebot.venues.coinbase import parse_coinbase_side, parse_rest_trade, parse_ws_match


def _make_tick(tid: int, sec: int, price: float = 50000.0, size: float = 0.1, side: int = 1) -> TickRow:
    return (tid, sec * 1_000_000, price, size, side)


class FakeVenueAdapter(VenueAdapter):
    """In-memory exchange adapter simulating sequential trade_ids, REST pages, and WS jumps."""

    name = "coinbase"

    def __init__(self, all_trades: List[TickRow], ws_stream: List[TickRow]):
        self.by_id = {t[0]: t for t in all_trades}
        self.sorted_desc = sorted(all_trades, key=lambda r: r[0], reverse=True)
        self.ws_stream = list(ws_stream)

    async def validate_symbol(self, session: aiohttp.ClientSession, symbol: str) -> Tuple[bool, str]:
        return (True, f"{symbol} (online)")

    async def fetch_trades_before(
        self,
        session: aiohttp.ClientSession,
        symbol: str,
        before_id: Optional[int] = None,
        limit: int = 1000,
    ) -> Tuple[List[TickRow], Optional[int]]:
        if before_id is None:
            rows = self.sorted_desc[:limit]
        else:
            rows = [r for r in self.sorted_desc if r[0] < before_id][:limit]
        if not rows:
            return [], None
        return rows, min(r[0] for r in rows)

    async def find_trade_id_at_time(
        self,
        session: aiohttp.ClientSession,
        symbol: str,
        target_ts_us: int,
        hi_id: int,
    ) -> int:
        older = [r[0] for r in self.sorted_desc if r[0] <= hi_id and r[1] <= target_ts_us]
        return max(older) if older else min(r[0] for r in self.sorted_desc)

    async def stream_trades(
        self,
        session: aiohttp.ClientSession,
        symbol: str,
        on_trade: Callable[[TickRow], Awaitable[None]],
        on_status: Callable[[str], Awaitable[None]],
        stop_event: asyncio.Event,
    ) -> None:
        await on_status("live")
        for row in self.ws_stream:
            if stop_event.is_set():
                break
            await on_trade(row)
            await asyncio.sleep(0.005)
        await stop_event.wait()
        await on_status("stopped")


def test_coinbase_side_and_timestamp_parsing():
    # Coinbase maker 'buy' -> taker sold (-1); maker 'sell' -> taker bought (+1)
    assert parse_coinbase_side("buy") == -1
    assert parse_coinbase_side("sell") == 1

    ts_us = parse_iso_us("2027-01-02T15:14:48.354282Z")
    dt = datetime.fromtimestamp(ts_us / 1_000_000, tz=timezone.utc)
    assert (dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second, dt.microsecond) == (2027, 1, 2, 15, 14, 48, 354282)
    assert utc_day_from_us(ts_us) == "2027-01-02"

    tr = parse_rest_trade(
        {"trade_id": 100, "time": "2027-01-02T00:00:01.500000Z", "price": "45000.5", "size": "0.25", "side": "buy"}
    )
    assert tr == (100, parse_iso_us("2027-01-02T00:00:01.500000Z"), 45000.5, 0.25, -1)

    ws = parse_ws_match(
        {"type": "match", "product_id": "BTC-USD", "trade_id": 101, "time": "2027-01-02T00:00:02.000000Z", "price": "45001", "size": "0.1", "side": "sell"},
        "BTC-USD",
    )
    assert ws is not None and ws[0] == 101 and ws[4] == 1
    assert parse_ws_match({"type": "heartbeat", "product_id": "BTC-USD"}, "BTC-USD") is None


def test_parquet_atomic_merge_dedupe_and_gap_audit(tmp_path: Path):
    base_sec = int(datetime(2026, 12, 31, 12, 0, 0, tzinfo=timezone.utc).timestamp())
    # Write live segments with overlap and a gap (missing 103, 104)
    write_live_segment(tmp_path, "coinbase", "BTC-USD", "2026-12-31", [_make_tick(101, base_sec), _make_tick(102, base_sec + 1)])
    write_live_segment(tmp_path, "coinbase", "BTC-USD", "2026-12-31", [_make_tick(102, base_sec + 1), _make_tick(105, base_sec + 4)])

    s1 = merge_day_partition(tmp_path, "coinbase", "BTC-USD", "2026-12-31", compact_live=True)
    assert s1 is not None
    assert s1["trade_count"] == 3
    assert s1["internal_gaps"] == 1
    assert s1["gaps"] == [(103, 104)]

    # Fill the missing ids and re-merge
    s2 = merge_day_partition(
        tmp_path,
        "coinbase",
        "BTC-USD",
        "2026-12-31",
        new_rows=[_make_tick(103, base_sec + 2), _make_tick(104, base_sec + 3)],
        compact_live=True,
    )
    assert s2 is not None
    assert s2["trade_count"] == 5
    assert s2["internal_gaps"] == 0

    audit = verify_archive(tmp_path, "BTC-USD")
    assert audit["gap_count"] == 0
    assert audit["total_trades"] == 5


def test_ml4t_dollar_and_time_bars(tmp_path: Path):
    # Four $800 trades against a $1,000 threshold MUST produce TWO $1,600 bars (reset on crossing)
    base_sec = int(datetime(2026, 12, 31, 10, 0, 0, tzinfo=timezone.utc).timestamp())
    rows = [
        _make_tick(1, base_sec + 0, price=100.0, size=8.0, side=1),    # $800 -> bar 0 (cum 800)
        _make_tick(2, base_sec + 10, price=100.0, size=8.0, side=-1),  # $800 -> bar 0 closes at 1600, reset!
        _make_tick(3, base_sec + 20, price=100.0, size=8.0, side=1),   # $800 -> bar 1 (cum 800)
        _make_tick(4, base_sec + 30, price=100.0, size=8.0, side=1),   # $800 -> bar 1 closes at 1600
    ]
    merge_day_partition(tmp_path, "coinbase", "BTC-USD", "2026-12-31", new_rows=rows)

    dbars = build_bars(tmp_path, "BTC-USD", bar_type="dollar", threshold=1000.0)
    assert dbars.height == 2
    assert dbars["dollar_volume"].to_list() == [1600.0, 1600.0]
    assert dbars["delta"].to_list() == [0.0, 16.0]
    assert dbars["vwap"].to_list() == [100.0, 100.0]

    tbars = build_bars(tmp_path, "BTC-USD", bar_type="time", every="1m")
    assert tbars.height == 1
    assert tbars["trade_count"][0] == 4
    assert tbars["buy_volume"][0] == pytest.approx(24.0)
    assert tbars["sell_volume"][0] == pytest.approx(8.0)
    assert tbars["delta"][0] == pytest.approx(16.0)


def test_config_and_lock(tmp_path: Path):
    cfg = load_config(data_dir=tmp_path, create_default=True)
    assert len(cfg.tickers) == 1 and cfg.tickers[0].symbol == "BTC-USD"

    upsert_ticker(cfg, "eth-usd", lookback_days=180)
    cfg2 = load_config(data_dir=tmp_path, create_default=False)
    assert [t.symbol for t in cfg2.tickers] == ["BTC-USD", "ETH-USD"]

    assert remove_ticker(cfg2, "ETH-USD") is True
    assert [t.symbol for t in load_config(data_dir=tmp_path).tickers] == ["BTC-USD"]

    lock1 = SingleInstanceLock(tmp_path / "tradebot.lock")
    lock2 = SingleInstanceLock(tmp_path / "tradebot.lock")
    lock1.acquire()
    with pytest.raises(RuntimeError):
        lock2.acquire()
    lock1.release()
    lock2.acquire()
    lock2.release()


def test_daemon_worker_live_gap_fill_and_backfill(tmp_path: Path):
    """End-to-end test: WS skips IDs 1002..1005, daemon auto-fills gap AND backfills 950..1000."""
    now_sec = int(datetime.now(timezone.utc).timestamp())
    # Create 60 contiguous trades: ids 950..1009 spanning the last few minutes
    all_trades = [_make_tick(950 + i, now_sec - (60 - i), price=47000.0 + i, size=0.05, side=1 if i % 2 == 0 else -1) for i in range(60)]
    # WS delivers 1001, then jumps to 1006..1009 (simulating missed trades 1002..1005 during disconnect)
    ws_trades = [t for t in all_trades if t[0] in (1001, 1006, 1007, 1008, 1009)]

    cfg = BotConfig(
        data_dir=str(tmp_path),
        flush_interval_sec=0.1,
        flush_batch_size=10,
        backfill_flush_trades=20,
        compact_interval_sec=60.0,
        tickers=[TickerSpec(symbol="BTC-USD", venue="coinbase", lookback_days=1, enabled=True)],
    )
    state = StateStore(tmp_path / "state.db")
    adapter = FakeVenueAdapter(all_trades=all_trades, ws_stream=ws_trades)

    async def _run():
        stop = asyncio.Event()
        async with aiohttp.ClientSession() as session:
            worker = TickerWorker(cfg.tickers[0], cfg, state, adapter, session, stop)
            worker.start()
            # Wait until backfill finishes and pending gaps hit 0
            for _ in range(100):
                row = state.get_ticker("coinbase", "BTC-USD")
                pend_n, _ = state.pending_gap_stats("coinbase", "BTC-USD")
                if row and row["backfill_done"] == 1 and pend_n == 0 and (row["live_last_id"] or 0) >= 1009:
                    break
                await asyncio.sleep(0.05)
            stop.set()
            await worker.stop()

    asyncio.run(_run())
    state.close()

    audit = verify_archive(tmp_path, "BTC-USD")
    assert audit["gap_count"] == 0
    assert audit["total_trades"] == 60
    df = scan_ticks(tmp_path, "BTC-USD").collect()
    assert df["trade_id"].to_list() == list(range(950, 1010))
