#!/usr/bin/env python3
"""APA quarterly revenue from the inline-XBRL instance of each 10-Q / 10-K.

APA Corporation (CIK 1841666, holding company since 2021-03-01) tags its income-statement
revenue lines with company-extension elements or dimensions, so SEC company-facts has no
usable undimensioned total from 2021 on (it reports 0 for 2021Q1-Q2). This reads each filing's
own instance and takes the undimensioned 3-month fact, in this order:
    us-gaap:Revenues  ->  apa:RevenuesAndOther
A quarter is tagged "SEC 10-Q XBRL instance [V]" when two filings (the quarter's own 10-Q and
the next year's comparative column) agree within 0.5 %, otherwise "[S]". Q4 comes from the
10-K full year minus the three 10-Q quarters of that year (tagged "Q4-derived").
Existing values are replaced only when they are missing or exactly zero; each replacement is
logged in the file's "corrections" list.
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

# Apache Corporation (CIK 6769) keeps filing as a subsidiary with its own, smaller numbers,
# so only the APA Corporation parent is read.
CIKS = ["0001841666"]
ORDER = ["us-gaap:Revenues", "apa:RevenuesAndOther"]
P = sec.ROOT / "data" / "briefs" / "quarterly" / "APA.json"


def contexts(h: str):
    out = {}
    for m in re.finditer(r'<xbrli:context id="([^"]+)">(.*?)</xbrli:context>', h, re.S):
        body = m.group(2)
        if "explicitMember" in body or "typedMember" in body:
            continue
        s = re.search(r"<xbrli:startDate>([^<]+)", body)
        e = re.search(r"<xbrli:endDate>([^<]+)", body)
        if s and e:
            out[m.group(1)] = (s.group(1), e.group(1))
    return out


def facts(h: str, ctx):
    got = defaultdict(dict)
    for m in re.finditer(r"<ix:nonFraction([^>]*)>(.*?)</ix:nonFraction>", h, re.S):
        a = m.group(1)
        name = re.search(r'name="([^"]+)"', a).group(1)
        if name not in ORDER:
            continue
        c = re.search(r'contextRef="([^"]+)"', a).group(1)
        if c not in ctx:
            continue
        txt = re.sub(r"<[^>]+>", "", m.group(2)).replace(",", "").strip()
        if not re.fullmatch(r"-?\d+(\.\d+)?", txt or "x"):
            continue
        scale = int((re.search(r'scale="(-?\d+)"', a) or [0, "0"])[1])
        v = float(txt) * 10 ** scale * (-1 if 'sign="-"' in a else 1)
        got[ctx[c]][name] = v
    return got


def main():
    doc = json.loads(P.read_text())
    seen = defaultdict(list)  # (start,end) -> [(value, tag, url, form)]
    for cik in CIKS:
        sub = sec.submissions(cik)
        for f in sec.forms(sub, ["10-Q", "10-K"], "2021-04-01"):
            url = sec.filing_url(cik, f["accessionNumber"], f["primaryDocument"])
            h = sec.get(url)
            if not h:
                continue
            for per, vals in facts(h, contexts(h)).items():
                for tag in ORDER:
                    if tag in vals:
                        seen[per].append((vals[tag], tag, url, f["form"]))
                        break
    q3, ytd = {}, {}
    for (s, e), obs in seen.items():
        days = (date.fromisoformat(e) - date.fromisoformat(s)).days
        qk = _date_to_qkey(e)
        tags = {t for _, t, _, _ in obs}
        if len(tags) > 1:  # do not mix definitions inside one period
            obs = [o for o in obs if o[1] == ORDER[0]] or obs
        v0 = obs[0][0]
        agree = [o for o in obs if abs(o[0] - v0) <= 0.005 * max(abs(v0), 1)]
        rec = {"value": v0, "tag": obs[0][1], "url": obs[0][2], "n": len({o[2] for o in agree})}
        if 80 <= days <= 100:
            q3[qk] = rec
        elif 350 <= days <= 380:
            ytd[qk] = rec
    rows = {r["qkey"]: r for r in doc["quarterly"]}
    corrections = doc.setdefault("corrections", [])
    filled = []
    for qk, r in sorted(rows.items()):
        if qk < "2021Q1" or (r.get("revenue") not in (None, 0, 0.0)):
            continue
        rec, how = q3.get(qk), "reported 3M"
        if rec is None and qk.endswith("Q4") and qk in ytd:
            y = qk[:4]
            parts = [q3.get(f"{y}Q{i}") for i in (1, 2, 3)]
            if all(parts) and len({p["tag"] for p in parts} | {ytd[qk]["tag"]}) == 1:
                rec = dict(ytd[qk], value=ytd[qk]["value"] - sum(p["value"] for p in parts), n=1)
                how = "Q4-derived (10-K FY minus 10-Q Q1-Q3)"
        if rec is None:
            continue
        if r.get("revenue") == 0:
            corrections.append({"qkey": qk, "field": "revenue", "old": 0, "reason": "company-facts reported 0 for a dimension-only tag"})
        r["revenue"] = rec["value"]
        r["revenue_xbrl"] = {"tag": rec["tag"], "url": rec["url"], "how": how,
                             "src": f"SEC 10-Q XBRL instance [{'V' if rec['n'] >= 2 else 'S'}]"}
        filled.append(f"{qk}={rec['value'] / 1e6:,.0f}M {rec['tag'].split(':')[1]} [{'V' if rec['n'] >= 2 else 'S'}]")
    doc["revenue_basis_note"] = ("2021Q1+ revenue from each filing's XBRL instance (undimensioned us-gaap:Revenues, else "
                                 "apa:RevenuesAndOther). Earlier quarters come from company-facts and may use the "
                                 "contract-revenue tag; compare definitions before reading a trend across 2021.")
    P.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    print(f"APA filled {len(filled)}: " + "; ".join(filled))


if __name__ == "__main__":
    main()
