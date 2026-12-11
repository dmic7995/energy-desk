#!/usr/bin/env python3
"""Fill missing quarters from each filing's own XBRL instance (inline or XML).

SEC company-facts drops two kinds of facts the history builder needs:
  * facts that carry a dimension (MPLX tags EPS per common unit with
    LimitedPartnersCommonUnitsMember), and
  * company-extension elements (PSX reports one cash-flow line,
    psx:CapitalExpendituresAndInvestments).
RULES below says, per ticker and field, which element to read and which dimension member
(if any) to accept. Flows are un-accumulated from year-to-date facts as in xbrl_gap_fill.py;
EPS only from ~3-month facts. Only empty cells are filled; each carries <field>_xbrl with the
filing URL. A quarter is [V] when two filings (own quarter + next year's comparative) agree
within 0.5 %, otherwise [S].
Usage: python pipeline/xbrl_instance_fill.py MPLX PSX
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec_common as sec  # noqa: E402
from quarterly_history_2018 import _date_to_qkey  # noqa: E402

QDIR = sec.ROOT / "data" / "briefs" / "quarterly"
# ticker -> field -> (elements in priority order, member regex or None for undimensioned, note)
RULES = {
    "MPLX": {"eps_diluted": (["us-gaap:NetIncomeLossNetOfTaxPerOutstandingLimitedPartnershipUnitDiluted",
                              "us-gaap:NetIncomeLossPerOutstandingLimitedPartnershipUnitDilutedNetOfTax",
                              "us-gaap:NetIncomeLossPerOutstandingLimitedPartnershipUnitBasicAndDilutedNetOfTax"],
                             r"CommonUnits", "per limited-partner common unit (dimension member)")},
    "VLO": {"capex": (["us-gaap:PaymentsToAcquirePropertyPlantAndEquipment"], ("sum", "ConsolidatedEntitiesAxis"),
                      "sum of the cash-flow lines 'Capital expenditures (excluding VIEs)' and 'Capital expenditures of VIEs'")},
    "NC": {"capex": (["nacco:PaymentsToAcquirePropertyPlantAndEquipmentAndMineralRights"], None,
                     "the company's line 'Expenditures for property, plant and equipment and acquisition of mineral interests'")},
    "PSX": {"capex": (["psx:CapitalExpendituresAndInvestments"], None,
                      "the company's single cash-flow line 'Capital expenditures and investments' (includes investments in affiliates)")},
}


def instance_doc(cik: str, f: dict) -> str | None:
    docs = [d["name"] for d in sec.filing_docs(cik, f["accessionNumber"])]
    xml = [d for d in docs if d.endswith(".xml") and not re.search(r"_(cal|def|lab|pre)\.xml$|FilingSummary", d)]
    if xml:
        return sec.get(sec.filing_url(cik, f["accessionNumber"], xml[0]))
    return sec.get(sec.filing_url(cik, f["accessionNumber"], f["primaryDocument"]))


def parse(h: str, elements: list, member: str | None):
    ctx = {}
    for m in re.finditer(r'<xbrli:context id="([^"]+)">(.*?)</xbrli:context>|<context id="([^"]+)">(.*?)</context>', h, re.S):
        cid, body = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        mems = re.findall(r"explicitMember[^>]*>\s*([^<\s]+)", body)
        axes = re.findall(r'dimension="([^"]+)"', body)
        s = re.search(r"startDate>([^<]+)", body)
        e = re.search(r"endDate>([^<]+)", body)
        if not (s and e):
            continue
        if member is None and mems:
            continue
        if isinstance(member, tuple):
            if not (len(axes) == 1 and member[1] in axes[0]):
                continue
        elif member is not None and not (len(mems) == 1 and re.search(member, mems[0])):
            continue
        ctx[cid] = (s.group(1).strip(), e.group(1).strip())
    out = []
    for el in elements:
        pat_x = r"<%s\b([^>]*)>([^<]*)</%s>" % (re.escape(el), re.escape(el))
        for m in re.finditer(pat_x, h):
            c = re.search(r'contextRef="([^"]+)"', m.group(1))
            if c and c.group(1) in ctx and re.fullmatch(r"-?[\d.]+", m.group(2).strip()):
                out.append((el, *ctx[c.group(1)], float(m.group(2))))
        for m in re.finditer(r'<ix:nonFraction([^>]*name="%s"[^>]*)>(.*?)</ix:nonFraction>' % re.escape(el), h, re.S):
            a = m.group(1)
            c = re.search(r'contextRef="([^"]+)"', a)
            txt = re.sub(r"<[^>]+>", "", m.group(2)).replace(",", "").strip()
            if c and c.group(1) in ctx and re.fullmatch(r"-?[\d.]+", txt):
                sc = int((re.search(r'scale="(-?\d+)"', a) or [0, "0"])[1])
                out.append((el, *ctx[c.group(1)], float(txt) * 10 ** sc * (-1 if 'sign="-"' in a else 1)))
        if out:
            break
    if isinstance(member, tuple) and out:  # sum the members of one axis per period
        agg = defaultdict(float)
        for el, s_, e_, v in out:
            agg[(el, s_, e_)] += v
        out = [(el, s_, e_, v) for (el, s_, e_), v in agg.items()]
    return out


def days(s, e):
    return (date.fromisoformat(e) - date.fromisoformat(s)).days


def run(tk: str, replace=()):
    """replace: quarters whose stored value is replaced (old value kept under "corrections")."""
    p = QDIR / f"{tk}.json"
    doc = json.loads(p.read_text())
    rows = {r["qkey"]: r for r in doc["quarterly"]}
    rep = json.loads((QDIR / "_coverage_2018.json").read_text())
    miss = next((t["missing"] for t in rep["tickers"] if t["ticker"] == tk), {})
    ciks = doc.get("ciks") or [sec.cik_map().get(tk)]
    report = []
    for field, (elements, member, note) in RULES[tk].items():
        want = sorted(set(miss.get("fcf" if field == "capex" else field, [])))
        want = [q for q in want if q in rows and rows[q].get(field) is None]
        want = sorted(set(want) | {q for q in replace if q in rows})
        if not want:
            continue
        lo, hi = want[0][:4] + "-01-01", str(int(want[-1][:4]) + 2) + "-03-31"
        obs = defaultdict(list)  # (start,end) -> [(val, el, url)]
        for cik in ciks:
            for f in sec.forms(sec.submissions(cik), ["10-Q", "10-K"], lo):
                if f["filingDate"] > hi:
                    continue
                h = instance_doc(cik, f)
                if not h:
                    continue
                url = sec.filing_url(cik, f["accessionNumber"], f["primaryDocument"])
                for el, s, e, v in parse(h, elements, member):
                    obs[(s, e)].append((v, el, url))
        q3 = {}
        ytd = defaultdict(list)
        for (s, e), lst in obs.items():
            qk = _date_to_qkey(e)
            n = len({u for v, _, u in lst if abs(v - lst[0][0]) <= 0.005 * max(abs(lst[0][0]), 1e-9)})
            rec = (lst[0][0], lst[0][1], lst[0][2], n)
            if 80 <= days(s, e) <= 100:
                q3[qk] = rec
            elif days(s, e) > 100:
                ytd[qk].append((s, e, rec))
        for qk in want:
            got, how = q3.get(qk), "reported 3M"
            if got is None and field != "eps_diluted":
                for s, e, rec in ytd.get(qk, []):
                    prior = [(s2, e2, r2) for (s2, e2), _ in obs.items() for r2 in [q3.get(_date_to_qkey(e2)) or None]
                             if s2 == s and 60 < days(e2, e) < 110]
                    for s2, e2, _ in prior:
                        pv = obs[(s2, e2)][0][0]
                        got = (rec[0] - pv, rec[1], rec[2], 1)
                        how = f"{round(days(s, e) / 30.4)}M minus {round(days(s2, e2) / 30.4)}M"
                        break
                    if got:
                        break
            if got is None:
                report.append(f"skip {field} {qk}: not in instances")
                continue
            v, el, url, n = got
            r = rows[qk]
            new = abs(v) if field == "capex" else v
            if r.get(field) is not None:
                if abs(r[field] - new) <= 0.005 * max(abs(new), 1e-9):
                    continue
                doc.setdefault("corrections", []).append({"qkey": qk, "field": field, "old": r[field], "new": new,
                                                          "reason": f"replaced from filing instances ({note})", "on": "2026-12-10"})
                if field == "capex" and r.get("operating_cash_flow") is not None:
                    r["fcf"] = None  # recomputed below from the corrected capex
            r[field] = new
            r[field + "_xbrl"] = {"tag": el, "url": url, "how": how, "note": note,
                                  "src": f"SEC XBRL instance [{'V' if n >= 2 else 'S'}]"}
            if field == "capex" and r.get("fcf") is None and r.get("operating_cash_flow") is not None:
                r["fcf"] = r["operating_cash_flow"] - abs(v)
                r["fcf_xbrl"] = {"how": "OCF - capex", "note": note}
            report.append(f"{field} {qk}={v:,.2f} [{'V' if n >= 2 else 'S'}] {how}")
    p.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="+")
    ap.add_argument("--replace", default="", help="comma-separated quarters to re-read and replace, e.g. 2019Q1,2019Q2")
    a = ap.parse_args()
    for tk in a.tickers:
        rep = run(tk, [q for q in a.replace.split(",") if q])
        print(tk, len([x for x in rep if not x.startswith("skip")]), "filled")
        for x in rep:
            print("  ", x)
