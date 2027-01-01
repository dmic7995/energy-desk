import datetime as dt
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import universe_factors as uf  # noqa: E402


def synthetic(n_stocks=60, days=1500, seed=7):
    """Daily prices where each stock's drift persists for months (so 12-1 momentum predicts), plus USO."""
    rng = np.random.default_rng(seed)
    d0 = dt.date(2019, 1, 2)
    dates = [d0 + dt.timedelta(days=i) for i in range(days * 7 // 5) if (d0 + dt.timedelta(days=i)).weekday() < 5][:days]
    rows = []
    oil = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, len(dates))))
    rows += [{"symbol": "USO", "date": d, "close": float(p), "adj": float(p), "volume": 1e6} for d, p in zip(dates, oil)]
    members = []
    for k in range(n_stocks):
        drift = np.repeat(rng.normal(0, 0.0015, len(dates) // 250 + 1), 250)[: len(dates)]
        r = drift + rng.normal(0, 0.02, len(dates)) + 0.3 * np.diff(np.log(oil), prepend=np.log(oil[0]))
        p = 20 * np.exp(np.cumsum(r))
        sym = f"S{k:02d}"
        rows += [{"symbol": sym, "date": d, "close": float(x), "adj": float(x), "volume": float(1e5 * (1 + k))} for d, x in zip(dates, p)]
        members.append({"ticker": sym, "yahoo": sym, "sector": "E&P" if k % 2 else "Midstream", "first_date": "2019-01-02"})
    return pl.DataFrame(rows), members


def test_factor_study_shapes_and_planted_momentum():
    prices, members = synthetic()
    doc = uf.build(prices, members, "2027-01-01T00:00:00Z", {"members": []})
    f = doc["factors"]
    assert set(f) == set(uf.FACTORS)
    mom = f["mom_12_1"]["ic"]["h4"]
    assert mom["mean"] > 0.03 and mom["n_independent"] * 4 <= mom["n_dates"] + 4   # persistent drift -> positive IC
    assert all("q_bh" in f[k]["ic"]["h4"] for k in f if "mean" in f[k]["ic"]["h4"])
    assert len(f["mom_12_1"]["quintiles_h4"]) == 5
    assert doc["absorption"] and 0 < doc["absorption"][-1]["pc1"] <= doc["absorption"][-1]["pc3"] <= 1
    assert "S00" in doc["latest_ranks"] and 0 <= doc["latest_ranks"]["S00"]["mom_12_1"] <= 100
    assert doc["caveats"][0].startswith("Survivorship")


def test_absorption_survives_flat_and_broken_series():
    prices, members = synthetic()
    d0 = prices.filter(pl.col("symbol") == "S00")
    flat = d0.with_columns(pl.lit("FLAT").alias("symbol"), pl.lit(5.0).alias("adj"), pl.lit(5.0).alias("close"))
    zero = d0.with_columns(pl.lit("ZERO").alias("symbol"), pl.lit(0.0).alias("adj"))
    prices = pl.concat([prices, flat, zero])
    members = members + [{"ticker": t, "yahoo": t, "sector": "E&P", "first_date": "2019-01-02"} for t in ("FLAT", "ZERO")]
    doc = uf.build(prices, members, "2027-01-01T00:00:00Z", {"members": []})
    assert doc["absorption"] and all(0 < a["pc1"] <= 1 for a in doc["absorption"])


def test_bh_is_monotone():
    q = uf.bh([0.01, 0.04, 0.03, None, 0.5])
    assert q[3] is None and q[0] <= q[2] <= q[1] <= q[4] <= 1
