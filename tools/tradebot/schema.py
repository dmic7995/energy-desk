"""Canonical tick schema and atomic Polars Parquet storage."""
from __future__ import annotations

import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

import polars as pl

TICK_SCHEMA = {
    "trade_id": pl.Int64,
    "ts_us": pl.Int64,      # UTC microseconds since Unix epoch
    "price": pl.Float64,
    "size": pl.Float64,
    "side": pl.Int8,        # +1 = taker buy (lifted offer), -1 = taker sell (hit bid)
}
TICK_COLUMNS = list(TICK_SCHEMA.keys())


def parse_iso_us(ts: str) -> int:
    """Parse an ISO-8601 UTC timestamp string into integer microseconds since epoch."""
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    # Exact integer arithmetic avoids float64 microsecond rounding beyond 2^53
    secs = int(dt.timestamp())
    return secs * 1_000_000 + dt.microsecond


def utc_day_from_us(ts_us: int) -> str:
    """Return YYYY-MM-DD UTC date string for a microsecond timestamp."""
    return datetime.fromtimestamp(ts_us / 1_000_000, tz=timezone.utc).strftime("%Y-%m-%d")


def rows_to_df(rows: Sequence[Tuple[int, int, float, float, int]]) -> pl.DataFrame:
    """Convert raw tuples (trade_id, ts_us, price, size, side) to a typed Polars DataFrame."""
    if not rows:
        return pl.DataFrame(schema=TICK_SCHEMA)
    return pl.DataFrame(rows, schema=TICK_SCHEMA, orient="row")


def partition_path(data_dir: Path, venue: str, symbol: str, day: str) -> Path:
    """Canonical daily Parquet path: <data_dir>/<venue>/<symbol>/<YYYY>/<MM>/<YYYY-MM-DD>.parquet."""
    yyyy, mm, _ = day.split("-")
    return data_dir / venue / symbol / yyyy / mm / f"{day}.parquet"


def live_segment_dir(data_dir: Path, venue: str, symbol: str, day: str) -> Path:
    """Staging directory for incremental live-WS segments before daily compaction."""
    return data_dir / venue / symbol / "_live" / day


def write_parquet_atomic(df: pl.DataFrame, path: Path, compression_level: int = 6) -> int:
    """Sort & deduplicate on trade_id, then write zstd Parquet atomically. Returns byte size."""
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = (
        df.select(TICK_COLUMNS)
        .cast(TICK_SCHEMA)
        .unique(subset=["trade_id"], keep="last")
        .sort("trade_id")
    )
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}.{secrets.token_hex(4)}")
    try:
        clean.write_parquet(tmp, compression="zstd", compression_level=compression_level)
        os.replace(tmp, path)
    except Exception:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise
    return path.stat().st_size


def write_live_segment(
    data_dir: Path,
    venue: str,
    symbol: str,
    day: str,
    rows: Sequence[Tuple[int, int, float, float, int]],
) -> Optional[Path]:
    """Flush a small live-trade batch to _live/<day>/ without rewriting the full day file."""
    if not rows:
        return None
    df = rows_to_df(rows)
    seg_dir = live_segment_dir(data_dir, venue, symbol, day)
    seg_dir.mkdir(parents=True, exist_ok=True)
    min_id = int(df["trade_id"].min())
    max_id = int(df["trade_id"].max())
    path = seg_dir / f"{min_id}_{max_id}_{secrets.token_hex(3)}.parquet"
    write_parquet_atomic(df, path, compression_level=3)
    return path


def audit_gaps(df: pl.DataFrame) -> List[Tuple[int, int]]:
    """Return missing inclusive (start_id, end_id) ranges where trade_id jumps by > 1."""
    if df.height < 2:
        return []
    ids = df["trade_id"].sort()
    diffs = ids.diff()
    gap_idx = diffs.gt(1).arg_true()
    if len(gap_idx) == 0:
        return []
    gaps: List[Tuple[int, int]] = []
    for idx in gap_idx.to_list():
        prev_id = int(ids[idx - 1])
        curr_id = int(ids[idx])
        gaps.append((prev_id + 1, curr_id - 1))
    return gaps


def merge_day_partition(
    data_dir: Path,
    venue: str,
    symbol: str,
    day: str,
    new_rows: Optional[Sequence[Tuple[int, int, float, float, int]]] = None,
    compact_live: bool = True,
) -> Optional[dict]:
    """Merge canonical day file + optional new_rows + optional _live segments atomically.

    Returns summary dict {day, min_id, max_id, trade_count, bytes, internal_gaps, gaps}
    or None if no data exists for the day.
    """
    canon = partition_path(data_dir, venue, symbol, day)
    frames: List[pl.DataFrame] = []
    live_files: List[Path] = []

    if canon.exists():
        frames.append(pl.read_parquet(canon))
    if compact_live:
        seg_dir = live_segment_dir(data_dir, venue, symbol, day)
        if seg_dir.is_dir():
            live_files = sorted(seg_dir.glob("*.parquet"))
            for lf in live_files:
                try:
                    frames.append(pl.read_parquet(lf))
                except Exception:
                    # Skip corrupted temp segment; gap verifier will recover if needed
                    continue
    if new_rows:
        frames.append(rows_to_df(new_rows))

    if not frames:
        return None

    merged = (
        pl.concat(frames, how="vertical")
        .select(TICK_COLUMNS)
        .cast(TICK_SCHEMA)
        .unique(subset=["trade_id"], keep="last")
        .sort("trade_id")
    )
    if merged.is_empty():
        return None

    nbytes = write_parquet_atomic(merged, canon)

    # Remove compacted live segments after canonical file is safely replaced
    for lf in live_files:
        try:
            lf.unlink()
        except OSError:
            pass
    if compact_live:
        seg_dir = live_segment_dir(data_dir, venue, symbol, day)
        try:
            if seg_dir.is_dir() and not any(seg_dir.iterdir()):
                seg_dir.rmdir()
        except OSError:
            pass

    gaps = audit_gaps(merged)
    return {
        "day": day,
        "min_id": int(merged["trade_id"][0]),
        "max_id": int(merged["trade_id"][-1]),
        "trade_count": int(merged.height),
        "bytes": int(nbytes),
        "internal_gaps": len(gaps),
        "gaps": gaps,
    }


def list_parquet_files(
    data_dir: Path,
    venue: str,
    symbol: str,
    start_day: Optional[str] = None,
    end_day: Optional[str] = None,
    include_live: bool = True,
) -> List[Path]:
    """Return sorted Parquet files for a symbol filtered by optional inclusive YYYY-MM-DD bounds."""
    root = data_dir / venue / symbol
    if not root.is_dir():
        return []
    out: List[Path] = []
    for p in sorted(root.rglob("*.parquet")):
        if "_live" in p.parts:
            if not include_live:
                continue
            day = p.parent.name
        else:
            day = p.stem
        if start_day and day < start_day:
            continue
        if end_day and day > end_day:
            continue
        out.append(p)
    return out


def scan_ticks(
    data_dir: Path,
    symbol: str,
    venue: str = "coinbase",
    start_day: Optional[str] = None,
    end_day: Optional[str] = None,
    include_live: bool = True,
) -> pl.LazyFrame:
    """Return a deduplicated, trade_id-sorted Polars LazyFrame over stored tick partitions."""
    files = list_parquet_files(data_dir, venue, symbol, start_day=start_day, end_day=end_day, include_live=include_live)
    if not files:
        return pl.DataFrame(schema=TICK_SCHEMA).lazy()
    return (
        pl.scan_parquet(files)
        .select(TICK_COLUMNS)
        .unique(subset=["trade_id"], keep="last")
        .sort("trade_id")
    )


def group_rows_by_day(rows: Iterable[Tuple[int, int, float, float, int]]) -> dict[str, List[Tuple[int, int, float, float, int]]]:
    """Bucket raw tick tuples by UTC date (YYYY-MM-DD)."""
    buckets: dict[str, List[Tuple[int, int, float, float, int]]] = {}
    for r in rows:
        day = utc_day_from_us(r[1])
        buckets.setdefault(day, []).append(r)
    return buckets
