"""Backtest bar builder (ml4t-build-bars) and archive verifier on Polars."""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np
import polars as pl

from .schema import audit_gaps, list_parquet_files, scan_ticks


def _reset_bar_index(values: np.ndarray, threshold: float) -> np.ndarray:
    """Assign bar IDs using reset-on-crossing accumulation (ml4t-build-bars).

    Avoids cumulative floor division (cum // threshold), which lets an overshooting
    bar steal volume from the next bar.
    """
    n = len(values)
    idx = np.empty(n, dtype=np.int64)
    bar = 0
    acc = 0.0
    for i in range(n):
        idx[i] = bar
        acc += values[i]
        if acc >= threshold:
            bar += 1
            acc = 0.0
    return idx


def _enrich_ticks(lf: pl.LazyFrame) -> pl.LazyFrame:
    return lf.with_columns(
        pl.from_epoch(pl.col("ts_us"), time_unit="us").alias("timestamp"),
        (pl.col("price") * pl.col("size")).alias("dollar_vol"),
        pl.when(pl.col("side") > 0).then(pl.col("size")).otherwise(0.0).alias("buy_vol"),
        pl.when(pl.col("side") < 0).then(pl.col("size")).otherwise(0.0).alias("sell_vol"),
    )


def build_time_bars(ticks: pl.LazyFrame, every: str = "1m") -> pl.DataFrame:
    """Aggregate tick data into UTC clock-aligned OHLCV + order-flow delta bars."""
    enriched = _enrich_ticks(ticks)
    return (
        enriched.sort("timestamp", "trade_id")
        .group_by_dynamic("timestamp", every=every)
        .agg(
            pl.col("ts_us").first().alias("first_ts_us"),
            pl.col("price").first().alias("open"),
            pl.col("price").max().alias("high"),
            pl.col("price").min().alias("low"),
            pl.col("price").last().alias("close"),
            pl.col("size").sum().alias("volume"),
            pl.col("dollar_vol").sum().alias("dollar_volume"),
            pl.col("buy_vol").sum().alias("buy_volume"),
            pl.col("sell_vol").sum().alias("sell_volume"),
            (pl.col("buy_vol").sum() - pl.col("sell_vol").sum()).alias("delta"),
            (pl.col("dollar_vol").sum() / pl.col("size").sum()).alias("vwap"),
            pl.len().alias("trade_count"),
            pl.col("trade_id").first().alias("first_trade_id"),
            pl.col("trade_id").last().alias("last_trade_id"),
        )
        .sort("timestamp")
        .collect()
    )


def build_activity_bars(ticks: pl.LazyFrame, kind: str, threshold: float) -> pl.DataFrame:
    """Aggregate tick data into tick, volume, or dollar bars (ml4t-build-bars reset semantics)."""
    if kind not in ("tick", "volume", "dollar"):
        raise ValueError(f"Unsupported activity bar kind: {kind!r}")
    if threshold <= 0:
        raise ValueError("threshold must be > 0")

    df = _enrich_ticks(ticks).sort("trade_id").collect()
    if df.is_empty():
        return pl.DataFrame(
            schema={
                "bar_idx": pl.Int64,
                "timestamp": pl.Datetime("us"),
                "end_timestamp": pl.Datetime("us"),
                "open": pl.Float64,
                "high": pl.Float64,
                "low": pl.Float64,
                "close": pl.Float64,
                "volume": pl.Float64,
                "dollar_volume": pl.Float64,
                "buy_volume": pl.Float64,
                "sell_volume": pl.Float64,
                "delta": pl.Float64,
                "vwap": pl.Float64,
                "trade_count": pl.UInt32,
                "first_trade_id": pl.Int64,
                "last_trade_id": pl.Int64,
            }
        )

    if kind == "tick":
        bar_ids = np.arange(df.height, dtype=np.int64) // int(max(1, round(threshold)))
    elif kind == "volume":
        bar_ids = _reset_bar_index(df["size"].to_numpy(), float(threshold))
    else:
        bar_ids = _reset_bar_index(df["dollar_vol"].to_numpy(), float(threshold))

    return (
        df.with_columns(pl.Series("bar_idx", bar_ids))
        .group_by("bar_idx")
        .agg(
            pl.col("timestamp").first().alias("timestamp"),
            pl.col("timestamp").last().alias("end_timestamp"),
            pl.col("price").first().alias("open"),
            pl.col("price").max().alias("high"),
            pl.col("price").min().alias("low"),
            pl.col("price").last().alias("close"),
            pl.col("size").sum().alias("volume"),
            pl.col("dollar_vol").sum().alias("dollar_volume"),
            pl.col("buy_vol").sum().alias("buy_volume"),
            pl.col("sell_vol").sum().alias("sell_volume"),
            (pl.col("buy_vol").sum() - pl.col("sell_vol").sum()).alias("delta"),
            (pl.col("dollar_vol").sum() / pl.col("size").sum()).alias("vwap"),
            pl.len().alias("trade_count"),
            pl.col("trade_id").first().alias("first_trade_id"),
            pl.col("trade_id").last().alias("last_trade_id"),
        )
        .sort("bar_idx")
    )


def build_bars(
    data_dir: Path,
    symbol: str,
    venue: str = "coinbase",
    bar_type: str = "time",
    every: str = "1m",
    threshold: Optional[float] = None,
    start_day: Optional[str] = None,
    end_day: Optional[str] = None,
) -> pl.DataFrame:
    """High-level entry point to build bars from the local Parquet tick archive."""
    lf = scan_ticks(data_dir, symbol=symbol, venue=venue, start_day=start_day, end_day=end_day)
    if bar_type == "time":
        return build_time_bars(lf, every=every)
    if threshold is None:
        raise ValueError(f"--threshold is required for bar_type={bar_type!r}")
    return build_activity_bars(lf, kind=bar_type, threshold=float(threshold))


def verify_archive(
    data_dir: Path,
    symbol: str,
    venue: str = "coinbase",
    start_day: Optional[str] = None,
    end_day: Optional[str] = None,
) -> dict:
    """Audit all Parquet day partitions for continuity, duplicates, and cross-day gaps."""
    files = list_parquet_files(data_dir, venue, symbol, start_day=start_day, end_day=end_day, include_live=False)
    total_trades = 0
    total_bytes = 0
    gaps: List[Tuple[str, int, int]] = []
    prev_max_id: Optional[int] = None
    prev_day: Optional[str] = None
    first_day: Optional[str] = None
    last_day: Optional[str] = None

    for p in files:
        day = p.stem
        if first_day is None:
            first_day = day
        last_day = day
        total_bytes += p.stat().st_size
        df = pl.read_parquet(p, columns=["trade_id"])
        if df.is_empty():
            continue
        ids = df["trade_id"].sort()
        total_trades += df.height
        min_id = int(ids[0])
        max_id = int(ids[-1])
        if prev_max_id is not None and min_id > prev_max_id + 1:
            gaps.append((f"{prev_day}->{day}", prev_max_id + 1, min_id - 1))
        for g_lo, g_hi in audit_gaps(df):
            gaps.append((day, g_lo, g_hi))
        prev_max_id = max(prev_max_id or max_id, max_id)
        prev_day = day

    return {
        "venue": venue,
        "symbol": symbol,
        "files": len(files),
        "first_day": first_day,
        "last_day": last_day,
        "total_trades": total_trades,
        "total_bytes": total_bytes,
        "gap_count": len(gaps),
        "missing_ids": sum(hi - lo + 1 for _, lo, hi in gaps),
        "gaps": gaps,
    }
