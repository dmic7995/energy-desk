#!/usr/bin/env python3
"""Fill single missing quarters for SEC 10-Q/10-K filers from alternative XBRL tags.

quarterly_history_2018.py uses a short, prioritised tag list. Some companies switch
tags over time (capex: PaymentsToAcquireProductiveAssets vs ...PropertyPlantAndEquipment;
MLPs report EPS per unit; some report "basic and diluted" EPS as one line). This script
looks only at quarters and fields the coverage check reports as missing and tries the
alternatives below, in order, across every CIK in the history file.

Rules
  * Flows (revenue, OCF, capex): a ~3-month fact is used directly; otherwise the
    year-to-date fact minus the prior year-to-date fact with the same start date.
  * EPS: only a ~3-month fact; never differenced (share counts change).
  * Fills only fields that are empty; never overwrites. FCF = OCF - |capex| when both exist.
  * Every filled value carries <field>_xbrl = {tag, accession, form, filed, how}.
  * Quarters split by fresh-start accounting (predecessor/successor) are left empty and
    reported: they are not a standard quarter.

Usage: python pipeline/xbrl_gap_fill.py TICKER [TICKER ...]
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec_common as sec  # noqa: E402

ROOT = sec.ROOT
QDIR = ROOT / "data" / "briefs" / "quarterly"
ALT = {
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax",
                "SalesRevenueNet", "OilAndGasRevenue", "RevenuesNetOfInterestExpense", "RevenueMineralSales", "RoyaltyIncomeNonoperating"],
    "eps_diluted": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "IncomeLossFromContinuingOperationsPerDilutedShare",
                    "NetIncomeLossPerOutstandingLimitedPartnershipUnitDilutedNetOfTax", "NetIncomeLossPerOutstandingLimitedPartnershipUnitBasicAndDilutedNetOfTax",
                    "NetIncomeLossPerOutstandingLimitedPartnershipUnit", "IncomeLossFromContinuingOperationsPerBasicAndDilutedShare",
                    "EarningsPerShareBasic"],
    "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets", "PaymentsToAcquireOilAndGasPropertyAndEquipment",
              "PaymentsToExploreAndDevelopOilAndGasProperties", "PaymentsForCapitalImprovements", "PaymentsToAcquireOtherPropertyPlantAndEquipment",
              "PaymentsToDevelopRealEstateAssets", "PaymentsToAcquireAndDevelopRealEstate"],
}
EPS_BASIC_ONLY = "EarningsPerShareBasic"


def d(s: str) -> date:
    return date.fromisoformat(s[:10])


def qkey_of(end: str) -> Optional[str]:
    from quarterly_history_2018 import _date_to_qkey  # same labels as the history builder
    return _date_to_qkey(end)


def facts_for(cik: str) -> Dict[str, Any]:
    return (sec.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{str(cik).zfill(10)}.json", as_json=True, ttl_hours=24) or {}).get("facts", {})


def obs(facts: Dict[str, Any], tag: str, unit_hint: str) -> List[Dict[str, Any]]:
    node = facts.get("us-gaap", {}).get(tag) or {}
    out = []
    for u, rows in (node.get("units") or {}).items():
        if unit_hint == "per" and "/" not in u:
            continue
        if unit_hint == "usd" and u != "USD":
            continue
        for r in rows:
            if r.get("form") in ("10-Q", "10-K", "10-Q/A", "10-K/A", "10-KT") and r.get("start") and r.get("end"):
                out.append(r)
    return out


def pick(facts: Dict[str, Any], field: str, qk: str) -> Optional[Dict[str, Any]]:
    for tag in ALT[field]:
        rows = obs(facts, tag, "per" if field == "eps_diluted" else "usd")
        if not rows:
            continue
        q3 = [r for r in rows if 80 <= (d(r["end"]) - d(r["start"])).days <= 100 and qkey_of(r["end"]) == qk]
        if q3:
            r = sorted(q3, key=lambda r: r["filed"])[-1]
            return {"value": r["val"], "tag": tag, "accn": r["accn"], "form": r["form"], "filed": r["filed"], "how": "reported 3M"}
        if field == "eps_diluted":
            continue
        ytd = [r for r in rows if qkey_of(r["end"]) == qk and (d(r["end"]) - d(r["start"])).days > 100]
        for r in sorted(ytd, key=lambda r: r["filed"], reverse=True):
            span = (d(r["end"]) - d(r["start"])).days
            prior = [p for p in rows if p["start"] == r["start"] and 0 < (d(r["end"]) - d(p["end"])).days < 100 and 60 < span - (d(p["end"]) - d(p["start"])).days < 110]
            if prior:
                p = sorted(prior, key=lambda p: p["filed"])[-1]
                return {"value": r["val"] - p["val"], "tag": tag, "accn": r["accn"], "form": r["form"], "filed": r["filed"],
                        "how": f"{round(span / 30.4)}M minus {round((d(p['end']) - d(p['start'])).days / 30.4)}M"}
    return None


def fresh_start(facts: Dict[str, Any], qk: str) -> bool:
    """A quarter split into predecessor and successor periods (bankruptcy emergence)."""
    rows = obs(facts, "NetCashProvidedByUsedInOperatingActivities", "usd") + obs(facts, "Revenues", "usd")
    short = [r for r in rows if qkey_of(r["end"]) == qk and (d(r["end"]) - d(r["start"])).days < 80]
    starts_inside = [r for r in rows if r["start"][:7] != r["end"][:7] and qkey_of(r["end"]) == qk and 10 < (d(r["end"]) - d(r["start"])).days < 80]
    return bool(short or starts_inside)


def run(tk: str) -> Dict[str, Any]:
    p = QDIR / f"{tk.replace(':', '_')}.json"
    doc = json.loads(p.read_text())
    rep = json.loads((QDIR / "_coverage_2018.json").read_text())
    miss = next((t["missing"] for t in rep["tickers"] if t["ticker"] == tk), {})
    ciks = doc.get("ciks") or [sec.cik_map().get(tk)]
    facts_list = [facts_for(c) for c in ciks if c]
    rows = {r["qkey"]: r for r in doc["quarterly"]}
    filled, skipped = [], []
    want = {(f if f != "fcf" else "capex", q) for f, qs in miss.items() for q in qs}
    want |= {("operating_cash_flow", q) for f, qs in miss.items() if f == "fcf" for q in qs}
    for field, qk in sorted(want):
        r = rows.get(qk)
        if r is None or r.get(field) is not None:
            continue
        got = None
        for facts in facts_list:
            got = pick(facts, field, qk)
            if got:
                break
        if not got:
            if any(fresh_start(f, qk) for f in facts_list):
                skipped.append(f"{field} {qk}: fresh-start split quarter (predecessor/successor), not a standard quarter")
            else:
                skipped.append(f"{field} {qk}: no alternative tag found")
            continue
        if field == "eps_diluted" and got["tag"] == EPS_BASIC_ONLY:
            got["how"] += " (basic EPS: no diluted figure tagged for this quarter)"
        r[field] = abs(got["value"]) if field == "capex" else got["value"]
        r[field + "_xbrl"] = {k: got[k] for k in ("tag", "accn", "form", "filed", "how")}
        filled.append(f"{field} {qk} ({got['tag']}, {got['how']})")
    for r in rows.values():
        if r.get("fcf") is None and r.get("operating_cash_flow") is not None and r.get("capex") is not None:
            r["fcf"] = r["operating_cash_flow"] - abs(r["capex"])
            r["fcf_xbrl"] = {"how": "OCF - capex"}
    p.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    return {"ticker": tk, "filled": filled, "skipped": skipped}


if __name__ == "__main__":
    for tk in sys.argv[1:]:
        r = run(tk)
        print(f"{tk:6} filled {len(r['filled'])}: {'; '.join(r['filled'][:4])}{' …' if len(r['filled']) > 4 else ''}")
        for s in r["skipped"][:6]:
            print(f"       skip {s}")
