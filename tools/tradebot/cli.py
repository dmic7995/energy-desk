#!/usr/bin/env python3
"""Command-line interface for Energy Desk's autonomous multi-ticker tradebot.

Examples:
  python3 tools/tradebot/cli.py status
  python3 tools/tradebot/cli.py add ETH-USD --days 365
  python3 tools/tradebot/cli.py verify BTC-USD --enqueue-gaps
  python3 tools/tradebot/cli.py bars BTC-USD --type dollar --threshold 5000000 --out /tmp/btc_dollar.parquet
  python3 tools/tradebot/cli.py install-daemon
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import os
import plistlib
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

import aiohttp

# Allow invoking as `python3 tools/tradebot/cli.py` from any working directory
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.tradebot.bars import build_bars, verify_archive  # noqa: E402
from tools.tradebot.config import DEFAULT_DATA_DIR, load_config, remove_ticker, upsert_ticker  # noqa: E402
from tools.tradebot.daemon import TradeBotDaemon  # noqa: E402
from tools.tradebot.schema import merge_day_partition, utc_day_from_us  # noqa: E402
from tools.tradebot.state import StateStore  # noqa: E402
from tools.tradebot.venues import get_venue  # noqa: E402

LAUNCHD_LABEL = "com.dmic7995.energy-desk-tradebot"
LAUNCHD_PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LAUNCHD_LABEL}.plist"


def _fmt_bytes(n: int) -> str:
    val = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024.0 or unit == "TB":
            return f"{val:.2f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{n} B"


def _fmt_age(ts: Optional[float]) -> str:
    if not ts:
        return "—"
    sec = max(0, int(time.time() - ts))
    if sec < 60:
        return f"{sec}s ago"
    if sec < 3600:
        return f"{sec // 60}m {sec % 60}s ago"
    return f"{sec // 3600}h {(sec % 3600) // 60}m ago"


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def cmd_run(args: argparse.Namespace) -> int:
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    daemon = TradeBotDaemon(data_dir=args.data_dir)
    asyncio.run(daemon.run())
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    cfg = load_config(data_dir=args.data_dir, create_default=False)
    db_path = cfg.data_path / "state.db"
    print(f"Data dir:   {cfg.data_path}")
    print(f"Config:     {cfg.config_path} ({len(cfg.tickers)} ticker(s))")

    if not db_path.exists():
        print("State DB:   not initialized yet (daemon has not run)")
        for t in cfg.tickers:
            print(f"  - {t.venue}:{t.symbol} (lookback={t.lookback_days}d, enabled={t.enabled})")
        return 0

    st = StateStore(db_path)
    try:
        meta = st.get_meta()
        pid_str, _ = meta.get("pid", ("", 0.0))
        hb_str, hb_ts = meta.get("heartbeat", ("—", 0.0))
        pid = int(pid_str) if pid_str.isdigit() else 0
        alive = bool(pid and _pid_alive(pid))
        status_word = f"RUNNING (pid {pid}, heartbeat {_fmt_age(hb_ts)})" if alive else f"STOPPED (last heartbeat {hb_str})"
        print(f"Daemon:     {status_word}")
        print()

        rows = st.list_tickers()
        if not rows:
            print("No tickers recorded in state.db yet.")
            return 0

        total_bytes = 0
        total_trades = 0
        for r in rows:
            venue, sym = r["venue"], r["symbol"]
            ds = st.day_summary(venue, sym)
            # Also count uncompacted live segment bytes
            live_dir = cfg.data_path / venue / sym / "_live"
            live_bytes = sum(p.stat().st_size for p in live_dir.rglob("*.parquet")) if live_dir.is_dir() else 0
            disk_bytes = int(ds["bytes"] or 0) + live_bytes
            total_bytes += disk_bytes
            total_trades += int(ds["trades"] or 0)

            pend_n, pend_ids = st.pending_gap_stats(venue, sym)
            start_id = r["backfill_start_id"]
            target_id = r["target_start_id"]
            cur_id = r["backfill_cursor_id"]
            if r["backfill_done"]:
                pct = 100.0
                bf_text = "100.0% DONE"
            elif start_id and target_id and cur_id and start_id > target_id:
                done_span = max(0, start_id - cur_id)
                total_span = start_id - target_id
                pct = min(99.99, 100.0 * done_span / total_span)
                cur_day = utc_day_from_us(r["backfill_cursor_ts_us"]) if r["backfill_cursor_ts_us"] else "?"
                tgt_day = utc_day_from_us(r["target_start_ts_us"]) if r["target_start_ts_us"] else "?"
                # Estimate ETA from elapsed runtime and rest_trades
                elapsed = max(1.0, time.time() - (r["started_at"] or time.time()))
                rate = (r["rest_trades"] or 0) / elapsed
                rem = max(0, cur_id - target_id)
                eta = f", ETA ~{rem / rate / 3600:.1f}h" if rate > 50 else ""
                bf_text = f"{pct:5.2f}% ({cur_day} -> {tgt_day}{eta})"
            else:
                bf_text = "initializing…"

            live_age = _fmt_age(r["live_last_ts_us"] / 1_000_000) if r["live_last_ts_us"] else "—"
            print(f"{venue}:{sym} (target {r['lookback_days']}d)")
            print(f"  Live WS:   {r['ws_status']} | last trade {live_age} (id={r['live_last_id']}) | ws_trades={r['ws_trades']:,} | reconnects={r['ws_reconnects']}")
            print(f"  Backfill:  {bf_text} | rest_trades={r['rest_trades']:,} | pages={r['rest_pages']:,} | 429s={r['rate_limit_hits']}")
            print(f"  Archive:   {ds['days']} day file(s) ({ds['first_day'] or '—'} .. {ds['last_day'] or '—'}) | {int(ds['trades'] or 0):,} trades | {_fmt_bytes(disk_bytes)}")
            print(f"  Gaps:      {pend_n} pending ({pend_ids:,} ids) | {int(ds['internal_gaps'] or 0)} internal day gap(s)")
            if r["last_error"]:
                print(f"  Last err:  {r['last_error']}")
        print(f"\nTotal stored: {total_trades:,} compacted trades, {_fmt_bytes(total_bytes)}")
    finally:
        st.close()
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    cfg = load_config(data_dir=args.data_dir, create_default=True)
    symbol = args.symbol.strip().upper()
    venue = args.venue.strip().lower()

    if not args.no_validate:
        async def _check():
            adapter = get_venue(venue)
            async with aiohttp.ClientSession() as session:
                return await adapter.validate_symbol(session, symbol)

        ok, msg = asyncio.run(_check())
        if not ok:
            print(f"Validation failed: {msg}", file=sys.stderr)
            return 1
        print(f"Validated on {venue}: {msg}")

    upsert_ticker(cfg, symbol=symbol, venue=venue, lookback_days=args.days, enabled=True)
    print(f"Saved {venue}:{symbol} (lookback={args.days}d) in {cfg.config_path}")
    print("If the daemon is running, it will pick up the new ticker within 30 seconds.")
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    cfg = load_config(data_dir=args.data_dir, create_default=False)
    removed = remove_ticker(cfg, symbol=args.symbol, venue=args.venue)
    if removed:
        print(f"Removed {args.venue}:{args.symbol.upper()} from {cfg.config_path} (Parquet files kept untouched).")
        return 0
    print(f"{args.venue}:{args.symbol.upper()} was not in {cfg.config_path}.", file=sys.stderr)
    return 1


def cmd_list(args: argparse.Namespace) -> int:
    cfg = load_config(data_dir=args.data_dir, create_default=False)
    for t in cfg.tickers:
        print(f"{t.venue:10s} {t.symbol:12s} lookback={t.lookback_days:4d}d  enabled={t.enabled}")
    return 0


def cmd_compact(args: argparse.Namespace) -> int:
    cfg = load_config(data_dir=args.data_dir, create_default=False)
    st = StateStore(cfg.data_path / "state.db")
    try:
        targets = [t for t in cfg.tickers if not args.symbol or t.symbol == args.symbol.upper()]
        for t in targets:
            live_root = cfg.data_path / t.venue / t.symbol / "_live"
            if not live_root.is_dir():
                print(f"{t.venue}:{t.symbol}: no pending live segments")
                continue
            n = 0
            for d in sorted(live_root.iterdir()):
                if not d.is_dir():
                    continue
                s = merge_day_partition(cfg.data_path, t.venue, t.symbol, d.name, compact_live=True)
                if s:
                    n += 1
                    st.upsert_day(t.venue, t.symbol, s["day"], s["min_id"], s["max_id"], s["trade_count"], s["bytes"], s["internal_gaps"])
            print(f"{t.venue}:{t.symbol}: compacted {n} day(s)")
    finally:
        st.close()
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    cfg = load_config(data_dir=args.data_dir, create_default=False)
    sym = args.symbol.strip().upper()
    venue = args.venue.strip().lower()
    res = verify_archive(cfg.data_path, symbol=sym, venue=venue, start_day=args.start, end_day=args.end)
    print(f"{venue}:{sym} — {res['files']} day file(s) ({res['first_day'] or '—'} .. {res['last_day'] or '—'})")
    print(f"  Trades: {res['total_trades']:,}  Size: {_fmt_bytes(res['total_bytes'])}")
    print(f"  Gaps:   {res['gap_count']} ({res['missing_ids']:,} missing trade_ids)")
    for where, lo, hi in res["gaps"][:20]:
        print(f"    {where}: [{lo}..{hi}] ({hi - lo + 1} ids)")
    if args.enqueue_gaps and res["gaps"]:
        st = StateStore(cfg.data_path / "state.db")
        try:
            added = sum(1 for where, lo, hi in res["gaps"] if st.add_gap(venue, sym, lo, hi, reason=f"verify:{where}"))
        finally:
            st.close()
        print(f"  Enqueued {added} gap(s) into state.db for automatic REST fill.")
    return 0 if res["gap_count"] == 0 else 2


def cmd_bars(args: argparse.Namespace) -> int:
    cfg = load_config(data_dir=args.data_dir, create_default=False)
    sym = args.symbol.strip().upper()
    df = build_bars(
        cfg.data_path,
        symbol=sym,
        venue=args.venue.strip().lower(),
        bar_type=args.type,
        every=args.every,
        threshold=args.threshold,
        start_day=args.start,
        end_day=args.end,
    )
    print(f"Built {df.height:,} {args.type} bar(s) for {sym}")
    if args.out:
        out = Path(args.out).expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.suffix.lower() == ".csv":
            df.write_csv(out)
        else:
            df.write_parquet(out, compression="zstd")
        print(f"Wrote {out} ({_fmt_bytes(out.stat().st_size)})")
    else:
        print(df.tail(10))
    return 0


def cmd_install_daemon(args: argparse.Namespace) -> int:
    cfg = load_config(data_dir=args.data_dir, create_default=True)
    log_path = cfg.data_path / "tradebot.log"
    python_bin = Path(args.python or sys.executable).resolve()
    cli_path = Path(__file__).resolve()

    plist = {
        "Label": LAUNCHD_LABEL,
        "ProgramArguments": [
            str(python_bin),
            str(cli_path),
            "--data-dir",
            str(cfg.data_path),
            "run",
        ],
        "WorkingDirectory": str(REPO_ROOT),
        "RunAtLoad": True,
        "KeepAlive": {"SuccessfulExit": False},
        "ThrottleInterval": 15,
        "ProcessType": "Background",
        "StandardOutPath": str(log_path),
        "StandardErrorPath": str(log_path),
        "EnvironmentVariables": {
            "PYTHONUNBUFFERED": "1",
            "PATH": "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin",
        },
    }
    LAUNCHD_PLIST.parent.mkdir(parents=True, exist_ok=True)
    with LAUNCHD_PLIST.open("wb") as f:
        plistlib.dump(plist, f)
    print(f"Wrote LaunchAgent plist: {LAUNCHD_PLIST}")

    if not args.no_start:
        uid = os.getuid()
        subprocess.run(["launchctl", "bootout", f"gui/{uid}", str(LAUNCHD_PLIST)], capture_output=True)
        res = subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", str(LAUNCHD_PLIST)], capture_output=True, text=True)
        if res.returncode != 0:
            # Fallback to legacy load if gui domain unavailable
            res2 = subprocess.run(["launchctl", "load", "-w", str(LAUNCHD_PLIST)], capture_output=True, text=True)
            if res2.returncode != 0:
                print(f"launchctl error: {res.stderr.strip()} / {res2.stderr.strip()}", file=sys.stderr)
                return 1
        print(f"Started {LAUNCHD_LABEL} (log: {log_path})")
    return 0


def cmd_uninstall_daemon(args: argparse.Namespace) -> int:
    uid = os.getuid()
    if LAUNCHD_PLIST.exists():
        subprocess.run(["launchctl", "bootout", f"gui/{uid}", str(LAUNCHD_PLIST)], capture_output=True)
        subprocess.run(["launchctl", "unload", "-w", str(LAUNCHD_PLIST)], capture_output=True)
        LAUNCHD_PLIST.unlink()
        print(f"Stopped and removed {LAUNCHD_PLIST} (all Parquet data kept untouched).")
    else:
        print(f"Not installed ({LAUNCHD_PLIST} not found).")
    return 0


def cmd_logs(args: argparse.Namespace) -> int:
    cfg = load_config(data_dir=args.data_dir, create_default=False)
    log_path = cfg.data_path / "tradebot.log"
    if not log_path.exists():
        print(f"No log file yet at {log_path}")
        return 0
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    for line in lines[-args.lines :]:
        print(line)
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="tradebot", description="Autonomous multi-ticker tick-trade collector & bar builder")
    ap.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help=f"Local archive dir (default: {DEFAULT_DATA_DIR})")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Run the collector daemon in the foreground")
    p_run.add_argument("--log-level", default="INFO")
    p_run.set_defaults(func=cmd_run)

    p_st = sub.add_parser("status", help="Show daemon health, backfill %, gaps, and disk usage")
    p_st.set_defaults(func=cmd_status)

    p_add = sub.add_parser("add", help="Add or update a ticker in config.yml (hot-reloaded by daemon)")
    p_add.add_argument("symbol", help="Exchange product ID, e.g. BTC-USD, ETH-USD, SOL-USD")
    p_add.add_argument("--venue", default="coinbase", help="Exchange venue (default: coinbase)")
    p_add.add_argument("--days", type=int, default=365, help="Historical lookback in days (default: 365)")
    p_add.add_argument("--no-validate", action="store_true", help="Skip live product check on exchange")
    p_add.set_defaults(func=cmd_add)

    p_rm = sub.add_parser("remove", help="Remove a ticker from config.yml (keeps Parquet files)")
    p_rm.add_argument("symbol")
    p_rm.add_argument("--venue", default="coinbase")
    p_rm.set_defaults(func=cmd_remove)

    p_ls = sub.add_parser("list", help="List configured tickers")
    p_ls.set_defaults(func=cmd_list)

    p_cp = sub.add_parser("compact", help="Compact pending _live segments into canonical daily Parquet files")
    p_cp.add_argument("--symbol", default=None)
    p_cp.set_defaults(func=cmd_compact)

    p_vf = sub.add_parser("verify", help="Audit Parquet archive for trade_id continuity and gaps")
    p_vf.add_argument("symbol")
    p_vf.add_argument("--venue", default="coinbase")
    p_vf.add_argument("--start", default=None, help="Start day YYYY-MM-DD")
    p_vf.add_argument("--end", default=None, help="End day YYYY-MM-DD")
    p_vf.add_argument("--enqueue-gaps", action="store_true", help="Queue any detected gaps for automatic REST refill")
    p_vf.set_defaults(func=cmd_verify)

    p_bars = sub.add_parser("bars", help="Build time, tick, volume, or dollar bars for backtesting")
    p_bars.add_argument("symbol")
    p_bars.add_argument("--venue", default="coinbase")
    p_bars.add_argument("--type", choices=["time", "tick", "volume", "dollar"], default="time")
    p_bars.add_argument("--every", default="1m", help="Polars duration for --type time (e.g. 5s, 1m, 5m, 30m, 1h)")
    p_bars.add_argument("--threshold", type=float, default=None, help="Threshold for tick/volume/dollar bars")
    p_bars.add_argument("--start", default=None, help="Start day YYYY-MM-DD")
    p_bars.add_argument("--end", default=None, help="End day YYYY-MM-DD")
    p_bars.add_argument("--out", default=None, help="Output .parquet or .csv path")
    p_bars.set_defaults(func=cmd_bars)

    p_inst = sub.add_parser("install-daemon", help="Install and start the macOS launchd background agent")
    p_inst.add_argument("--python", default=None, help="Python interpreter path (default: current interpreter)")
    p_inst.add_argument("--no-start", action="store_true", help="Write plist without starting launchd")
    p_inst.set_defaults(func=cmd_install_daemon)

    p_un = sub.add_parser("uninstall-daemon", help="Stop and remove the macOS launchd agent")
    p_un.set_defaults(func=cmd_uninstall_daemon)

    p_log = sub.add_parser("logs", help="Show recent lines from tradebot.log")
    p_log.add_argument("-n", "--lines", type=int, default=40)
    p_log.set_defaults(func=cmd_logs)

    return ap


def main(argv: Optional[List[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
