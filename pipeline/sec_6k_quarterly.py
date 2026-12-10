#!/usr/bin/env python3
"""Fill quarterly gaps for foreign private issuers from their 6-K press releases.

Foreign filers (20-F) do not tag quarterly numbers in XBRL, so SEC's structured
feed only has their annual figures. Their quarterly results are in 6-K exhibits
(EX-99.x earnings releases). This script:

1. lists every 6-K since 2017 for the ticker's CIK,
2. reads each EX-99 exhibit's tables with financial_tables.extract(),
3. merges the same (field, period) across filings: a value two separate
   filings agree on (within 0.5%) is verified [V]; a value seen once is [S],
4. turns year-to-date flows (6/9/12 months) into single quarters where the
   earlier quarter is known (EPS is never differenced),
5. checks each fiscal year: the four quarters must sum to the 12-month figure
   within 2%, otherwise that year's derived values are dropped,
6. fills ONLY missing fields in data/briefs/quarterly/<TK>.json (SEC XBRL
   values are never overwritten) and writes full provenance to
   data/briefs/sec6k/<TK>.json.

Usage: python pipeline/sec_6k_quarterly.py FRO STNG DHT EC TTE [--since 2017-10-01]
       python pipeline/sec_6k_quarterly.py --auto   (every ticker with gaps that files 6-Ks)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import financial_tables as ft  # noqa: E402
import sec_common as sec  # noqa: E402

ROOT = sec.ROOT
QDIR = ROOT / "data" / "briefs" / "quarterly"
ODIR = ROOT / "data" / "briefs" / "sec6k"
FLOWS = ("revenue", "net_income", "operating_cash_flow", "capex")
REJECTED: list = []  # filled per run: values dropped by the fiscal-year check
KEEP = ("revenue", "net_income", "eps_diluted", "operating_cash_flow", "capex")
EARN_HINT = re.compile(r"(three months|quarter|q[1-4]\s?20\d\d|[1-4]q\s?\d\d|half[- ]year|first half|interim)", re.I)
MONEY_HINT = re.compile(r"(revenue|net income|net profit|operating activities|earnings per)", re.I)


def prev_q(qk: str, n: int = 1) -> str:
    y, q = int(qk[:4]), int(qk[-1]) - n
    while q < 1:
        y, q = y - 1, q + 4
    return f"{y}Q{q}"


def collect(tk: str, cik: str, since: str) -> List[Dict[str, Any]]:
    sub = sec.submissions(cik)
    facts: List[Dict[str, Any]] = []
    for f in sec.forms(sub, ["6-K", "6-K/A"], since):
        acc = f["accessionNumber"]
        for d in sec.filing_docs(cik, acc):
            name = d.get("name", "")
            if not re.search(r"\.html?$", name, re.I) or re.search(r"index", name, re.I) or re.fullmatch(r"R\d+\.htm", name):
                continue
            url = sec.filing_url(cik, acc, name)
            html = sec.get(url)
            if not html or len(html) < 3000:
                continue
            head = sec.html_text(html[:200000])[:12000]
            if not (EARN_HINT.search(head) and MONEY_HINT.search(head)):
                continue
            got, meta = ft.extract(html, url)
            for g in got:
                g.update({"filed": f["filingDate"], "accession": acc, "currency": meta["currency"]})
            facts.extend(got)
    return facts


def consolidate(facts: List[Dict[str, Any]]) -> Dict[tuple, Dict[str, Any]]:
    by = defaultdict(list)
    for f in facts:
        fld = "eps_diluted" if f["field"] == "eps_basic_or_unlabelled" else f["field"]
        by[(fld, f["months"], f["qkey"], f["field"] == "eps_basic_or_unlabelled")].append(f)
    out: Dict[tuple, Dict[str, Any]] = {}
    for (fld, m, qk, weak), fs in by.items():
        clusters: List[List[Dict[str, Any]]] = []
        for f in sorted(fs, key=lambda x: x["filed"], reverse=True):
            for c in clusters:
                ref = c[0]["value"]
                if (ref == 0 and f["value"] == 0) or (ref and abs(f["value"] - ref) / max(abs(ref), 1e-9) <= 0.005):
                    c.append(f); break
            else:
                clusters.append([f])
        best = max(clusters, key=lambda c: (len({x["accession"] for x in c}), max(x["filed"] for x in c)))
        n_filings = len({x["accession"] for x in best})
        key = (fld, m, qk)
        cand = {"value": best[0]["value"], "verified": n_filings >= 2, "filings": n_filings,
                "label": best[0]["label"], "source": best[0]["source"], "filed": best[0]["filed"],
                "currency": best[0]["currency"], "weak_label": weak,
                "conflict": len(clusters) > 1}
        prev = out.get(key)
        if prev is None or (prev["weak_label"] and not weak) or (prev["weak_label"] == weak and cand["filings"] > prev["filings"]):
            out[key] = cand
    return out


def quarterize(c: Dict[tuple, Dict[str, Any]]) -> Dict[str, Dict[str, Dict[str, Any]]]:
    q: Dict[str, Dict[str, Dict[str, Any]]] = defaultdict(dict)
    for (fld, m, qk), v in c.items():
        if m == 3:
            q[qk][fld] = {**v, "how": "reported 3M"}
    for fld in FLOWS:
        for (f2, m, qk), v in sorted(c.items(), key=lambda kv: kv[0][2]):
            if f2 != fld or m not in (6, 9, 12) or fld in q[qk]:
                continue
            prior = c.get((fld, m - 3, prev_q(qk))) if m > 3 else None
            if prior is None and m == 6:
                prior = q.get(prev_q(qk), {}).get(fld)
            if prior is None:
                continue
            q[qk][fld] = {**v, "value": v["value"] - prior["value"], "how": f"{m}M minus {m - 3}M",
                          "verified": v["verified"] and prior.get("verified", False)}
    # fiscal-year check: Q1..Q4 must sum to the 12M figure
    for (fld, m, qk), v in c.items():
        if m != 12 or fld not in FLOWS:
            continue
        qs = [qk, prev_q(qk), prev_q(qk, 2), prev_q(qk, 3)]
        vals = [q.get(x, {}).get(fld) for x in qs]
        if all(vals):
            tot = sum(x["value"] for x in vals)
            fy, note = v["value"], "ok"
            # A 12M column printed without its unit line reads 1,000x or 1,000,000x too small;
            # rescale it only by an exact power of 1,000. The 2 % tolerance itself is unchanged.
            for k in (1e3, 1e6):
                if fy and abs(tot - fy * k) <= 0.02 * abs(fy * k) and abs(tot - fy) > 0.02 * max(abs(fy), 1.0):
                    fy, note = fy * k, f"ok (12M figure rescaled x{int(k):,})"
            ok = abs(tot - fy) <= 0.02 * max(abs(fy), 1.0)
            for x in qs:
                if ok:
                    q[x][fld]["fy_check"] = note
                else:  # the year does not tie out: reject all four quarters for this field
                    REJECTED.append({"field": fld, "quarter": x, "value": q[x][fld]["value"], "reason": f"FY{qk[:4]} quarters sum {tot:,.0f} vs 12M {v['value']:,.0f}"})
                    q[x].pop(fld)
    return q


def merge(tk: str, qvals: Dict[str, Dict[str, Dict[str, Any]]], src: str = "SEC 6-K", suffix: str = "_6k", src_long: str = "SEC 6-K earnings releases (EX-99)") -> Dict[str, int]:
    safe = tk.replace(":", "_")
    p = QDIR / f"{safe}.json"
    doc = json.loads(p.read_text()) if p.exists() else {"ticker": tk, "safe_ticker": safe, "quarterly": []}
    rows = {r["qkey"]: r for r in doc.get("quarterly", [])}
    filled = defaultdict(int)
    fmap = {"revenue": "revenue", "net_income": "net_income", "eps_diluted": "eps_diluted",
            "operating_cash_flow": "operating_cash_flow", "capex": "capex"}
    for qk, fields in qvals.items():
        if qk < "2018Q1":
            continue
        r = rows.setdefault(qk, {"qkey": qk, "end": None, "source": src})
        for fld, v in fields.items():
            dst = fmap[fld]
            if r.get(dst) is not None:
                continue
            val = abs(v["value"]) if fld == "capex" else v["value"]
            r[dst] = round(val, 4) if fld == "eps_diluted" else round(val, 0)
            r[dst + suffix] = {"tag": f"{src} [V]" if v["verified"] else f"{src} [S]", "how": v["how"],
                             "url": v["source"], "filed": v["filed"], "currency": v["currency"],
                             **({"fy_check": v["fy_check"]} if v.get("fy_check") else {})}
            filled[dst] += 1
        if r.get("fcf") is None and r.get("operating_cash_flow") is not None and r.get("capex") is not None:
            r["fcf"] = round(r["operating_cash_flow"] - abs(r["capex"]), 0)
            filled["fcf"] += 1
    curs = {v["currency"] for f in qvals.values() for v in f.values() if v.get("currency")}
    if filled and len(curs) == 1:
        c = curs.pop()
        if (doc.get("currency") or "USD") != c:
            doc["currency_note"] = f"Filings report in {c}; currency field corrected from {doc.get('currency') or 'unset'}."
            doc["currency"] = c
    ordered = [rows[k] for k in sorted(rows)]
    doc["quarterly"] = ordered
    if ordered:
        doc["start_q"], doc["end_q"] = ordered[0]["qkey"], ordered[-1]["qkey"]
        doc["n_quarters"] = len(ordered)
    srcs = set(doc.get("sources") or [])
    if filled:
        srcs.add(src_long)
    doc["sources"] = sorted(srcs)
    p.write_text(json.dumps(doc, indent=1))
    return dict(filled)


def run(tk: str, cik: Optional[str], since: str) -> Dict[str, Any]:
    cik = cik or sec.cik_map().get(tk.replace(":CA", "").upper())
    if not cik:
        return {"ticker": tk, "error": "no SEC CIK"}
    REJECTED.clear()
    facts = collect(tk, cik, since)
    cons = consolidate(facts)
    qv = quarterize(cons)
    ODIR.mkdir(parents=True, exist_ok=True)
    (ODIR / f"{tk.replace(':', '_')}.json").write_text(json.dumps({
        "ticker": tk, "cik": cik, "facts_read": len(facts),
        "quarters": {k: v for k, v in sorted(qv.items())},
        "rejected_by_fy_check": list(REJECTED),
        "note": "[V] = same value in two or more separate 6-K filings; [S] = one filing only. "
                "Derived quarters are year-to-date minus the prior year-to-date and must tie to the 12-month figure.",
    }, indent=1, default=str))
    filled = merge(tk, qv)
    return {"ticker": tk, "cik": cik, "facts": len(facts), "quarters_found": len(qv), "filled": filled, "rejected": len(REJECTED)}


def auto_tickers() -> List[str]:
    rep = json.loads((QDIR / "_coverage_2018.json").read_text()) if (QDIR / "_coverage_2018.json").exists() else {}
    return [t["ticker"] for t in rep.get("tickers", []) if t.get("missing")]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*")
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--since", default="2017-10-01")
    a = ap.parse_args()
    tks = a.tickers or (auto_tickers() if a.auto else [])
    cm = sec.cik_map()
    for tk in tks:
        cik = cm.get(tk.upper())
        if not cik:
            print(f"{tk:8} skip: not an SEC registrant"); continue
        sub = sec.submissions(cik)
        if not sec.forms(sub, ["6-K"], a.since):
            print(f"{tk:8} skip: files no 6-Ks"); continue
        r = run(tk, cik, a.since)
        print(f"{tk:8} facts {r.get('facts')} quarters {r.get('quarters_found')} filled {r.get('filled') or r.get('error')} rejected {r.get('rejected', 0)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
