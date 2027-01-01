import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from history_merge import merge  # noqa: E402
import data_backfill as bf  # noqa: E402


def _doc(rows, **kw):
    d = {"ticker": "T", "sources": kw.pop("sources", ["SEC"]), "coverage_note": kw.pop("note", "GAP: x"), "quarterly": rows}
    d.update(kw)
    return d


def test_rebuild_never_drops_quarters_or_values():
    stored = _doc([{"qkey": "2018Q1", "revenue": 10, "rev_source": "6-K"}, {"qkey": "2018Q2", "revenue": 11, "eps_diluted": 0.5}],
                  sources=["SEC 6-K"], earliest_public_q="2018Q1", earliest_public_basis="first 10-Q", corrections=[{"q": "2018Q2"}],
                  note="Full history")
    fresh = _doc([{"qkey": "2018Q2", "revenue": 12, "operating_cash_flow": 3}, {"qkey": "2018Q3", "revenue": 13}])
    out = merge(stored, fresh)
    rows = {r["qkey"]: r for r in out["quarterly"]}
    assert list(rows) == ["2018Q1", "2018Q2", "2018Q3"]
    assert rows["2018Q1"]["revenue"] == 10 and rows["2018Q1"]["rev_source"] == "6-K"
    assert rows["2018Q2"]["revenue"] == 11  # stored value (may be a correction) wins
    assert rows["2018Q2"]["operating_cash_flow"] == 3  # empty cell filled from the rebuild
    assert out["earliest_public_q"] == "2018Q1" and out["corrections"] == [{"q": "2018Q2"}]
    assert out["sources"] == ["SEC 6-K", "SEC"]
    assert out["n_quarters"] == 3 and out["n_rev_quarters"] == 3 and out["start_q"] == "2018Q1"
    assert out["coverage_note"] == "Full history"


def test_no_stored_file_keeps_rebuild():
    fresh = _doc([{"qkey": "2019Q1", "revenue": 1}])
    assert merge(None, fresh) == fresh


def test_stale_workbook_detected_only_for_quarters_history_has():
    js = {"A": {"missing": {}, "wb_missing": {"revenue": ["2026Q3"]}},
          "B": {"missing": {"revenue": ["2018Q1"]}, "wb_missing": {"revenue": ["2018Q1"]}},
          "C": {"missing": {"revenue": ["all"]}, "wb_missing": {"revenue": ["2019Q1"]}}}
    assert bf.stale_workbooks(js) == ["A"]


def test_instance_fill_only_gets_tickers_with_rules():
    rules = bf.instance_rule_tickers()
    assert rules and "ANNA" not in rules


def test_override_adds_custom_composite_and_rationale():
    import deflator_fit as df
    ms = {"PCU221210221210": {"title": "Gas distribution", "monthly": {"2018-01": 100.0}}}
    choice = {"series_id": "CUSTOM_FIT_X", "method": "custom-fitted composite", "why": "Fitted.", "flags": ["Weak pass-through."],
              "monthly": {"2018-01": 100.0}, "components": [{"series": "PCU221210221210", "weight": 1.0}],
              "candidates": [{"series": "PCU221210221210", "r2": 0.4}]}
    o = df.override_for("X", choice, ms)
    assert o["ppi_series"] == "CUSTOM_FIT_X" and "CUSTOM_FIT_X" in ms
    assert o["deflator_rationale"].startswith("Fitted. Weak pass-through.") and "PCU221210221210 0.4" in o["deflator_rationale"]
    g = df.override_for("Y", {"series_id": "PCU221210221210", "method": "generic industry index", "why": "Generic.", "flags": []}, ms)
    assert g["ppi_name"] == "Gas distribution"


def test_backfill_steps_in_chain_order():
    s = bf.STEPS
    assert s.index("fit") < s.index("dossier") < s.index("workbooks") < s.index("gates")
