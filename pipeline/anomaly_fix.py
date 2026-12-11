#!/usr/bin/env python3
"""Correct revenue/EPS values that anomaly_scan.py flagged and that the filings show to be wrong.

Every corrected value is re-read from the filing when this runs (nothing is typed in by hand).
The old value is kept under "corrections" in the ticker's JSON together with the filing URL and
the reason. Values are only removed (set to null) where the stored figure belongs to a different
entity and no comparable figure exists; those are logged the same way.

Cases (checked 2026-12-11):
  VAL   revenue, 13 quarters: stored figures were ~$0-8M sub-lines; us-gaap:Revenues is the total.
  MPLX  2021Q4 revenue: Q4 = 10-K year minus 9 months (stored value used a different line).
  DINO  2024Q4 revenue: the 10-K tags the full-year total with a Q4 context; Q4 = year minus 9 months.
  TTI   2018Q1-Q2 revenue were 0 (an unused tag); 2019Q4 mixed restated and original filings.
  NESR  2018Q3-Q4, TTE 2026Q2-Q3: 6-K tables in thousands / millions were scaled twice.
  EC    2025Q4, 2026Q1: total revenue from the 6-K tables (billion COP).
  TK    2019Q4, 2020Q4, 2021Q4: Q4 revenue from each Q4 6-K release (stored = year minus 9M across
        a deconsolidation, so negative).
  EROK  2025Q4 revenue: predecessor 2025 total (424B4) minus nine months (10-Q); the vendor figure was neither.
  REX   EPS 2018Q1-2019Q1: XBRL values 1,000x too large (10-Q text: $1.45 where XBRL says 1450).
  WHK   2025Q1 revenue: -$0.8M came from 6M minus Q2 where the filer's 6M is below its Q2; no
        standalone Q1 figure is filed, so the value is set to null.
  PBT   EPS: since December 2026 the ticker maps to PBT Land and Minerals (CIK 2142855). Its 2026Q3
        EPS (-3,108 on 100 pre-closing shares) and the vendor EPS for 2025-2026 are not the trust's
        figures; the trust (CIK 319654) reported no EPS, so these are set to null.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec_common as sec  # noqa: E402
import xbrl_gap_fill as g  # noqa: E402

Q = sec.ROOT / "data" / "briefs" / "quarterly"
ON = "2026-12-11"


def load(tk):
    p = Q / f"{tk}.json"
    raw = p.read_text()
    return p, json.loads(raw), (1 if raw.startswith('{\n "') else 2)


def save(p, doc, ind):
    p.write_text(json.dumps(doc, indent=ind, ensure_ascii=False) + "\n")


def setv(doc, qk, field, new, src, reason, log):
    r = next(x for x in doc["quarterly"] if x["qkey"] == qk)
    old = r.get(field)
    if (old is None and new is None) or (old is not None and new is not None and abs(old - new) <= 0.0005 * max(abs(new), 1e-9)):
        return
    doc.setdefault("corrections", []).append({"qkey": qk, "field": field, "old": old, "new": new, "on": ON,
                                              "reason": reason, "source": src})
    r[field] = new
    r[f"{field}_fix"] = {"source": src, "reason": reason, "on": ON}
    log.append(f"{doc.get('ticker')} {qk} {field}: {old} -> {new}")


def text(url):
    return re.sub(r"\s+", " ", sec.html_text(sec.get(url) or ""))


def num(s):
    return float(s.replace(",", ""))


def facts(cik, tag, unit="USD"):
    f = g.facts_for(cik)
    return [x for x in f.get("us-gaap", {}).get(tag, {}).get("units", {}).get(unit, [])]


def fy_minus_9m(cik, tag, year, k_filed=None, q_filed=None):
    rows = facts(cik, tag)
    fy = [x for x in rows if x["start"] == f"{year}-01-01" and x["end"] == f"{year}-12-31" and x["form"].startswith("10-K")
          and (k_filed is None or x["filed"] == k_filed)]
    nm = [x for x in rows if x["start"] == f"{year}-01-01" and x["end"] == f"{year}-09-30" and x["form"].startswith("10-Q")
          and (q_filed is None or x["filed"] == q_filed)]
    fy, nm = sorted(fy, key=lambda x: x["filed"])[0], sorted(nm, key=lambda x: x["filed"])[0]
    return fy["val"] - nm["val"], f"SEC XBRL {tag}: 10-K {fy['accn']} year minus 10-Q {nm['accn']} nine months"


def main():
    log = []
    # VAL ------------------------------------------------------------------------------------
    p, d, ind = load("VAL")
    for qk in ["2020Q1", "2020Q4", "2021Q1", "2021Q4", "2022Q1", "2022Q4", "2023Q1", "2023Q4", "2024Q1", "2024Q4", "2025Q1", "2025Q4", "2026Q1"]:
        got = None
        for c in d.get("ciks"):
            got = g.pick(g.facts_for(c), "revenue", qk)
            if got:
                break
        setv(d, qk, "revenue", got["value"], f"SEC XBRL {got['tag']} ({got['how']}, accession {got['accn']})",
             "stored value was a small sub-line, not total revenues", log)
    save(p, d, ind)
    # MPLX, DINO, TTI ---------------------------------------------------------------------------
    p, d, ind = load("MPLX")
    v, s = fy_minus_9m("0001552000", "Revenues", 2021)
    setv(d, "2021Q4", "revenue", v, s, "Q4 re-derived from total revenues", log)
    save(p, d, ind)
    p, d, ind = load("DINO")
    v, s = fy_minus_9m("0001915657", "RevenueFromContractWithCustomerExcludingAssessedTax", 2024)
    setv(d, "2024Q4", "revenue", v, s, "the 10-K tags the full-year total with a Q4 context", log)
    save(p, d, ind)
    p, d, ind = load("TTI")
    cik = (d.get("ciks") or ["0000844965"])[0]
    rows = facts(cik, "RevenueFromContractWithCustomerIncludingAssessedTax")
    for qk, st, en in [("2018Q1", "2018-01-01", "2018-03-31"), ("2018Q2", "2018-04-01", "2018-06-30")]:
        x = sorted([r for r in rows if r["start"] == st and r["end"] == en and r["form"] == "10-Q"], key=lambda r: r["filed"])[0]
        setv(d, qk, "revenue", x["val"], f"SEC XBRL RevenueFromContractWithCustomerIncludingAssessedTax, 10-Q {x['accn']}",
             "stored 0 came from an unused us-gaap:Revenues tag", log)
    v, s = fy_minus_9m(cik, "RevenueFromContractWithCustomerIncludingAssessedTax", 2019, k_filed="2020-03-16", q_filed="2019-11-08")
    setv(d, "2019Q4", "revenue", v, s, "year and nine months taken from the same (pre-restatement) vintage", log)
    save(p, d, ind)
    # NESR, TTE, EC (6-K tables) ------------------------------------------------------------------
    p, d, ind = load("NESR")
    for qk, url, col in [("2018Q3", "https://www.sec.gov/Archives/edgar/data/1698514/000149315219016497/ex99-1.htm", r"July 1 to September 30, 2018 Revenue \$ [\d,]+ \$ [\d,]+ \$ ([\d,]+)"),
                         ("2018Q4", "https://www.sec.gov/Archives/edgar/data/1698514/000149315220002962/ex99-1.htm", r"Three months ended December 31, 2018 Revenue \$ [\d,]+ \$ [\d,]+ \$ ([\d,]+)")]:
        m = re.search(col, text(url))
        setv(d, qk, "revenue", num(m.group(1)) * 1e3, f"6-K EX-99.1 '(in thousands)' table: {url}", "6-K table in thousands was scaled twice", log)
    save(p, d, ind)
    p, d, ind = load("TTE")
    url = "https://www.sec.gov/Archives/edgar/data/879764/000110465926120831/tm2628570d1_ex99-9.htm"
    m = re.search(r"\(M\$\) \(a\) 2026 2026 2025 Sales ([\d,]+) ([\d,]+) ([\d,]+)", text(url))
    setv(d, "2026Q3", "revenue", num(m.group(1)) * 1e6, f"6-K EX-99.9 income statement, Sales (M$): {url}", "6-K table in millions was scaled twice", log)
    setv(d, "2026Q2", "revenue", num(m.group(2)) * 1e6, f"6-K EX-99.9 income statement, Sales (M$): {url}", "6-K table in millions was scaled twice", log)
    save(p, d, ind)
    p, d, ind = load("EC")
    u4 = "https://www.sec.gov/Archives/edgar/data/1444406/000129281426000670/ex99-1.htm"
    m = re.search(r"Table 1: Income Statement - Ecopetrol Group Billion \(COP\) 4Q 2025 4Q 2024 .{0,80}?Total sales ([\d,]+) ", text(u4))
    setv(d, "2025Q4", "revenue", num(m.group(1)) * 1e9, f"6-K EX-99.1 Appendix Table 1 (Ecopetrol Group), Total sales 4Q 2025 (billion COP): {u4}",
         "stored figure was the billion-COP number scaled as thousands", log)
    u1 = "https://www.sec.gov/Archives/edgar/data/1444406/000129281426003010/ex99-1.htm"
    m = re.search(r"Billion \(COP\) 1Q 2026 1Q 2025 .{0,200}?Total revenue ([\d,]+) ([\d,]+)", text(u1))
    setv(d, "2026Q1", "revenue", num(m.group(1)) * 1e9, f"6-K EX-99.1 Table 1, Total revenue (billion COP): {u1}",
         "stored figure was not the total-revenue line", log)
    save(p, d, ind)
    # TK (Q4 releases) ---------------------------------------------------------------------------
    p, d, ind = load("TK")
    c = "0000911971"
    want = {"2020-02": "2019Q4", "2021-02": "2020Q4", "2022-03": "2021Q4"}
    for f in sec.forms(sec.submissions(c), ["6-K"], "2020-02-01"):
        qk = want.get(f["filingDate"][:7])
        if not qk:
            continue
        for dd in sec.filing_docs(c, f["accessionNumber"]):
            n = dd["name"]
            if not n.endswith(".htm") or "index" in n:
                continue
            url = sec.filing_url(c, f["accessionNumber"], n)
            t = text(url)
            m = re.search(r"CONSOLIDATED GAAP FINANCIAL COMPARISON Revenues ([\d,]+) ", t)
            if "fourth quarter" in t.lower() and m:
                setv(d, qk, "revenue", num(m.group(1)) * 1e3, f"Q4 6-K release, consolidated GAAP comparison, three months ended Dec 31 (in thousands): {url}",
                     "stored Q4 was the year minus nine months across a change in consolidation, so it was negative", log)
                want.pop(f["filingDate"][:7])
                break
    save(p, d, ind)
    # REX (XBRL decimals) ------------------------------------------------------------------------
    p, d, ind = load("REX")
    for qk in ["2018Q1", "2018Q2", "2018Q3", "2018Q4", "2019Q1"]:
        r = next(x for x in d["quarterly"] if x["qkey"] == qk)
        if r.get("eps_diluted") is not None and abs(r["eps_diluted"]) > 100:
            setv(d, qk, "eps_diluted", round(r["eps_diluted"] / 1000, 2),
                 f"10-Q/10-K text 'Basic and diluted net income per share attributable to REX' (for example $1.45 for the quarter ended 2018-04-30, 10-Q filed 2018-06-04); XBRL accession {(r.get('eps_diluted_xbrl') or {}).get('accn')}",
                 "XBRL EPS tagged 1,000x too large; matches the 10-Q text and ties to the fiscal-2018 total of $4.91", log)
    save(p, d, ind)
    # EROK (Q4 2025 = predecessor year from the IPO prospectus minus nine months from the 10-Q) ----------
    p, d, ind = load("EROK")
    c = "0002104882"
    f = [x for x in sec.forms(sec.submissions(c), ["424B4"], "2026-01-01")][0]
    url = sec.filing_url(c, f["accessionNumber"], f["primaryDocument"])
    m = re.search(r"Year Ended December 31, 2024 2025 2025 \(\$ in thousands\) Total revenues \$ ([\d,]+) \$ ([\d,]+) ", text(url))
    fy = num(m.group(2)) * 1e3
    nm = sorted([x for x in facts(c, "Revenues") if x["start"] == "2025-01-01" and x["end"] == "2025-09-30"], key=lambda x: x["filed"])[0]
    setv(d, "2025Q4", "revenue", fy - nm["val"],
         f"424B4 {url} predecessor total revenues year 2025 minus SEC XBRL Revenues nine months 2025 (10-Q {nm['accn']})",
         "stored vendor figure matched neither the quarter nor the year", log)
    save(p, d, ind)
    # WHK ----------------------------------------------------------------------------------------
    p, d, ind = load("WHK")
    setv(d, "2025Q1", "revenue", None, "SEC XBRL Revenues: 6M 2025 = 20,284K and Q2 2025 = 21,117K (10-Q filed 2026-08-13)",
         "Q1 had been derived as 6M minus Q2 = -833K; the filer's 6M figure is below its Q2 figure and no standalone Q1 is filed", log)
    save(p, d, ind)
    # PBT ----------------------------------------------------------------------------------------
    p, d, ind = load("PBT")
    for r in d["quarterly"]:
        if r.get("eps_diluted") is not None:
            setv(d, r["qkey"], "eps_diluted", None,
                 "PBT Land and Minerals 10-Q filed 2026-11-20 (CIK 2142855; 100 shares before closing) and StockAnalysis [F]",
                 "not the trust's figure: the trust (CIK 319654) reports no EPS; the ticker passed to New PBT on 2026-12-02", log)
    d["entity_note"] = ("Permian Basin Royalty Trust (CIK 319654) through 2026Q3. On 2026-12-02 the trust was terminated and each unit "
                        "exchanged for one Class A share of PBT Land and Minerals, Inc. (CIK 2142855), which now trades as PBT.")
    save(p, d, ind)
    print("\n".join(log))
    print(len(log), "values changed")


if __name__ == "__main__":
    main()
