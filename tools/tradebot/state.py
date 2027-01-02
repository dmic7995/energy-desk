"""SQLite WAL state & telemetry store for resumable collection and gap tracking."""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple


SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA busy_timeout=15000;

CREATE TABLE IF NOT EXISTS tickers (
    venue TEXT NOT NULL,
    symbol TEXT NOT NULL,
    lookback_days INTEGER NOT NULL,
    target_start_ts_us INTEGER,
    target_start_id INTEGER,
    backfill_start_id INTEGER,
    backfill_cursor_id INTEGER,
    backfill_cursor_ts_us INTEGER,
    backfill_done INTEGER NOT NULL DEFAULT 0,
    live_first_id INTEGER,
    live_last_id INTEGER,
    live_last_ts_us INTEGER,
    ws_status TEXT NOT NULL DEFAULT 'idle',
    ws_reconnects INTEGER NOT NULL DEFAULT 0,
    ws_trades INTEGER NOT NULL DEFAULT 0,
    rest_trades INTEGER NOT NULL DEFAULT 0,
    rest_pages INTEGER NOT NULL DEFAULT 0,
    rate_limit_hits INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    started_at REAL,
    updated_at REAL NOT NULL,
    PRIMARY KEY (venue, symbol)
);

CREATE TABLE IF NOT EXISTS gaps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    venue TEXT NOT NULL,
    symbol TEXT NOT NULL,
    start_id INTEGER NOT NULL,
    end_id INTEGER NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    created_at REAL NOT NULL,
    filled_at REAL,
    UNIQUE (venue, symbol, start_id, end_id)
);

CREATE INDEX IF NOT EXISTS idx_gaps_pending ON gaps (venue, symbol, status, start_id);

CREATE TABLE IF NOT EXISTS days (
    venue TEXT NOT NULL,
    symbol TEXT NOT NULL,
    day TEXT NOT NULL,
    min_id INTEGER NOT NULL,
    max_id INTEGER NOT NULL,
    trade_count INTEGER NOT NULL,
    bytes INTEGER NOT NULL,
    internal_gaps INTEGER NOT NULL DEFAULT 0,
    updated_at REAL NOT NULL,
    PRIMARY KEY (venue, symbol, day)
);

CREATE TABLE IF NOT EXISTS daemon_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at REAL NOT NULL
);
"""


class StateStore:
    """Thread/process-safe SQLite WAL state store for tradebot."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA_SQL)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def set_meta(self, key: str, value: str) -> None:
        now = time.time()
        self.conn.execute(
            "INSERT INTO daemon_meta (key, value, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
            (key, str(value), now),
        )
        self.conn.commit()

    def get_meta(self) -> Dict[str, Tuple[str, float]]:
        rows = self.conn.execute("SELECT key, value, updated_at FROM daemon_meta").fetchall()
        return {r["key"]: (r["value"], r["updated_at"]) for r in rows}

    def ensure_ticker(self, venue: str, symbol: str, lookback_days: int) -> dict:
        now = time.time()
        row = self.conn.execute(
            "SELECT * FROM tickers WHERE venue=? AND symbol=?",
            (venue, symbol),
        ).fetchone()
        if row is None:
            self.conn.execute(
                "INSERT INTO tickers (venue, symbol, lookback_days, started_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (venue, symbol, lookback_days, now, now),
            )
            self.conn.commit()
            row = self.conn.execute(
                "SELECT * FROM tickers WHERE venue=? AND symbol=?",
                (venue, symbol),
            ).fetchone()
        elif row["lookback_days"] != lookback_days:
            # If lookback was expanded, mark backfill_done=0 and clear target_start_id so daemon extends it
            reopen = lookback_days > row["lookback_days"]
            self.conn.execute(
                "UPDATE tickers SET lookback_days=?, backfill_done=CASE WHEN ? THEN 0 ELSE backfill_done END, "
                "target_start_id=CASE WHEN ? THEN NULL ELSE target_start_id END, updated_at=? "
                "WHERE venue=? AND symbol=?",
                (lookback_days, 1 if reopen else 0, 1 if reopen else 0, now, venue, symbol),
            )
            self.conn.commit()
            row = self.conn.execute(
                "SELECT * FROM tickers WHERE venue=? AND symbol=?",
                (venue, symbol),
            ).fetchone()
        return dict(row)

    def get_ticker(self, venue: str, symbol: str) -> Optional[dict]:
        row = self.conn.execute(
            "SELECT * FROM tickers WHERE venue=? AND symbol=?",
            (venue, symbol),
        ).fetchone()
        return dict(row) if row else None

    def list_tickers(self) -> List[dict]:
        rows = self.conn.execute("SELECT * FROM tickers ORDER BY venue, symbol").fetchall()
        return [dict(r) for r in rows]

    def update_ticker(self, venue: str, symbol: str, **fields) -> None:
        if not fields:
            return
        fields["updated_at"] = time.time()
        cols = ", ".join(f"{k}=?" for k in fields)
        vals = list(fields.values()) + [venue, symbol]
        self.conn.execute(f"UPDATE tickers SET {cols} WHERE venue=? AND symbol=?", vals)
        self.conn.commit()

    def increment_ticker(self, venue: str, symbol: str, **deltas) -> None:
        if not deltas:
            return
        sets = ", ".join(f"{k}=COALESCE({k}, 0) + ?" for k in deltas)
        vals = list(deltas.values()) + [time.time(), venue, symbol]
        self.conn.execute(f"UPDATE tickers SET {sets}, updated_at=? WHERE venue=? AND symbol=?", vals)
        self.conn.commit()

    def add_gap(self, venue: str, symbol: str, start_id: int, end_id: int, reason: str = "") -> bool:
        if end_id < start_id:
            return False
        cur = self.conn.execute(
            "INSERT OR IGNORE INTO gaps (venue, symbol, start_id, end_id, reason, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, 'pending', ?)",
            (venue, symbol, int(start_id), int(end_id), reason, time.time()),
        )
        self.conn.commit()
        return cur.rowcount > 0

    def next_pending_gap(self, venue: str, symbol: str) -> Optional[dict]:
        row = self.conn.execute(
            "SELECT * FROM gaps WHERE venue=? AND symbol=? AND status='pending' ORDER BY end_id DESC LIMIT 1",
            (venue, symbol),
        ).fetchone()
        return dict(row) if row else None

    def mark_gap_filled(self, gap_id: int) -> None:
        self.conn.execute(
            "UPDATE gaps SET status='done', filled_at=? WHERE id=?",
            (time.time(), gap_id),
        )
        self.conn.commit()

    def pending_gap_stats(self, venue: str, symbol: str) -> Tuple[int, int]:
        """Return (pending_gap_count, total_missing_trade_ids)."""
        row = self.conn.execute(
            "SELECT COUNT(*) AS n, COALESCE(SUM(end_id - start_id + 1), 0) AS ids "
            "FROM gaps WHERE venue=? AND symbol=? AND status='pending'",
            (venue, symbol),
        ).fetchone()
        return int(row["n"]), int(row["ids"])

    def upsert_day(
        self,
        venue: str,
        symbol: str,
        day: str,
        min_id: int,
        max_id: int,
        trade_count: int,
        nbytes: int,
        internal_gaps: int,
    ) -> None:
        self.conn.execute(
            "INSERT INTO days (venue, symbol, day, min_id, max_id, trade_count, bytes, internal_gaps, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(venue, symbol, day) DO UPDATE SET "
            "min_id=excluded.min_id, max_id=excluded.max_id, trade_count=excluded.trade_count, "
            "bytes=excluded.bytes, internal_gaps=excluded.internal_gaps, updated_at=excluded.updated_at",
            (venue, symbol, day, min_id, max_id, trade_count, nbytes, internal_gaps, time.time()),
        )
        self.conn.commit()

    def day_summary(self, venue: str, symbol: str) -> dict:
        row = self.conn.execute(
            "SELECT COUNT(*) AS days, MIN(day) AS first_day, MAX(day) AS last_day, "
            "COALESCE(SUM(trade_count), 0) AS trades, COALESCE(SUM(bytes), 0) AS bytes, "
            "COALESCE(SUM(internal_gaps), 0) AS internal_gaps, "
            "MIN(min_id) AS min_id, MAX(max_id) AS max_id "
            "FROM days WHERE venue=? AND symbol=?",
            (venue, symbol),
        ).fetchone()
        return dict(row)
