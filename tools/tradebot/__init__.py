"""Autonomous multi-ticker tick-trade collector and backtest bar builder for Energy Desk.

Collects live trades over exchange WebSockets, backfills configurable historical windows
over public REST APIs, auto-fills any gaps caused by sleep/wake or network drops, stores
deduplicated zstd-compressed daily Parquet partitions locally, and builds time/tick/volume/
dollar bars for backtesting.
"""
from __future__ import annotations

__all__ = ["__version__"]
__version__ = "0.1.0"
