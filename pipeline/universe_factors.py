#!/usr/bin/env python3
"""Factor research over the energy universe (called by universe_metrics.py with the prices it fetched):
data/universe/factors.json.

Six price-based signals, measured every week (the last trading day of each week) for every stock with enough
history, each using only prices up to that week (point in time):
  mom_12_1   return from 52 to 4 weeks ago (12-month momentum, skipping the last month)
  rev_1m     return over the last 4 weeks (short-term reversal: expected to rank negatively)
  low_vol    minus the annualised volatility of the last 13 weekly returns (higher = calmer)
  oil_beta   52-week beta of weekly returns to WTI (USO)
  near_high  close against the highest close of the last 52 weeks
  liquidity  log of the average daily traded value over the last 13 weeks (a size proxy)
Forward returns over 1, 4 and 13 weeks. For each signal and horizon (ml4t-information-coefficient):
  rank IC = Spearman correlation of signal and forward return across stocks on one date (at least 30 stocks);
  mean IC, its t-statistic on non-overlapping dates only (every h-th date), IR (mean / sd), hit rate;
  Benjamini–Hochberg q-values across all 18 tests (ml4t-backtest-overfitting);
  sector-neutral IC at 4 weeks (ranks within each sector);
  equal-weight quintile returns at 4 weeks and the top-minus-bottom spread (ml4t-evaluate-factor);
  mean IC by calendar year (stability).
Absorption ratio (ml4t-latent-factors): share of weekly return variance explained by the first and the first
three principal components of the correlation matrix, rolling 104 weeks, every 4 weeks, stocks with full data.

Caveats written into the file: the universe is today's listed companies (survivorship bias: companies that
delisted since 2018 are missing, which flatters low-risk and momentum signals); equal weights include small,
thin names (stale and erratic price series are excluded); no trading costs. Descriptive research, not a signal
to trade.
"""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "universe" / "factors.json"
HORIZONS = (1, 4, 13)
MIN_STOCKS = 30
FACTORS = {
    "mom_12_1": ("12-month momentum (skip 1 month)", "+", "Return from 52 to 4 weeks ago."),
    "rev_1m": ("1-month reversal", "-", "Return over the last 4 weeks; stocks that just rose tend to give some back."),
    "low_vol": ("Low volatility", "+", "Minus the annualised volatility of the last 13 weekly returns."),
    "oil_beta": ("Oil beta", "?", "52-week beta of weekly returns to WTI (USO)."),
    "near_high": ("Near 52-week high", "+", "Close against the highest weekly close of the last 52 weeks."),
    "liquidity": ("Traded value (size proxy)", "?", "Log of average daily close × volume over the last 13 weeks."),
}


def weekly(prices: pl.DataFrame, symbols: List[str]) -> pl.DataFrame:
    """Last adjusted close of each week per symbol, with the week's mean daily traded value."""
    d = (prices.filter(pl.col("symbol").is_in(symbols)).sort(["symbol", "date"])
         .with_columns(pl.col("date").cast(pl.Date), (pl.col("close") * pl.col("volume")).alias("dv"))
         .with_columns(pl.col("date").dt.truncate("1w").alias("wk")))
    return (d.group_by(["symbol", "wk"]).agg(pl.col("date").last(), pl.col("adj").last(), pl.col("dv").mean().alias("dv"))
            .sort(["symbol", "wk"]))


def signals(w: pl.DataFrame, oil: pl.DataFrame) -> pl.DataFrame:
    w = w.join(oil, on="wk", how="left").sort(["symbol", "wk"])
    g = pl.col("adj")
    w = w.with_columns([
        (g / g.shift(1).over("symbol") - 1).alias("r1"),
        (pl.col("oil") / pl.col("oil").shift(1).over("symbol") - 1).alias("ro"),
    ])
    w = w.with_columns([
        (g.shift(4).over("symbol") / g.shift(52).over("symbol") - 1).alias("mom_12_1"),
        (g / g.shift(4).over("symbol") - 1).alias("rev_1m"),
        (-pl.col("r1").rolling_std(13).over("symbol") * math.sqrt(52)).alias("low_vol"),
        (g / g.rolling_max(52).over("symbol") - 1).alias("near_high"),
        pl.col("dv").rolling_mean(13).over("symbol").log().alias("liquidity"),
    ])
    # 52-week beta to oil: cov / var from rolling means (E[xy] - E[x]E[y]) / (E[x²] - E[x]²)
    w = w.with_columns([(pl.col("r1") * pl.col("ro")).alias("xy"), (pl.col("ro") ** 2).alias("xx")])
    m = lambda c: pl.col(c).rolling_mean(52, min_samples=40).over("symbol")  # noqa: E731
    w = w.with_columns(((m("xy") - m("r1") * m("ro")) / (m("xx") - m("ro") ** 2)).alias("oil_beta"))
    for h in HORIZONS:
        w = w.with_columns((g.shift(-h).over("symbol") / g - 1).alias(f"f{h}"))
    return w.drop(["xy", "xx"])


def bh(ps: List[Optional[float]]) -> List[Optional[float]]:
    idx = [i for i, p in enumerate(ps) if p is not None]
    m = len(idx)
    out: List[Optional[float]] = [None] * len(ps)
    prev = 1.0
    for rank, i in sorted(enumerate(sorted(idx, key=lambda i: ps[i]), 1), key=lambda t: -t[0]):
        q = min(prev, ps[i] * m / rank)
        out[i] = round(q, 4)
        prev = q
    return out


def t_p(x: np.ndarray) -> tuple:
    n = len(x)
    if n < 8 or x.std(ddof=1) == 0:
        return None, None
    t = x.mean() / (x.std(ddof=1) / math.sqrt(n))
    p = math.erfc(abs(t) / math.sqrt(2))   # two-sided, normal approximation (n is large)
    return float(t), float(p)


def ic_series(panel: pl.DataFrame, f: str, h: int, by_sector: bool = False) -> pl.DataFrame:
    grp = ["wk", "sector"] if by_sector else ["wk"]
    d = panel.filter(pl.col(f).is_not_null() & pl.col(f"f{h}").is_not_null() & pl.col(f).is_finite())
    d = d.with_columns([pl.col(f).rank().over(grp).alias("rf"), pl.col(f"f{h}").rank().over(grp).alias("rr"),
                        pl.len().over(grp).alias("n")])
    if by_sector:
        d = d.filter(pl.col("n") >= 5)
        # demeaned ranks within sector, then one correlation per date across all stocks
        d = d.with_columns([(pl.col("rf") - pl.col("rf").mean().over(grp)) / pl.col("n"),
                            (pl.col("rr") - pl.col("rr").mean().over(grp)) / pl.col("n")])
        out = d.group_by("wk").agg(pl.corr("rf", "rr").alias("ic"), pl.len().alias("n"))
    else:
        out = d.group_by("wk").agg(pl.corr("rf", "rr").alias("ic"), pl.len().alias("n"))
    return out.filter((pl.col("n") >= MIN_STOCKS) & pl.col("ic").is_not_nan()).sort("wk")


def quintiles(panel: pl.DataFrame, f: str, h: int) -> pl.DataFrame:
    """Equal-weight forward return by signal quintile, with each week's returns clipped at its 1st and 99th
    percentiles first: a handful of extreme moves (often bad split adjustments in the price feed) otherwise
    decide every quintile's mean. The rank IC needs no clipping."""
    d = panel.filter(pl.col(f).is_not_null() & pl.col(f"f{h}").is_not_null() & pl.col(f).is_finite())
    d = d.with_columns(pl.len().over("wk").alias("n")).filter(pl.col("n") >= MIN_STOCKS)
    r = pl.col(f"f{h}")
    d = d.with_columns(r.clip(r.quantile(0.01).over("wk"), r.quantile(0.99).over("wk")).alias(f"f{h}"))
    d = d.with_columns(((pl.col(f).rank("ordinal").over("wk") - 1) * 5 // pl.col("n") + 1).alias("q"))
    return d.group_by(["wk", "q"]).agg(pl.col(f"f{h}").mean().alias("ret")).sort(["wk", "q"])


def absorption(panel: pl.DataFrame, window: int = 104, step: int = 4) -> List[Dict[str, Any]]:
    wide = panel.select(["wk", "symbol", "r1"]).pivot(on="symbol", index="wk", values="r1").sort("wk")
    dates = wide["wk"].to_list()
    X = wide.drop("wk").to_numpy()
    out = []
    for end in range(window, len(dates) + 1, step):
        blk = X[end - window:end]
        fin = np.isfinite(blk).all(axis=0)
        sd = np.zeros(blk.shape[1])
        sd[fin] = blk[:, fin].std(axis=0)
        ok = fin & (sd > 1e-9)   # a flat series has no correlation
        if ok.sum() < 50:
            continue
        c = np.corrcoef(blk[:, ok], rowvar=False)
        if not np.isfinite(c).all():
            continue
        try:
            ev = np.sort(np.linalg.eigvalsh(c))[::-1]
        except np.linalg.LinAlgError:
            continue
        tot = ev.sum()
        out.append({"date": dates[end - 1].isoformat(), "pc1": round(float(ev[0] / tot), 4),
                    "pc3": round(float(ev[:3].sum() / tot), 4), "n": int(ok.sum())})
    return out


def build(prices: pl.DataFrame, members: List[Dict[str, Any]], now: str, metrics: Dict[str, Any], oil_symbol: str = "USO") -> Dict[str, Any]:
    bad = {r["ticker"] for r in metrics.get("members", []) if r.get("stale") or r.get("erratic")}
    sym_tk = {m["yahoo"]: m for m in members if m["ticker"] not in bad}
    w = weekly(prices, list(sym_tk))
    oil = weekly(prices, [oil_symbol]).select(["wk", pl.col("adj").alias("oil")])
    w = w.with_columns(pl.col("symbol").replace_strict({s: m["sector"] for s, m in sym_tk.items()}, default="Other").alias("sector"))
    panel = signals(w, oil)
    # the last week is often partial: drop it from the forward-return sample but keep it for the latest ranks
    tests, pvals = [], []
    res: Dict[str, Any] = {}
    for f, (label, expect, definition) in FACTORS.items():
        r: Dict[str, Any] = {"label": label, "expected_sign": expect, "definition": definition, "ic": {}}
        for h in HORIZONS:
            s = ic_series(panel, f, h)
            if s.height < 20:
                r["ic"][f"h{h}"] = {"n_dates": s.height}
                continue
            x = s["ic"].to_numpy()
            non = x[::h]
            t, p = t_p(non)
            r["ic"][f"h{h}"] = {"mean": round(float(x.mean()), 4), "sd": round(float(x.std(ddof=1)), 4),
                                "ir": round(float(x.mean() / x.std(ddof=1)), 3) if x.std(ddof=1) else None,
                                "hit": round(float((x > 0).mean()), 3), "t": round(t, 2) if t is not None else None,
                                "p": p, "n_dates": int(len(x)), "n_independent": int(len(non)),
                                "median_stocks": int(s["n"].median())}
            tests.append((f, h)); pvals.append(p)
            if h == 4:
                roll = s.with_columns(pl.col("ic").rolling_mean(26, min_samples=13).alias("roll"))
                r["ic_series_h4"] = [[d.isoformat(), round(v, 4)] for d, v in zip(roll["wk"].to_list(), roll["roll"].to_list()) if v is not None][::2]
                by_year = s.with_columns(pl.col("wk").dt.year().alias("y")).group_by("y").agg(pl.col("ic").mean().alias("ic"), pl.len().alias("n")).sort("y")
                r["ic_by_year_h4"] = {str(y): {"ic": round(v, 4), "n": n} for y, v, n in zip(by_year["y"], by_year["ic"], by_year["n"])}
        sn = ic_series(panel, f, 4, by_sector=True)
        if sn.height >= 20:
            x = sn["ic"].to_numpy()
            t, _ = t_p(x[::4])
            r["ic_sector_neutral_h4"] = {"mean": round(float(x.mean()), 4), "t": round(t, 2) if t is not None else None, "n_dates": int(len(x))}
        q = quintiles(panel, f, 4)
        if q.height:
            qm = q.group_by("q").agg(pl.col("ret").mean()).sort("q")
            r["quintiles_h4"] = [round(float(v) * 100, 3) for v in qm["ret"].to_list()]
            wide = q.pivot(on="q", index="wk", values="ret").sort("wk")
            if "5" in wide.columns and "1" in wide.columns:
                spread = (wide["5"] - wide["1"]).drop_nulls().to_numpy()
                non = spread[::4]
                t, p = t_p(non)
                r["spread_h4"] = {"mean_pct": round(float(spread.mean()) * 100, 3), "t": round(t, 2) if t is not None else None,
                                  "hit": round(float((spread > 0).mean()), 3), "n_dates": int(len(spread))}
        res[f] = r
    for (f, h), q in zip(tests, bh(pvals)):
        res[f]["ic"][f"h{h}"]["q_bh"] = q
    last_wk = panel["wk"].max()
    latest = panel.filter(pl.col("wk") == last_wk)
    ranks: Dict[str, Dict[str, Optional[float]]] = {}
    for f in FACTORS:
        col = latest.filter(pl.col(f).is_not_null() & pl.col(f).is_finite()).with_columns(
            (pl.col(f).rank() / pl.len() * 100).round(0).alias("pr"))
        for sym, pr in zip(col["symbol"], col["pr"]):
            ranks.setdefault(sym_tk[sym]["ticker"], {})[f] = pr
    dates = panel.filter(pl.col("f1").is_not_null())["wk"]
    late = [m for m in members if (m.get("first_date") or "") > "2019-01-01"]
    res_doc = {
        "as_of": last_wk.isoformat() if last_wk else None, "generated_at": now,
        "sample": {"start": dates.min().isoformat() if dates.len() else None, "end": dates.max().isoformat() if dates.len() else None,
                   "weeks": int(dates.n_unique()), "stocks": len(sym_tk), "excluded_stale_or_erratic": len(bad)},
        "factors": res,
        "latest_ranks": ranks,
        "absorption": absorption(panel),
        "caveats": [
            "Survivorship: the universe is today's listed energy companies; companies that delisted since 2018 are missing, which flatters low-volatility and momentum results.",
            "Equal weights include small, thinly traded names; stale and erratic price series are excluded. Quintile returns clip each week's forward returns at its 1st and 99th percentiles, because a few extreme moves (often bad split adjustments) otherwise set every quintile's mean.",
            "No trading costs or borrowing constraints. Descriptive research, not a signal to trade.",
            f"t-statistics use non-overlapping dates; q-values correct across {len(tests)} tests (Benjamini–Hochberg).",
        ],
        "provenance": {"prices": "Yahoo Finance daily adjusted close, the same fetch as data/universe/metrics.json",
                       "oil": oil_symbol, "late_listings": len(late)},
    }
    return res_doc


def write(doc: Dict[str, Any], out: Path = OUT) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, separators=(",", ":"), default=float) + "\n")


def check(path: Path = OUT) -> int:
    """Gate: every factor present with IC at each horizon, q-values, caveats and an absorption series."""
    import sys
    try:
        d = json.loads(path.read_text())
    except (OSError, ValueError):
        print("FAIL: data/universe/factors.json missing or unreadable"); return 1
    fails = [f"missing factor {k}" for k in FACTORS if k not in d.get("factors", {})]
    for k, f in d.get("factors", {}).items():
        for h in HORIZONS:
            c = f["ic"].get(f"h{h}", {})
            if "mean" in c and "q_bh" not in c:
                fails.append(f"{k} h{h}: no q-value")
    if not d.get("caveats") or not d["caveats"][0].startswith("Survivorship"):
        fails.append("survivorship caveat missing")
    if not d.get("absorption"):
        fails.append("no absorption series")
    for x in fails:
        print("FAIL:", x)
    print(f"universe factors gate: {'FAIL' if fails else 'PASS'} ({d.get('sample', {}).get('stocks')} stocks, {d.get('sample', {}).get('weeks')} weeks)")
    return 1 if fails else 0


if __name__ == "__main__":
    import sys
    sys.exit(check() if "--check" in sys.argv[1:] else 0)
