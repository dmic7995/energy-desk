#!/usr/bin/env python3
"""Flag mergers, acquisitions, renames and delistings for every ticker.

Evidence comes only from filings and the desk's own news log:
  - SEC former names (renames, reincorporations, holding-company reorganisations)
  - Rule 425 communications: their cover names who is filing and the "Subject Company"
  - merger proxies / registrations: DEFM14A, PREM14A, S-4, F-4, DEFM14C
  - tender offers: SC TO-T (third-party bid), SC 14D9 (target's response)
  - completed deals: 8-K Item 2.01 (the filer completed an acquisition or disposal)
  - deregistration / delisting: Form 15-12B/15-12G/15F-12B, Form 25 / 25-NSE
  - data/news/developments.json and data/news/feed.json headlines mentioning a deal
  - the coverage tracker's status ("Deal closed") where present

Output: data/briefs/corp_actions/<TK>.json and a table in data/briefs/corp_actions/README.md.
A headline line is written only from evidence found; nothing is inferred beyond it.

Usage: python pipeline/corporate_actions.py [TICKERS...]   (default: every ticker with a history file)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec_common as sec  # noqa: E402

ROOT = sec.ROOT
OUT = ROOT / "data" / "briefs" / "corp_actions"
SINCE = "2023-06-01"  # "recent" = roughly the last 3.5 years
DEAL_FORMS = {"425", "DEFM14A", "PREM14A", "DEFM14C", "PREM14C", "S-4", "S-4/A", "F-4", "F-4/A",
              "SC TO-T", "SC TO-T/A", "SC 14D9", "SC 14D9/A", "SC TO-I", "SC 13E3"}
EXIT_FORMS = {"15-12B", "15-12G", "15-15D", "15F-12B", "15F-12G", "25", "25-NSE"}
DEAL_WORDS = re.compile(r"\b(acquir\w*|acquisition|merg\w*|combination|takeover|tender offer|buyout|to be bought|agreed to buy|all-stock|all-cash|amalgamation|plan of arrangement)\b", re.I)


def subject_of_425(cik: str, acc: str, doc: str) -> Dict[str, str]:
    html = sec.get(sec.filing_url(cik, acc, doc)) or ""
    t = sec.html_text(html[:60000])
    out = {}
    m = re.search(r"Filed by:?\s*(.{3,120}?)\s+(Pursuant|Subject|Commission|Securities)", t, re.I)
    if m: out["filed_by"] = m.group(1).strip(" ,.")
    m = re.search(r"Subject Compan(?:y|ies):?\s*(.{3,120}?)\s*(\(|Commission|File No|SEC File|Date:|$)", t, re.I)
    if m: out["subject_company"] = m.group(1).strip(" ,.")
    return out


def news_mentions(tk: str) -> List[Dict[str, Any]]:
    hits = []
    for rel in ("data/news/developments.json", "data/news/feed.json"):
        p = ROOT / rel
        if not p.exists():
            continue
        try:
            rows = json.loads(p.read_text())
        except Exception:
            continue
        rows = rows.get("rows", rows) if isinstance(rows, dict) else rows
        for r in rows if isinstance(rows, list) else []:
            tks = r.get("tickers") or ([r.get("ticker")] if r.get("ticker") else [])
            txt = " ".join(str(r.get(k) or "") for k in ("headline", "text", "context", "summary"))
            if tk in tks and DEAL_WORDS.search(txt):
                hits.append({"date": r.get("date") or str(r.get("ts", ""))[:10], "headline": (r.get("headline") or r.get("text") or "")[:200],
                             "source": r.get("source") or r.get("handle"), "url": r.get("url")})
    return sorted(hits, key=lambda h: h["date"] or "", reverse=True)[:6]


def coverage_status(tk: str) -> str | None:
    p = ROOT / "data" / "coverage" / "coverage.json"
    if not p.exists():
        return None
    try:
        rows = json.loads(p.read_text())
    except Exception:
        return None
    rows = rows.get("rows", rows) if isinstance(rows, dict) else rows
    for r in rows if isinstance(rows, list) else []:
        if r.get("ticker") == tk:
            return " · ".join(str(r[k]) for k in ("status", "action") if r.get(k)) or None
    return None


def check(tk: str, cik: str | None) -> Dict[str, Any]:
    res: Dict[str, Any] = {"ticker": tk, "cik": cik, "events": [], "former_names": [], "news": news_mentions(tk),
                           "coverage_status": coverage_status(tk)}
    if cik:
        sub = sec.submissions(cik)
        res["name"] = sub.get("name")
        res["former_names"] = [{"name": f.get("name"), "from": (f.get("from") or "")[:10], "to": (f.get("to") or "")[:10]}
                               for f in sub.get("formerNames", [])]
        latest_periodic = max((r["filingDate"] for r in sub.get("_all", []) if r.get("form") in ("10-Q", "10-K", "20-F", "40-F", "6-K")), default=None)
        res["latest_periodic_filing"] = latest_periodic
        seen425 = 0
        for r in sub.get("_all", []):
            f, d = r.get("form"), r.get("filingDate") or ""
            if d < SINCE:
                continue
            ev = None
            if f in DEAL_FORMS:
                ev = {"date": d, "form": f, "url": sec.filing_url(cik, r["accessionNumber"], r.get("primaryDocument") or "")}
                if f == "425" and seen425 < 3:
                    seen425 += 1
                    ev.update(subject_of_425(cik, r["accessionNumber"], r.get("primaryDocument") or ""))
            elif f in EXIT_FORMS:
                ev = {"date": d, "form": f, "url": sec.filing_url(cik, r["accessionNumber"], r.get("primaryDocument") or ""), "note": "deregistration/delisting"}
            elif f in ("8-K", "8-K/A") and "2.01" in str(r.get("items") or ""):
                ev = {"date": d, "form": f, "items": r.get("items"), "url": sec.filing_url(cik, r["accessionNumber"], r.get("primaryDocument") or ""),
                      "note": "Item 2.01: completed acquisition or disposition of assets (filer is the party that completed it)"}
            if ev:
                res["events"].append(ev)
    res["headline"] = summarise(res)
    return res


def summarise(r: Dict[str, Any]) -> str:
    parts = []
    exits = [e for e in r["events"] if e["form"] in EXIT_FORMS]
    tender = [e for e in r["events"] if e["form"].startswith("SC 14D9")]
    f425 = [e for e in r["events"] if e["form"] == "425" and e.get("subject_company")]
    prox = [e for e in r["events"] if e["form"] in ("DEFM14A", "PREM14A", "S-4", "F-4", "DEFM14C")]
    done = [e for e in r["events"] if e["form"].startswith("8-K")]
    lp = r.get("latest_periodic_filing") or ""
    company_exit = [e for e in exits if lp <= e["date"]]
    class_exit = [e for e in exits if lp > e["date"]]
    if company_exit:
        parts.append(f"Stopped reporting: {company_exit[0]['form']} filed {company_exit[0]['date']} and no periodic report since")
    elif class_exit:
        parts.append(f"A security class was delisted or deregistered ({class_exit[0]['form']}, {class_exit[0]['date']}) but the company still files reports (often notes or an exchange move)")
    if tender:
        parts.append(f"Target of a tender offer (SC 14D9 filed {tender[-1]['date']})")
    if f425:
        e = f425[0]
        me = re.sub(r"[^a-z]", "", (r.get("name") or "").lower())[:10]
        subj = re.sub(r"&#\d+;|^[:\s]+", "", e["subject_company"]).strip()
        filer = re.sub(r"\s*\((commission|sec) file.*$", "", e.get("filed_by", "?"), flags=re.I).strip()
        subj_me = me and me in re.sub(r"[^a-z]", "", subj.lower())
        filer_me = me and me in re.sub(r"[^a-z]", "", filer.lower())
        if subj_me and not filer_me:
            parts.append(f"TARGET: {filer} has filed deal communications naming this company as the subject (latest {e['date']})")
        elif filer_me and not subj_me:
            parts.append(f"ACQUIRER: this company filed deal communications naming {subj} as the subject (latest {e['date']})")
        else:
            parts.append(f"Deal communications on its own transaction (latest {e['date']}; Rule 425 filed by {filer})")
    if prox and not f425:
        parts.append(f"Merger proxy/registration on file ({prox[0]['form']}, {prox[0]['date']})")
    if done:
        parts.append(f"Completed an acquisition or disposal (8-K Item 2.01, latest {done[0]['date']})")
    recent_rename = [f for f in r["former_names"] if (f.get("to") or "") >= SINCE]
    if recent_rename:
        parts.append(f"Renamed: formerly {recent_rename[0]['name']} (until {recent_rename[0]['to']})")
    if r.get("coverage_status") and re.search(r"deal|merg|acqui", r["coverage_status"], re.I):
        parts.append(f"Tracker: {r['coverage_status']}")
    if r["news"]:
        n = r["news"][0]
        parts.append(f"News {n['date']}: {n['headline'][:120]} ({n.get('source') or 'desk log'})")
    if r.get("latest_periodic_filing") and r["latest_periodic_filing"] < "2026-06-01":
        parts.append(f"No periodic filing since {r['latest_periodic_filing']}")
    return "; ".join(parts) or "No merger, acquisition, rename or delisting found since " + SINCE


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*")
    a = ap.parse_args()
    tks = a.tickers or sorted(json.loads(p.read_text())["ticker"] for p in (ROOT / "data/briefs/quarterly").glob("*.json") if not p.name.startswith("_"))
    cm = sec.cik_map()
    OUT.mkdir(parents=True, exist_ok=True)
    lines = ["# Corporate actions (mergers, acquisitions, renames, delistings)", "",
             f"Generated by `pipeline/corporate_actions.py` from SEC filings since {SINCE} and the desk news log. "
             "Each line is only what the evidence shows; open the JSON for links.", "",
             "| Ticker | Company | Finding |", "|---|---|---|"]
    for tk in tks:
        r = check(tk, cm.get(tk.upper()))
        (OUT / f"{tk.replace(':', '_')}.json").write_text(json.dumps(r, indent=1))
        lines.append(f"| {tk} | {r.get('name') or ''} | {r['headline'].replace('|', '/')} |")
        print(f"{tk:8} {r['headline'][:150]}")
    (OUT / "README.md").write_text("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
