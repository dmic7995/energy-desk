#!/usr/bin/env python3
"""Build PPI reconciliation workbooks for every ticker, including those without a
Fincept data file, using the history in data/briefs/quarterly/ and the deflator
chosen by deflator_fit.py.

For each ticker:
  1. company name and industry: the Fincept file if present, else SEC submissions (name, SIC)
  2. generic industry index: classify_subsector() (the existing mapping)
  3. deflator_fit.fit(): custom-fitted composite, single fitted index, confirmed choice or generic
  4. build_ppi_workbook() with that deflator (a fitted composite is added to the macro data
     in memory only, with its components listed in the workbook README)
  5. check_history_2018.check_workbook() on the result

Usage: python pipeline/build_workbooks_sec.py [TICKERS...] [--only-missing]
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_history_2018 as chk  # noqa: E402
import deflator_fit as dfit  # noqa: E402
from build_ppi_workbook import build_ppi_workbook  # noqa: E402
from fincept_valuation import classify_subsector  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
XLSX = ROOT / "data" / "workbooks" / "xlsx"


def company_doc(tk: str, cm) -> tuple[dict, str, str]:
    safe = tk.replace(":", "_")
    p = ROOT / "data" / "briefs" / "data" / f"{safe}.json"
    sic = ""
    if p.exists():
        doc = json.loads(p.read_text())
        fin = doc.get("fincept") or {}
        ind = (fin.get("profile") or {}).get("industry") or (fin.get("info") or {}).get("industry") or ""
        desc = (fin.get("profile") or {}).get("description") or (fin.get("info") or {}).get("description") or ""
    else:
        doc, ind, desc = None, "", ""
    cik = cm.get(tk.upper())
    if cik:
        import sec_common as sec
        sub = sec.submissions(cik)
        sic = str(sub.get("sic") or "")
        ind = ind or sub.get("sicDescription") or ""
        name = sub.get("name") or tk
    else:
        name = tk
    if doc is None:
        doc = {"ticker": tk, "fincept": {"profile": {"companyName": name, "industry": ind, "description": desc}, "info": {}, "financials": {}, "sec_xbrl": {}}}
    info = doc["fincept"].setdefault("info", {})
    if cik:
        # cover-page share count (dei:EntityCommonStockSharesOutstanding): lets the builder derive EPS = net income / shares
        # for issuers whose releases print no per-share figure; the workbook marks those quarters as derived. The filing is
        # the source of record and counts ordinary shares; a vendor count can be ADRs (EC: 2.06bn ADRs vs 41.1bn shares).
        import sec_common as sec
        facts = sec.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json", as_json=True, ttl_hours=24 * 7) or {}
        obs = ((facts.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding", {}) or {}).get("units", {}) or {}).get("shares", [])
        if obs:
            info["shares_outstanding"] = sorted(obs, key=lambda o: o.get("end", ""))[-1]["val"]
            info["shares_outstanding_source"] = "SEC dei:EntityCommonStockSharesOutstanding"
    return doc, sic, f"{name} {ind} {desc[:600]}"


def _gaps(wb: dict) -> int:
    return sum(len(v) for v in (wb.get("missing") or {}).values())


def guarded_build(tk: str, make) -> tuple:
    """Build into a scratch folder and replace the stored workbook only if the new one is at least as complete,
    measured on the current history window (a rebuild must never leave a workbook with fewer quarters)."""
    import shutil
    import tempfile
    XLSX.mkdir(parents=True, exist_ok=True)
    q = json.loads((chk.ROOT / "data/briefs/quarterly" / f"{tk.replace(':', '_')}.json").read_text())
    fl, _ = chk.floor_for(q)
    dest = XLSX / f"{tk.replace(':', '_')}_PPI_Reconciliation.xlsx"
    with tempfile.TemporaryDirectory() as d:
        built = make(Path(d))
        if not built:
            return None, {"workbook": "not built"}, ""
        new = chk.check_workbook(tk, fl, q.get("end_q"), Path(built))
        if dest.exists():
            old = chk.check_workbook(tk, fl, q.get("end_q"), dest)
            if _gaps(new) > _gaps(old):
                return dest, old, f" (stored workbook kept: rebuild had {_gaps(new) - _gaps(old)} more gaps)"
        shutil.move(str(built), dest)
    return dest, new, ""


def build(tk: str, cm, keep_deflator: bool = False) -> dict:
    doc, sic, text = company_doc(tk, cm)
    prof = doc["fincept"].get("profile") or {}
    saved = dfit.OUT / f"{tk.replace(':', '_')}.json"
    if keep_deflator and not saved.exists():
        # workbook was built on the classic subsector path; rebuild it the same way so the deflator does not move
        path, wb, kept = guarded_build(tk, lambda d: build_ppi_workbook(tk, fincept_doc=doc, out_dir=d))
        return {"ticker": tk, "deflator": "unchanged (classic subsector path)", "method": "kept" + kept, "r2": None,
                "workbook": path.name if path else None, "workbook_gaps": {k: len(v) for k, v in (wb.get("missing") or {}).items()}}
    if keep_deflator:
        choice = json.loads(saved.read_text())  # reuse the recorded choice; no refit, file untouched
    else:
        sub = classify_subsector(tk, prof.get("industry", ""), prof.get("description", "") or text)
        choice = dfit.fit(tk, sic, text, sub.get("ppi_series"))
        dfit.OUT.mkdir(parents=True, exist_ok=True)
        saved.write_text(json.dumps(choice, indent=1))
    macro = copy.deepcopy(json.loads(dfit.MACRO.read_text()))
    sid = choice["series_id"]
    if sid.startswith("CUSTOM_FIT_"):
        macro["series"][sid] = {"title": f"Custom-fitted output-price composite for {tk}", "bls_id": sid, "monthly": choice["monthly"],
                                "components": [{"series": c["series"], "weight": c["weight"], "label": c.get("label") or c["series"]} for c in choice["components"]]}
    title = macro["series"].get(sid, {}).get("title", sid)
    override = {
        "ppi_series": sid, "ppi_name": title, "deflator_type": choice["method"],
        "deflator_rationale": choice["why"] + (" " + " ".join(choice["flags"]) if choice["flags"] else "")
                              + " Candidates scored (R² of revenue changes on price changes): "
                              + "; ".join(f"{c['series']} {c['r2']}" for c in choice["candidates"][:6]) + ".",
    }
    path, wb, kept = guarded_build(tk, lambda d: build_ppi_workbook(tk, fincept_doc=doc, macro_doc=macro, out_dir=d, deflator_override=override))
    return {"ticker": tk, "deflator": sid, "method": choice["method"] + kept, "r2": choice.get("r2"), "workbook": path.name if path else None,
            "workbook_gaps": {k: len(v) for k, v in (wb.get("missing") or {}).items()}}


def main() -> int:
    import sec_common as sec
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*")
    ap.add_argument("--only-missing", action="store_true", help="skip tickers that already have a workbook")
    ap.add_argument("--keep-deflator", action="store_true", help="rebuild with the deflator already recorded for the ticker (no refit)")
    a = ap.parse_args()
    tks = a.tickers or sorted(json.loads(p.read_text())["ticker"] for p in (ROOT / "data/briefs/quarterly").glob("*.json")
                              if not p.name.startswith("_") and json.loads(p.read_text()).get("end_q"))
    cm = sec.cik_map()
    for tk in tks:
        if a.only_missing and (XLSX / f"{tk.replace(':', '_')}_PPI_Reconciliation.xlsx").exists():
            continue
        try:
            r = build(tk, cm, a.keep_deflator)
            print(f"{tk:8} {r['method']:26} {r['deflator']:24} R2 {r['r2']}  {r['workbook']}  gaps {r['workbook_gaps'] or 'none'}")
        except Exception as e:  # keep going; report the failure
            print(f"{tk:8} FAILED: {type(e).__name__}: {str(e)[:160]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
