"""Tests for the brief chain wiring and the stage gates (pipeline/brief_gates.py)."""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))

import brief_figures  # noqa: E402
import brief_gates as g  # noqa: E402
import brief_pipeline  # noqa: E402


# ---- the repo hierarchy is self-consistent without the library -------------------------------

def test_hierarchy_chains_have_gates_and_local_skills_exist():
    h = yaml.safe_load((ROOT / ".agents" / "hierarchy.yml").read_text())
    manifest = yaml.safe_load((ROOT / ".agents" / "skills" / "manifest.yml").read_text())
    local = {s["name"] for s in manifest["skills"]}
    for name in h["skills"]:
        assert name in local, f"{name} missing from manifest"
        assert (ROOT / ".agents" / "skills" / name / "SKILL.md").is_file(), f"{name} has no SKILL.md"
    for stage, chain in brief_pipeline.STAGES:
        assert chain in h["chains"], f"stage {stage}: chain {chain} missing"
        assert h["chains"][chain].get("gate"), f"{chain} has no gate"
    for param, path in h["provides"].items():
        assert (ROOT / str(path).split(" ")[0]).exists(), f"provides {param}: {path} missing"


def test_fill_expands_tickers():
    assert brief_pipeline.fill("python3 x.py --tickers {tickers} --y", ["XOM", "PSX"]) == \
        ["python3", "x.py", "--tickers", "XOM", "PSX", "--y"]


# ---- draft gate: number matching ---------------------------------------------------------------

def test_percent_matches_fraction_or_percent_storage():
    x, dec, sc = g.parse_written("16.7", "%")
    assert g.matches(x, dec, sc, [0.16695])
    assert g.matches(x, dec, sc, [16.69])
    assert not g.matches(x, dec, sc, [0.1650])


def test_millions_and_billions_match_raw_dollars():
    x, dec, sc = g.parse_written("$191.6", "million")
    assert g.matches(x, dec, sc, [191603000.0])
    x, dec, sc = g.parse_written("$1.2", "B")
    assert g.matches(x, dec, sc, [1.24e9])
    assert not g.matches(x, dec, sc, [1.36e9])


def test_labels_are_not_figures():
    t = "the 200-DMA at $4.81, RSI(14) at 37, and Ichimoku (9,26,52,26) in 2025"
    hits = []
    for m in g.NUM.finditer(t):
        x, dec, unit = *g.parse_written(m.group(1), m.group(2))[:2], m.group(2)
        hits.append((m.group(1), g.exempt(t, m.start(1), m.end(1), x, dec, unit)))
    d = dict(hits)
    assert d["200"] and d["14"] and d["9,26,52,26"] and d["2025"]
    assert not d["$4.81"]


def test_recommendation_wording():
    bad = "Analysts rate EROK a buy (mean target $9)."
    ok = "Sell-side analysts cut targets; buybacks resumed and selling prices fell."
    assert any(not g.RECO_OK.search(bad[max(0, m.start() - 15):m.end() + 6]) for m in g.RECO.finditer(bad))
    assert all(g.RECO_OK.search(ok[max(0, m.start() - 15):m.end() + 6]) for m in g.RECO.finditer(ok))


# ---- quant gate: what may be cited -----------------------------------------------------------

def test_cite_rules():
    mods = {
        "02_intraday_seasonality": {"status": "needs_intraday_data", "reason": "daily only"},
        "07_signal_decay": {"as_of": "2026-12-04", "decay_curve": [1, 2, 3, 4]},
        "08_transaction_cost_sensitivity": {"status": "ok", "observations": 500, "scenarios": [{"bps": 5}]},
        "10_triple_barrier_labels": {"status": "ok", "events_labeled": 400, "max_holding_days": 10,
                                     "upper_vol_mult": 1.5, "vol_window": 20},
        "06_overnight_effect": {"status": "ok", "sessions": 12},
    }
    r = g.cite_rules(mods, {"months_evaluated": 23, "universe_size": 53})
    assert r["02_intraday_seasonality"]["citable"] is False
    assert "in-sample from 4 horizons" in r["07_signal_decay"]["caveat"]
    assert "net-of-cost" in r["08_transaction_cost_sensitivity"]["caveat"]
    assert "not independent" in r["10_triple_barrier_labels"]["caveat"]
    assert r["06_overnight_effect"]["citable"] is False and "too few" in r["06_overnight_effect"]["reason"]
    assert r["09_cross_sectional_ic"]["citable"] is False
    assert g.cite_rules({}, {"months_evaluated": 36, "universe_size": 50})["09_cross_sectional_ic"]["citable"]


def test_days_between():
    assert g.days_between("2026-12-04", "2026-12-21") == 17


# ---- recon gate: allowed series ----------------------------------------------------------------

def test_allowed_series_are_output_prices():
    allowed = g.allowed_series()
    assert "PCU483111483111" in allowed and "PCU213112213112" in allowed   # confirmed FRO / HLX, NESR
    assert "WPU0561" in allowed                                            # crude output price
    assert "CPIAUCSL" not in allowed                                       # only via the no-PPI flag


# ---- derived figures ---------------------------------------------------------------------------

def test_brief_figures_shares_changes_and_distances():
    s = {"ticker": "T", "price": 10.0,
         "quarterly_financials": [{"qkey": "2026Q3", "revenue": 200.0, "cost_of_revenue": 150.0, "net_income": 20.0},
                                  {"qkey": "2026Q2", "revenue": 100.0, "net_income": 10.0},
                                  {"qkey": "2025Q3", "revenue": 160.0}],
         "income_and_capital_fy": [{"year": "2025", "revenue": 400.0, "net_income": 40.0}, {"year": "2024", "revenue": 320.0}],
         "technicals": {"close": 10.0, "sma50": 8.0},
         "returns": {"hi52": 12.5},
         "dual_deflator": {"stats": {"cv_nominal": 0.3, "cv_real": 0.2}}}
    f = brief_figures.figures(s)
    q = f["quarters"]["2026Q3"]
    assert q["cost_of_revenue_pct_of_revenue"] == 75.0
    assert q["revenue_change_vs_2026Q2_pct"] == 100.0
    assert q["revenue_change_vs_2025Q3_pct"] == 25.0
    assert f["annual"]["2025"]["net_income_pct_of_revenue"] == 10.0
    assert f["annual"]["2025"]["revenue_change_vs_2024_pct"] == 25.0
    assert f["price_levels"]["close_vs_sma50_pct"] == 25.0
    assert f["price_levels"]["hi52_vs_close_pct"] == 25.0
    assert f["deflator_ratios"]["revenue_cv_nominal_over_real"] == 1.5
