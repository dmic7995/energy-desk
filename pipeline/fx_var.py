#!/usr/bin/env python3
"""ECB euro reference rates since 1999 and a 99 % one-day historical VaR backtest.

Source of record: European Central Bank, euro foreign exchange reference rates, full history
(eurofxref-hist.zip). Rates are quoted per euro; a dollar cross is USD-per-EUR divided by X-per-EUR.
EUR here is the euro (currency), not estimated ultimate recovery.

Writes (CONTRACTS.md §K)
  data/fx/ecb_reference.csv   daily reference rates per euro for the currencies the desk uses
  data/fx/var.json            backtest results per currency against the dollar, with the euro-dollar
                              VaR line and breaks for the chart

VaR method (stated, so a break count can be checked by hand)
  * returns: daily log returns of the dollar value of one unit of the currency (a dollar holder long it)
  * VaR(t): the 1st percentile (linear interpolation) of the previous 250 returns, t excluded, so the
    forecast uses only what was known the day before (no lookahead)
  * a break: the day's return is below VaR(t). Expected breaks = 1 % of test days
  * tests: Kupiec proportion of failures (1 df), Christoffersen independence (1 df) and conditional
    coverage (2 df), and the Basel traffic light on the last 250 days (green 0-4, yellow 5-9, red 10+)
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import math
import sys
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "data" / "fx"
RATES_CSV = DIR / "ecb_reference.csv"
OUT = DIR / "var.json"
UA = "energy-desk/1.0 (+https://github.com/dmic7995/energy-desk)"
URL = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
# currencies kept: the dollar, and the home currencies of foreign energy names in the universe
KEEP = ["USD", "GBP", "JPY", "CHF", "CAD", "AUD", "NOK", "SEK", "DKK", "CNY", "INR", "BRL", "MXN", "KRW", "ZAR"]
WINDOW = 250
LEVEL = 0.99


# ------------------------------------------------------------------------------------------ fetch
def fetch(tries: int = 4) -> Dict[str, Dict[str, float]]:
    err = None
    for i in range(tries):
        try:
            req = urllib.request.Request(URL, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                blob = r.read()
            with zipfile.ZipFile(io.BytesIO(blob)) as z:
                text = z.read(z.namelist()[0]).decode("utf-8-sig")
            return parse(text)
        except Exception as e:
            err = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"{type(err).__name__}: {err}")


def parse(text: str) -> Dict[str, Dict[str, float]]:
    out: Dict[str, Dict[str, float]] = {}
    for r in csv.DictReader(io.StringIO(text)):
        d = (r.get("Date") or "").strip()
        if not d:
            continue
        row = {}
        for c in KEEP:
            v = (r.get(c) or "").strip()
            if v and v != "N/A":
                row[c] = float(v)
        if row:
            out[d] = row
    return out


def read_rates(path: Path = RATES_CSV) -> Dict[str, Dict[str, float]]:
    if not path.exists():
        return {}
    with path.open() as f:
        return {r["date"]: {c: float(r[c]) for c in KEEP if r.get(c)} for r in csv.DictReader(f)}


def write_rates(rows: Dict[str, Dict[str, float]], path: Path = RATES_CSV) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date"] + KEEP)
        for d in sorted(rows):
            w.writerow([d] + [("%g" % rows[d][c]) if c in rows[d] else "" for c in KEEP])


def usd_per_unit(rows: Dict[str, Dict[str, float]], ccy: str) -> List[tuple]:
    """[(date, dollars per one unit of ccy)]; for EUR this is the USD column itself."""
    out = []
    for d in sorted(rows):
        r = rows[d]
        if "USD" not in r:
            continue
        if ccy == "EUR":
            out.append((d, r["USD"]))
        elif ccy in r and r[ccy] > 0:
            out.append((d, r["USD"] / r[ccy]))
    return out


# --------------------------------------------------------------------------------------- backtest
def chi2_sf(x: float, df: int) -> float:
    if x <= 0:
        return 1.0
    if df == 1:
        return math.erfc(math.sqrt(x / 2))
    if df == 2:
        return math.exp(-x / 2)
    raise ValueError(df)


def _ll(p: float, x: int, n: int) -> float:
    """log of p^x (1-p)^(n-x), with 0 log 0 = 0."""
    a = x * math.log(p) if x else 0.0
    b = (n - x) * math.log(1 - p) if n - x else 0.0
    return a + b


def kupiec(breaks: int, n: int, p: float) -> Dict[str, float]:
    lr = -2 * (_ll(p, breaks, n) - _ll(breaks / n, breaks, n)) if 0 < breaks < n else -2 * _ll(p, breaks, n)
    return {"lr": lr, "p_value": chi2_sf(lr, 1)}


def christoffersen(hits: Sequence[int]) -> Dict[str, float]:
    n00 = n01 = n10 = n11 = 0
    for a, b in zip(hits, hits[1:]):
        if a == 0 and b == 0:
            n00 += 1
        elif a == 0:
            n01 += 1
        elif b == 0:
            n10 += 1
        else:
            n11 += 1
    pi = (n01 + n11) / max(n00 + n01 + n10 + n11, 1)
    pi01 = n01 / max(n00 + n01, 1)
    pi11 = n11 / max(n10 + n11, 1)
    if pi in (0, 1):
        return {"lr": 0.0, "p_value": 1.0, "n01": n01, "n11": n11}
    l0 = _ll(pi, n01 + n11, n00 + n01 + n10 + n11)
    l1 = _ll(pi01, n01, n00 + n01) if 0 < pi01 < 1 else 0.0
    l1 += _ll(pi11, n11, n10 + n11) if 0 < pi11 < 1 else 0.0
    lr = max(-2 * (l0 - l1), 0.0)
    return {"lr": lr, "p_value": chi2_sf(lr, 1), "n01": n01, "n11": n11}


def traffic_light(breaks_250: int) -> str:
    return "green" if breaks_250 <= 4 else "yellow" if breaks_250 <= 9 else "red"


def var_backtest(dates: Sequence[str], returns: Sequence[float], window: int = WINDOW,
                 level: float = LEVEL, keep_series: bool = False) -> Optional[dict]:
    """Rolling historical VaR on `returns` (log returns, long position). None when there are too few days."""
    r = np.asarray(returns, dtype=float)
    if len(r) <= window + 20:
        return None
    q = 1 - level
    var = np.full(len(r), np.nan)
    for t in range(window, len(r)):
        var[t] = np.quantile(r[t - window:t], q, method="linear")
    test = slice(window, len(r))
    hits = (r[test] < var[test]).astype(int)
    n, x = len(hits), int(hits.sum())
    pof = kupiec(x, n, q)
    ind = christoffersen(hits.tolist())
    cc_lr = pof["lr"] + ind["lr"]
    last250 = int(hits[-250:].sum())
    tdates = list(dates[window:])
    by_year: Dict[str, int] = {}
    for d, h in zip(tdates, hits):
        by_year[d[:4]] = by_year.get(d[:4], 0) + int(h)
    worst_i = int(np.argmin(r[test] - var[test])) if x else None
    out = {
        "test_days": n, "first_test_day": tdates[0], "last_day": tdates[-1], "breaks": x,
        "expected": round(n * q, 1), "break_rate": x / n,
        "kupiec_lr": round(pof["lr"], 3), "kupiec_p": round(pof["p_value"], 5),
        "independence_lr": round(ind["lr"], 3), "independence_p": round(ind["p_value"], 5),
        "back_to_back_breaks": ind["n11"],
        "cc_lr": round(cc_lr, 3), "cc_p": round(chi2_sf(cc_lr, 2), 5),
        "breaks_last_250": last250, "traffic_light": traffic_light(last250),
        "var_latest": float(np.quantile(r[-window:], q, method="linear")),
        "breaks_by_year": by_year,
        "worst_break": {"date": tdates[worst_i], "return": float(r[window + worst_i]), "var": float(var[window + worst_i])} if x else None,
    }
    if keep_series:
        out["series"] = {"date": tdates, "ret": [round(float(v), 6) for v in r[test]],
                         "var": [round(float(v), 6) for v in var[test]], "break": hits.tolist()}
    return out


def log_returns(prices: Sequence[tuple]):
    d = [p[0] for p in prices][1:]
    v = np.log(np.asarray([p[1] for p in prices], dtype=float))
    return d, np.diff(v)


# ------------------------------------------------------------------------------------------ build
NAMES = {"EUR": "Euro", "GBP": "Pound sterling", "JPY": "Japanese yen", "CHF": "Swiss franc", "CAD": "Canadian dollar",
         "AUD": "Australian dollar", "NOK": "Norwegian krone", "SEK": "Swedish krona", "DKK": "Danish krone",
         "CNY": "Chinese yuan", "INR": "Indian rupee", "BRL": "Brazilian real", "MXN": "Mexican peso",
         "KRW": "South Korean won", "ZAR": "South African rand"}


def build(rows: Dict[str, Dict[str, float]], errors: Dict[str, str], now: str) -> dict:
    pairs = []
    chart = None
    for ccy in ["EUR"] + [c for c in KEEP if c != "USD"]:
        px = usd_per_unit(rows, ccy)
        if len(px) < WINDOW + 50:
            continue
        d, r = log_returns(px)
        res = var_backtest(d, r, keep_series=(ccy == "EUR"))
        if not res:
            continue
        if ccy == "EUR":
            chart = res.pop("series")
        pairs.append({"ccy": ccy, "name": NAMES.get(ccy, ccy), "pair": f"{ccy}/USD", "first": px[0][0],
                      "last": px[-1][0], "usd_per_unit": px[-1][1], **res})
    last = max(rows)
    return {
        "as_of": last, "generated_at": now, "stale": bool(errors), "errors": errors,
        "provenance": {"source": "European Central Bank, euro foreign exchange reference rates (full history)",
                       "url": URL, "units": "currency per euro; returns are daily log returns of USD per unit",
                       "frequency": "daily (TARGET business days, 16:00 CET)", "first_date": min(rows), "accessed": now,
                       "method": f"1-day {LEVEL:.0%} historical VaR, {WINDOW}-day window ending the day before, linear quantile; "
                                 "long the currency against the dollar"},
        "window": WINDOW, "level": LEVEL,
        "pairs": pairs,
        "eurusd_chart": chart,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--offline", action="store_true", help="rebuild var.json from data/fx/ecb_reference.csv")
    a = ap.parse_args(argv)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    stored = read_rates()
    errors: Dict[str, str] = {}
    rows = dict(stored)
    if not a.offline:
        try:
            got = fetch()
            if len(got) < len(stored) * 0.98:
                raise RuntimeError(f"ECB file has {len(got)} days, store has {len(stored)}: kept the store")
            rows.update(got)
        except Exception as e:
            errors["ecb"] = str(e)[:200]
    if not rows:
        print("no ECB data:", errors, file=sys.stderr)
        return 1
    if not a.offline:
        write_rates(rows)
    out = build(rows, errors, now)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    eur = next(p for p in out["pairs"] if p["ccy"] == "EUR")
    print(f"fx: {len(rows)} days to {out['as_of']}; EUR/USD 99% VaR breaks {eur['breaks']} vs {eur['expected']} expected "
          f"(Kupiec p {eur['kupiec_p']}), last 250 days {eur['breaks_last_250']} ({eur['traffic_light']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
