# Energy Desk Tradebot (`tools/tradebot/`)

Autonomous local tick-trade collector, gap-filler, historical backfiller, and Polars bar builder for strategy backtesting on macOS.

## What it does
- **Live WebSocket capture** (`wss://ws-feed.exchange.coinbase.com` `matches` + `heartbeat`): streams every trade into staged segments and compacts them into zstd-compressed daily Parquet files (`~/energy-desk-data/trades/<venue>/<symbol>/YYYY/MM/YYYY-MM-DD.parquet`).
- **Automatic gap recovery:** tracks sequential `trade_id` across disconnects, Wi-Fi drops, and MacBook sleep/wake. Any jumped `trade_id` range is queued in SQLite (`state.db`) and filled automatically over REST before resuming historical backfill.
- **Resumable historical backfill:** binary-searches the exact `trade_id` at `T - lookback_days` in ~18 REST calls (< 3s) and crawls backward at a polite adaptive rate limit (~7.5 req/s with 429 backoff), checkpointing every batch so reboots/sleep lose zero work.
- **Multi-ticker & extensible:** add/remove any Coinbase product (`ETH-USD`, `SOL-USD`, etc.) while the daemon is running (hot-reloaded every 30s). New exchanges/asset classes implement `VenueAdapter` in `tools/tradebot/venues/`.
- **Backtest bars (`ml4t-build-bars`):** resamples raw ticks lazily with Polars into **time, tick, volume, or dollar bars** with taker buy/sell volume, order-flow delta (`buy - sell`, matching `site/src/tracker/btc_tape.js` and Sierra V3), and VWAP.

## Canonical tick schema
| Column | Type | Meaning |
|---|---|---|
| `trade_id` | `Int64` | Exchange trade ID (deduplicated primary key) |
| `ts_us` | `Int64` | UTC microseconds since Unix epoch |
| `price` | `Float64` | Execution price |
| `size` | `Float64` | Base quantity |
| `side` | `Int8` | Taker/aggressor side (`+1` buyer lifted offer, `-1` seller hit bid) |

## Quick commands
```bash
PY=/Users/danielmichael/opt/anaconda3/envs/hf-cpu/bin/python3
TB=~/energy-desk/tools/tradebot/cli.py

# Check live health, backfill %, gaps, and disk usage
$PY $TB status

# Add more tickers anytime (daemon picks them up automatically within 30s)
$PY $TB add ETH-USD --days 365
$PY $TB add SOL-USD --days 180

# Audit Parquet continuity and auto-queue any missing trade_id ranges
$PY $TB verify BTC-USD --enqueue-gaps

# Build backtest bars (time, tick, volume, or dollar)
$PY $TB bars BTC-USD --type dollar --threshold 5000000 --start 2026-12-01 --out /tmp/btc_5m_dollar.parquet
$PY $TB bars BTC-USD --type time --every 5m --start 2026-12-01 --out /tmp/btc_5m.parquet

# Inspect daemon logs / manage macOS launchd background agent
$PY $TB logs -n 50
$PY $TB install-daemon
$PY $TB uninstall-daemon
```

## Loading ticks directly in Python (Polars)
```python
from pathlib import Path
from tools.tradebot.schema import scan_ticks
from tools.tradebot.bars import build_bars

data_dir = Path("~/energy-desk-data/trades").expanduser()
ticks = scan_ticks(data_dir, "BTC-USD", start_day="2026-12-01", end_day="2026-12-31").collect()
dollar_bars = build_bars(data_dir, "BTC-USD", bar_type="dollar", threshold=5_000_000, start_day="2026-12-01")
```
