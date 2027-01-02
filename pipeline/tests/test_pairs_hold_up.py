"""Pairs: a half-life is reported only if the pair holds in both years and survives the correction for luck."""
import importlib
import math
import random
from datetime import date, timedelta

import pytest

pairs = importlib.import_module("pipeline.quants.03_mean_reversion_halflife")


def _bars(closes):
    d0 = date(2024, 1, 1)
    return [{"date": str(d0 + timedelta(days=i)), "close": c} for i, c in enumerate(closes)]


def _pair(tied_before, tied_now, n=252, seed=3):
    """Two price series, tied together (half-life about 1.4 days) or apart in each of two years."""
    rng = random.Random(seed)
    x, gap, a, b = 0.0, 0.0, [], []
    for i in range(2 * n):
        x += rng.gauss(0, 0.012)
        gap = (0.6 if (tied_before if i < n else tied_now) else 1.0) * gap + rng.gauss(0, 0.008)
        a.append(50 * math.exp(x + gap))
        b.append(50 * math.exp(x))
    return {"AAA": _bars(a), "BBB": _bars(b)}


def test_holds_in_both_years():
    r = pairs.run_mean_reversion_halflife("AAA", _pair(True, True))
    assert r["status"] == "ok" and r["half_life_days"] > 0 and r["prior_year"]["cointegrated"] is True


def test_this_year_only_is_not_confirmed():
    r = pairs.run_mean_reversion_halflife("AAA", _pair(False, True))
    assert r["status"] == "not_confirmed" and not r["cointegrated"] and r["half_life_days"] is None
    assert "not the year before" in r["brief_summary"]


def test_no_earlier_year_is_not_confirmed():
    bars = {k: v[-252:] for k, v in _pair(True, True).items()}
    r = pairs.run_mean_reversion_halflife("AAA", bars)
    assert r["status"] == "not_confirmed" and r["prior_year"]["cointegrated"] is None


def _row(a, b, p):
    return {"symbol": a, "pair_symbol": b, "subsector": "e", "p_value": p, "cointegrated": True, "half_life_days": 5.0,
            "spread_z_score": 1.0, "status": "ok", "brief_summary": ""}


def test_holm_keeps_the_strong_and_drops_the_lucky():
    rows = {"A": _row("A", "B", 0.0001), "C": _row("C", "D", 0.03), "E": _row("E", "F", 0.04), "G": {"symbol": "G", "status": "no_same_subsector_peer"}}
    out = pairs.confirm_pairs(rows)
    assert out["A"]["status"] == "ok" and out["A"]["p_holm"] == pytest.approx(0.0003) and out["A"]["pairs_tested"] == 3
    assert out["C"]["status"] == out["E"]["status"] == "not_confirmed" and out["C"]["half_life_days"] is None
    assert out["C"]["p_holm"] == out["E"]["p_holm"] == pytest.approx(0.06)
    assert "p_holm" not in out["G"] and rows["C"]["status"] == "ok"


def test_the_same_pair_from_both_sides_counts_once():
    out = pairs.confirm_pairs({"A": _row("A", "B", 0.01), "B": _row("B", "A", 0.02)})
    assert out["A"]["pairs_tested"] == 1 and out["A"]["p_holm"] == out["B"]["p_holm"] == pytest.approx(0.02)


def test_p_value_matches_the_table():
    sm = pytest.importorskip("statsmodels.tsa.adfvalues")
    bars = _pair(True, True)
    for w in (60, 120, 252):
        y, x = ([math.log(b["close"]) for b in bars[k][:w]] for k in ("AAA", "BBB"))
        e = pairs._engle_granger_test(y, x)
        assert e["p_value"] == pytest.approx(float(sm.mackinnonp(e["adf_t_stat"], regression="c", N=2)), abs=1e-6)
