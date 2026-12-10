#!/usr/bin/env python3
"""Extract concrete 2024, 2025, and 2026 operational project milestones from SEC EDGAR
filings (latest 10-K / 20-F, latest 10-Q / 6-K, recent 8-Ks) + Fincept news so brief
introductory sections contain rich, filing-backed project details (acquisitions,
divestitures, field/basin developments, vessel deliveries, capex programs, contracts,
and balance-sheet actions) just like Daniel Michael's Seeking Alpha articles.

Outputs:
    data/briefs/projects/<SAFE_TK>.json
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
SEC_HEADERS = {
    "User-Agent": os.environ.get("SEC_USER_AGENT", "").strip() or "energy-desk research (set SEC_USER_AGENT)",
    "Accept-Encoding": "gzip, deflate",
}

PROJECT_KW_RE = re.compile(
    r"\b(acquir\w+|acquisition|divest\w+|merger|joint venture|expand\w+|expansion|project|develop\w+|"
    r"complet\w+|commenc\w+|online|start-?up|deliver\w+|newbuild|vessel|fleet|tanker|refiner\w+|"
    r"well(?:s)?|drilling|rig(?:s)?|basin|field|offshore|pipeline|terminal|facility|train|capacity|"
    r"boe/d|mbbl|bpd|mmcf|bcfe|mtpa|contract\w+|agreement|charter|credit facility|notes due|"
    r"redeem\w+|refinanc\w+|capital expenditure|capex|turnaround|throughput|production)\b",
    re.I,
)
BOILERPLATE_RE = re.compile(
    r"(forward-looking statement|safe harbor|risk factors|item 1a|table of contents|"
    r"pursuant to the requirements|signatures|internal control|sarbanes|xbrl|cik|"
    r"form 10-k|form 10-q|united states securities and exchange commission|"
    r"accounting standards update|asc \d+|fasb|critical accounting)",
    re.I,
)


def _strip_html(raw: str) -> str:
    txt = re.sub(r"<(script|style|ix:header)[^>]*>.*?</\1>", " ", raw, flags=re.I | re.S)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = html.unescape(txt)
    txt = re.sub(r"\s+", " ", txt)
    return txt.strip()


def _extract_sentences(text: str, max_chars: int = 650000) -> List[str]:
    text = text[:max_chars]
    # Split on sentence boundaries carefully
    raw_sents = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text)
    out: List[str] = []
    for s in raw_sents:
        s = s.strip()
        if len(s) < 60 or len(s) > 520:
            continue
        if BOILERPLATE_RE.search(s):
            continue
        if not PROJECT_KW_RE.search(s):
            continue
        # Require at least one concrete detail (a year, dollar figure, unit, or percentage)
        if not re.search(r"(\$|202[3-7]|%|million|billion|boe|bbl|mcf|mtpa|vessel|rig|well|field|basin|facility|train|refiner|acre|barrel)", s, re.I):
            continue
        out.append(s)
    return out


def _score_sentence(s: str, target_year: str) -> int:
    score = 0
    if target_year in s:
        score += 5
    if "$" in s or "million" in s.lower() or "billion" in s.lower():
        score += 3
    if re.search(r"\b(acquir\w+|divest\w+|merger|completed|commenced|delivered|newbuild|online|production|boe/d|mbbl|mtpa|well|field|refiner|fleet|pipeline|contract)\b", s, re.I):
        score += 3
    if re.search(r"\b(first quarter|second quarter|third quarter|fourth quarter|q[1-4]\s*202[4-6]|in 202[4-6]|during 202[4-6])\b", s, re.I):
        score += 2
    return score


def _filing_url(cik: str, fl: Dict[str, Any]) -> Optional[str]:
    u = fl.get("filing_url") or fl.get("url") or fl.get("filingUrl") or fl.get("document_url")
    if u and str(u).startswith("http"):
        return str(u)
    acc = str(fl.get("accessionNumber") or "").replace("-", "")
    doc = str(fl.get("primaryDocument") or "")
    cik_int = str(int(cik)) if str(cik).isdigit() else str(cik).lstrip("0")
    if cik_int and acc and doc:
        return f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc}/{doc}"
    return None


def extract_project_context(ticker: str, fincept_doc: Optional[Dict[str, Any]] = None, force: bool = False) -> Dict[str, Any]:
    tk_u = ticker.strip().upper()
    safe_tk = tk_u.replace(":", "_")
    proj_dir = REPO_ROOT / "data" / "briefs" / "projects"
    proj_dir.mkdir(parents=True, exist_ok=True)
    out_path = proj_dir / f"{safe_tk}.json"
    if not force and out_path.exists() and out_path.stat().st_size > 200:
        try:
            return json.loads(out_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    if fincept_doc is None:
        dp = REPO_ROOT / "data" / "briefs" / "data" / f"{safe_tk}.json"
        if not dp.exists():
            return {"ticker": tk_u, "by_year": {"2026": [], "2025": [], "2024": []}, "filings_read": []}
        fincept_doc = json.loads(dp.read_text(encoding="utf-8"))

    fin = fincept_doc.get("fincept") if isinstance(fincept_doc.get("fincept"), dict) else {}
    raw_sf = fin.get("sec_filings")
    if isinstance(raw_sf, dict):
        sec_filings = raw_sf.get("data") or raw_sf.get("filings") or []
    elif isinstance(raw_sf, list):
        sec_filings = raw_sf
    else:
        sec_filings = []
    sec_xbrl = fin.get("sec_xbrl") if isinstance(fin.get("sec_xbrl"), dict) else {}
    cik = str(sec_xbrl.get("cik") or "")
    raw_news = fin.get("news")
    ticker_news = (raw_news.get("data") if isinstance(raw_news, dict) else raw_news) or []

    # Select high-value filings: up to 2 Form 10-Ks/20-Fs (covers 2025 & 2024 projects), 2 latest 10-Qs/6-Ks, and up to 4 recent 8-Ks
    picked: List[Dict[str, Any]] = []
    seen_forms = {"10-K": 0, "10-Q": 0, "8-K": 0}
    for fl in sec_filings:
        if not isinstance(fl, dict):
            continue
        form = str(fl.get("form") or "").upper()
        if form in ("10-K", "20-F") and seen_forms["10-K"] < 2:
            picked.append(fl)
            seen_forms["10-K"] += 1
        elif form in ("10-Q", "6-K") and seen_forms["10-Q"] < 2:
            picked.append(fl)
            seen_forms["10-Q"] += 1
        elif form == "8-K" and seen_forms["8-K"] < 4:
            picked.append(fl)
            seen_forms["8-K"] += 1
        if len(picked) >= 8:
            break

    by_year: Dict[str, List[Dict[str, Any]]] = {"2026": [], "2025": [], "2024": []}
    filings_read: List[str] = []
    seen_norm = set()

    for fl in picked:
        url = _filing_url(cik, fl)
        if not url:
            continue
        form = str(fl.get("form") or "")
        fdate = str(fl.get("filingDate") or "")[:10]
        rdate = str(fl.get("reportDate") or fdate)[:10]
        try:
            resp = requests.get(url, headers=SEC_HEADERS, timeout=18)
            if resp.status_code != 200 or not resp.text:
                continue
            filings_read.append(f"Form {form} ({fdate}, period {rdate})")
            plain = _strip_html(resp.text)
            sents = _extract_sentences(plain)
            for s in sents:
                norm = re.sub(r"\W+", "", s.lower())[:90]
                if norm in seen_norm:
                    continue
                for yr in ("2026", "2025", "2024"):
                    if yr in s or (yr == rdate[:4] and not re.search(r"202[0-6]", s)):
                        sc = _score_sentence(s, yr)
                        if sc >= 6:
                            seen_norm.add(norm)
                            by_year[yr].append({
                                "score": sc,
                                "source": f"SEC {form} ({fdate})",
                                "text": s,
                            })
                            break
            time.sleep(0.15)  # Polite SEC rate limiting
        except Exception:
            continue

    # Also fold in Fincept ticker news items for 2026/2025 operational headlines
    for n in ticker_news[:20]:
        if not isinstance(n, dict):
            continue
        title = str(n.get("title") or "").strip()
        summ = str(n.get("summary") or "").strip()
        pub = str(n.get("published") or "")
        blob = f"{title}. {summ}".strip(". ") if summ else title
        if not blob or len(blob) < 25:
            continue
        yr = "2026" if "2026" in pub else ("2025" if "2025" in pub else ("2024" if "2024" in pub else "2026"))
        if yr in by_year:
            norm = re.sub(r"\W+", "", blob.lower())[:90]
            if norm not in seen_norm:
                seen_norm.add(norm)
                by_year[yr].append({
                    "score": 5 if PROJECT_KW_RE.search(blob) else 3,
                    "source": f"News ({n.get('source') or 'Fincept'}, {pub[:10]})",
                    "text": blob[:380],
                })

    # Rank and keep top 6 distinct high-signal operational facts per year
    trimmed: Dict[str, List[Dict[str, str]]] = {}
    for yr in ("2026", "2025", "2024"):
        ranked = sorted(by_year[yr], key=lambda x: (-x["score"], -len(x["text"])))
        picked_yr: List[Dict[str, str]] = []
        picked_toks: List[set] = []
        for item in ranked:
            toks = set(re.findall(r"[a-z]{4,}", item["text"].lower()))
            if toks and any(len(toks & prev) / max(1, min(len(toks), len(prev))) > 0.58 for prev in picked_toks):
                continue
            picked_yr.append({"source": item["source"], "text": item["text"]})
            picked_toks.append(toks)
            if len(picked_yr) >= 8:
                break
        trimmed[yr] = picked_yr

    doc = {
        "ticker": tk_u,
        "cik": cik,
        "filings_read": filings_read,
        "by_year": trimmed,
    }
    out_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return doc


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract 2024-2026 operational project context from SEC EDGAR filings.")
    ap.add_argument("--tickers", nargs="+", help="One or more tickers")
    ap.add_argument("--all", action="store_true", help="Run for all tickers in data/briefs/data/")
    ap.add_argument("--force", action="store_true", help="Re-fetch even if cached")
    args = ap.parse_args()

    data_dir = REPO_ROOT / "data" / "briefs" / "data"
    tickers: List[str] = []
    if args.tickers:
        for chunk in args.tickers:
            for tk in chunk.split(","):
                if tk.strip():
                    tickers.append(tk.strip().upper())
    elif args.all:
        tickers = sorted(fp.stem.replace("_", ":").upper() for fp in data_dir.glob("*.json"))
    else:
        ap.error("Provide --tickers <TK ...> or --all")

    for tk in tickers:
        doc = extract_project_context(tk, force=args.force)
        counts = {yr: len(doc["by_year"][yr]) for yr in ("2026", "2025", "2024")}
        print(f"  {tk:8s}: filings={len(doc['filings_read'])} projects={counts}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
