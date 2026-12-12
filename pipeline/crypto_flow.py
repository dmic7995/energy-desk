#!/usr/bin/env python3
"""Crypto order flow from Kraken's public trade history: 1-minute bars with buy and sell volume.

Every Kraken trade carries the taker's side (b = buyer lifted the offer, s = seller hit the bid), so
summing volume by side per minute gives the same "delta" (buy minus sell volume) her Sierra Chart method
uses, for free and without Sierra. The site builds 5-minute and 30-minute bars from these and scores
delta pushes with the same math as sierra/MetricsOutlierZonesV3.cpp.

  python3 pipeline/crypto_flow.py                 # update all coins from where the last run stopped
  python3 pipeline/crypto_flow.py --backfill-hours 72

Output: data/flow/<COIN>_1m.csv  (t = minute start, Unix seconds UTC; open, high, low, close;
        volume, buy, sell, trades) and data/flow/state.json (Kraken cursor per coin). Keeps 7 days.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT = REPO_ROOT / "data" / "flow"
COINS = {"BTC": "XBTUSD", "ETH": "ETHUSD", "XMR": "XMRUSD"}  # Kraken REST pair names
RETAIN_SECONDS = 7 * 86400
FIELDS = ["t", "open", "high", "low", "close", "volume", "buy", "sell", "trades"]
UA = "energy-desk research (github.com/dmic7995/energy-desk)"
PAUSE = 1.2          # seconds between calls: Kraken's public endpoints allow about one call per second
MAX_CALLS = 900      # per coin per run, so one run cannot loop for ever


def fetch_page(pair: str, since: str) -> Tuple[List[list], str]:
    q = urllib.parse.urlencode({"pair": pair, "since": since, "count": 1000})
    req = urllib.request.Request(f"https://api.kraken.com/0/public/Trades?{q}", headers={"User-Agent": UA})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:  # nosec: fixed public endpoint
                body = json.loads(r.read().decode("utf-8"))
            break
        except Exception as e:
            if attempt == 4:
                raise
            print(f"  {pair}: {type(e).__name__}, retrying", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    if body.get("error"):
        errs = ";".join(body["error"])
        if "EAPI:Rate limit" in errs or "Too many" in errs:
            time.sleep(10)
            return [], since
        raise RuntimeError(f"Kraken error for {pair}: {errs}")
    res = body["result"]
    last = str(res.pop("last"))
    trades = next(iter(res.values()), [])
    return trades, last


def to_minutes(trades: Iterable[list]) -> Dict[int, dict]:
    """Kraken trade rows [price, volume, time, side, type, misc, id] -> {minute: bar}."""
    bars: Dict[int, dict] = {}
    for tr in trades:
        price, vol, ts, side = float(tr[0]), float(tr[1]), float(tr[2]), tr[3]
        if price <= 0 or vol <= 0:
            continue
        m = int(ts // 60) * 60
        b = bars.get(m)
        if b is None:
            b = bars[m] = {"t": m, "open": price, "high": price, "low": price, "close": price,
                           "volume": 0.0, "buy": 0.0, "sell": 0.0, "trades": 0, "_first": ts, "_last": ts}
        if ts < b["_first"]:
            b["_first"], b["open"] = ts, price
        if ts >= b["_last"]:
            b["_last"], b["close"] = ts, price
        b["high"], b["low"] = max(b["high"], price), min(b["low"], price)
        b["volume"] += vol
        b["buy" if side == "b" else "sell"] += vol
        b["trades"] += 1
    return bars


def merge(existing: Dict[int, dict], new: Dict[int, dict]) -> Dict[int, dict]:
    """New trades for a minute already on file (the run boundary) are added to that minute."""
    for m, b in new.items():
        old = existing.get(m)
        if old is None:
            existing[m] = b
            continue
        if b.get("_first", 0) < old.get("_first", float("inf")):
            old["open"], old["_first"] = b["open"], b.get("_first")
        if b.get("_last", 0) >= old.get("_last", 0):
            old["close"], old["_last"] = b["close"], b.get("_last")
        old["high"], old["low"] = max(old["high"], b["high"]), min(old["low"], b["low"])
        for k in ("volume", "buy", "sell", "trades"):
            old[k] += b[k]
    return existing


def read_bars(path: Path) -> Dict[int, dict]:
    if not path.exists():
        return {}
    out = {}
    with path.open() as f:
        for r in csv.DictReader(f):
            b = {k: float(r[k]) for k in FIELDS}
            b["t"], b["trades"] = int(b["t"]), int(b["trades"])
            # stored minute: any later trade (the cursor only moves forward) keeps its open, updates its close
            b["_first"] = b["_last"] = float(b["t"])
            out[b["t"]] = b
    return out


def write_bars(path: Path, bars: Dict[int, dict], now: float) -> int:
    keep = [bars[m] for m in sorted(bars) if m >= now - RETAIN_SECONDS]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for b in keep:
            w.writerow([b["t"]] + [f"{b[k]:.10g}" for k in ("open", "high", "low", "close")]
                       + [f"{b[k]:.8f}".rstrip("0").rstrip(".") or "0" for k in ("volume", "buy", "sell")] + [b["trades"]])
    return len(keep)


def update_coin(coin: str, state: dict, backfill_hours: float, now: float) -> str:
    pair = COINS[coin]
    path = OUT / f"{coin}_1m.csv"
    bars = read_bars(path)
    since = state.get(coin) or str(int((now - backfill_hours * 3600) * 1e9))
    calls, total = 0, 0
    while calls < MAX_CALLS:
        trades, last = fetch_page(pair, since)
        calls += 1
        if trades:
            merge(bars, to_minutes(trades))
            total += len(trades)
        if last == since or not trades:
            break
        since = last
        if len(trades) < 1000:
            break
        time.sleep(PAUSE)
    state[coin] = since
    n = write_bars(path, bars, now)
    newest = max(bars) if bars else None
    return f"{coin}: {total} trades in {calls} calls; {n} minutes on file; newest " + \
        (time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(newest)) if newest else "none")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backfill-hours", type=float, default=72, help="history to fetch for a coin with no cursor yet")
    ap.add_argument("--coins", nargs="*", default=list(COINS))
    a = ap.parse_args(argv)
    state_path = OUT / "state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    now = time.time()
    failed = 0
    for coin in a.coins:
        try:
            print(update_coin(coin, state.setdefault("cursor", {}), a.backfill_hours, now))
        except Exception as e:
            failed += 1
            print(f"{coin}: failed ({type(e).__name__}: {str(e)[:120]})", file=sys.stderr)
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        state["source"] = "Kraken public trades (api.kraken.com/0/public/Trades); side = taker side"
        state_path.write_text(json.dumps(state, indent=1))
    return 1 if failed == len(a.coins) else 0


if __name__ == "__main__":
    sys.exit(main())
