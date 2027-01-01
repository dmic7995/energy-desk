#!/usr/bin/env python3
"""Coverage research scorecard: one row per coverage ticker, joined from files already in the repository.

    python pipeline/coverage_scorecard.py        # writes data/universe/coverage_scorecard.json (site build runs it)

Columns and where each comes from (nothing is fetched or estimated here):
  history    data/briefs/quarterly/_coverage_2018.json (check_history_2018.py): floor, end, quarters missing by field,
             workbook gaps
  deflator   data/briefs/deflators/<TK>.json: method, series, R², flags, holdout; absent = the subsector default
  buyback    data/liquidity/buybacks.json: today's window state, the current window's dates and labels, trailing
             buybacks and yield
  market     data/universe/metrics.json: returns, momentum, volatility, drawdown, betas, traded value, and each
             one's percentile within the energy universe
  factors    data/universe/factors.json latest_ranks: percentile of each factor signal this week
  brief      data/briefs/summaries/<TK>.json and data/briefs/index.json
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from bisect import bisect_right
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "universe" / "coverage_scorecard.json"
MARKET_COLS = ["ret_1m", "ret_3m", "ret_12m", "mom_12_1", "vol_60", "dd_52w", "beta_wti", "beta_xle", "adv_20"]


def load(rel: str, default: Any = None) -> Any:
    p = ROOT / rel
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def pct_rank(vals: List[float], v: Optional[float]) -> Optional[float]:
    if v is None or not vals:
        return None
    return round(100.0 * bisect_right(vals, v) / len(vals), 0)


def history_row(h: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not h:
        return {"state": "no file"}
    miss = {f: (qs if qs == ["all"] else len(qs)) for f, qs in (h.get("missing") or {}).items() if qs}
    wb = {f: len(qs) for f, qs in (h.get("wb_missing") or {}).items() if qs}
    n = sum(99 if v == ["all"] else v for v in miss.values())
    return {"state": "complete" if not miss else ("none" if all(v == ["all"] for v in miss.values()) else "gaps"),
            "floor": h.get("floor"), "floor_basis": h.get("floor_basis"), "end": h.get("end"),
            "missing": {f: ("all" if v == ["all"] else v) for f, v in miss.items()}, "missing_total": n if miss else 0,
            "workbook_missing": wb}


def deflator_row(tk: str) -> Dict[str, Any]:
    d = load(f"data/briefs/deflators/{tk.replace(':', '_')}.json")
    if not d:
        return {"method": "subsector default", "series": None}
    hold = d.get("holdout") or {}
    return {"method": d.get("method"), "series": d.get("series_id"), "r2": d.get("r2"), "n_obs": d.get("n_obs"),
            "flags": d.get("flags") or [], "why": d.get("why"),
            "holdout": {"ok": hold.get("ok"), "fit": hold.get("r2_holdout_fit"), "generic": hold.get("r2_holdout_generic")} if hold else None}


def buyback_row(c: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not c:
        return None
    w = c.get("current_window") or {}
    return {"status": c.get("status_today"), "blackout_start": w.get("blackout_start"), "blackout_end": w.get("blackout_end"),
            "release": w.get("release"), "release_label": w.get("release_label"), "release_rule": w.get("release_rule"),
            "period_end": w.get("period_end"), "yield_pct": c.get("buyback_yield_pct"),
            "trailing_bn": round(bb["ttm_usd"] / 1e9, 2) if (bb := c.get("buybacks") or {}).get("ttm_usd") is not None else None,
            "trailing_through": bb.get("ttm_through"), "trailing_method": bb.get("ttm_method"),
            "market_cap_bn": c.get("market_cap_bn")}


def build() -> Dict[str, Any]:
    stocks = (load("data/stocks.json", {}) or {}).get("stocks") or []
    metrics = load("data/universe/metrics.json", {}) or {}
    members = {m["ticker"]: m for m in metrics.get("members", [])}
    dist = {c: sorted(v for m in members.values() if (v := m.get(c)) is not None) for c in MARKET_COLS}
    factors = load("data/universe/factors.json", {}) or {}
    ranks = factors.get("latest_ranks") or {}
    hist = {t["ticker"]: t for t in (load("data/briefs/quarterly/_coverage_2018.json", {}) or {}).get("tickers", [])}
    buys = {c["ticker"]: c for c in (load("data/liquidity/buybacks.json", {}) or {}).get("companies", [])}
    idx = (load("data/briefs/index.json", {}) or {}).get("briefs") or []
    brief_by = {}
    for b in idx if isinstance(idx, list) else []:
        tk = str(b.get("ticker") or "").upper()
        if tk and (tk not in brief_by or str(b.get("date") or "") > str(brief_by[tk].get("date") or "")):
            brief_by[tk] = b
    rows = []
    for st in stocks:
        tk = st["ticker"]
        m = members.get(tk)
        mk = {c: {"value": m.get(c), "pct": pct_rank(dist[c], m.get(c))} for c in MARKET_COLS} if m else None
        summ = load(f"data/briefs/summaries/{tk.replace(':', '_')}.json")
        b = brief_by.get(tk.upper())
        rows.append({
            "ticker": tk, "name": st.get("name"), "group": st.get("group"), "priority": st.get("priority"),
            "sector": m.get("sector") if m else None,
            "history": history_row(hist.get(tk)),
            "deflator": deflator_row(tk),
            "buyback": buyback_row(buys.get(tk)),
            "market": mk, "market_as_of": m.get("last_date") if m else None,
            "market_note": None if m else "not in the US-listed energy universe (SEC SIC codes), so no universe percentiles",
            "factors": ranks.get(tk),
            "brief": {"summary": bool(summ), "summary_date": (summ or {}).get("generated_at") or (summ or {}).get("as_of"),
                      "published": (b or {}).get("date"), "href": (b or {}).get("html") or (b or {}).get("href")},
        })
    return {"generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "universe_as_of": metrics.get("as_of"), "factors_as_of": factors.get("as_of"),
            "rows": rows, "n": len(rows),
            "definitions": {**(metrics.get("definitions") or {}),
                            "pct": "percentile within the energy universe (0 lowest, 100 highest)",
                            "history": "quarters of revenue, diluted EPS, operating cash flow and FCF from Q1 2018 (or the evidenced first public quarter)"},
            "sources": {"history": "data/briefs/quarterly/_coverage_2018.json", "deflator": "data/briefs/deflators/",
                        "buyback": "data/liquidity/buybacks.json", "market": "data/universe/metrics.json",
                        "factors": "data/universe/factors.json", "brief": "data/briefs/summaries/, data/briefs/index.json"}}


def main() -> int:
    doc = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    states = {}
    for r in doc["rows"]:
        states[r["history"]["state"]] = states.get(r["history"]["state"], 0) + 1
    print(f"coverage scorecard: {doc['n']} tickers; history {states}; "
          f"with market data {sum(1 for r in doc['rows'] if r['market'])}; buyback windows {sum(1 for r in doc['rows'] if r['buyback'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
