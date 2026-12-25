"""universe_analytics: breadth counts, sector median index, correlation, surprises and the crack spread,
each against hand arithmetic on small synthetic panels."""
import datetime as dt
import math
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import universe_analytics as UA  # noqa: E402


def panel(n_days=320, names=6):
    rows = []
    d0 = dt.date(2018, 1, 1)
    for k in range(names):
        p = 100.0
        for i in range(n_days):
            p *= 1 + (0.001 * (k + 1) if i % 2 else -0.0005)
            rows.append({"symbol": f"S{k}", "date": d0 + dt.timedelta(days=i), "close": p, "adj": p, "volume": 1e6})
    return pl.DataFrame(rows)


def metrics_for(names=6, sector="E&P"):
    return {"members": [{"ticker": f"S{k}", "sector": sector} for k in range(names)]}, \
           [{"ticker": f"S{k}", "yahoo": f"S{k}"} for k in range(names)]


def test_sector_median_and_breadth():
    pr = panel()
    m, um = metrics_for()
    p = UA.member_panel(pr, dict(m, _universe_members=um))
    sr = UA.sector_returns(p)
    day = sr.filter((pl.col("sector") == "E&P")).sort("date")["r"].to_list()
    # first return day (odd day): returns 0.001..0.006 -> median of six = (0.003 + 0.004) / 2
    assert math.isclose(day[0], 0.0035, rel_tol=1e-9)
    assert math.isclose(day[1], -0.0005, rel_tol=1e-9)
    b = UA.breadth(p.with_columns(pl.col("date") + dt.timedelta(days=400)), set())
    last = b["latest"]["E&P"]
    assert last["members"] == 6 and last["pct_above_200d"] == 1.0   # every name trends up
    assert last["new_highs"] == 6 and last["new_lows"] == 0


def test_too_few_names_is_null():
    pr = panel(names=4)
    m, um = metrics_for(4)
    sr = UA.sector_returns(UA.member_panel(pr, dict(m, _universe_members=um)))
    assert sr.filter(pl.col("r").is_not_null()).height == 0          # fewer than MIN_NAMES


def test_surprise_uses_five_prior_years_only():
    hist, v = [], 1000.0
    d = dt.date(2015, 1, 2)
    for i in range(52 * 7):
        v += 10 if d.year < 2020 else 30
        hist.append({"period": d.isoformat(), "value": v})
        d += dt.timedelta(days=7)
    s = {x["period"].year: x for x in UA.surprises(hist)}
    assert 2017 not in s or s[2017]["surprise"] == 0                 # needs 3 prior years
    x = s[2020]
    assert x["change"] == 30 and math.isclose(x["norm"], 10) and math.isclose(x["surprise"], 20)


def test_ols():
    x = [i / 10 for i in range(-30, 31)]
    f = UA.ols(x, [2 * a + 1 for a in x])
    assert math.isclose(f["slope"], 2, rel_tol=1e-9) and math.isclose(f["corr"], 1, rel_tol=1e-9)
    assert UA.ols([1, 2], [3, 4]) == {"n": 2}


def test_crack_formula_and_missing():
    assert "missing" in UA.crack(pl.DataFrame({"date": [], "sector": [], "r": []}), {"series": {}})
    days = [dt.date(2024, 1, 1) + dt.timedelta(days=i) for i in range(40)]
    obs = lambda v: {d.isoformat(): v for d in days}
    fred = {"series": {"DCOILWTICO": {"observations": obs(80.0)}, "DGASUSGULF": {"observations": obs(2.5)},
                       "DDFUELUSGULF": {"observations": obs(3.0)}}}
    sr = pl.DataFrame({"date": days, "sector": ["Refining"] * 40, "r": [0.0] * 40})
    k = UA.crack(sr, fred)
    assert k["latest"]["crack_321"] == round((2 * 2.5 * 42 + 3.0 * 42 - 3 * 80) / 3, 2)
    assert k["latest"]["gas_crack"] == round(2.5 * 42 - 80, 2) and k["latest"]["ulsd_crack"] == round(3.0 * 42 - 80, 2)
