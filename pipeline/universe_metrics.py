#!/usr/bin/env python3
"""Rolling metrics for the broad energy universe, computed with Polars.

Reads data/universe/energy.json (pipeline/energy_universe.py), fetches daily prices from 2018 for
every member and four benchmarks from the Yahoo Finance chart API, and writes:

  data/universe/metrics.json          latest value of every metric for every ticker (site tab, briefs)
  exports/breve/energy_universe.json  a short summary for Breve Matutinum
  data/universe/analytics.json        breadth, correlation regimes, inventory reactions, crack spread
                                      (pipeline/universe_analytics.py, from the same prices)
  data/risk/universe_risk.json        factor betas, VaR backtests, FX exposure (pipeline/universe_risk.py)

Prices are fetched in full each run (about 300 symbols, a minute or two): adjusted closes change
back through history at every dividend and split, so appending to old data would mix bases.
Raw prices are not committed. Every value is computed from the fetched prices; a metric whose
window isn't full is null, never estimated (CONTRACTS.md §J).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import polars as pl

import universe_analytics
import universe_risk

ROOT = Path(__file__).resolve().parents[1]
UNIVERSE = ROOT / "data" / "universe" / "energy.json"
OUT = ROOT / "data" / "universe" / "metrics.json"
BREVE = ROOT / "exports" / "breve" / "energy_universe.json"
ANALYTICS = ROOT / "data" / "universe" / "analytics.json"
START = dt.date(2018, 1, 1)
TRADING_DAYS = 252
# Oil and gas through the funds that hold front-month futures and roll them. Yahoo's continuous futures
# series (CL=F, NG=F) jump at each roll and halved producers' measured correlation with oil (XOM: 0.29
# against CL=F, 0.63 against USO, 252 days to 24 Dec 2026), so they are not used here.
BENCH = {"WTI": "USO", "HH": "UNG", "XLE": "XLE", "SPX": "^GSPC"}
BENCH_NAME = {"WTI": "WTI crude via the United States Oil Fund (front-month futures, rolled)",
              "HH": "Henry Hub natural gas via the United States Natural Gas Fund (front-month futures, rolled)",
              "XLE": "Energy Select Sector SPDR", "SPX": "S&P 500 index"}
UA = "Mozilla/5.0 (energy-desk; +https://github.com/dmic7995/energy-desk)"

DEFINITIONS = {
    "ret_1w": "Total return over 5 trading days (adjusted close)",
    "ret_1m": "Total return over 21 trading days",
    "ret_3m": "Total return over 63 trading days",
    "ret_12m": "Total return over 252 trading days",
    "mom_12_1": "Return from 252 to 21 trading days ago (12-month momentum, skipping the last month)",
    "vol_20": "Annualised standard deviation of daily returns, last 20 trading days",
    "vol_60": "Annualised standard deviation of daily returns, last 60 trading days",
    "vol_ratio": "vol_20 divided by the 252-day volatility: above 1.5 is unusually volatile for the stock",
    "dd_52w": "Close against the highest close of the last 252 trading days",
    "max_dd": "Deepest fall from a previous peak since 2018 (adjusted close)",
    "beta_wti": "Beta of daily returns to WTI (USO) over 252 trading days",
    "corr_wti": "Correlation of daily returns with WTI over 252 trading days",
    "beta_hh": "Beta to Henry Hub natural gas (UNG) over 252 trading days",
    "corr_hh": "Correlation with Henry Hub over 252 trading days",
    "beta_xle": "Beta to XLE over 252 trading days",
    "beta_spx": "Beta to the S&P 500 over 252 trading days",
    "adv_20": "Average daily traded value (close × volume), last 20 trading days, in dollars",
}
METRICS = list(DEFINITIONS)
ERRATIC_VOL = 3.0  # 60-day volatility over 300%: a thin or broken price series, kept out of medians and Breve


# ---------------------------------------------------------------------------------------------- prices
def fetch_daily(sym: str, start: dt.date = START, tries: int = 4) -> list[dict]:
    p1 = int(dt.datetime(start.year, start.month, start.day, tzinfo=dt.timezone.utc).timestamp())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym, safe='')}"
           f"?period1={p1}&period2=9999999999&interval=1d&events=div%2Csplit")
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
                res = json.loads(r.read())["chart"]["result"][0]
            ts = res.get("timestamp") or []
            q = res["indicators"]["quote"][0]
            adj = ((res["indicators"].get("adjclose") or [{}])[0].get("adjclose")) or q["close"]
            tz = dt.timezone(dt.timedelta(seconds=res["meta"].get("gmtoffset", 0)))
            out = []
            for k, t in enumerate(ts):
                c, a, v = q["close"][k], adj[k], (q.get("volume") or [None] * len(ts))[k]
                if c is None or a is None or c <= 0 or a <= 0:
                    continue
                out.append({"date": dt.datetime.fromtimestamp(t, tz).date(), "close": float(c), "adj": float(a),
                            "volume": float(v or 0)})
            return out
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return []
            last = e
        except Exception as e:  # retried, then reported as missing
            last = e
        time.sleep(1.5 * (i + 1) ** 2)
    raise RuntimeError(f"{sym}: {last}")


def fetch_all(symbols: list[str], workers: int = 4) -> tuple[pl.DataFrame, dict[str, str]]:
    frames, missing = [], {}

    def one(sym):
        time.sleep(0.1)
        try:
            return sym, fetch_daily(sym), None
        except Exception as e:
            return sym, [], str(e)[:160]

    with ThreadPoolExecutor(workers) as ex:
        for sym, rows, err in ex.map(one, symbols):
            if err or not rows:
                missing[sym] = err or "no price history at Yahoo Finance"
                continue
            frames.append(pl.DataFrame(rows).with_columns(pl.lit(sym).alias("symbol")))
    df = pl.concat(frames) if frames else pl.DataFrame(schema={"date": pl.Date, "close": pl.Float64, "adj": pl.Float64,
                                                               "volume": pl.Float64, "symbol": pl.Utf8})
    return df.unique(["symbol", "date"], keep="last").sort(["symbol", "date"]), missing


# --------------------------------------------------------------------------------------------- metrics
def compute(prices: pl.DataFrame, bench: pl.DataFrame) -> pl.DataFrame:
    """prices: symbol, date, close, adj, volume. bench: date and one adjusted price column per benchmark
    (p_WTI, p_HH, p_XLE, p_SPX). Benchmarks are put on each stock's own trading days (last known price
    carried over a day the benchmark didn't trade), so a holiday in one market doesn't blank a window.
    Returns one row per symbol and date with every metric."""
    s = pl.col("adj")
    per = lambda e: e.over("symbol")
    df = (prices.sort(["symbol", "date"])
          .join(bench, on="date", how="left")
          .with_columns([per(pl.col(f"p_{b}").forward_fill()) for b in BENCH])
          .with_columns(r=per(s.pct_change()),
                        **{f"r_{b}": per(pl.col(f"p_{b}").pct_change()) for b in BENCH})
          .with_columns(
              ret_1w=per(s / s.shift(5) - 1),
              ret_1m=per(s / s.shift(21) - 1),
              ret_3m=per(s / s.shift(63) - 1),
              ret_12m=per(s / s.shift(252) - 1),
              mom_12_1=per(s.shift(21) / s.shift(252) - 1),
              vol_20=per(pl.col("r").rolling_std(20)) * math.sqrt(TRADING_DAYS),
              vol_60=per(pl.col("r").rolling_std(60)) * math.sqrt(TRADING_DAYS),
              vol_252=per(pl.col("r").rolling_std(252)) * math.sqrt(TRADING_DAYS),
              dd_52w=per(pl.col("close") / pl.col("close").rolling_max(252, min_samples=252) - 1),
              max_dd=per((s / s.cum_max() - 1).cum_min()),
              adv_20=per((pl.col("close") * pl.col("volume")).rolling_mean(20)),
          )
          .with_columns(vol_ratio=pl.col("vol_20") / pl.col("vol_252")))
    for b in BENCH:
        rb = pl.col(f"r_{b}")
        cov = per(pl.rolling_cov(pl.col("r"), rb, window_size=252))
        var = per(rb.rolling_var(252))
        df = df.with_columns((cov / var).alias(f"beta_{b.lower()}"),
                             per(pl.rolling_corr(pl.col("r"), rb, window_size=252)).alias(f"corr_{b.lower()}"))
    return df


def bench_prices(prices: pl.DataFrame) -> pl.DataFrame:
    wide = None
    for name, sym in BENCH.items():
        b = (prices.filter(pl.col("symbol") == sym).sort("date")
             .select("date", pl.col("adj").alias(f"p_{name}")))
        wide = b if wide is None else wide.join(b, on="date", how="full", coalesce=True)
    return wide.sort("date")


def snapshot(df: pl.DataFrame) -> pl.DataFrame:
    last = df.group_by("symbol").agg(pl.all().sort_by("date").last(), pl.col("date").min().alias("first_date"),
                                     pl.len().alias("days"))
    return last.sort("symbol")


# ---------------------------------------------------------------------------------------------- output
def clean(v):
    if v is None:
        return None
    if isinstance(v, float):
        return None if (math.isnan(v) or math.isinf(v)) else round(v, 6)
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    return v


def median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def build(universe: dict, prices: pl.DataFrame, missing: dict[str, str], now: str) -> dict:
    members = universe["members"]
    sym_of = {m["yahoo"]: m for m in members}
    df = compute(prices.filter(pl.col("symbol").is_in(list(sym_of))), bench_prices(prices))
    snap = snapshot(df)
    as_of = prices.filter(pl.col("symbol") == BENCH["SPX"])["date"].max() or prices["date"].max()
    rows, gaps = [], []
    for r in snap.iter_rows(named=True):
        m = sym_of[r["symbol"]]
        lag = (as_of - r["date"]).days if as_of and r["date"] else None
        row = {"ticker": m["ticker"], "name": m["name"], "sector": m["sector"], "exchange": m["exchange"],
               "coverage": m["coverage"], "last_date": clean(r["date"]), "first_date": clean(r["first_date"]),
               "days": r["days"], "close": clean(r["close"])}
        row.update({k: clean(r[k]) for k in METRICS})
        if lag is not None and lag > 7:
            row["stale"] = f"last price {r['date']}, {lag} days before the universe's last trading day"
        if (row.get("vol_60") or 0) > ERRATIC_VOL:
            row["erratic"] = (f"60-day volatility {row['vol_60']:.0%}: a thin or broken price series, "
                              "left out of the sector medians and the Breve summary")
        rows.append(row)
    have = {r["symbol"] for r in snap.iter_rows(named=True)}
    for m in members:
        if m["yahoo"] not in have:
            gaps.append({"ticker": m["ticker"], "yahoo": m["yahoo"],
                         "reason": missing.get(m["yahoo"], "no price history at Yahoo Finance")})
    sectors = {}
    for r in rows:
        if r.get("stale") or r.get("erratic"):
            continue
        sectors.setdefault(r["sector"], []).append(r)
    sector_rows = [{"sector": k, "n": len(v), **{f"median_{key}": clean(median([x[key] for x in v]))
                    for key in ("ret_1m", "ret_12m", "vol_60", "beta_wti", "beta_hh", "dd_52w")}}
                   for k, v in sorted(sectors.items(), key=lambda kv: -len(kv[1]))]
    return {
        "as_of": clean(as_of), "generated_at": now,
        "provenance": {
            "prices": "Yahoo Finance chart API (query1.finance.yahoo.com/v8/finance/chart), daily, adjusted close "
                      "for returns and risk, unadjusted close for drawdown from the 52-week high and traded value",
            "universe": "data/universe/energy.json (SEC EDGAR SIC codes plus the coverage list), built "
                        + str(universe.get("as_of")),
            "benchmarks": {k: f"{BENCH[k]}: {BENCH_NAME[k]}" for k in BENCH},
            "from": START.isoformat(),
        },
        "definitions": DEFINITIONS,
        "counts": {"universe": len(members), "with_prices": len(rows), "missing": len(gaps),
                   "stale": sum(1 for r in rows if r.get("stale")),
                   "erratic": sum(1 for r in rows if r.get("erratic"))},
        "sectors": sector_rows,
        "members": rows,
        "missing": gaps,
        "benchmarks_missing": [k for k, s in BENCH.items() if s in missing],
    }


def breve(m: dict, k: int = 5) -> dict:
    """A short, neutral summary: no buy or sell language (CLAUDE.md R5)."""
    live = [r for r in m["members"] if not r.get("stale") and not r.get("erratic") and (r.get("adv_20") or 0) >= 1e6]

    def top(key, rev=True, n=k):
        xs = [r for r in live if r.get(key) is not None]
        xs.sort(key=lambda r: r[key], reverse=rev)
        return [{"ticker": r["ticker"], "name": r["name"], "sector": r["sector"], key: r[key]} for r in xs[:n]]

    return {
        "as_of": m["as_of"], "generated_at": m["generated_at"], "source": "data/universe/metrics.json",
        "note": "Energy universe of %d listed names (SEC energy SIC codes plus coverage); this summary counts the "
                "%d with at least $1 million traded a day. Returns use adjusted closes from Yahoo Finance."
                % (m["counts"]["universe"], len(live)),
        "sectors": [{key: s[key] for key in ("sector", "n", "median_ret_1m", "median_vol_60", "median_beta_wti")}
                    for s in m["sectors"]],
        "leaders_1m": top("ret_1m"), "laggards_1m": top("ret_1m", rev=False),
        "unusual_volatility": top("vol_ratio"),
        "most_oil_sensitive": top("beta_wti"),
        "farthest_below_52w_high": top("dd_52w", rev=False),
        "coverage": [{key: r.get(key) for key in ("ticker", "ret_1m", "vol_60", "beta_wti", "dd_52w")}
                     for r in m["members"] if r["coverage"]],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--universe", default=str(UNIVERSE))
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--breve", default=str(BREVE))
    ap.add_argument("--limit", type=int, default=0, help="only the first N members (for a quick test)")
    ap.add_argument("--analytics", default=str(ANALYTICS))
    ap.add_argument("--cache", help="local testing: read prices from this Parquet file if it exists, else save them there")
    a = ap.parse_args()
    universe = json.loads(Path(a.universe).read_text())
    if a.limit:
        universe["members"] = universe["members"][: a.limit]
    symbols = [m["yahoo"] for m in universe["members"]] + list(BENCH.values())
    t0 = time.time()
    if a.cache and Path(a.cache).exists():
        prices = pl.read_parquet(a.cache)
        missing = json.loads(Path(a.cache + ".missing.json").read_text())
    else:
        prices, missing = fetch_all(symbols)
        if a.cache:
            prices.write_parquet(a.cache)
            Path(a.cache + ".missing.json").write_text(json.dumps(missing))
    if any(s in missing for s in BENCH.values()):
        print(f"benchmarks missing: {[s for s in BENCH.values() if s in missing]}", file=sys.stderr)
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    t1 = time.time()
    m = build(universe, prices, missing, now)
    t2 = time.time()
    out = Path(a.out)
    old = None
    if out.exists():
        try:
            old = json.loads(out.read_text())
        except ValueError:
            pass
    if old and m["counts"]["with_prices"] < 0.8 * old["counts"]["with_prices"]:
        print(f"only {m['counts']['with_prices']} tickers priced against {old['counts']['with_prices']} last time: "
              "keeping the last good file", file=sys.stderr)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(m, separators=(",", ":")) + "\n")
    Path(a.breve).parent.mkdir(parents=True, exist_ok=True)
    Path(a.breve).write_text(json.dumps(breve(m), indent=1) + "\n")
    t3 = time.time()
    an = universe_analytics.build(prices, m, universe["members"], now,
                                  universe_analytics.load(universe_analytics.EIA),
                                  universe_analytics.load(universe_analytics.FRED))
    Path(a.analytics).write_text(json.dumps(an, separators=(",", ":")) + "\n")
    try:  # factor betas, VaR backtests and FX exposure from the same prices (pipeline/universe_risk.py)
        if not a.limit:
            universe_risk.write(universe_risk.build(prices, universe["members"], now, BENCH["SPX"], m))
    except Exception as e:  # a risk failure never blocks the metrics; the last good file stays
        print(f"universe risk not written: {type(e).__name__}: {e}", file=sys.stderr)
    try:  # factor research from the same prices (pipeline/universe_factors.py): rank IC, quintiles, absorption
        if not a.limit:
            import universe_factors
            universe_factors.write(universe_factors.build(prices, universe["members"], now, m, BENCH["WTI"]))
    except Exception as e:  # never blocks the metrics; the last good file stays
        print(f"universe factors not written: {type(e).__name__}: {e}", file=sys.stderr)
    print(f"metrics: {m['counts']} as of {m['as_of']} | {prices.height:,} price rows | "
          f"fetch {t1 - t0:.0f}s, Polars {t2 - t1:.2f}s, analytics {time.time() - t3:.2f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
