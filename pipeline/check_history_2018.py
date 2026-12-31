#!/usr/bin/env python3
"""Enforce the Q1 2018 history rule (CONTRACTS.md §E.1).

Every ticker must carry revenue, diluted EPS, operating cash flow and free cash
flow, nominal AND inflation-adjusted, for every quarter from Q1 2018 (or from the
company's earliest publicly available quarter, when that is later) through its
latest reported quarter.

A floor later than 2018Q1 is accepted only when the history file states it with
evidence:  "earliest_public_q": "2024Q3",
           "earliest_public_basis": "<first filing with numbers: form, date, link>"
Anything else is a GAP, not an exemption.

Checks
  1. data/briefs/quarterly/<TK>.json  - nominal series, every quarter in the window
  2. data/workbooks/xlsx/<TK>_PPI_Reconciliation.xlsx
       RAW_Financials  - same window, rev/EPS/OCF/CapEx present (FCF = OCF - CapEx)
       PPI_Quarterly   - a deflator row for the floor quarter (Base A)
     The adjusted series are live formulas on these two sheets, so they are
     complete when both are.
  3. data/fincept/macro_deflators.json - each deflator series reaches the floor
  4. every ticker in data/stocks.json has a history file

Usage: python pipeline/check_history_2018.py [--json out.json] [--strict]
  --strict exits 1 when any gap exists (for CI once the backfill is done).
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLOOR = "2018Q1"
SERIES = {"revenue": "Revenue", "eps_diluted": "EPS", "operating_cash_flow": "OCF", "fcf": "FCF"}


def qrange(a: str, b: str) -> list[str]:
    out, y, q = [], int(a[:4]), int(a[-1])
    while (y, q) <= (int(b[:4]), int(b[-1])):
        out.append(f"{y}Q{q}")
        q += 1
        if q > 4:
            y, q = y + 1, 1
    return out


def floor_for(doc: dict) -> tuple[str, str | None]:
    q, basis = doc.get("earliest_public_q"), doc.get("earliest_public_basis")
    if q and basis and q > FLOOR:
        return q, basis
    return FLOOR, None


def check_quarterly(doc: dict) -> dict:
    Q = {r["qkey"]: r for r in doc.get("quarterly", [])}
    end = doc.get("end_q") or (max(Q) if Q else None)
    fl, basis = floor_for(doc)
    res = {"ticker": doc.get("ticker"), "floor": fl, "floor_basis": basis, "end": end, "missing": {}}
    if not end:
        res["missing"] = {k: ["all"] for k in SERIES}
        return res
    win = qrange(fl, end)
    for k in SERIES:
        miss = [q for q in win if Q.get(q, {}).get(k) is None]
        if miss:
            res["missing"][k] = miss
    return res


def check_workbook(tk: str, fl: str, end: str | None, path: Path | None = None) -> dict:
    p = path or ROOT / "data" / "workbooks" / "xlsx" / f"{tk.replace(':', '_')}_PPI_Reconciliation.xlsx"
    if not p.exists():
        return {"workbook": "missing"}
    try:
        import openpyxl
    except ImportError:
        return {"workbook": "openpyxl not installed"}
    wb = openpyxl.load_workbook(p, read_only=True)
    out: dict = {"workbook": p.name, "missing": {}}
    rows = {}
    if "RAW_Financials" in wb.sheetnames:
        for r in wb["RAW_Financials"].iter_rows(min_row=4, values_only=True):
            if r and isinstance(r[0], str) and len(r[0]) == 6 and r[0][4] == "Q":
                rows[r[0]] = r
    win = qrange(fl, end) if end else []
    num = lambda v: isinstance(v, (int, float))
    tests = {
        "revenue": lambda r: num(r[2]) or num(r[3]),
        "eps_diluted": lambda r: num(r[5]) or num(r[6]),
        "operating_cash_flow": lambda r: num(r[8]),
        "fcf": lambda r: num(r[8]) and num(r[9]),
    }
    for k, t in tests.items():
        miss = [q for q in win if q not in rows or not t(rows[q])]
        if miss:
            out["missing"][k] = miss
    pq = set()
    if "PPI_Quarterly" in wb.sheetnames:
        pq = {r[0] for r in wb["PPI_Quarterly"].iter_rows(values_only=True) if r and isinstance(r[0], str)}
    out["deflator_base_row"] = fl in pq
    return out


def check_deflators(fl: str = FLOOR) -> dict:
    p = ROOT / "data" / "fincept" / "macro_deflators.json"
    if not p.exists():
        return {"file": "missing"}
    s = json.load(open(p)).get("series", {})
    short = {}
    for sid, v in s.items():
        o = v.get("observations") or v.get("data") or v.get("monthly") or v if isinstance(v, dict) else {}
        ks = sorted(o) if isinstance(o, dict) else []
        ks = [k for k in ks if k[:2] in ("19", "20")]
        if ks and ks[0] > f"{fl[:4]}-01":
            short[sid] = ks[0]
    return {"series_starting_after_floor": short}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="write the full report here")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()

    report = {"rule": "Revenue, EPS, OCF and FCF, nominal and adjusted, from 2018Q1 or the earliest public quarter",
              "tickers": [], "no_history_file": [], "deflators": check_deflators()}
    have = set()
    for p in sorted(glob.glob(str(ROOT / "data" / "briefs" / "quarterly" / "*.json"))):
        doc = json.load(open(p))
        if not isinstance(doc, dict) or "quarterly" not in doc:
            continue
        r = check_quarterly(doc)
        r.update({"wb_" + k: v for k, v in check_workbook(r["ticker"], r["floor"], r["end"]).items()})
        report["tickers"].append(r)
        have.add(r["ticker"])
    sp = ROOT / "data" / "stocks.json"
    if sp.exists():
        want = {s["ticker"] for s in json.load(open(sp)).get("stocks", [])}
        report["no_history_file"] = sorted(want - have)

    gaps = 0
    for r in report["tickers"]:
        bad = {k: len(v) for k, v in r["missing"].items()}
        wbad = {k: len(v) for k, v in (r.get("wb_missing") or {}).items()}
        wb = r.get("wb_workbook")
        if bad or wbad or wb == "missing" or r.get("wb_deflator_base_row") is False:
            gaps += 1
            print(f"GAP  {r['ticker']:8} floor {r['floor']} end {r['end']}  history {bad or 'ok'}  "
                  f"workbook {wbad or ('missing' if wb == 'missing' else 'ok')}")
        else:
            print(f"OK   {r['ticker']:8} {r['floor']}..{r['end']}" + (f"  (floor: {r['floor_basis']})" if r["floor_basis"] else ""))
    for t in report["no_history_file"]:
        gaps += 1
        print(f"GAP  {t:8} no data/briefs/quarterly file")
    sh = report["deflators"].get("series_starting_after_floor") or {}
    for sid, first in sh.items():
        print(f"WARN deflator {sid} starts {first}; use a spliced series for earlier quarters")
    print(f"{len(report['tickers']) + len(report['no_history_file']) - gaps} complete, {gaps} with gaps")
    if a.json:
        json.dump(report, open(a.json, "w"), indent=1)
    return 1 if (a.strict and gaps) else 0


if __name__ == "__main__":
    sys.exit(main())
