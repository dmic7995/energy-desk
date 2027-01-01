#!/usr/bin/env python3
"""Market analytics for the Markets board and the Today tab (CONTRACTS.md §J style).

Reads the committed daily bars (``data/bars/<KEY>.csv``) for every series in ``data/summary.json`` and writes
``data/markets/stats.json``: realised volatility, the last move in units of its own recent volatility, where the
close sits in its 52-week range and its 5-year history, trend against the 50- and 200-day averages, drawdown,
60-day correlation with WTI and the S&P 500, a cross-asset correlation matrix, and the unusual moves.

Every figure is computed from the bars; nothing is estimated. A series with too few bars for a figure gets None
for it, with the sample size beside it. Yields and swap rates (``rate`` in summary.json) move in basis points, so
their returns are daily changes in bp; every other series uses log returns.

Run: ``python3 pipeline/market_stats.py`` (site/build.py also runs it, so the board always matches the bars).
"""
from __future__ import annotations

import csv
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUMMARY = ROOT / "data" / "summary.json"
BARS = ROOT / "data" / "bars"
OUT = ROOT / "data" / "markets" / "stats.json"

ANNUAL = 252
VOL_SHORT, VOL_LONG = 20, 60
Z_WINDOW = 60          # the last move is measured against the 60 moves before it
CORR_WINDOW = 60
CORR_MIN = 40          # fewer common days than this and the correlation is left out
UNUSUAL_Z = 2.5
SPARK_POINTS = 60
SPARK_DAYS = 126       # about six months of closes in the sparkline
MATRIX_KEYS = ["WTI", "BRENT", "GOLD", "SILVER", "SPX", "RUT", "DXY", "EURUSD", "USDJPY", "US2Y", "US10Y", "US30Y", "VIX", "OVX"]


def read_bars(path: Path) -> list[tuple[str, float]]:
    """(date, close) rows with a usable final close, oldest first, one per date (the last row wins)."""
    rows: dict[str, float] = {}
    with path.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                c = float(r.get("close") or "nan")
            except ValueError:
                continue
            if str(r.get("final", "1")).strip() == "0":   # a provisional intraday bar: summary.json waits for the final close too
                continue
            if math.isfinite(c) and r.get("date"):
                rows[r["date"][:10]] = c
    return sorted(rows.items())


def moves(closes: list[float], rate: bool) -> list[float]:
    """Daily changes: basis points for rates, log returns in percent otherwise (non-positive prices skipped)."""
    out = []
    for a, b in zip(closes, closes[1:]):
        if rate:
            out.append((b - a) * 100.0)
        elif a > 0 and b > 0:
            out.append(math.log(b / a) * 100.0)
        else:
            out.append(float("nan"))
    return out


def _clean(xs):
    return [x for x in xs if x is not None and math.isfinite(x)]


def stdev(xs: list[float]) -> float | None:
    xs = _clean(xs)
    if len(xs) < 2:
        return None
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def pearson(a: list[float], b: list[float]) -> float | None:
    pairs = [(x, y) for x, y in zip(a, b) if math.isfinite(x) and math.isfinite(y)]
    if len(pairs) < CORR_MIN:
        return None
    mx = sum(p[0] for p in pairs) / len(pairs)
    my = sum(p[1] for p in pairs) / len(pairs)
    sxy = sum((x - mx) * (y - my) for x, y in pairs)
    sxx = sum((x - mx) ** 2 for x, _ in pairs)
    syy = sum((y - my) ** 2 for _, y in pairs)
    if sxx <= 0 or syy <= 0:
        return None
    return sxy / math.sqrt(sxx * syy)


def sma(xs: list[float], n: int) -> float | None:
    return sum(xs[-n:]) / n if len(xs) >= n else None


def rnd(v, d=4):
    return None if v is None or not math.isfinite(v) else round(v, d)


def downsample(xs: list[float], n: int) -> list[float]:
    if len(xs) <= n:
        return list(xs)
    step = (len(xs) - 1) / (n - 1)
    return [xs[round(i * step)] for i in range(n)]


def series_stats(rows: list[tuple[str, float]], rate: bool) -> dict:
    dates = [d for d, _ in rows]
    closes = [c for _, c in rows]
    n = len(closes)
    last_d = date.fromisoformat(dates[-1])
    mv = moves(closes, rate)
    vol_mult = math.sqrt(ANNUAL)
    v20 = stdev(mv[-VOL_SHORT:]) if len(mv) >= VOL_SHORT else None
    v60 = stdev(mv[-VOL_LONG:]) if len(mv) >= VOL_LONG else None
    prior = mv[-Z_WINDOW - 1:-1]
    sd_prior = stdev(prior) if len(prior) >= Z_WINDOW else None
    z = (mv[-1] / sd_prior) if (mv and sd_prior and math.isfinite(mv[-1])) else None

    yr = [c for d, c in rows if date.fromisoformat(d) > last_d - timedelta(days=365)]
    hi, lo = (max(yr), min(yr)) if len(yr) >= 2 else (None, None)
    pos52 = (closes[-1] - lo) / (hi - lo) if hi is not None and hi > lo else None
    five = [c for d, c in rows if date.fromisoformat(d) > last_d - timedelta(days=5 * 365 + 1)]
    pctl5 = (sum(1 for c in five if c <= closes[-1]) / len(five)) if len(five) >= 250 else None

    s50, s200 = sma(closes, 50), sma(closes, 200)
    def gap(s):
        if s is None:
            return None
        return (closes[-1] - s) * 100.0 if rate else (closes[-1] / s - 1.0) * 100.0
    trend = None
    if s50 is not None and s200 is not None:
        c = closes[-1]
        trend = "up" if c > s50 > s200 else "down" if c < s50 < s200 else "mixed"
    dd52 = (closes[-1] / hi - 1.0) * 100.0 if (not rate and hi) else None
    dd_bp = (closes[-1] - hi) * 100.0 if (rate and hi is not None) else None

    spark_src = closes[-SPARK_DAYS:]
    return {
        "n": n,
        "first": dates[0],
        "last": dates[-1],
        "close": rnd(closes[-1], 6),
        # shown as the simple change (as summary.json shows it); volatility and z use the log moves
        "move_1d": rnd((closes[-1] - closes[-2]) * 100.0 if rate else (closes[-1] / closes[-2] - 1.0) * 100.0, 4) if n >= 2 and (rate or closes[-2] > 0) else None,
        "move_unit": "bp" if rate else "%",
        "vol20": rnd(v20 * vol_mult if v20 is not None else None, 3),
        "vol60": rnd(v60 * vol_mult if v60 is not None else None, 3),
        "vol_unit": "bp a year" if rate else "% a year",
        "z_1d": rnd(z, 3),
        "z_n": len(_clean(prior)),
        "pos_52w": rnd(pos52, 4),
        "pctl_5y": rnd(pctl5, 4),
        "pctl_5y_n": len(five),
        "gap_50d": rnd(gap(s50), 3),
        "gap_200d": rnd(gap(s200), 3),
        "gap_unit": "bp" if rate else "%",
        "trend": trend,
        "dd_52w": rnd(dd52, 3),
        "dd_52w_bp": rnd(dd_bp, 2),
        "spark": [rnd(x, 6) for x in downsample(spark_src, SPARK_POINTS)],
        "spark_from": dates[-len(spark_src)],
        "_moves": dict(zip(dates[1:], mv)),   # dropped before writing
    }


def aligned(a: dict, b: dict, window: int) -> tuple[list[float], list[float]]:
    common = sorted(set(a) & set(b))[-window:]
    return [a[d] for d in common], [b[d] for d in common]


def build(summary_path: Path = SUMMARY, bars_dir: Path = BARS) -> dict:
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    series = summary.get("series") or {}
    stats: dict[str, dict] = {}
    missing = []
    for key, meta in series.items():
        path = bars_dir / f"{key}.csv"
        if not path.exists():
            missing.append({"key": key, "reason": "no bar file"})
            continue
        rows = read_bars(path)
        if len(rows) < 3:
            missing.append({"key": key, "reason": f"only {len(rows)} bars"})
            continue
        st = series_stats(rows, bool(meta.get("rate")))
        st["name"] = meta.get("name") or key
        st["group"] = meta.get("group")
        st["rate"] = bool(meta.get("rate"))
        stats[key] = st

    for anchor, field in (("WTI", "corr_wti"), ("SPX", "corr_spx")):
        base = stats.get(anchor, {}).get("_moves")
        for key, st in stats.items():
            if base is None or key == anchor:
                st[field] = None
                continue
            a, b = aligned(st["_moves"], base, CORR_WINDOW)
            st[field] = rnd(pearson(a, b), 3)

    keys = [k for k in MATRIX_KEYS if k in stats]
    matrix = {"keys": keys, "window_short": CORR_WINDOW, "window_long": ANNUAL, "short": [], "long": []}
    for i in keys:
        rs, rl = [], []
        for j in keys:
            if i == j:
                rs.append(1.0); rl.append(1.0); continue
            a, b = aligned(stats[i]["_moves"], stats[j]["_moves"], CORR_WINDOW)
            rs.append(rnd(pearson(a, b), 3))
            a, b = aligned(stats[i]["_moves"], stats[j]["_moves"], ANNUAL)
            rl.append(rnd(pearson(a, b), 3))
        matrix["short"].append(rs)
        matrix["long"].append(rl)

    as_of = max((st["last"] for st in stats.values()), default=None)
    # a series counts as current if its last bar is within 5 calendar days of the newest (weekends, holidays, 24/7 crypto)
    cutoff = (date.fromisoformat(as_of) - timedelta(days=5)).isoformat() if as_of else None
    for st in stats.values():
        st["current"] = bool(cutoff and st["last"] >= cutoff)
    unusual = sorted(
        ({"key": k, "name": st["name"], "z_1d": st["z_1d"], "move_1d": st["move_1d"], "move_unit": st["move_unit"], "last": st["last"]}
         for k, st in stats.items() if st["z_1d"] is not None and abs(st["z_1d"]) >= UNUSUAL_Z and st["current"]),
        key=lambda x: -abs(x["z_1d"]),
    )
    for st in stats.values():
        st.pop("_moves", None)

    return {
        "as_of": as_of,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "provenance": {
            "bars": "data/bars/<KEY>.csv, the desk's committed daily bars (sources per row in the src column)",
            "series": "data/summary.json",
        },
        "definitions": {
            "move_1d": "Last final close against the one before, in percent, or in basis points for yields and swap rates. Volatility and z use log returns.",
            "vol20": "Standard deviation of the last 20 daily moves, times the square root of 252.",
            "vol60": "The same over the last 60 daily moves.",
            "z_1d": f"The last move divided by the standard deviation of the {Z_WINDOW} moves before it. |z| of {UNUSUAL_Z} or more is listed as unusual.",
            "pos_52w": "Where the close sits between the lowest (0) and highest (1) close of the last 365 days.",
            "pctl_5y": "Share of closes in the last five years at or below today's close (needs 250 or more).",
            "gap_50d": "Close against its 50-day simple average: percent, or basis points for rates.",
            "trend": "up: close above the 50-day average and the 50-day above the 200-day; down: both below; mixed: anything else.",
            "dd_52w": "Close against the highest close of the last 365 days, in percent (basis points for rates).",
            "corr": f"Pearson correlation of daily moves over the last {CORR_WINDOW} common trading days (at least {CORR_MIN}).",
            "matrix": f"The same correlation for the benchmark series over {CORR_WINDOW} and {ANNUAL} common days.",
        },
        "unusual_z": UNUSUAL_Z,
        "series": stats,
        "matrix": matrix,
        "unusual": unusual,
        "missing": missing,
    }


def main() -> int:
    out = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    print(f"market_stats: {len(out['series'])} series, {len(out['unusual'])} unusual moves, as of {out['as_of']} -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
