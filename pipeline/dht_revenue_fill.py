#!/usr/bin/env python3
"""DHT Holdings quarterly revenue from the reconciliation table of each earnings release (6-K EX-99).

Each release has a table headed "USD in thousands except time charter equivalent per day" with five
quarter columns and one or two full-year columns, e.g.
    Q1 2023 Q4 2022 Q3 2022 Q2 2022 Q1 2022 2022 2021 ... Shipping revenues 131,468 166,522 108,227 99,233 76,400 450,...
The generic 6-K parser mixed this table with the "USD mill." highlights table, so the stored series
had values off by 1,000x and other wrong rows. This reads only the thousands table.

  * A quarter is [V] when two or more releases print the same figure (most quarters appear in five).
  * Each year whose four quarters exist is checked against the release's full-year column (2%).
  * Replaces the stored revenue for every quarter it finds; old values go to "corrections".
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec_common as sec  # noqa: E402

CIK = "0001331284"
P = sec.ROOT / "data" / "briefs" / "quarterly" / "DHT.json"
HEAD = re.compile(r"USD in thousands[^.]{0,80}?((?:Q[1-4] \d{4} ){2,6})((?:\d{4} ){0,3})")


def num(s: str) -> float:
    s = s.replace(",", "")
    return -float(s.strip("()")) if s.startswith("(") else float(s)


def tables(t: str):
    for m in HEAD.finditer(t):
        qs = re.findall(r"Q([1-4]) (\d{4})", m.group(1))
        ys = m.group(2).split()
        seg = t[m.end(): m.end() + 600]
        r = re.search(r"Shipping revenues ((?:\(?[\d,]+\)? ?){%d})" % (len(qs) + len(ys)), seg)
        if not r:
            continue
        vals = [num(v) * 1000 for v in r.group(1).split()]
        yield [f"{y}Q{q}" for q, y in qs], ys, vals


def main():
    obs, fyobs = defaultdict(list), defaultdict(list)
    for f in sec.forms(sec.submissions(CIK), ["6-K"], "2018-04-01"):
        for d in sec.filing_docs(CIK, f["accessionNumber"]):
            n = d["name"]
            if not n.lower().endswith((".htm", ".html")) or "index" in n.lower():
                continue
            url = sec.filing_url(CIK, f["accessionNumber"], n)
            t = re.sub(r"\s+", " ", sec.html_text(sec.get(url) or ""))
            if "Shipping revenues" not in t:
                continue
            for qks, ys, vals in tables(t):
                for qk, v in zip(qks, vals):
                    obs[qk].append((v, url))
                for y, v in zip(ys, vals[len(qks):]):
                    fyobs[y].append((v, url))
                break
    doc = json.loads(P.read_text())
    rows = {r["qkey"]: r for r in doc["quarterly"]}
    chosen = {}
    for qk, lst in obs.items():
        vals = [v for v, _ in lst]
        best = max(set(vals), key=vals.count)  # the figure most releases print
        n = vals.count(best)
        chosen[qk] = (best, next(u for v, u in lst if v == best), n, len(set(vals)) > 1)
    bad_years = []
    for y, lst in fyobs.items():
        fy = max(set(v for v, _ in lst), key=[v for v, _ in lst].count)
        qs = [chosen.get(f"{y}Q{i}") for i in range(1, 5)]
        if all(qs) and abs(sum(q[0] for q in qs) - fy) > 0.02 * fy:
            bad_years.append(y)
    out, corr = [], doc.setdefault("corrections", [])
    for qk, (v, url, n, disagree) in sorted(chosen.items()):
        if qk < "2018Q1" or qk not in rows or qk[:4] in bad_years:
            continue
        r = rows[qk]
        old = r.get("revenue")
        if old is not None and abs(old - v) <= 0.0005 * v:
            continue
        if old is not None:
            corr.append({"qkey": qk, "field": "revenue", "old": old, "new": v, "on": "2026-12-10",
                         "reason": "re-read from the 'USD in thousands' reconciliation table of the 6-K release (Shipping revenues)"})
        r["revenue"] = v
        r["revenue_6k"] = {"tag": f"SEC 6-K [{'V' if n >= 2 else 'S'}]", "how": "reported 3M", "url": url,
                           "label": "Shipping revenues (USD in thousands table)",
                           **({"note": "releases differ; the figure most of them print is used"} if disagree else {})}
        out.append(f"{qk}={v / 1e6:,.1f}M{'' if n >= 2 else ' [S]'}")
    P.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    print(f"DHT revenue set for {len(out)} quarters: " + "; ".join(out))
    print("years failing the 2% check (left unchanged):", bad_years or "none")
    print("quarters found:", len(chosen), "| missing 2018Q1+:", [k for k in rows if k >= "2018Q1" and k not in chosen])


if __name__ == "__main__":
    main()
