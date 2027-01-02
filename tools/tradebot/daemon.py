"""Autonomous async collector daemon: live WS streaming + gap-filling + historical backfill."""
from __future__ import annotations

import asyncio
import fcntl
import logging
import os
import signal
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import aiohttp

from .config import BotConfig, TickerSpec, load_config
from .schema import (
    group_rows_by_day,
    live_segment_dir,
    merge_day_partition,
    utc_day_from_us,
    write_live_segment,
)
from .state import StateStore
from .venues import AsyncTokenBucket, TickRow, VenueAdapter, get_venue

log = logging.getLogger("tradebot.daemon")


class SingleInstanceLock:
    """Exclusive non-blocking flock so only one daemon owns a given data_dir."""

    def __init__(self, lock_path: Path):
        self.lock_path = lock_path
        self._fp = None

    def acquire(self) -> None:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        fp = self.lock_path.open("a+", encoding="utf-8")
        try:
            fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            fp.close()
            raise RuntimeError(f"Another tradebot daemon is already running (lock: {self.lock_path})")
        fp.seek(0)
        fp.truncate()
        fp.write(f"{os.getpid()}\n")
        fp.flush()
        self._fp = fp

    def release(self) -> None:
        if self._fp is not None:
            try:
                fcntl.flock(self._fp.fileno(), fcntl.LOCK_UN)
                self._fp.close()
            except OSError:
                pass
            self._fp = None


class TickerWorker:
    """Owns live WS capture, gap filling, historical backfill, and compaction for one ticker."""

    def __init__(
        self,
        spec: TickerSpec,
        cfg: BotConfig,
        state: StateStore,
        adapter: VenueAdapter,
        session: aiohttp.ClientSession,
        stop_event: asyncio.Event,
    ):
        self.spec = spec
        self.cfg = cfg
        self.state = state
        self.adapter = adapter
        self.session = session
        self.stop_event = stop_event
        self.ticker_stop = asyncio.Event()

        self._live_buf: List[TickRow] = []
        self._live_lock = asyncio.Lock()
        self._last_flush = time.monotonic()
        self._live_last_id: Optional[int] = None
        self._live_first_id: Optional[int] = None
        self._live_last_ts_us: Optional[int] = None
        self._tasks: List[asyncio.Task] = []
        self._boot_ready = asyncio.Event()

    @property
    def key(self) -> Tuple[str, str]:
        return (self.spec.venue, self.spec.symbol)

    def _should_stop(self) -> bool:
        return self.stop_event.is_set() or self.ticker_stop.is_set()

    def start(self) -> None:
        row = self.state.ensure_ticker(self.spec.venue, self.spec.symbol, self.spec.lookback_days)
        self._live_last_id = row["live_last_id"]
        self._live_first_id = row["live_first_id"]
        self._live_last_ts_us = row["live_last_ts_us"]
        self._tasks = [
            asyncio.create_task(self._live_loop(), name=f"ws:{self.spec.symbol}"),
            asyncio.create_task(self._flush_loop(), name=f"flush:{self.spec.symbol}"),
            asyncio.create_task(self._rest_loop(), name=f"rest:{self.spec.symbol}"),
            asyncio.create_task(self._compact_loop(), name=f"compact:{self.spec.symbol}"),
        ]

    async def stop(self) -> None:
        self.ticker_stop.set()
        for t in self._tasks:
            t.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        await self.flush_live(force=True)
        await self._compact_and_record()
        self.state.update_ticker(self.spec.venue, self.spec.symbol, ws_status="stopped")

    async def _on_ws_status(self, status: str) -> None:
        if status.startswith("reconnecting"):
            self.state.increment_ticker(self.spec.venue, self.spec.symbol, ws_reconnects=1)
        self.state.update_ticker(self.spec.venue, self.spec.symbol, ws_status=status)

    async def _on_ws_trade(self, row: TickRow) -> None:
        tid, ts_us = row[0], row[1]
        async with self._live_lock:
            if self._live_last_id is not None:
                if tid <= self._live_last_id:
                    return  # duplicate / replay
                if tid > self._live_last_id + 1:
                    gap_lo = self._live_last_id + 1
                    gap_hi = tid - 1
                    added = self.state.add_gap(
                        self.spec.venue, self.spec.symbol, gap_lo, gap_hi, reason="ws_jump"
                    )
                    if added:
                        log.info(
                            "%s queued WS gap [%d..%d] (%d trades)",
                            self.spec.symbol,
                            gap_lo,
                            gap_hi,
                            gap_hi - gap_lo + 1,
                        )
            else:
                self._live_first_id = tid
            self._live_last_id = tid
            self._live_last_ts_us = ts_us
            self._live_buf.append(row)
            should_flush = len(self._live_buf) >= self.cfg.flush_batch_size
        if not self._boot_ready.is_set():
            self._boot_ready.set()
        if should_flush:
            await self.flush_live(force=True)

    async def flush_live(self, force: bool = False) -> int:
        async with self._live_lock:
            if not self._live_buf:
                return 0
            if not force and (time.monotonic() - self._last_flush) < self.cfg.flush_interval_sec:
                return 0
            batch = self._live_buf
            self._live_buf = []
            self._last_flush = time.monotonic()
            last_id = self._live_last_id
            first_id = self._live_first_id
            last_ts = self._live_last_ts_us

        by_day = group_rows_by_day(batch)
        for day, rows in by_day.items():
            await asyncio.to_thread(
                write_live_segment, self.cfg.data_path, self.spec.venue, self.spec.symbol, day, rows
            )
        self.state.update_ticker(
            self.spec.venue,
            self.spec.symbol,
            live_first_id=first_id,
            live_last_id=last_id,
            live_last_ts_us=last_ts,
        )
        self.state.increment_ticker(self.spec.venue, self.spec.symbol, ws_trades=len(batch))
        return len(batch)

    async def _live_loop(self) -> None:
        combined_stop = asyncio.Event()

        async def _watch_stops():
            while not self._should_stop():
                await asyncio.sleep(0.5)
            combined_stop.set()

        watcher = asyncio.create_task(_watch_stops())
        try:
            await self.adapter.stream_trades(
                self.session,
                self.spec.symbol,
                on_trade=self._on_ws_trade,
                on_status=self._on_ws_status,
                stop_event=combined_stop,
            )
        finally:
            watcher.cancel()

    async def _flush_loop(self) -> None:
        while not self._should_stop():
            await asyncio.sleep(min(5.0, max(1.0, self.cfg.flush_interval_sec / 3)))
            try:
                await self.flush_live(force=False)
            except Exception as exc:
                log.exception("%s live flush error: %s", self.spec.symbol, exc)
                self.state.update_ticker(self.spec.venue, self.spec.symbol, last_error=f"flush: {exc}")

    async def _init_backfill_bounds(self) -> Optional[dict]:
        """Initialize target_start_id and backfill_cursor_id if not yet computed."""
        row = self.state.get_ticker(self.spec.venue, self.spec.symbol)
        if row is None:
            return None

        # Wait briefly for WS to emit a first live trade so backfill starts cleanly right behind it
        if row["backfill_cursor_id"] is None and not self._boot_ready.is_set():
            try:
                await asyncio.wait_for(self._boot_ready.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                pass

        row = self.state.get_ticker(self.spec.venue, self.spec.symbol)
        latest_id = row["backfill_cursor_id"] or self._live_first_id or self._live_last_id
        if latest_id is None:
            latest_rows, _ = await self.adapter.fetch_trades_before(
                self.session, self.spec.symbol, before_id=None, limit=5
            )
            if not latest_rows:
                return None
            latest_id = max(r[0] for r in latest_rows)
            latest_ts = max(r[1] for r in latest_rows)
            if self._live_last_id is None:
                self._live_first_id = latest_id
                self._live_last_id = latest_id
                self._live_last_ts_us = latest_ts
                self.state.update_ticker(
                    self.spec.venue,
                    self.spec.symbol,
                    live_first_id=latest_id,
                    live_last_id=latest_id,
                    live_last_ts_us=latest_ts,
                )

        if row["target_start_id"] is None:
            now_us = int(time.time() * 1_000_000)
            target_ts_us = now_us - int(self.spec.lookback_days * 86400 * 1_000_000)
            log.info(
                "%s binary-searching %d-day boundary (%s)...",
                self.spec.symbol,
                self.spec.lookback_days,
                datetime.fromtimestamp(target_ts_us / 1_000_000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            )
            target_id = await self.adapter.find_trade_id_at_time(
                self.session, self.spec.symbol, target_ts_us, hi_id=latest_id
            )
            updates = {
                "target_start_ts_us": target_ts_us,
                "target_start_id": target_id,
            }
            if row["backfill_start_id"] is None:
                updates["backfill_start_id"] = latest_id
            if row["backfill_cursor_id"] is None:
                updates["backfill_cursor_id"] = latest_id
            self.state.update_ticker(self.spec.venue, self.spec.symbol, **updates)
            log.info(
                "%s backfill window ready: trade_id %d -> %d (%s trades)",
                self.spec.symbol,
                latest_id,
                target_id,
                f"{max(0, latest_id - target_id):,}",
            )
        return self.state.get_ticker(self.spec.venue, self.spec.symbol)

    async def _flush_rest_buffer(
        self,
        buf: List[TickRow],
        cursor_id: Optional[int] = None,
        cursor_ts_us: Optional[int] = None,
        backfill_done: Optional[int] = None,
    ) -> None:
        if buf:
            by_day = group_rows_by_day(buf)
            for day, rows in by_day.items():
                summary = await asyncio.to_thread(
                    merge_day_partition,
                    self.cfg.data_path,
                    self.spec.venue,
                    self.spec.symbol,
                    day,
                    rows,
                    False,
                )
                if summary:
                    self.state.upsert_day(
                        self.spec.venue,
                        self.spec.symbol,
                        summary["day"],
                        summary["min_id"],
                        summary["max_id"],
                        summary["trade_count"],
                        summary["bytes"],
                        summary["internal_gaps"],
                    )
            self.state.increment_ticker(self.spec.venue, self.spec.symbol, rest_trades=len(buf))

        updates = {}
        if cursor_id is not None:
            updates["backfill_cursor_id"] = cursor_id
        if cursor_ts_us is not None:
            updates["backfill_cursor_ts_us"] = cursor_ts_us
        if backfill_done is not None:
            updates["backfill_done"] = backfill_done
        if updates:
            self.state.update_ticker(self.spec.venue, self.spec.symbol, **updates)

    async def _fill_one_gap(self, gap: dict) -> None:
        start_id, end_id = int(gap["start_id"]), int(gap["end_id"])
        log.info(
            "%s filling gap #%d [%d..%d] (%d ids, reason=%s)",
            self.spec.symbol,
            gap["id"],
            start_id,
            end_id,
            end_id - start_id + 1,
            gap["reason"],
        )
        cursor = end_id + 1
        buf: List[TickRow] = []
        pages = 0
        while not self._should_stop() and cursor > start_id:
            rows, next_cursor = await self.adapter.fetch_trades_before(
                self.session, self.spec.symbol, before_id=cursor, limit=1000
            )
            pages += 1
            if not rows:
                break
            in_range = [r for r in rows if start_id <= r[0] <= end_id]
            if in_range:
                buf.extend(in_range)
            if len(buf) >= self.cfg.backfill_flush_trades:
                await self._flush_rest_buffer(buf)
                buf = []
                self.state.increment_ticker(self.spec.venue, self.spec.symbol, rest_pages=pages)
                pages = 0
            if next_cursor is None or next_cursor >= cursor:
                break
            cursor = next_cursor
            if min(r[0] for r in rows) <= start_id:
                break

        if buf:
            await self._flush_rest_buffer(buf)
        if pages:
            self.state.increment_ticker(self.spec.venue, self.spec.symbol, rest_pages=pages)
        if not self._should_stop():
            self.state.mark_gap_filled(gap["id"])
            log.info("%s filled gap #%d [%d..%d]", self.spec.symbol, gap["id"], start_id, end_id)

    async def _rest_loop(self) -> None:
        """Priority 1: drain pending live/verified gaps. Priority 2: historical backfill."""
        buf: List[TickRow] = []
        pages = 0
        try:
            while not self._should_stop():
                try:
                    # Priority 1: fill any pending gap first
                    gap = self.state.next_pending_gap(self.spec.venue, self.spec.symbol)
                    if gap is not None:
                        if buf:
                            await self._flush_rest_buffer(buf)
                            buf = []
                        await self._fill_one_gap(gap)
                        continue

                    # Priority 2: historical backfill
                    row = await self._init_backfill_bounds()
                    if row is None:
                        await asyncio.sleep(5.0)
                        continue
                    if row["backfill_done"]:
                        await asyncio.sleep(5.0)
                        continue

                    cursor = int(row["backfill_cursor_id"])
                    target_id = int(row["target_start_id"])
                    if cursor <= target_id:
                        await self._flush_rest_buffer(buf, cursor_id=cursor, backfill_done=1)
                        buf = []
                        log.info("%s historical backfill COMPLETE (reached id %d)", self.spec.symbol, target_id)
                        continue

                    last_ts_us = row["backfill_cursor_ts_us"]
                    while not self._should_stop() and cursor > target_id:
                        # Yield immediately if a live WS gap arrives
                        if self.state.next_pending_gap(self.spec.venue, self.spec.symbol) is not None:
                            break
                        rows, next_cursor = await self.adapter.fetch_trades_before(
                            self.session, self.spec.symbol, before_id=cursor, limit=1000
                        )
                        pages += 1
                        if not rows:
                            await self._flush_rest_buffer(buf, cursor_id=cursor, cursor_ts_us=last_ts_us, backfill_done=1)
                            buf = []
                            log.info("%s reached beginning of exchange history at id %d", self.spec.symbol, cursor)
                            break
                        keep = [r for r in rows if r[0] >= target_id]
                        if keep:
                            buf.extend(keep)
                        oldest = min(rows, key=lambda r: r[0])
                        last_ts_us = oldest[1]
                        if next_cursor is None or next_cursor >= cursor:
                            cursor = oldest[0]
                            break
                        cursor = next_cursor

                        if len(buf) >= self.cfg.backfill_flush_trades or cursor <= target_id:
                            done_flag = 1 if cursor <= target_id else 0
                            await self._flush_rest_buffer(
                                buf, cursor_id=cursor, cursor_ts_us=last_ts_us, backfill_done=done_flag
                            )
                            buf = []
                            self.state.increment_ticker(self.spec.venue, self.spec.symbol, rest_pages=pages)
                            pages = 0
                            if done_flag:
                                log.info(
                                    "%s historical backfill COMPLETE (%s reached)",
                                    self.spec.symbol,
                                    utc_day_from_us(last_ts_us),
                                )
                                break
                    if buf:
                        await self._flush_rest_buffer(buf, cursor_id=cursor, cursor_ts_us=last_ts_us)
                        buf = []
                    if pages:
                        self.state.increment_ticker(self.spec.venue, self.spec.symbol, rest_pages=pages)
                        pages = 0
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    log.exception("%s REST worker error: %s", self.spec.symbol, exc)
                    self.state.update_ticker(self.spec.venue, self.spec.symbol, last_error=f"rest: {exc}")
                    await asyncio.sleep(5.0)
        finally:
            if buf:
                try:
                    await self._flush_rest_buffer(buf)
                except Exception:
                    log.exception("%s error flushing REST buffer on shutdown", self.spec.symbol)

    def compact_pending_days(self) -> List[dict]:
        """Compact all _live/<day>/ segments into canonical daily Parquet files (pure disk I/O)."""
        live_root = self.cfg.data_path / self.spec.venue / self.spec.symbol / "_live"
        if not live_root.is_dir():
            return []
        summaries: List[dict] = []
        for day_dir in sorted(live_root.iterdir()):
            if not day_dir.is_dir():
                continue
            day = day_dir.name
            summary = merge_day_partition(
                self.cfg.data_path, self.spec.venue, self.spec.symbol, day, new_rows=None, compact_live=True
            )
            if summary:
                summaries.append(summary)
        return summaries

    async def _compact_and_record(self) -> int:
        summaries = await asyncio.to_thread(self.compact_pending_days)
        for summary in summaries:
            self.state.upsert_day(
                self.spec.venue,
                self.spec.symbol,
                summary["day"],
                summary["min_id"],
                summary["max_id"],
                summary["trade_count"],
                summary["bytes"],
                summary["internal_gaps"],
            )
            for g_lo, g_hi in summary["gaps"]:
                self.state.add_gap(
                    self.spec.venue, self.spec.symbol, g_lo, g_hi, reason=f"compact:{summary['day']}"
                )
        return len(summaries)

    async def _compact_loop(self) -> None:
        while not self._should_stop():
            try:
                await asyncio.wait_for(self.stop_event.wait(), timeout=self.cfg.compact_interval_sec)
                break
            except asyncio.TimeoutError:
                pass
            if self._should_stop():
                break
            try:
                await self.flush_live(force=True)
                n = await self._compact_and_record()
                if n:
                    log.info("%s compacted %d live day partition(s)", self.spec.symbol, n)
            except Exception as exc:
                log.exception("%s compaction error: %s", self.spec.symbol, exc)


class TradeBotDaemon:
    """Top-level multi-ticker daemon with hot config reload and single-instance lock."""

    def __init__(self, data_dir: Optional[Path] = None):
        self.cfg = load_config(data_dir=data_dir, create_default=True)
        self.state = StateStore(self.cfg.data_path / "state.db")
        self.lock = SingleInstanceLock(self.cfg.data_path / "tradebot.lock")
        self.stop_event = asyncio.Event()
        self._limiters: Dict[str, AsyncTokenBucket] = {}
        self._workers: Dict[Tuple[str, str], TickerWorker] = {}

    def _adapter_for(self, venue: str, symbol: str) -> VenueAdapter:
        if venue not in self._limiters:
            self._limiters[venue] = AsyncTokenBucket(rate=self.cfg.rate_limit_rps, burst=max(5.0, self.cfg.rate_limit_rps * 1.4))

        def on_rl() -> None:
            self.state.increment_ticker(venue, symbol, rate_limit_hits=1)

        return get_venue(venue, limiter=self._limiters[venue], on_rate_limit=on_rl)

    async def _reconcile_tickers(self, session: aiohttp.ClientSession) -> None:
        self.cfg = load_config(data_dir=self.cfg.data_path, create_default=True)
        desired = {(t.venue, t.symbol): t for t in self.cfg.tickers if t.enabled}

        # Stop removed or disabled tickers cleanly
        for key in list(self._workers):
            if key not in desired:
                log.info("Stopping worker for removed/disabled ticker %s:%s", key[0], key[1])
                worker = self._workers.pop(key)
                await worker.stop()

        # Start new tickers or update lookback if changed
        for key, spec in desired.items():
            if key not in self._workers:
                log.info("Starting worker for %s:%s (lookback=%dd)", spec.venue, spec.symbol, spec.lookback_days)
                adapter = self._adapter_for(spec.venue, spec.symbol)
                worker = TickerWorker(spec, self.cfg, self.state, adapter, session, self.stop_event)
                self._workers[key] = worker
                worker.start()
            elif self._workers[key].spec.lookback_days != spec.lookback_days:
                self._workers[key].spec = spec
                self.state.ensure_ticker(spec.venue, spec.symbol, spec.lookback_days)

    async def run(self) -> None:
        self.lock.acquire()
        self.state.set_meta("pid", str(os.getpid()))
        self.state.set_meta("started_at", datetime.now(timezone.utc).isoformat())
        self.state.set_meta("status", "running")

        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, self.stop_event.set)
            except NotImplementedError:
                pass

        connector = aiohttp.TCPConnector(limit=32, ttl_dns_cache=300)
        try:
            async with aiohttp.ClientSession(connector=connector) as session:
                await self._reconcile_tickers(session)
                while not self.stop_event.is_set():
                    self.state.set_meta("heartbeat", datetime.now(timezone.utc).isoformat())
                    try:
                        await asyncio.wait_for(self.stop_event.wait(), timeout=self.cfg.config_reload_sec)
                    except asyncio.TimeoutError:
                        await self._reconcile_tickers(session)

                log.info("Shutdown signal received; flushing %d worker(s)...", len(self._workers))
                await asyncio.gather(*(w.stop() for w in self._workers.values()), return_exceptions=True)
        finally:
            self.state.set_meta("status", "stopped")
            self.state.close()
            self.lock.release()
            log.info("Tradebot stopped cleanly.")
