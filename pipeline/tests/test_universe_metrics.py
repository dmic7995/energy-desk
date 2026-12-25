"""Tests for pipeline/universe_metrics.py and pipeline/energy_universe.py. Prices here are invented series
with known answers, checked against plain-Python calculations, not against the code under test."""
import datetime as dt
import json
import math
import random
import statistics
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import energy_universe as eu  # noqa: E402
import universe_metrics as um  # noqa: E402

D0 = dt.date(2024, 1, 1)


def days(n, skip=()):
    out, d = [], D0
    while len(out) < n:
        if d.weekday() < 5 and d not in skip:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def frame(symbol, dates, closes, volume=1000.0):
    return pl.DataFrame({"symbol": [symbol] * len(dates), "date": dates, "close": closes, "adj": closes,
                         "volume": [volume] * len(dates)})


def bench_series(n, seed=1):
    rnd = random.Random(seed)
    rets = [rnd.gauss(0, 0.02) for _ in range(n - 1)]
    px = [100.0]
    for r in rets:
        px.append(px[-1] * (1 + r))
    return px, rets


def setup(n=400, k=2.0, seed=1):
    """A stock whose daily return is exactly k times the oil fund's, plus three other benchmarks."""
    dates = days(n)
    px, rets = bench_series(n, seed)
    stock = [50.0]
    for r in rets:
        stock.append(stock[-1] * (1 + k * r))
    frames = [frame("AAA", dates, stock)]
    for i, (name, sym) in enumerate(um.BENCH.items()):
        frames.append(frame(sym, dates, px if name == "WTI" else bench_series(n, seed + 10 + i)[0]))
    return pl.concat(frames), dates, stock, rets


def last_row(prices):
    df = um.compute(prices.filter(pl.col("symbol") == "AAA"), um.bench_prices(prices))
    return um.snapshot(df).row(0, named=True)


def test_beta_and_correlation_to_oil():
    prices, *_ = setup(k=2.0)
    r = last_row(prices)
    assert abs(r["beta_wti"] - 2.0) < 1e-9
    assert abs(r["corr_wti"] - 1.0) < 1e-9


def test_returns_volatility_and_drawdowns_match_plain_python():
    prices, dates, stock, rets = setup(k=1.0, seed=7)
    r = last_row(prices)
    assert abs(r["ret_1m"] - (stock[-1] / stock[-22] - 1)) < 1e-12
    assert abs(r["ret_12m"] - (stock[-1] / stock[-253] - 1)) < 1e-12
    assert abs(r["mom_12_1"] - (stock[-22] / stock[-253] - 1)) < 1e-12
    daily = [stock[i] / stock[i - 1] - 1 for i in range(1, len(stock))]
    assert abs(r["vol_60"] - statistics.stdev(daily[-60:]) * math.sqrt(252)) < 1e-12
    assert abs(r["vol_ratio"] - statistics.stdev(daily[-20:]) / statistics.stdev(daily[-252:])) < 1e-9
    assert abs(r["dd_52w"] - (stock[-1] / max(stock[-252:]) - 1)) < 1e-12
    peak, worst = stock[0], 0.0
    for p in stock:
        peak = max(peak, p)
        worst = min(worst, p / peak - 1)
    assert abs(r["max_dd"] - worst) < 1e-12
    assert abs(r["adv_20"] - statistics.fmean(c * 1000.0 for c in stock[-20:])) < 1e-6


def test_short_history_leaves_long_windows_empty():
    prices, *_ = setup(n=100)
    r = last_row(prices)
    assert r["ret_1m"] is not None and r["vol_60"] is not None
    for k in ("ret_12m", "mom_12_1", "dd_52w", "beta_wti", "corr_wti", "vol_ratio"):
        assert r[k] is None, k  # a window that isn't full is empty, never estimated


def test_a_benchmark_holiday_does_not_blank_the_window():
    prices, dates, *_ = setup(n=400, k=2.0)
    hol = dates[-30]
    prices = prices.filter(~((pl.col("symbol") == um.BENCH["WTI"]) & (pl.col("date") == hol)))
    r = last_row(prices)
    assert r["beta_wti"] is not None and 1.5 < r["beta_wti"] < 2.5


def test_build_marks_missing_and_stale_tickers():
    prices, dates, *_ = setup(n=300)
    old = frame("OLD", dates[:200], [10.0 + i * 0.01 for i in range(200)])
    universe = {"as_of": "test", "members": [
        {"ticker": "AAA", "yahoo": "AAA", "name": "A", "sector": "Refining", "exchange": "NYSE", "coverage": True},
        {"ticker": "OLD", "yahoo": "OLD", "name": "O", "sector": "Refining", "exchange": "NYSE", "coverage": False},
        {"ticker": "GONE", "yahoo": "GONE", "name": "G", "sector": "Coal", "exchange": "OTC", "coverage": False}]}
    m = um.build(universe, pl.concat([prices, old]), {"GONE": "no price history at Yahoo Finance"}, "now")
    assert m["counts"] == {"universe": 3, "with_prices": 2, "missing": 1, "stale": 1, "erratic": 0}
    assert m["missing"][0]["ticker"] == "GONE"
    assert next(r for r in m["members"] if r["ticker"] == "OLD")["stale"].startswith("last price")
    assert json.loads(json.dumps(m))  # plain JSON, no NaN
    b = um.breve(m)
    text = json.dumps(b).lower()
    assert not any(w in text for w in (" buy", " sell", "overweight", "underweight"))


def test_yahoo_symbols_for_toronto_listings():
    assert eu.yahoo_symbol("GEI:CA") == "GEI.TO"
    assert eu.yahoo_symbol("BRK.B") == "BRK-B"
    assert eu.yahoo_symbol("XOM") == "XOM"


def test_erratic_series_are_flagged_and_left_out_of_medians():
    dates = days(120)
    wild = [10.0 * (3 if i % 2 else 1) for i in range(120)]  # +200% / -67% every day
    steady = [10.0 + i * 0.01 for i in range(120)]
    prices = pl.concat([frame("WILD", dates, wild), frame("CALM", dates, steady)] +
                       [frame(sym, dates, steady) for sym in um.BENCH.values()])
    universe = {"as_of": "test", "members": [
        {"ticker": t, "yahoo": t, "name": t, "sector": "Coal", "exchange": "OTC", "coverage": False} for t in ("WILD", "CALM")]}
    m = um.build(universe, prices, {}, "now")
    wild_row = next(r for r in m["members"] if r["ticker"] == "WILD")
    assert "erratic" in wild_row and m["counts"]["erratic"] == 1
    assert m["sectors"][0]["n"] == 1  # only CALM counts toward the Coal medians
