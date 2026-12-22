#!/usr/bin/env python3
"""Derived figures a brief may cite, computed by a tool rather than in the prose.

Drafts quote shares of revenue, margins, changes and distances from moving averages. Those are
computed here from the ticker's summary, so every number in a draft can be traced to a file
(the draft gate in pipeline/brief_gates.py checks this).

    python3 pipeline/brief_figures.py --tickers XOM PSX

Output: data/briefs/figures/<TK>.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
BRIEFS = ROOT / "data" / "briefs"
OUT = BRIEFS / "figures"

Q_LINES = ["cost_of_revenue", "gross_profit", "sga", "other_taxes", "other_opex", "ebitda", "ebit", "depreciation",
           "interest_expense", "tax_provision", "net_income", "operating_cash_flow", "capex", "fcf", "dividends_paid",
           "buybacks", "equity_returns_total", "debt_repaid"]
CHANGE_LINES = ["revenue", "eps_diluted", "net_income", "operating_cash_flow", "fcf", "capex"]
LEVELS = ["sma50", "sma200", "tenkan", "kijun", "span_a", "span_b"]


def num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
    return round(a / b * 100, 4) if a is not None and b not in (None, 0) else None


def change(new: Optional[float], old: Optional[float]) -> Optional[float]:
    return round((new - old) / abs(old) * 100, 4) if new is not None and old not in (None, 0) else None


def shares_of_revenue(row: Dict[str, Any], rev_key: str = "revenue") -> Dict[str, float]:
    rev = num(row.get(rev_key))
    out = {}
    for k in Q_LINES + ["ocf", "eps_diluted"]:
        v = pct(num(row.get(k)), rev) if k != "eps_diluted" else None
        if v is not None:
            out[f"{k}_pct_of_revenue"] = v
    return out


def figures(s: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {"ticker": s.get("ticker"), "from_summary_compiled": s.get("compiled_date"),
                           "computed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    qf = [q for q in s.get("quarterly_financials") or [] if isinstance(q, dict)]
    by_q = {q.get("qkey"): q for q in qf}
    quarters = {}
    for q in qf:
        k = q.get("qkey")
        row = shares_of_revenue(q)
        y, n = k[:4], k[4:] if k else ("", "")
        prev_q = sorted(x for x in by_q if x and x < k)[-1:] if k else []
        yago = f"{int(y) - 1}{n}" if k and y.isdigit() else None
        for line in CHANGE_LINES:
            if prev_q:
                c = change(num(q.get(line)), num(by_q[prev_q[0]].get(line)))
                if c is not None:
                    row[f"{line}_change_vs_{prev_q[0]}_pct"] = c
            if yago in by_q:
                c = change(num(q.get(line)), num(by_q[yago].get(line)))
                if c is not None:
                    row[f"{line}_change_vs_{yago}_pct"] = c
        quarters[k] = row
    out["quarters"] = quarters

    annual = {}
    fy = s.get("income_and_capital_fy")
    rows = fy if isinstance(fy, list) else (fy.get("years") if isinstance(fy, dict) else []) or []
    rows = [r for r in rows if isinstance(r, dict)]
    for i, r in enumerate(rows):
        key = str(r.get("year") or r.get("fy") or i)
        rev_key = "revenue" if "revenue" in r else ("total_revenue" if "total_revenue" in r else "revenue")
        row = shares_of_revenue(r, rev_key)
        prev = next((p for p in rows if str(p.get("year") or p.get("fy")) == str(int(key) - 1)), None) if key.isdigit() else None
        if prev:
            for line in CHANGE_LINES + ["ocf"]:
                c = change(num(r.get(line)), num(prev.get(line)))
                if c is not None:
                    row[f"{line}_change_vs_{int(key) - 1}_pct"] = c
        annual[key] = row
    out["annual"] = annual

    t = s.get("technicals") or {}
    close = num(t.get("close")) or num(s.get("price"))
    dist = {}
    for lv in LEVELS:
        v = num(t.get(lv))
        if v and close:
            dist[f"close_vs_{lv}_pct"] = round((close / v - 1) * 100, 4)
            dist[f"{lv}_vs_close_pct"] = round((v / close - 1) * 100, 4)
    r = s.get("returns") or {}
    for lv in ("hi52", "lo52"):
        v = num(r.get(lv))
        if v and close:
            dist[f"close_vs_{lv}_pct"] = round((close / v - 1) * 100, 4)
            dist[f"{lv}_vs_close_pct"] = round((v / close - 1) * 100, 4)
    out["price_levels"] = {"close": close, **dist}

    st = (s.get("dual_deflator") or {}).get("stats") or {}
    ratios = {}
    for a, b, name in (("cv_nominal", "cv_real", "revenue_cv_nominal_over_real"),
                       ("ocf_cv_nominal", "ocf_cv_real_ppi", "ocf_cv_nominal_over_real_ppi"),
                       ("nom_max_min", "real_max_min", "revenue_max_min_nominal_over_real")):
        if num(st.get(a)) and num(st.get(b)):
            ratios[name] = round(st[a] / st[b], 4)
    out["deflator_ratios"] = ratios
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tickers", nargs="+", required=True)
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    rc = 0
    for tk in [t for x in a.tickers for t in x.split(",") if t]:
        p = BRIEFS / "summaries" / f"{tk.replace(':', '_')}.json"
        if not p.exists():
            print(f"skip {tk}: no summary (run render_mensura_brief.py first)")
            rc = 1
            continue
        f = figures(json.loads(p.read_text(encoding="utf-8")))
        (OUT / f"{tk.replace(':', '_')}.json").write_text(json.dumps(f, indent=1), encoding="utf-8")
        print(f"ok   {tk}: {len(f['quarters'])} quarters, {len(f['annual'])} years, {len(f['price_levels']) - 1} price distances")
    return rc


if __name__ == "__main__":
    sys.exit(main())
