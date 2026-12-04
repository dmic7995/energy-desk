#!/usr/bin/env python3
"""Pull corporate fundamentals snapshot, company news, and optional EIA petroleum data
from Fincept Terminal scripts to enrich Tabula Mercatuum, energy-desk, and Breve Matutinum.

Purely additive — writes:
  - data/fincept/corporate_snapshot.json
  - data/news/fincept_news.json
  - data/fincept/eia_petroleum.json (when EIA_API_KEY is configured)
  - data/_ready/fincept-sync/<YYYY-MM-DD>.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.export_breve import DEFAULT_DESK_STOCKS
from pipeline.fincept_bridge import find_scripts_dir, run_fincept_script, to_yahoo_symbol


def load_json_safe(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def resolve_tickers(limit: int = 0) -> List[Tuple[str, str]]:
    by_tk: Dict[str, str] = {tk: name for tk, name, _ in DEFAULT_DESK_STOCKS}
    stocks = load_json_safe(REPO_ROOT / "data" / "stocks.json", {})
    if isinstance(stocks, dict):
        for row in stocks.get("stocks") or []:
            if isinstance(row, dict) and row.get("ticker"):
                tk = str(row["ticker"]).strip().upper()
                by_tk[tk] = str(row.get("name") or by_tk.get(tk) or tk)
    pairs = sorted(by_tk.items())
    return pairs[:limit] if limit > 0 else pairs


def fetch_ticker_bundle(tk: str, name: str, sdir: Path, include_events: bool) -> Tuple[str, Dict[str, Any], List[Dict[str, Any]]]:
    sym = to_yahoo_symbol(tk)
    ratios_res = run_fincept_script("yfinance_data.py", ["financial_ratios", sym], timeout=35, scripts_dir=sdir)
    news_res = run_fincept_script("yfinance_data.py", ["news", sym], timeout=30, scripts_dir=sdir)
    events_data = None
    if include_events:
        ev_res = run_fincept_script("equity_research_data.py", ["events", sym], timeout=35, scripts_dir=sdir)
        if ev_res["ok"]:
            events_data = ev_res["data"]

    ratios = ratios_res["data"] if ratios_res["ok"] and isinstance(ratios_res["data"], dict) else {}
    snap = {
        "ticker": tk,
        "name": name,
        "yahoo_symbol": sym,
        "pe_trailing": ratios.get("peRatio") or ratios.get("pe_ratio") or ratios.get("trailingPE"),
        "pe_forward": ratios.get("forwardPE") or ratios.get("forward_pe"),
        "pb": ratios.get("priceToBook") or ratios.get("price_to_book"),
        "ev_ebitda": ratios.get("enterpriseToEbitda") or ratios.get("ev_to_ebitda"),
        "dividend_yield": ratios.get("dividendYield") or ratios.get("dividend_yield"),
        "market_cap": ratios.get("marketCap") or ratios.get("market_cap"),
        "roe": ratios.get("returnOnEquity") or ratios.get("roe"),
        "debt_to_equity": ratios.get("debtToEquity") or ratios.get("debt_to_equity"),
        "profit_margin": ratios.get("profitMargin") or ratios.get("profit_margin"),
        "operating_margin": ratios.get("operatingMargin") or ratios.get("operating_margin"),
        "fcf_per_share": ratios.get("freeCashFlowPerShare"),
        "revenue_growth": ratios.get("revenueGrowth"),
        "next_earnings": (events_data or {}).get("next_earnings_date") if isinstance(events_data, dict) else None,
        "raw_ratios_ok": ratios_res["ok"],
    }

    news_items: List[Dict[str, Any]] = []
    raw_news = news_res["data"] if news_res["ok"] else None
    if isinstance(raw_news, dict):
        raw_news = raw_news.get("news") or raw_news.get("articles") or raw_news.get("data") or []
    if isinstance(raw_news, list):
        for it in raw_news[:6]:
            if not isinstance(it, dict):
                continue
            title = str(it.get("title") or "").strip()
            url = str(it.get("link") or it.get("url") or "").strip()
            if not title:
                continue
            news_items.append({
                "ticker": tk,
                "tickers": [tk],
                "title": title,
                "url": url,
                "source": str(it.get("publisher") or it.get("source") or "Yahoo Finance"),
                "published": str(it.get("published_date") or it.get("providerPublishTime") or it.get("date") or ""),
                "summary": str(it.get("summary") or it.get("description") or "")[:360],
                "provider": "fincept_yfinance",
            })

    return tk, snap, news_items


def fetch_sector_gnews(sdir: Path, max_per_query: int = 8) -> List[Dict[str, Any]]:
    queries = [
        ("energy", "crude oil WTI Brent OPEC refining"),
        ("natgas", "natural gas LNG Henry Hub pipeline"),
    ]
    out: List[Dict[str, Any]] = []
    for tag, q in queries:
        res = run_fincept_script("fetch_company_news.py", ["search", q, str(max_per_query)], timeout=30, scripts_dir=sdir)
        data = res["data"] if res["ok"] else None
        articles = data.get("articles") if isinstance(data, dict) else (data if isinstance(data, list) else [])
        for it in articles or []:
            if not isinstance(it, dict) or not it.get("title"):
                continue
            pub = it.get("publisher")
            if isinstance(pub, dict):
                pub = pub.get("title") or pub.get("name") or ""
            out.append({
                "ticker": None,
                "tickers": [],
                "topic": tag,
                "title": str(it.get("title", "")).strip(),
                "url": str(it.get("url") or it.get("link") or "").strip(),
                "source": str(pub or "GNews"),
                "published": str(it.get("published_date") or it.get("published") or ""),
                "summary": str(it.get("description") or "")[:360],
                "provider": "fincept_gnews",
            })
    return out


def fetch_eia_if_configured(sdir: Path) -> Dict[str, Any] | None:
    if not os.environ.get("EIA_API_KEY", "").strip():
        return None
    end = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    start = (datetime.now(timezone.utc) - timedelta(days=90)).strftime("%Y-%m-%d")
    crude = run_fincept_script("eia_petroleum_data.py", ["crude_stocks", "1", start, end], timeout=35, scripts_dir=sdir)
    refinery = run_fincept_script("eia_petroleum_data.py", ["refinery", "1", start, end], timeout=35, scripts_dir=sdir)
    return {
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "crude_stocks": crude["data"] if crude["ok"] else {"error": crude["error"]},
        "refinery_runs": refinery["data"] if refinery["ok"] else {"error": refinery["error"]},
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Sync Fincept corporate info & news into energy-desk and Tabula.")
    p.add_argument("--limit", type=int, default=0, help="Limit number of tickers (for quick tests)")
    p.add_argument("--workers", type=int, default=4, help="Parallel worker count")
    p.add_argument("--with-events", action="store_true", help="Also fetch next earnings dates via equity_research_data.py")
    args = p.parse_args()

    sdir = find_scripts_dir()
    if not sdir:
        print("fincept_tabula_sync: Fincept scripts directory not found; skipping gracefully.", file=sys.stderr)
        return 0

    pairs = resolve_tickers(limit=args.limit)
    snapshots: Dict[str, Dict[str, Any]] = {}
    all_news: List[Dict[str, Any]] = []

    total = len(pairs)
    done = 0
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = [pool.submit(fetch_ticker_bundle, tk, name, sdir, args.with_events) for tk, name in pairs]
        for fut in as_completed(futs):
            tk, snap, news_items = fut.result()
            snapshots[tk] = snap
            all_news.extend(news_items)
            done += 1
            filled = int(20 * done / max(1, total))
            bar = "█" * filled + "░" * (20 - filled)
            print(f"[{bar}] {done:2d}/{total} {tk:<7s} ratios={'OK' if snap['raw_ratios_ok'] else '--'} news={len(news_items)}", flush=True)

    all_news.extend(fetch_sector_gnews(sdir))

    # Deduplicate news by URL/title while keeping newest first
    deduped: List[Dict[str, Any]] = []
    seen = set()
    for it in sorted(all_news, key=lambda r: r.get("published", ""), reverse=True):
        key = it.get("url") or it.get("title")
        if key and key not in seen:
            seen.add(key)
            deduped.append(it)

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")

    (REPO_ROOT / "data" / "fincept").mkdir(parents=True, exist_ok=True)
    (REPO_ROOT / "data" / "news").mkdir(parents=True, exist_ok=True)

    snap_path = REPO_ROOT / "data" / "fincept" / "corporate_snapshot.json"
    snap_path.write_text(
        json.dumps(
            {
                "generated_at": now_utc,
                "date": today,
                "provider": "FinceptTerminal",
                "count": len(snapshots),
                "stocks": dict(sorted(snapshots.items())),
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    news_path = REPO_ROOT / "data" / "news" / "fincept_news.json"
    news_path.write_text(
        json.dumps(
            {
                "generated_at": now_utc,
                "date": today,
                "provider": "FinceptTerminal",
                "count": len(deduped),
                "items": deduped[:150],
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    written = ["data/fincept/corporate_snapshot.json", "data/news/fincept_news.json"]
    eia = fetch_eia_if_configured(sdir)
    if eia is not None:
        eia_path = REPO_ROOT / "data" / "fincept" / "eia_petroleum.json"
        eia_path.write_text(json.dumps(eia, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append("data/fincept/eia_petroleum.json")

    ready_dir = REPO_ROOT / "data" / "_ready" / "fincept-sync"
    ready_dir.mkdir(parents=True, exist_ok=True)
    (ready_dir / f"{today}.json").write_text(
        json.dumps(
            {
                "stage": "fincept-sync",
                "date": today,
                "tz": "America/New_York",
                "produced_at": now_utc,
                "produced_by": "fincept_bridge",
                "files": written,
                "rows": {"snapshots": len(snapshots), "news": len(deduped)},
                "unreachable": [],
                "notes": f"Fincept scripts from {sdir}",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"fincept_tabula_sync: {len(snapshots)} corporate snapshots, {len(deduped)} news items -> {written}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
