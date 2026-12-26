#!/usr/bin/env python3
"""US Treasury curve: daily par yields from the Treasury, a bootstrapped zero curve and a bond pricer.

Source of record: home.treasury.gov, Daily Treasury Par Yield Curve Rates (one CSV per year, back to 1990).
The par yields are bond-equivalent (semi-annual) yields read from the Treasury's own curve (CONTRACTS.md §K).

Writes
  data/rates/ust_par.csv    every published day since 1990, one column per tenor (blank when not published)
  data/rates/curve.json     latest par and zero curves, discount factors, 6-month forwards, curves a week,
                            a month and a year earlier, key-tenor history, the example bond, and the
                            risk-free inputs the briefs cite

Bootstrap (stated, so the numbers can be checked by hand)
  * Tenors up to 6 months are bills: zero-coupon, so the published yield is already a zero rate
    (semi-annual compounding): D(t) = (1 + y/2) ** (-2t).
  * From 1 year on, par yields are interpolated linearly at every half year and stripped in order:
    D(t_n) = (1 - c/2 * sum(D(t_i), i < n)) / (1 + c/2), where c is the par yield at t_n.
  * Between nodes, discount factors are interpolated log-linearly (flat forwards).
  * A par bond priced on the bootstrapped curve comes back at 100 (tested in pipeline/tests).

A fetch never replaces stored days with older or fewer ones: rows merge by date, and a failed year
leaves the stored file as it was, marked stale with the reason.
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
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
PAR_CSV = ROOT / "data" / "rates" / "ust_par.csv"
OUT = ROOT / "data" / "rates" / "curve.json"
UA = "energy-desk/1.0 (+https://github.com/dmic7995/energy-desk)"
URL = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
       "{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv")
FIRST_YEAR = 1990

# Treasury column name -> (our column, years)
TENORS: List[Tuple[str, str, float]] = [
    ("1 Mo", "1M", 1 / 12), ("1.5 Month", "6W", 0.125), ("2 Mo", "2M", 1 / 6), ("3 Mo", "3M", 0.25),
    ("4 Mo", "4M", 1 / 3), ("6 Mo", "6M", 0.5), ("1 Yr", "1Y", 1.0), ("2 Yr", "2Y", 2.0), ("3 Yr", "3Y", 3.0),
    ("5 Yr", "5Y", 5.0), ("7 Yr", "7Y", 7.0), ("10 Yr", "10Y", 10.0), ("20 Yr", "20Y", 20.0), ("30 Yr", "30Y", 30.0),
]
COLS = [c for _, c, _ in TENORS]
YEARS = {c: t for _, c, t in TENORS}
KEY_TENORS = ["3M", "2Y", "5Y", "10Y", "30Y"]


# ----------------------------------------------------------------------------------------- fetch
def _get(url: str, tries: int = 4) -> str:
    err: Optional[Exception] = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/csv"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8-sig")
        except Exception as e:  # network errors are retried, then reported
            err = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"{type(err).__name__}: {err}")


def parse_year(text: str) -> Dict[str, Dict[str, float]]:
    """{iso date: {col: yield in %}} from one Treasury CSV; blank or N/A cells are left out."""
    out: Dict[str, Dict[str, float]] = {}
    names = {src: col for src, col, _ in TENORS}
    for r in csv.DictReader(io.StringIO(text)):
        raw = (r.get("Date") or "").strip()
        if not raw:
            continue
        m, d, y = raw.split("/")
        day = f"{y}-{int(m):02d}-{int(d):02d}"
        row = {}
        for src, val in r.items():
            col = names.get((src or "").strip())
            if col and val not in (None, "", "N/A"):
                try:
                    row[col] = float(val)
                except ValueError:
                    pass
        if row:
            out[day] = row
    return out


def read_par(path: Path = PAR_CSV) -> Dict[str, Dict[str, float]]:
    if not path.exists():
        return {}
    out = {}
    with path.open() as f:
        for r in csv.DictReader(f):
            out[r["date"]] = {c: float(r[c]) for c in COLS if r.get(c)}
    return out


def write_par(rows: Dict[str, Dict[str, float]], path: Path = PAR_CSV) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date"] + COLS)
        for d in sorted(rows):
            w.writerow([d] + [("%g" % rows[d][c]) if c in rows[d] else "" for c in COLS])


def update(full: bool = False) -> Tuple[Dict[str, Dict[str, float]], Dict[str, str]]:
    """Merge the Treasury's files into the stored history. Current year always; earlier years when the
    store is empty, on --full, or in the first week of January (late revisions to December)."""
    stored = read_par()
    today = dt.date.today()
    years = set([today.year])
    if full or not stored:
        years |= set(range(FIRST_YEAR, today.year + 1))
    if today.month == 1 and today.day <= 10:
        years.add(today.year - 1)
    errors = {}
    merged = dict(stored)
    for y in sorted(years):
        try:
            got = parse_year(_get(URL.format(y=y)))
        except Exception as e:
            errors[str(y)] = str(e)[:200]
            continue
        merged.update(got)
    return merged, errors


# ------------------------------------------------------------------------------------- bootstrap
def bootstrap(par: Dict[str, float]) -> List[Dict[str, float]]:
    """Nodes [{t, df, zero_sa, zero_cc, fwd_6m}] from one day's par yields (percent)."""
    bills = sorted((YEARS[c], par[c] / 100) for c in COLS if c in par and YEARS[c] <= 0.5)
    coupons = sorted((YEARS[c], par[c] / 100) for c in COLS if c in par and YEARS[c] >= 0.5)
    nodes: List[Tuple[float, float]] = [(t, (1 + y / 2) ** (-2 * t)) for t, y in bills]
    if len(coupons) < 2:
        return _decorate(nodes)
    ts = [t for t, _ in coupons]
    ys = [y for _, y in coupons]

    def par_at(t: float) -> float:
        return interp(ts, ys, t)

    grid = [0.5 * k for k in range(1, int(round(ts[-1] * 2)) + 1)]
    dfs: List[float] = []
    for t in grid:
        c = par_at(t)
        if t == 0.5:
            d = (1 + c / 2) ** (-1)
        else:
            d = (1 - c / 2 * sum(dfs)) / (1 + c / 2)
        dfs.append(d)
    have = {round(t, 6) for t, _ in nodes}
    nodes += [(t, d) for t, d in zip(grid, dfs) if round(t, 6) not in have]
    return _decorate(sorted(nodes))


def _decorate(nodes: Sequence[Tuple[float, float]]) -> List[Dict[str, float]]:
    out = []
    for t, d in nodes:
        node = {"t": round(t, 6), "df": d, "zero_sa": 2 * (d ** (-1 / (2 * t)) - 1) * 100,
                "zero_cc": -math.log(d) / t * 100}
        if t >= 1.0 and abs(t * 2 - round(t * 2)) < 1e-9:
            prev = discount(nodes, t - 0.5)
            node["fwd_6m"] = 2 * (prev / d - 1) * 100
        out.append(node)
    return out


def interp(xs: Sequence[float], ys: Sequence[float], x: float) -> float:
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            w = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + w * (ys[i] - ys[i - 1])
    return ys[-1]


def discount(nodes, t: float) -> float:
    """D(t) from nodes (dicts or (t, df) pairs), log-linear between nodes, flat forward past the ends."""
    pts = [(n["t"], n["df"]) if isinstance(n, dict) else (n[0], n[1]) for n in nodes]
    pts = sorted(pts)
    if t <= 0:
        return 1.0
    if t <= pts[0][0]:
        return pts[0][1] ** (t / pts[0][0])
    for (t0, d0), (t1, d1) in zip(pts, pts[1:]):
        if t <= t1:
            w = (t - t0) / (t1 - t0)
            return math.exp((1 - w) * math.log(d0) + w * math.log(d1))
    tn, dn = pts[-1]
    return dn ** (t / tn)


# ------------------------------------------------------------------------------------ bond maths
def price_bond(nodes, coupon_pct: float, years: float, freq: int = 2) -> Dict[str, float]:
    """A bullet bond settling on a coupon date (no accrued interest): price per 100 face on the curve,
    its yield to maturity, Macaulay and modified duration, convexity and DV01 (per 100 face)."""
    n = int(round(years * freq))
    c = coupon_pct / freq
    times = [(k + 1) / freq for k in range(n)]
    flows = [c] * n
    flows[-1] += 100
    price = sum(f * discount(nodes, t) for f, t in zip(flows, times))
    y = ytm(flows, times, price, freq)
    mac, mod, conv = durations(flows, times, y, freq)
    return {"coupon_pct": coupon_pct, "years": years, "freq": freq, "price": price, "ytm_pct": y * 100,
            "macaulay": mac, "modified": mod, "convexity": conv, "dv01": mod * price / 10000}


def pv_at_yield(flows, times, y: float, freq: int) -> float:
    return sum(f / (1 + y / freq) ** (freq * t) for f, t in zip(flows, times))


def ytm(flows, times, price: float, freq: int = 2) -> float:
    lo, hi = -0.05, 0.5
    for _ in range(200):
        mid = (lo + hi) / 2
        if pv_at_yield(flows, times, mid, freq) > price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def durations(flows, times, y: float, freq: int) -> Tuple[float, float, float]:
    p = pv_at_yield(flows, times, y, freq)
    mac = sum(t * f / (1 + y / freq) ** (freq * t) for f, t in zip(flows, times)) / p
    mod = mac / (1 + y / freq)
    conv = sum(f * (freq * t) * (freq * t + 1) / (1 + y / freq) ** (freq * t + 2)
               for f, t in zip(flows, times)) / (p * freq ** 2)
    return mac, mod, conv


# ------------------------------------------------------------------------------------------ build
def day_on_or_before(days: Sequence[str], target: str) -> Optional[str]:
    best = None
    for d in days:
        if d <= target:
            best = d
        else:
            break
    return best


def build(rows: Dict[str, Dict[str, float]], errors: Dict[str, str], now: str,
          bond: Tuple[float, float] = (4.0, 10.0)) -> dict:
    days = sorted(rows)
    last = days[-1]
    ld = dt.date.fromisoformat(last)
    nodes = bootstrap(rows[last])

    def curve(day: Optional[str]):
        if not day:
            return None
        nd = bootstrap(rows[day])
        return {"date": day, "par": rows[day], "zero_sa": {f"{n['t']:g}": round(n["zero_sa"], 4) for n in nd}}

    compare = {lab: curve(day_on_or_before(days, (ld - dt.timedelta(days=k)).isoformat()))
               for lab, k in (("1w", 7), ("1m", 30), ("1y", 365))}
    # key tenors and spreads, every day since 2018 (the desk's analysis window) and weekly before that
    hist = []
    for d in days:
        if d < "2018-01-01" and dt.date.fromisoformat(d).weekday() != 4:
            continue
        r = rows[d]
        h = {"date": d, **{k: r.get(k) for k in KEY_TENORS}}
        if r.get("10Y") is not None and r.get("2Y") is not None:
            h["s10_2"] = round(r["10Y"] - r["2Y"], 3)
        if r.get("10Y") is not None and r.get("3M") is not None:
            h["s10_3m"] = round(r["10Y"] - r["3M"], 3)
        hist.append(h)
    cols = ["date"] + KEY_TENORS + ["s10_2", "s10_3m"]
    history = {c: [h.get(c) for h in hist] for c in cols}
    ex = price_bond(nodes, *bond)
    n10 = next((n for n in nodes if abs(n["t"] - 10) < 1e-9), None)
    r = rows[last]
    return {
        "as_of": last,
        "generated_at": now,
        "stale": bool(errors) and str(ld.year) in errors,
        "errors": errors,
        "provenance": {"source": "US Department of the Treasury, Daily Treasury Par Yield Curve Rates",
                       "url": URL.format(y=ld.year), "units": "percent, bond-equivalent (semi-annual) par yields",
                       "frequency": "daily (business days)", "first_date": days[0], "rows": len(days),
                       "method": "bills (<= 6M) as zero rates; par yields linear at half-year nodes, stripped in order; "
                                 "log-linear discount factors between nodes",
                       "accessed": now},
        "par": r,
        "nodes": [{k: (round(v, 8) if k == "df" else round(v, 4)) for k, v in n.items()} for n in nodes],
        "compare": compare,
        "history": history,  # columnar: daily since 2018, Fridays before
        "example_bond": {**{k: round(v, 6) for k, v in ex.items()},
                         "label": f"{bond[1]:g}-year {bond[0]:g}% bond settling {last}, semi-annual coupons"},
        "brief_inputs": {
            "as_of": last,
            "rf_3m_pct": r.get("3M"), "rf_10y_par_pct": r.get("10Y"), "rf_30y_par_pct": r.get("30Y"),
            "rf_10y_zero_cc_pct": round(n10["zero_cc"], 4) if n10 else None,
            "slope_10y_2y_pct": round(r["10Y"] - r["2Y"], 3) if "10Y" in r and "2Y" in r else None,
            "slope_10y_3m_pct": round(r["10Y"] - r["3M"], 3) if "10Y" in r and "3M" in r else None,
            "source": "US Treasury par yield curve (data/rates/curve.json)",
        },
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--full", action="store_true", help="refetch every year since 1990")
    ap.add_argument("--offline", action="store_true", help="rebuild curve.json from data/rates/ust_par.csv only")
    ap.add_argument("--price", nargs=2, type=float, metavar=("COUPON_PCT", "YEARS"),
                    help="print the price of a bond on the latest curve and exit")
    a = ap.parse_args(argv)
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if a.offline or a.price:
        rows, errors = read_par(), {}
    else:
        rows, errors = update(a.full)
    if not rows:
        print("no Treasury data stored or fetched:", errors, file=sys.stderr)
        return 1
    if a.price:
        last = max(rows)
        print(json.dumps({"as_of": last, **price_bond(bootstrap(rows[last]), *a.price)}, indent=1))
        return 0
    if not a.offline:
        stored = read_par()
        if len(rows) < len(stored):  # never shrink the store
            print("refusing to write fewer days than stored", file=sys.stderr)
            return 1
        write_par(rows)
    out = build(rows, errors, now)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    eb = out["example_bond"]
    print(f"treasury: {len(rows)} days to {out['as_of']}; {eb['label']}: {eb['price']:.2f} (ytm {eb['ytm_pct']:.3f}%)"
          + (f"; errors {errors}" if errors else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
