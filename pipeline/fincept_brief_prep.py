#!/usr/bin/env python3
"""Pull corporate fundamentals, valuation ratios, peers, earnings events, SEC filings,
insider activity, and news directly from Fincept Terminal scripts for brief preparation.

Merges additively into data/briefs/data/<TK>.json (preserving all existing keys).
Usage:
    python pipeline/fincept_brief_prep.py --tickers XOM PSX VLO
    python pipeline/fincept_brief_prep.py --all-coverage
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.fincept_bridge import find_scripts_dir, run_fincept_script, to_yahoo_symbol


def load_json_safe(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def coverage_tickers() -> List[str]:
    stocks = load_json_safe(REPO_ROOT / "data" / "stocks.json", {})
    out: List[str] = []
    if isinstance(stocks, dict):
        for row in stocks.get("stocks") or []:
            if isinstance(row, dict) and row.get("ticker"):
                out.append(str(row["ticker"]).strip().upper())
    return sorted(set(out))


def collect_for_ticker(ticker: str, scripts_dir: Path, max_news: int = 8) -> Dict[str, Any]:
    tk = ticker.strip().upper()
    sym = to_yahoo_symbol(tk)
    errors: Dict[str, str] = {}

    def grab(label: str, script: str, args: List[str], timeout: int = 45) -> Any:
        res = run_fincept_script(script, args, timeout=timeout, scripts_dir=scripts_dir)
        if res["ok"]:
            return res["data"]
        errors[label] = str(res["error"])
        return None

    profile = grab("company_profile", "yfinance_data.py", ["company_profile", sym])
    ratios = grab("financial_ratios", "yfinance_data.py", ["financial_ratios", sym])
    financials = grab("financials", "yfinance_data.py", ["financials", sym])
    events = grab("events", "equity_research_data.py", ["events", sym])
    yf_news = grab("yfinance_news", "yfinance_data.py", ["news", sym])

    # Auto-suggest peers and compare multiples
    peers_suggested = grab("peers_suggest", "equity_research_data.py", ["peers_suggest", sym, "6"])
    peer_syms: List[str] = [sym]
    if isinstance(peers_suggested, dict):
        for p in peers_suggested.get("peers") or peers_suggested.get("symbols") or []:
            ps = p.get("symbol") if isinstance(p, dict) else str(p)
            if ps and ps not in peer_syms:
                peer_syms.append(ps)
    peers_table = None
    if len(peer_syms) > 1:
        peers_table = grab("peers_compare", "equity_research_data.py", ["peers_compare", ",".join(peer_syms[:7])], timeout=60)

    # Company-specific GNews via Fincept's fetch_company_news.py
    company_name = ""
    if isinstance(profile, dict):
        company_name = str(profile.get("companyName") or profile.get("company_name") or profile.get("longName") or profile.get("name") or "").strip()
    news_query = f"{company_name} {tk}".strip() if company_name else tk
    gnews_res = grab("gnews", "fetch_company_news.py", ["search", news_query, str(max_news)])

    # SEC EDGAR filings & insider trading (US tickers only)
    sec_filings = None
    insider = None
    if ":" not in tk and "." not in sym:
        sec_filings = grab("sec_filings", "sec_data.py", ["company_filings", tk], timeout=45)
        insider = grab("insider_trading", "sec_data.py", ["insider_trading", tk], timeout=45)

    # Consolidate news items cleanly
    merged_news: List[Dict[str, Any]] = []
    seen_urls = set()

    def add_news(source_tag: str, items: Any) -> None:
        if isinstance(items, dict):
            items = items.get("articles") or items.get("news") or items.get("data") or []
        if not isinstance(items, list):
            return
        for it in items:
            if not isinstance(it, dict):
                continue
            url = str(it.get("url") or it.get("link") or "").strip()
            title = str(it.get("title") or "").strip()
            if not title or (url and url in seen_urls):
                continue
            if url:
                seen_urls.add(url)
            pub = it.get("published_date") or it.get("published") or it.get("providerPublishTime") or it.get("date") or ""
            publisher = it.get("publisher")
            if isinstance(publisher, dict):
                publisher = publisher.get("title") or publisher.get("name") or ""
            merged_news.append({
                "title": title,
                "url": url,
                "published": str(pub),
                "source": str(publisher or it.get("source") or source_tag),
                "provider": source_tag,
                "summary": str(it.get("description") or it.get("summary") or "")[:400],
            })

    add_news("fincept_yfinance", yf_news)
    add_news("fincept_gnews", gnews_res)

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "ticker": tk,
        "yahoo_symbol": sym,
        "retrieved_at": now_utc,
        "provider": "FinceptTerminal",
        "profile": profile,
        "ratios": ratios,
        "financials": financials,
        "events": events,
        "peers": {
            "suggested": peers_suggested,
            "comparison": peers_table,
        },
        "sec_filings": sec_filings,
        "insider_trading": insider,
        "news": merged_news[:25],
        "errors": errors,
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Enrich energy-desk brief data JSONs from Fincept scripts.")
    p.add_argument("--tickers", nargs="+", help="One or more tickers (space or comma separated)")
    p.add_argument("--all-coverage", action="store_true", help="Run for all tickers in data/stocks.json")
    p.add_argument("--max-news", type=int, default=8, help="Max GNews articles per ticker")
    args = p.parse_args()

    sdir = find_scripts_dir()
    if not sdir:
        print("fincept_brief_prep: Fincept scripts directory not found; skipping gracefully.", file=sys.stderr)
        return 0

    tickers: List[str] = []
    if args.tickers:
        for chunk in args.tickers:
            for tk in chunk.split(","):
                if tk.strip():
                    tickers.append(tk.strip().upper())
    elif args.all_coverage:
        tickers = coverage_tickers()
    else:
        p.error("Provide --tickers <TK ...> or --all-coverage")

    out_dir = REPO_ROOT / "data" / "briefs" / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    written: List[str] = []

    total = len(tickers)
    for idx, tk in enumerate(tickers, 1):
        filled = int(20 * idx / max(1, total))
        bar = "█" * filled + "░" * (20 - filled)
        print(f"[{bar}] {idx}/{total} Collecting {tk} via {sdir} ...", flush=True)
        fincept_block = collect_for_ticker(tk, sdir, max_news=args.max_news)
        safe_tk = tk.replace(":", "_")
        out_path = out_dir / f"{safe_tk}.json"
        existing = load_json_safe(out_path, {})
        if not isinstance(existing, dict):
            existing = {"legacy_data": existing}
        existing.setdefault("ticker", tk)
        existing["fincept"] = fincept_block
        existing["fincept_updated_at"] = fincept_block["retrieved_at"]
        out_path.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(str(out_path.relative_to(REPO_ROOT)))
        ok_parts = [k for k in ("profile", "ratios", "financials", "events", "sec_filings", "news") if fincept_block.get(k)]
        print(f"  -> {out_path.name}: populated={ok_parts} news={len(fincept_block['news'])} errors={list(fincept_block['errors'].keys())}")

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    ready_dir = REPO_ROOT / "data" / "_ready" / "fincept-brief-prep"
    ready_dir.mkdir(parents=True, exist_ok=True)
    (ready_dir / f"{today}.json").write_text(
        json.dumps(
            {
                "stage": "fincept-brief-prep",
                "date": today,
                "tz": "America/New_York",
                "produced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "produced_by": "fincept_bridge",
                "files": written,
                "rows": {"tickers": len(written)},
                "unreachable": [],
                "notes": f"Fincept scripts from {sdir}",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
