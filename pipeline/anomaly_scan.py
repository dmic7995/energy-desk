#!/usr/bin/env python3
"""Flag quarters whose revenue or EPS (nominal and inflation-adjusted) sit far off the ticker's own trend.

For each quarter the reference is the median of up to four quarters before and four after it
(the quarter itself excluded). A quarter is flagged when:
  revenue  : the value is <= 0 while the reference is positive, or it is more than 3x or less
             than 1/3 of the reference ("scale_1000" when the ratio is within 5% of 1,000x or 1/1,000x);
  EPS      : |EPS| above $100 a share in one quarter ("implausible_eps"), or the distance from the reference is more than 6 robust deviations (MAD of the series)
             and more than $1.00 / unit.
Adjusted values use the ticker's recorded deflator (data/briefs/deflators/<TK>.json; CPI otherwise),
rebased so the latest quarter is 1.0. A flag on the adjusted series alone points at the deflator.

Writes data/briefs/anomalies/_scan.json (all flags). Explanations and corrections live in
data/briefs/anomalies/<TK>.json, written by hand from filings; this script never edits data.
"""
from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from deflator_fit import monthly, quarterly  # noqa: E402

Q = ROOT / "data" / "briefs" / "quarterly"
OUT = ROOT / "data" / "briefs" / "anomalies"
MACRO = json.loads((ROOT / "data" / "fincept" / "macro_deflators.json").read_text())["series"]


def deflator_for(tk: str):
    p = ROOT / "data" / "briefs" / "deflators" / f"{tk.replace(':', '_')}.json"
    comps = {"CPIAUCSL": 1.0}
    if p.exists():
        d = json.loads(p.read_text())
        c = d.get("components")
        if isinstance(c, list) and c:
            comps = {x["series"]: float(x.get("weight", 1.0)) for x in c}
        elif isinstance(c, dict) and c:
            comps = {k: float(v) for k, v in c.items()}
        elif d.get("series_id") in MACRO:
            comps = {d["series_id"]: 1.0}
    qs = {s: quarterly(monthly(MACRO[s])) for s in comps if s in MACRO}
    keys = sorted(set.intersection(*[set(v) for v in qs.values()])) if qs else []
    idx = {k: sum(w * qs[s][k] for s, w in comps.items() if s in qs) for k in keys}
    last = idx[keys[-1]] if keys else None
    return {k: v / last for k, v in idx.items()} if last else {}


def ref(vals, i):
    win = [v for j, v in enumerate(vals) if j != i and abs(j - i) <= 4 and v is not None]
    return statistics.median(win) if len(win) >= 3 else None


def scan(tk: str, rows):
    idx = deflator_for(tk)
    flags = []
    for basis in ("nominal", "adjusted"):
        for field in ("revenue", "eps_diluted"):
            vals = []
            for r in rows:
                v = r.get(field)
                if basis == "adjusted" and v is not None:
                    f = idx.get(r["qkey"])
                    v = v / f if f else None
                vals.append(v)
            good = [v for v in vals if v is not None]
            if len(good) < 6:
                good = good or [0.0]
                short = True
            else:
                short = False
            mad = statistics.median([abs(v - statistics.median(good)) for v in good]) or 1e-9
            for i, v in enumerate(vals):
                m = ref(vals, i)
                if v is None:
                    continue
                if field == "eps_diluted" and abs(v) > 100:  # no desk company earns or loses $100 per share in a quarter
                    flags.append({"ticker": tk, "qkey": rows[i]["qkey"], "field": field, "basis": basis, "kind": "implausible_eps",
                                  "value": v, "reference_median": m, "ratio": None,
                                  "source": rows[i].get(f"{field}_xbrl") or rows[i].get("source")})
                    continue
                if m is None or short:
                    continue
                kind = None
                if field == "revenue" and m > 0:
                    ratio = v / m
                    if v <= 0:
                        kind = "nonpositive"
                    elif ratio > 3 or ratio < 1 / 3:
                        kind = "scale_1000" if min(abs(ratio / 1000 - 1), abs(ratio * 1000 - 1)) < 0.05 else ("spike" if ratio > 1 else "drop")
                elif field == "eps_diluted" and abs(v - m) > max(6 * 1.4826 * mad, 1.0):
                    kind = "eps_outlier"
                if kind:
                    flags.append({"ticker": tk, "qkey": rows[i]["qkey"], "field": field, "basis": basis, "kind": kind,
                                  "value": vals[i], "reference_median": m,
                                  "ratio": (v / m) if m else None, "source": rows[i].get(f"{field}_6k") or rows[i].get(f"{field}_xbrl")
                                  or rows[i].get("text_source") or rows[i].get("source")})
    return flags


def main():
    allf = []
    for p in sorted(Q.glob("*.json")):
        if p.name.startswith("_"):
            continue
        d = json.loads(p.read_text())
        rows = sorted([r for r in d.get("quarterly", []) if r.get("qkey", "") >= "2018Q1"], key=lambda r: r["qkey"])
        allf += scan(d.get("ticker") or p.stem, rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "_scan.json").write_text(json.dumps({"rule": __doc__.split("\n\n")[1], "flags": allf}, indent=2, ensure_ascii=False) + "\n")
    by = {}
    for f in allf:
        if f["basis"] == "nominal":
            by.setdefault(f["ticker"], []).append(f"{f['qkey']} {f['field'][:3]} {f['kind']}")
    adj_only = {(f["ticker"], f["qkey"], f["field"]) for f in allf if f["basis"] == "adjusted"} - \
               {(f["ticker"], f["qkey"], f["field"]) for f in allf if f["basis"] == "nominal"}
    print(f"{len(allf)} flags ({sum(f['basis'] == 'nominal' for f in allf)} nominal) across {len(by)} tickers; adjusted-only: {sorted(adj_only)}")
    for tk, xs in sorted(by.items()):
        print(f"  {tk}: {'; '.join(xs)}")


if __name__ == "__main__":
    main()
