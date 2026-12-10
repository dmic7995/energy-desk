#!/usr/bin/env python3
"""Recent listings: find the earliest public numbers and thesis material.

For each ticker whose history starts after 2018Q1 this script looks through the
company's SEC filings for:
  1. the offering or registration document (424B4/424B1 final prospectus, else the
     last S-1/A or F-1/A, else 10-12B/S-4/F-4 for spin-offs and de-SPACs),
  2. its financial tables (read with financial_tables.extract): any quarter they
     show fills the history (tag "SEC prospectus [V]/[S]"), and the earliest
     period becomes the evidenced `earliest_public_q` / `earliest_public_basis`,
  3. thesis material: the Overview, Competitive Strengths, Strategy, Summary Risk
     Factors and Use of Proceeds sections (short excerpts from the filing), plus
     investor presentations filed as 8-K/6-K exhibits,
  4. its first periodic report date.

Writes data/briefs/prospectus/<TK>.json and research/tickers/<TK>/thesis_sources.md.
Canadian/TSX-only issuers are not SEC registrants: they are listed as needing a
SEDAR+ pull (browser run on the Mac), never guessed.

Usage: python pipeline/prospectus_finder.py [TICKERS...]   (default: every gap ticker)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import financial_tables as ft  # noqa: E402
import sec_6k_quarterly as s6  # noqa: E402
import sec_common as sec  # noqa: E402

ROOT = sec.ROOT
OUT = ROOT / "data" / "briefs" / "prospectus"
QDIR = ROOT / "data" / "briefs" / "quarterly"
OFFER = ["424B4", "424B1", "424B3", "S-1/A", "S-1", "F-1/A", "F-1", "10-12B", "10-12B/A", "10-12G", "10-12G/A", "S-4/A", "S-4", "F-4/A", "F-4"]
PERIODIC = ("10-Q", "10-K", "20-F", "40-F")
SECTIONS = {
    "overview": r"(prospectus summary|our company|business overview|\boverview\b)",
    "strengths": r"(our )?competitive strengths",
    "strategy": r"(our )?(business )?strateg(y|ies)",
    "summary_risks": r"(summary (of )?risk factors|summary risk factors|risks related to our business and industry)",
    "use_of_proceeds": r"use of proceeds",
}


def excerpt(text: str, pat: str, n: int = 1400) -> Optional[str]:
    # take the second hit when the first is the table of contents
    hits = [m.start() for m in re.finditer(pat, text, re.I)]
    for h in hits[1:3] + hits[:1]:
        chunk = text[h:h + n * 2]
        if len(re.findall(r"\b\d{1,3}\b", chunk[:300])) > 12:  # looks like a contents list
            continue
        return chunk[:n].rsplit(". ", 1)[0] + "."
    return None


def pick_offer(rows: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    # de-SPAC: a business-combination registration (S-4/F-4) after the SPAC's own IPO prospectus holds
    # the operating company's history, so it wins over the shell's 424B4
    ipo = [r for r in rows if r.get("form") in ("424B4", "424B1")]
    combo = [r for r in rows if r.get("form") in ("S-4/A", "S-4", "F-4/A", "F-4") and (not ipo or r["filingDate"] > max(i["filingDate"] for i in ipo))]
    if ipo and combo:
        return sorted(combo, key=lambda r: r["filingDate"])[-1]
    for form in OFFER:
        cands = [r for r in rows if r.get("form") == form]
        if cands:
            # final prospectus: the earliest 424B4/B1; registration statements: the latest amendment
            return sorted(cands, key=lambda r: r["filingDate"])[0 if form.startswith("424") else -1]
    return None


def presentations(cik: str, rows: List[Dict[str, Any]], limit: int = 25) -> List[Dict[str, Any]]:
    out = []
    cands = [r for r in rows if r.get("form") in ("8-K", "6-K") and ("7.01" in str(r.get("items") or "") or r.get("form") == "6-K")]
    for r in sorted(cands, key=lambda r: r["filingDate"], reverse=True)[:limit]:
        for d in s6.sec.filing_docs(cik, r["accessionNumber"]):
            n = d.get("name", "")
            if re.search(r"present|investor|deck|ex99[-_]?2|ex-?99\.?2", n, re.I) and re.search(r"\.(htm|html|pdf)$", n, re.I):
                out.append({"date": r["filingDate"], "form": r["form"], "url": sec.filing_url(cik, r["accessionNumber"], n)})
    return out[:8]


def run(tk: str, cik: Optional[str]) -> Dict[str, Any]:
    res: Dict[str, Any] = {"ticker": tk, "cik": cik}
    if not cik:
        res["status"] = "not an SEC registrant: pull the listing prospectus and MD&A from SEDAR+ (browser run on the Mac)"
        return res
    sub = sec.submissions(cik)
    rows = sub.get("_all", [])
    res["name"] = sub.get("name")
    first_periodic = min((r["filingDate"] for r in rows if r.get("form") in PERIODIC), default=None)
    first_any = min((r["filingDate"] for r in rows), default=None)
    res["first_periodic_filing"], res["first_sec_filing"] = first_periodic, first_any
    if first_periodic and first_periodic < "2018-01-01":
        res["status"] = f"listed before 2018 (first periodic report {first_periodic}): not a recent listing; gaps are a collection problem, not a listing date"
        return res
    off = pick_offer([r for r in rows if (r.get("filingDate") or "") >= "2017-01-01"])
    if off:
        url = sec.filing_url(cik, off["accessionNumber"], off.get("primaryDocument") or "")
        html = sec.get(url) or ""
        text = sec.html_text(html)
        facts, meta = ft.extract(html, url)
        for f in facts:
            f.update({"filed": off["filingDate"], "accession": off["accessionNumber"], "currency": meta["currency"]})
        cons = s6.consolidate(facts)
        qv = s6.quarterize(cons)
        filled = s6.merge(tk, qv, src="SEC prospectus", suffix="_prospectus", src_long=f"SEC {off['form']} prospectus ({off['filingDate']})") if qv else {}
        periods = sorted({k[2] for k in cons})
        res["offering"] = {"form": off["form"], "date": off["filingDate"], "url": url, "currency": meta["currency"],
                           "periods_in_tables": periods, "quarters_filled": filled,
                           "annual": {f"{fld} FY{qk[:4]}": v["value"] for (fld, m, qk), v in cons.items() if m == 12}}
        res["thesis_sections"] = {k: excerpt(text, p) for k, p in SECTIONS.items()}
        res["thesis_sections"] = {k: v for k, v in res["thesis_sections"].items() if v}
    res["presentations"] = presentations(cik, rows)
    if str(sub.get("sic")) == "6770" or any(re.search(r"acquisition corp", f.get("name", ""), re.I) for f in sub.get("formerNames", [])) or (off and off["form"].startswith(("S-4", "F-4")) and any(r.get("form") in ("424B4", "424B1") for r in rows)):
        res["spac_note"] = ("This registrant began as a SPAC (blank-check company). Quarters before the business combination may be the shell's own "
                            "figures, not the operating company's; use the operating company's history in the merger S-4/F-4 and the post-merger 10-Qs.")
    # evidenced floor: earliest quarter with revenue in the merged history, if the company has no SEC filing before it
    p = QDIR / f"{tk.replace(':', '_')}.json"
    if p.exists():
        doc = json.loads(p.read_text())
        F4 = ("revenue", "eps_diluted", "operating_cash_flow", "fcf")
        anyq = [r for r in doc.get("quarterly", []) if any(r.get(k) is not None for k in F4)]
        if anyq and anyq[0]["qkey"] > "2018Q1" and first_any and first_any >= "2018-04-01":
            q0 = anyq[0]
            basis = f"No SEC filing before {first_any}; earliest quarter on file is {q0['qkey']} (source: {q0.get('source', 'unknown')})"
            if off:
                o = res["offering"]
                annual = sorted({k.split()[-1] for k in o.get("annual", {})})
                basis += (f"; the {off['form']} filed {off['filingDate']} ({o['url']}) shows periods {', '.join(o['periods_in_tables'][:10]) or 'none parsed'}"
                          + (f", with years before the listing as annual totals only ({', '.join(annual)})" if annual else ""))
            elif first_periodic:
                basis += f"; first periodic report filed {first_periodic}"
            basis += ". Scope: SEC filings only; check any earlier foreign exchange listing."
            if res.get("spac_note"):
                basis += " " + res["spac_note"]
            doc["earliest_public_q"], doc["earliest_public_basis"] = q0["qkey"], basis
            p.write_text(json.dumps(doc, indent=1))
            res["earliest_public_q"], res["earliest_public_basis"] = q0["qkey"], basis
    write_md(tk, res)
    return res


def write_md(tk: str, r: Dict[str, Any]) -> None:
    d = ROOT / "research" / "tickers" / tk.replace(":", "_")
    d.mkdir(parents=True, exist_ok=True)
    L = [f"# {tk} — thesis sources (recent listing)", "", f"Generated by `pipeline/prospectus_finder.py`. Excerpts are from the company's own SEC filings; read the full documents before drawing a thesis.", ""]
    if r.get("status"):
        L += [r["status"], ""]
    if r.get("offering"):
        o = r["offering"]
        L += [f"**Offering document:** [{o['form']} filed {o['date']}]({o['url']}) · currency {o['currency']}",
              f"**Periods in its tables:** {', '.join(o['periods_in_tables'][:12]) or 'none found'}", ""]
    if r.get("spac_note"):
        L += [f"**Note:** {r['spac_note']}", ""]
    if r.get("earliest_public_q"):
        L += [f"**Earliest public quarter:** {r['earliest_public_q']} — {r['earliest_public_basis']}", ""]
    for k, v in (r.get("thesis_sections") or {}).items():
        L += [f"## {k.replace('_', ' ').title()}", "", v, ""]
    if r.get("presentations"):
        L += ["## Investor presentations on file", ""] + [f"- [{p['form']} {p['date']}]({p['url']})" for p in r["presentations"]] + [""]
    (d / "thesis_sources.md").write_text("\n".join(L))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*")
    a = ap.parse_args()
    tks = a.tickers
    if not tks:
        rep = json.loads((QDIR / "_coverage_2018.json").read_text())
        tks = [t["ticker"] for t in rep["tickers"] if t.get("missing")]
    cm = sec.cik_map()
    OUT.mkdir(parents=True, exist_ok=True)
    for tk in tks:
        r = run(tk, cm.get(tk.upper()))
        (OUT / f"{tk.replace(':', '_')}.json").write_text(json.dumps(r, indent=1, default=str))
        o = r.get("offering") or {}
        print(f"{tk:8} {o.get('form', '-'):7} {o.get('date', ''):10} filled {o.get('quarters_filled') or {}} floor {r.get('earliest_public_q', '-')} "
              f"sections {len(r.get('thesis_sections') or {})} decks {len(r.get('presentations') or [])} {r.get('status', '')[:60]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
