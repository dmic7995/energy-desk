#!/usr/bin/env python3
"""Pull comprehensive corporate, valuation, forensic quality, SEC XBRL, QuantStats,
peer comparison, historical bars, macro deflators, and news directly from Fincept
Terminal scripts for Mensura × Seeking Alpha stock brief preparation.

Merges additively into data/briefs/data/<TK>.json (preserving all existing keys).
Usage:
    .venv/bin/python pipeline/fincept_brief_prep.py --tickers XOM PSX VLO RRC
    .venv/bin/python pipeline/fincept_brief_prep.py --all-coverage
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.fincept_bridge import find_scripts_dir, run_fincept_script, to_yahoo_symbol
from pipeline.fincept_macro import get_macro_deflators
from pipeline.fincept_valuation import classify_subsector, date_to_qkey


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


def _extract_sec_xbrl_quarterly(cik: str, scripts_dir: Path) -> Dict[str, Any]:
    """Pull compact standalone quarterly Revenue & Diluted EPS from Fincept sec_xbrl_data.py."""
    res = run_fincept_script("sec_xbrl_data.py", ["facts", str(cik)], timeout=45, scripts_dir=scripts_dir)
    if not res["ok"] or not isinstance(res["data"], dict):
        return {"ok": False, "error": res.get("error"), "cik": cik, "quarterly": []}

    facts = (res["data"].get("facts") or {}).get("us-gaap") or {}
    rev_tags = [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
        "OilAndGasRevenue",
        "RegulatedAndUnregulatedOperatingRevenue",
    ]
    eps_tags = ["EarningsPerShareDiluted", "EarningsPerShareBasic"]

    def parse_q_series(tags: List[str], unit_key: str) -> Dict[str, Dict[str, Any]]:
        by_q: Dict[str, Dict[str, Any]] = {}
        for tag in tags:
            node = facts.get(tag)
            if not isinstance(node, dict):
                continue
            entries = (node.get("units") or {}).get(unit_key) or []
            for e in entries:
                if not isinstance(e, dict):
                    continue
                form = str(e.get("form") or "").upper()
                if form not in ("10-Q", "10-K", "10-Q/A", "10-K/A"):
                    continue
                start_s, end_s = str(e.get("start") or ""), str(e.get("end") or "")
                if len(start_s) < 10 or len(end_s) < 10:
                    continue
                try:
                    d0 = datetime.strptime(start_s[:10], "%Y-%m-%d")
                    d1 = datetime.strptime(end_s[:10], "%Y-%m-%d")
                    days = (d1 - d0).days
                except ValueError:
                    continue
                # Standalone single quarter is 75-105 days
                if not (75 <= days <= 105):
                    continue
                qk = date_to_qkey(end_s[:10])
                if not qk:
                    continue
                filed = str(e.get("filed") or "")
                val = e.get("val")
                if val is None:
                    continue
                prev = by_q.get(qk)
                # Prefer latest filed value for each quarter
                if prev is None or filed >= prev["filed"]:
                    by_q[qk] = {
                        "qkey": qk,
                        "end": end_s[:10],
                        "filed": filed,
                        "form": form,
                        "tag": tag,
                        "val": float(val),
                        "accn": str(e.get("accn") or ""),
                    }
            if len(by_q) >= 12:
                break
        return by_q

    rev_q = parse_q_series(rev_tags, "USD")
    eps_q = parse_q_series(eps_tags, "USD/shares")
    all_qkeys = sorted(set(rev_q.keys()) | set(eps_q.keys()))[-20:]
    rows = []
    for qk in all_qkeys:
        rq = rev_q.get(qk)
        eq = eps_q.get(qk)
        rows.append({
            "qkey": qk,
            "end": (rq or eq)["end"],
            "filed": (rq or eq)["filed"],
            "form": (rq or eq)["form"],
            "revenue": rq["val"] if rq else None,
            "eps_diluted": eq["val"] if eq else None,
            "rev_tag": rq["tag"] if rq else None,
            "eps_tag": eq["tag"] if eq else None,
        })
    return {
        "ok": True,
        "cik": str(cik).zfill(10),
        "entity_name": res["data"].get("entityName"),
        "quarterly": rows,
    }


def _ensure_bars_csv(sym: str, dest_name: str, scripts_dir: Path, period: str = "5y") -> Optional[int]:
    """Ensure a daily OHLCV CSV exists in data/bars/<dest_name>.csv using Fincept yfinance_data.py."""
    bars_dir = REPO_ROOT / "data" / "bars"
    bars_dir.mkdir(parents=True, exist_ok=True)
    out_csv = bars_dir / f"{dest_name}.csv"
    # Refresh only if missing or older than 20 hours (keep existing Tabula bars fresh)
    if out_csv.exists():
        age_h = (datetime.now().timestamp() - out_csv.stat().st_mtime) / 3600.0
        if age_h < 20 and out_csv.stat().st_size > 2000:
            return None
    res = run_fincept_script("yfinance_data.py", ["historical_period", sym, period, "1d"], timeout=40, scripts_dir=scripts_dir)
    if not res["ok"] or not isinstance(res["data"], list) or len(res["data"]) < 20:
        return None
    rows = []
    for pt in res["data"]:
        if not isinstance(pt, dict):
            continue
        ts = pt.get("timestamp") or pt.get("date")
        if isinstance(ts, (int, float)):
            dstr = datetime.fromtimestamp(float(ts), tz=timezone.utc).strftime("%Y-%m-%d")
        else:
            dstr = str(ts or "")[:10]
        c = pt.get("close")
        if not dstr or c is None:
            continue
        rows.append({
            "date": dstr,
            "open": pt.get("open", c),
            "high": pt.get("high", c),
            "low": pt.get("low", c),
            "close": c,
            "volume": pt.get("volume", 0) or 0,
        })
    if len(rows) < 20:
        return None
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["date", "open", "high", "low", "close", "volume"])
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def _run_fincept_analytics(tk: str, profile: Dict[str, Any], financials: Dict[str, Any], scripts_dir: Path) -> Dict[str, Any]:
    """Feed Fincept yfinance financials directly into Fincept Analytics/financial_analysis_cli.py."""
    if not isinstance(financials, dict) or not financials.get("income_statement"):
        return {}
    payload = {
        "company": {
            "ticker": tk,
            "name": (profile or {}).get("companyName") or tk,
            "sector": (profile or {}).get("sector") or "Energy",
            "industry": (profile or {}).get("industry") or "Energy",
            "country": (profile or {}).get("country") or "United States",
            "currency": (profile or {}).get("currency") or "USD",
            "reporting_standard": "US_GAAP",
        },
        "financials": financials,
    }
    stdin_s = json.dumps(payload)
    out: Dict[str, Any] = {}
    for cmd, key in [("analyze_quality", "quality"), ("analyze_comprehensive", "comprehensive")]:
        res = run_fincept_script(
            "Analytics/financial_analysis_cli.py",
            [cmd, "-"],
            timeout=45,
            scripts_dir=scripts_dir,
            stdin_text=stdin_s,
        )
        if res["ok"] and isinstance(res["data"], dict) and res["data"].get("success"):
            out[key] = res["data"]
    return out


def _run_fincept_quantstats(sym: str, benchmark: str, rf_rate: float, scripts_dir: Path) -> Optional[Dict[str, Any]]:
    """Run Fincept quantstats_analysis.py on single ticker vs benchmark over 3y."""
    payload = {
        "symbols": [sym],
        "weights": [1.0],
        "benchmark": benchmark,
        "risk_free_rate": rf_rate,
        "period": "3y",
        "base_currency": "USD",
    }
    res = run_fincept_script(
        "quantstats_analysis.py",
        [],
        timeout=50,
        scripts_dir=scripts_dir,
        stdin_text=json.dumps(payload),
    )
    if res["ok"] and isinstance(res["data"], dict) and "performance" in res["data"]:
        # Strip bulky series arrays to keep JSON crisp (we have full bars in data/bars/)
        d = dict(res["data"])
        d.pop("series", None)
        d.pop("rolling", None)
        d.pop("monthly", None)
        return d
    return None


def _progress_line(prefix: str, step: int, total_steps: int, detail: str) -> None:
    filled = int(16 * step / max(1, total_steps))
    bar = "█" * filled + "░" * (16 - filled)
    print(f"  {prefix} [{bar}] {step}/{total_steps} {detail}", flush=True)


def collect_for_ticker(ticker: str, scripts_dir: Path, rf_rate: float = 0.043) -> Dict[str, Any]:
    tk = ticker.strip().upper()
    sym = to_yahoo_symbol(tk)
    errors: Dict[str, str] = {}
    total_steps = 11

    def grab(label: str, script: str, args: List[str], timeout: int = 45) -> Any:
        res = run_fincept_script(script, args, timeout=timeout, scripts_dir=scripts_dir)
        if res["ok"]:
            return res["data"]
        errors[label] = str(res["error"])
        return None

    _progress_line(tk, 1, total_steps, "profile + info + ratios (yfinance_data.py)")
    profile = grab("company_profile", "yfinance_data.py", ["company_profile", sym])
    info = grab("info", "yfinance_data.py", ["info", sym])
    ratios = grab("financial_ratios", "yfinance_data.py", ["financial_ratios", sym])

    _progress_line(tk, 2, total_steps, "annual + quarterly + TTM financials (yfinance_data.py)")
    financials = grab("financials", "yfinance_data.py", ["financials", sym], timeout=55)

    _progress_line(tk, 3, total_steps, "earnings events + dividends (equity_research_data.py)")
    events = grab("events", "equity_research_data.py", ["events", sym])

    # Classify subsector to pick primary peer & sector ETF
    sub = classify_subsector(
        tk,
        str((profile or {}).get("industry") or (info or {}).get("industry") or ""),
        str((profile or {}).get("description") or (info or {}).get("description") or ""),
    )

    _progress_line(tk, 4, total_steps, "peer discovery & comparison (equity_research_data.py)")
    peers_suggested = grab("peers_suggest", "equity_research_data.py", ["peers_suggest", sym, "6"])
    peer_syms: List[str] = [sym]
    if sub.get("primary_peer") and sub["primary_peer"] not in peer_syms:
        peer_syms.append(to_yahoo_symbol(sub["primary_peer"]))
    if isinstance(peers_suggested, dict):
        for p in peers_suggested.get("peers") or peers_suggested.get("symbols") or []:
            ps = p.get("symbol") if isinstance(p, dict) else str(p)
            if ps and ps not in peer_syms:
                peer_syms.append(ps)
    for dp in sub.get("default_peers") or []:
        if len(peer_syms) >= 7:
            break
        dps = to_yahoo_symbol(dp)
        if dps not in peer_syms:
            peer_syms.append(dps)
    peers_table = grab("peers_compare", "equity_research_data.py", ["peers_compare", ",".join(peer_syms[:7])], timeout=60) if len(peer_syms) > 1 else None

    _progress_line(tk, 5, total_steps, "ticker news (yfinance_data.py news)")
    yf_news = grab("yfinance_news", "yfinance_data.py", ["news", sym])

    _progress_line(tk, 6, total_steps, "SEC EDGAR filings + Form 4 insiders (sec_data.py)")
    sec_filings = None
    insider = None
    sec_xbrl = None
    if ":" not in tk and "." not in sym:
        sec_filings = grab("sec_filings", "sec_data.py", ["company_filings", tk], timeout=45)
        insider = grab("insider_trading", "sec_data.py", ["insider_trading", tk], timeout=45)

        _progress_line(tk, 7, total_steps, "SEC EDGAR XBRL primary quarterly facts (sec_xbrl_data.py)")
        cik = None
        if isinstance(sec_filings, dict):
            cik = sec_filings.get("cik") or (sec_filings.get("company") or {}).get("cik")
            if not cik and isinstance(sec_filings.get("data"), list) and sec_filings["data"]:
                cik = sec_filings["data"][0].get("cik")
        if not cik:
            srch = grab("sec_xbrl_search", "sec_xbrl_data.py", ["search", tk], timeout=30)
            if isinstance(srch, dict):
                for r in srch.get("results") or []:
                    if str(r.get("ticker") or "").upper() == tk:
                        cik = str(r.get("cik"))
                        break
        if cik:
            sec_xbrl = _extract_sec_xbrl_quarterly(str(cik), scripts_dir)
    else:
        _progress_line(tk, 7, total_steps, "SEC XBRL skipped (non-US listing)")

    _progress_line(tk, 8, total_steps, "Fincept Financial Statement Quality CLI (financial_analysis_cli.py)")
    fincept_analytics = _run_fincept_analytics(tk, profile or {}, financials or {}, scripts_dir)

    _progress_line(tk, 9, total_steps, f"Fincept QuantStats 3Y risk vs SPY & {sub['sector_etf']} (quantstats_analysis.py)")
    qs_spy = _run_fincept_quantstats(sym, "SPY", rf_rate, scripts_dir)
    qs_sector = _run_fincept_quantstats(sym, sub["sector_etf"], rf_rate, scripts_dir)

    _progress_line(tk, 10, total_steps, f"daily 5Y bars for {tk}, peer {sub.get('primary_peer')}, & {sub['sector_etf']}")
    safe_tk = tk.replace(":", "_")
    _ensure_bars_csv(sym, f"S_{safe_tk}", scripts_dir, period="5y")
    if sub.get("primary_peer"):
        pp = sub["primary_peer"]
        _ensure_bars_csv(to_yahoo_symbol(pp), f"S_{pp.replace(':', '_')}", scripts_dir, period="5y")
    for etf in {sub["sector_etf"], "XLE", "XOP"}:
        _ensure_bars_csv(etf, f"S_{etf}", scripts_dir, period="5y")
    # Ensure NG (Henry Hub futures) daily bars exist for gas/midstream ratios
    if sub["primary_commodity"] == "NG":
        _ensure_bars_csv("NG=F", "NG", scripts_dir, period="5y")

    _progress_line(tk, 11, total_steps, "consolidating news & payload")
    merged_news: List[Dict[str, Any]] = []
    seen_urls = set()
    items = yf_news.get("articles") or yf_news.get("news") or yf_news.get("data") or [] if isinstance(yf_news, dict) else (yf_news if isinstance(yf_news, list) else [])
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
            "source": str(publisher or it.get("source") or "Fincept Yahoo"),
            "provider": "fincept_yfinance",
            "summary": str(it.get("description") or it.get("summary") or "")[:400],
        })

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "ticker": tk,
        "yahoo_symbol": sym,
        "subsector": sub,
        "retrieved_at": now_utc,
        "provider": "FinceptTerminal",
        "profile": profile,
        "info": info,
        "ratios": ratios,
        "financials": financials,
        "events": events,
        "peers": {
            "suggested": peers_suggested,
            "comparison": peers_table,
        },
        "sec_filings": sec_filings,
        "sec_xbrl": sec_xbrl,
        "insider_trading": insider,
        "analytics": fincept_analytics,
        "quantstats": {
            "vs_spy": qs_spy,
            "vs_sector": qs_sector,
            "sector_benchmark": sub["sector_etf"],
        },
        "news": merged_news[:25],
        "errors": errors,
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Enrich energy-desk brief data JSONs from Fincept Terminal scripts.")
    p.add_argument("--tickers", nargs="+", help="One or more tickers (space or comma separated)")
    p.add_argument("--all-coverage", action="store_true", help="Run for all tickers in data/stocks.json")
    p.add_argument("--refresh-macro", action="store_true", help="Force refresh of FRED/BLS macro deflators")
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

    print("Fetching/verifying Fincept macro deflators (CPI, M2, NAICS Energy PPIs, 10Y Treasury, commodities)...", flush=True)
    macro = get_macro_deflators(force_refresh=args.refresh_macro)
    rf_pct = None
    if isinstance(macro.get("risk_free_usd"), dict):
        rf_pct = macro["risk_free_usd"].get("rate_pct") or macro["risk_free_usd"].get("yield_pct") or macro["risk_free_usd"].get("rate")
    try:
        rf_rate = (float(rf_pct) / 100.0) if (rf_pct and float(rf_pct) > 1.0) else (float(rf_pct) if rf_pct else 0.043)
    except (TypeError, ValueError):
        rf_rate = 0.043
    print(f"  -> Macro vintage {macro.get('vintage_date')}: {len(macro.get('series', {}))} deflator series, {len(macro.get('benchmarks', {}))} live quotes, Rf={rf_rate*100:.2f}%", flush=True)

    out_dir = REPO_ROOT / "data" / "briefs" / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    written: List[str] = []

    total = len(tickers)
    for idx, tk in enumerate(tickers, 1):
        filled = int(20 * idx / max(1, total))
        bar = "█" * filled + "░" * (20 - filled)
        print(f"\n[{bar}] {idx}/{total} Collecting {tk} via Fincept ({sdir.name}) ...", flush=True)
        fincept_block = collect_for_ticker(tk, sdir, rf_rate=rf_rate)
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
        ok_parts = [k for k in ("profile", "info", "ratios", "financials", "events", "sec_filings", "sec_xbrl", "analytics", "quantstats", "news") if fincept_block.get(k)]
        print(f"  => Saved {out_path.name}: populated={ok_parts} news={len(fincept_block['news'])} errors={list(fincept_block['errors'].keys())}")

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
                "notes": f"Fincept scripts + SEC XBRL + QuantStats + Macro Deflators (vintage {macro.get('vintage_date')})",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
