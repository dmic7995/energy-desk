"""The universe block in brief figures: own metrics, sector medians, gaps and ranks."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from brief_figures import figures, universe_figures  # noqa: E402

U = {"as_of": "2026-12-24",
     "sectors": [{"sector": "E&P", "n": 3, "median_ret_12m": 0.10, "median_beta_wti": 0.40, "median_vol_60": 0.50}],
     "members": [
         {"ticker": "AAA", "sector": "E&P", "ret_12m": 0.25, "beta_wti": 0.50, "vol_60": 0.30},
         {"ticker": "BBB", "sector": "E&P", "ret_12m": 0.10, "beta_wti": 0.40, "vol_60": 0.50},
         {"ticker": "CCC", "sector": "E&P", "ret_12m": -0.05, "beta_wti": 0.20, "vol_60": 0.70},
         {"ticker": "ZZZ", "sector": "E&P", "ret_12m": 9.0, "vol_60": 4.0, "erratic": True}]}


def test_gaps_and_ranks():
    f = universe_figures("AAA", U)
    assert f["sector_n"] == 3 and f["as_of"] == "2026-12-24"
    assert f["gaps"]["ret_12m_vs_sector_median"] == 15.0       # percentage points
    assert f["gaps"]["beta_wti_vs_sector_median"] == 0.1        # plain difference
    assert f["gaps"]["vol_60_vs_sector_median"] == -20.0
    assert f["sector_ranks"]["ret_12m"] == {"rank_high_to_low": 1, "of": 3}   # erratic ZZZ left out
    assert f["sector_ranks"]["vol_60"] == {"rank_high_to_low": 3, "of": 3}


def test_absent_or_erratic():
    assert universe_figures("NOPE", U) is None
    assert universe_figures("AAA", None) is None
    z = universe_figures("ZZZ", U)
    assert z["erratic"] and z["sector_ranks"] == {}
    assert "universe" not in figures({"ticker": "NOPE"}, U)
    assert figures({"ticker": "AAA"}, U)["universe"]["sector"] == "E&P"
