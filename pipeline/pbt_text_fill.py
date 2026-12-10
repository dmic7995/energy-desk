#!/usr/bin/env python3
"""Permian Basin Royalty Trust (CIK 319654) quarters from 10-Q / 10-K text, 2018Q1 onward (empty cells only).

The trust reports on a modified cash basis with no cash-flow statement and no XBRL tags the
history builder can use. From the "Statements of Distributable Income":
    revenue              = Royalty income
    operating_cash_flow  = Distributable income   (cash distributed to unit holders)
    fcf                  = Distributable income   (the trust has no capital spending)
Q1-Q3 come from the "Three Months Ended" columns of the 10-Qs (current-year column; the
prior-year column of the next year's 10-Q is the cross-check that makes a value [V]).
Q4 = the 10-K year minus the "Nine Months Ended" column of that year's Q3 10-Q.
Only empty cells are filled.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec_common as sec  # noqa: E402

CIK = "0000319654"
P = sec.ROOT / "data" / "briefs" / "quarterly" / "PBT.json"
MON = {"March": 1, "June": 2, "September": 3, "December": 4}
NUM = r"\$?\s*\(?([\d,]+)\s*\)?"


def num(s: str) -> float:
    return float(s.replace(",", ""))


def statement(t: str, head: str):
    """Return [(year, royalty, distributable), ...] for the two columns after `head`."""
    out = []
    for m in re.finditer(head + r" (March|June|September|December) \d+, (\d{4}) " + head + r" (?:March|June|September|December) \d+, (\d{4})", t, re.I):
        seg = t[m.end(): m.end() + 1500]
        r = re.search(r"Royalty income " + NUM + r" " + NUM, seg)
        d = re.search(r"Distributable income " + NUM + r" " + NUM, seg)
        if r and d:
            q = MON[m.group(1)]
            out.append((int(m.group(2)), q, num(r.group(1)), num(d.group(1))))
            out.append((int(m.group(3)), q, num(r.group(2)), num(d.group(2))))
            break
    return out


def main():
    doc = json.loads(P.read_text())
    sub = sec.submissions(CIK)
    q3m, nine, fy, q4_check, dist_fy = defaultdict(list), {}, {}, {}, {}
    for f in sec.forms(sub, ["10-Q", "10-K"], "2018-04-01"):
        url = sec.filing_url(CIK, f["accessionNumber"], f["primaryDocument"])
        t = sec.html_text(sec.get(url) or "")
        t = re.sub(r"\s+", " ", t)
        if f["form"] == "10-Q":
            for y, q, r, d in statement(t, "Three Months Ended"):
                q3m[f"{y}Q{q}"].append((r, d, url))
            for y, q, r, d in statement(t, "Nine Months Ended")[:1]:
                nine[y] = (r, d, url)
        else:
            # Statements of distributable income, or Item 6 Selected Financial Data (same two rows)
            for m in re.finditer(r"Years? Ended,? December 31,? ((?:\d{4} ){1,5})Royalty income " + NUM, t, re.I):
                dm = re.search(r"Distributable income " + NUM, t[m.end():m.end() + 1500])
                if dm:
                    y = int(m.group(1).split()[0])
                    fy.setdefault(y, (num(m.group(2)), num(dm.group(1)), url))
                    break
            # From 2021 the 10-K drops Item 6; MD&A states the year's totals in text.
            for m in re.finditer(r"Distributable income for (\d{4}) was \$([\d,]+)", t):
                y = int(m.group(1))
                dist_fy.setdefault(y, (num(m.group(2)), url))
                rv = re.search(r"Year Ended December 31, Royalt(?:y income|ies).{0,200}?(\d{4}) \d{4} \d{4} Total Revenue \$ ([\d,]+)", t, re.I)
                if y not in fy and rv and int(rv.group(1)) == y:
                    fy[y] = (num(rv.group(2)), num(m.group(2)), url)
            for m in re.finditer(r"Royalty income received by the Trust for the fourth quarter of (\d{4}) amounted to \$([\d,]+)", t):
                q4_check[int(m.group(1))] = num(m.group(2))
    rows = {r["qkey"]: r for r in doc["quarterly"]}
    ends = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}
    for y in range(2018, 2022):
        for q in range(1, 5):
            qk = f"{y}Q{q}"
            if qk <= "2021Q3" and qk not in rows:
                rows[qk] = {"qkey": qk, "end": f"{y}-{ends[q]}", "revenue": None}
    filled = []
    for qk, r in sorted(rows.items()):
        if qk < "2018Q1" or all(r.get(k) is not None for k in ("revenue", "operating_cash_flow", "fcf")):
            continue
        y, q = int(qk[:4]), int(qk[-1])
        if q < 4 and q3m.get(qk):
            obs = q3m[qk]
            agree = [o for o in obs if abs(o[0] - obs[0][0]) <= 0.005 * obs[0][0]]
            rv, dv, url = obs[0]
            tag = "V" if len({o[2] for o in agree}) >= 2 else "S"
            how = "10-Q three months"
        elif q == 4 and y in fy and y in nine:
            rv, dv = fy[y][0] - nine[y][0], fy[y][1] - nine[y][1]
            url, how = fy[y][2], "10-K year minus Q3 10-Q nine months"
            chk = q4_check.get(y)
            tag = "V" if chk is not None and abs(chk - rv) <= 0.005 * rv else "S"
            if chk is not None and tag == "S":
                print(f"  {qk}: derived royalty {rv:,.0f} differs from the 10-K's stated Q4 {chk:,.0f}; using the stated figure")
                rv = chk
        elif q == 4 and y in dist_fy and y in nine and y in q4_check:
            # 10-K without a royalty-total table: Q4 royalty is stated in MD&A; Q4 distributable = year minus nine months
            rv, dv = q4_check[y], dist_fy[y][0] - nine[y][1]
            url, tag, how = dist_fy[y][1], "S", "Q4 royalty stated in 10-K MD&A; distributable = 10-K year minus Q3 10-Q nine months"
        else:
            continue
        if r.get("revenue") is None:
            r["revenue"] = rv
            r["source"] = r["rev_source"] = f"SEC 10-Q text [{tag}]"
        elif abs(r["revenue"] - rv) > 0.005 * rv:
            print(f"  {qk}: stored revenue {r['revenue']:,.0f} vs 10-Q royalty income {rv:,.0f} (kept stored value)")
        for k in ("operating_cash_flow", "fcf"):
            if r.get(k) is None:
                r[k] = dv
        r["text_source"] = {"src": f"SEC 10-Q text [{tag}]", "url": url, "how": how,
                            "rows": "Royalty income; Distributable income (Statements of Distributable Income)"}
        filled.append(f"{qk} {rv / 1e6:.2f}/{dv / 1e6:.2f}M [{tag}]")
    doc["quarterly"] = [rows[k] for k in sorted(rows) if k >= "2021Q4" or rows[k].get("revenue") is not None]
    if filled:
        doc["start_q"] = doc["quarterly"][0]["qkey"]
        doc["n_quarters"] = len(doc["quarterly"])
        doc["coverage_note"] = ("2018Q1-2021Q3 from the trust's own 10-Q/10-K Statements of Distributable Income "
                                "(royalty income as revenue; distributable income as OCF and FCF); 2021Q4+ as before.")
    P.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    print(f"PBT filled {len(filled)}: " + "; ".join(filled))


if __name__ == "__main__":
    main()
