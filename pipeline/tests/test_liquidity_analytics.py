import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pipeline.liquidity import analytics as an  # noqa: E402


def test_rank_orientation_and_short_series():
    s = [(f"2020-01-{i:02d}", float(i)) for i in range(1, 29)]
    hi = an.rank(s, "higher")
    lo = an.rank(s, "lower")
    assert hi["pct_rank"] == 100.0 and hi["stress"] == 100.0   # the latest value is the highest ever
    assert lo["stress"] == 0.0                                 # ...which is the easiest for a lower-is-tighter gauge
    assert len(hi["spark"]) == min(an.SPARK, len(s))
    assert an.rank(s[:10], "higher") is None                   # fewer than 20 observations: unranked


def test_runs_merge_consecutive_states():
    r = an.runs([("d1", "a"), ("d2", "a"), ("d3", "b"), ("d4", "a")])
    assert [(x["state"], x["n"]) for x in r] == [("a", 2), ("b", 1), ("a", 1)]
    assert r[0]["from"] == "d1" and r[0]["to"] == "d2"


def test_regime_history_uses_the_fixed_bands():
    hist = [{"date": "2022-01-03", "sofr_iorb_bp": "-6", "sofr_p99": "0.1", "srf_bn": "", "rrp_bn": "1500"},
            {"date": "2022-01-04", "sofr_iorb_bp": "3", "sofr_p99": "0.2", "srf_bn": "5", "rrp_bn": "40"}]
    rh = an.regime_history(hist)
    assert [r["state"] for r in rh["funding"]["runs"]] == ["soft", "pressure, at the ceiling"]
    assert [r["state"] for r in rh["buffer"]["runs"]] == ["ample", "drained"]


def test_forward_panel_marks_month_and_quarter_ends():
    hist = [{"date": "2026-12-29", "settle_gross_mn": "0", "settle_net_mn": "0", "tax_day": "0", "quarter_end": "0",
             "month_end": "0", "fomc_day": "0", "rrp_bn": ""}]
    rows = an.forward_panel(hist, dt.date(2026, 12, 29))
    by = {r["date"]: r for r in rows}
    assert by["2026-12-31"]["quarter_end"] == "1"
    assert by["2027-01-29"]["month_end"] == "1" and by["2027-01-15"]["tax_day"] == "1"


def test_flows_weekly_share_of_reserves():
    hist = [{"date": "2024-03-11", "settle_net_mn": "50000", "reserves_mn": "3000000"},
            {"date": "2024-03-12", "settle_net_mn": "10000", "reserves_mn": "3000000"}]
    w = an.flows_weekly(hist)
    assert w == [{"week": "2024-03-11", "net_bn": 60.0, "pct_reserves": 2.0}]
