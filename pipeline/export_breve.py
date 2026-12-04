#!/usr/bin/env python3
"""T17: Export markets.json, wire_since.json, and desk_stocks.json for Breve Matutinum."""
import json
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

DEFAULT_DESK_STOCKS = [
    ("PSX", "Phillips 66", "Coverage"),
    ("VLO", "Valero Energy", "Coverage"),
    ("AR", "Antero Resources", "Coverage"),
    ("RRC", "Range Resources", "Coverage"),
    ("WMB", "The Williams Companies", "Coverage"),
    ("MPLX", "MPLX LP", "Coverage"),
    ("PARR", "Par Pacific Holdings", "Coverage"),
    ("LNG", "Cheniere Energy", "Coverage"),
    ("AMPY", "Amplify Energy", "Coverage"),
    ("APA", "APA Corporation", "Coverage"),
    ("HOS", "Hornbeck Offshore", "Coverage"),
    ("FRO", "Frontline", "Coverage"),
    ("AETUF", "ARC Resources", "Coverage"),
    ("TTE", "TotalEnergies", "Coverage"),
    ("NESR", "National Energy Services Reunited", "Coverage"),
    ("ALVOF", "Alvopetro Energy", "Coverage"),
    ("HP", "Helmerich & Payne", "Coverage"),
    ("EC", "Ecopetrol", "Coverage"),
    ("LBRT", "Liberty Energy", "Coverage"),
    ("EQT", "EQT Corporation", "Coverage"),
    ("DHT", "DHT Holdings", "Coverage"),
    ("STNG", "Scorpio Tankers", "Coverage"),
    ("VAL", "Valaris", "Coverage"),
    ("DINO", "HF Sinclair", "Coverage"),
    ("PBF", "PBF Energy", "Coverage"),
    ("EROK", "EagleRock Land", "Queue"),
    ("BDCO", "Blue Dolphin Energy", "Queue"),
    ("NUCL", "Eagle Nuclear Energy", "Queue"),
    ("KLXE", "KLX Energy Services", "Queue"),
    ("TVK:CA", "TerraVest Industries", "Queue"),
    ("CPK", "Chesapeake Utilities", "Queue"),
    ("NC", "NACCO Industries", "Queue"),
]

REPO_OWNER = "dmic7995"
REPO_NAME = "energy-desk"


def load_json_safe(path, default):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def load_latest_rss():
    if not os.path.isdir("work"):
        return []
    rss_files = sorted(
        (fn for fn in os.listdir("work") if fn.startswith("rss_") and fn.endswith(".json")),
        reverse=True,
    )
    for fn in rss_files:
        payload = load_json_safe(os.path.join("work", fn), {})
        items = payload.get("items") if isinstance(payload, dict) else None
        if isinstance(items, list) and items:
            return items
    return []


def main():
    summary = load_json_safe("data/summary.json", {})
    stocks = load_json_safe("data/stocks.json", {})
    live_quotes = load_json_safe("data/live/quotes.json", {})
    feed = load_json_safe("data/news/feed.json", [])
    if not feed:
        feed = load_latest_rss()
    fincept_news_doc = load_json_safe("data/news/fincept_news.json", {})
    fincept_news = fincept_news_doc.get("items") if isinstance(fincept_news_doc, dict) else []
    fincept_corp_doc = load_json_safe("data/fincept/corporate_snapshot.json", {})
    fincept_corp = (fincept_corp_doc.get("stocks") or {}) if isinstance(fincept_corp_doc, dict) else {}

    # Additively merge existing wire/RSS with Fincept corporate & energy news
    combined_wire = []
    seen_wire = set()
    for row in list(feed or []) + list(fincept_news or []):
        if not isinstance(row, dict):
            continue
        k = row.get("url") or row.get("link") or row.get("title")
        if k and k in seen_wire:
            continue
        if k:
            seen_wire.add(k)
        combined_wire.append(row)

    coverage = load_json_safe("data/coverage/coverage.json", [])
    queue = load_json_safe("data/coverage/queue.json", {"tickers": [], "names": {}})

    os.makedirs("exports/breve", exist_ok=True)
    with open("exports/breve/markets.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "stocks": stocks, "live": live_quotes}, f, indent=2, ensure_ascii=False)
    with open("exports/breve/wire_since.json", "w", encoding="utf-8") as f:
        json.dump(combined_wire[:150], f, indent=2, ensure_ascii=False)
    if fincept_corp_doc:
        with open("exports/breve/fincept_corporate.json", "w", encoding="utf-8") as f:
            json.dump(fincept_corp_doc, f, indent=2, ensure_ascii=False)

    # Build public-safe desk_stocks.json for Breve Matutinum news-to-desk linking
    series_map = (summary.get("series") or {}) if isinstance(summary, dict) else {}
    gold_close = None
    gold_entry = series_map.get("GOLD")
    if isinstance(gold_entry, dict) and isinstance(gold_entry.get("close"), (int, float)) and gold_entry["close"] > 0:
        gold_close = float(gold_entry["close"])

    by_ticker = {}
    for tk, name, grp in DEFAULT_DESK_STOCKS:
        by_ticker[tk] = {"ticker": tk, "name": name, "group": grp}

    if isinstance(coverage, list):
        for row in coverage:
            if not isinstance(row, dict):
                continue
            if row.get("action") == "Retire" or row.get("status") == "Deal closed":
                continue
            tk = str(row.get("ticker", "")).strip().upper()
            if tk:
                by_ticker[tk] = {
                    "ticker": tk,
                    "name": row.get("name") or by_ticker.get(tk, {}).get("name", tk),
                    "group": row.get("group") or "Coverage",
                }

    if isinstance(stocks, dict):
        for row in (stocks.get("stocks") or []):
            if not isinstance(row, dict):
                continue
            tk = str(row.get("ticker", "")).strip().upper()
            if tk:
                existing = by_ticker.get(tk, {"ticker": tk, "name": tk, "group": row.get("group") or "Coverage"})
                if row.get("name"):
                    existing["name"] = row["name"]
                if row.get("group"):
                    existing["group"] = row["group"]
                by_ticker[tk] = existing

    q_names = (queue.get("names") or {}) if isinstance(queue, dict) else {}
    for tk in ((queue.get("tickers") or []) if isinstance(queue, dict) else []):
        t = str(tk).strip().upper()
        if t and t not in by_ticker:
            by_ticker[t] = {"ticker": t, "name": q_names.get(t, t), "group": "Queue"}

    # Check prepared PDFs and writeups
    pdf_by_tk = {}
    for root_dir in ("data/briefs/pdf",):
        if os.path.isdir(root_dir):
            for fn in sorted(os.listdir(root_dir), reverse=True):
                if fn.lower().endswith(".pdf"):
                    prefix = fn.split("_")[0].split("-")[0].upper()
                    if prefix and prefix not in pdf_by_tk:
                        pdf_by_tk[prefix] = f"{root_dir}/{fn}"

    html_by_tk = {}
    if os.path.isdir("data/briefs/html"):
        for fn in sorted(os.listdir("data/briefs/html"), reverse=True):
            if fn.lower().endswith(".html"):
                tk_key = os.path.splitext(fn)[0].upper().replace("_", ":")
                html_by_tk[tk_key] = f"data/briefs/html/{fn}"

    writeup_by_tk = {}
    tickers_root = "research/tickers"
    if os.path.isdir(tickers_root):
        for tk_dir in sorted(os.listdir(tickers_root)):
            w_dir = os.path.join(tickers_root, tk_dir, "writeups")
            if os.path.isdir(w_dir):
                mds = sorted([x for x in os.listdir(w_dir) if x.endswith(".md")], reverse=True)
                if mds:
                    writeup_by_tk[tk_dir.upper()] = f"research/tickers/{tk_dir}/writeups/{mds[0]}"

    desk_entries = {}
    for tk, meta in sorted(by_ticker.items()):
        s_key = "S_" + tk.replace(":", "_")
        s_val = series_map.get(s_key) if isinstance(series_map.get(s_key), dict) else None
        close_px = s_val.get("close") if s_val else None
        px_date = s_val.get("date") if s_val else None
        div_gold = round(float(close_px) / gold_close, 4) if (isinstance(close_px, (int, float)) and gold_close) else None
        slug = tk.replace(":", "_").lower()

        fc_row = fincept_corp.get(tk) if isinstance(fincept_corp.get(tk), dict) else {}
        desk_entries[tk] = {
            "ticker": tk,
            "name": meta["name"],
            "group": meta["group"],
            "close": close_px,
            "price_date": px_date,
            "chg_1d_pct": s_val.get("chg_pct") if s_val else None,
            "chg_mtd_pct": (s_val.get("mtd") or {}).get("chg_pct") if s_val else None,
            "div_gold": div_gold,
            "fincept": {
                "pe_trailing": fc_row.get("pe_trailing"),
                "pe_forward": fc_row.get("pe_forward"),
                "ev_ebitda": fc_row.get("ev_ebitda"),
                "pb": fc_row.get("pb"),
                "dividend_yield": fc_row.get("dividend_yield"),
                "market_cap": fc_row.get("market_cap"),
                "roe": fc_row.get("roe"),
                "next_earnings": fc_row.get("next_earnings"),
            } if fc_row else None,
            "brief_html": html_by_tk.get(tk),
            "brief_pdf": pdf_by_tk.get(tk),
            "writeup_md": writeup_by_tk.get(tk),
            "repo_brief_url": f"https://github.com/{REPO_OWNER}/{REPO_NAME}/tree/main/data/briefs/pdf",
            "repo_ticker_url": f"https://github.com/{REPO_OWNER}/{REPO_NAME}/tree/main/research/tickers/{tk}",
            "request_brief_url": f"https://github.com/{REPO_OWNER}/{REPO_NAME}/issues/new?template=brief-request.yml&title={tk}%20Brief",
            "local_tabula_url": f"http://localhost:8770/tabula/#{slug}-weekly",
            "desk_tracker_url": f"https://github.com/{REPO_OWNER}/{REPO_NAME}#coverage",
        }

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    desk_stocks_payload = {
        "generated_at": now_utc,
        "date": today,
        "repo": f"{REPO_OWNER}/{REPO_NAME}",
        "count": len(desk_entries),
        "stocks": desk_entries,
    }
    with open("exports/breve/desk_stocks.json", "w", encoding="utf-8") as f:
        json.dump(desk_stocks_payload, f, indent=2, ensure_ascii=False)

    os.makedirs("data/_ready/breve-export", exist_ok=True)
    flag = {
        "stage": "breve-export",
        "date": today,
        "tz": "America/New_York",
        "produced_at": now_utc,
        "produced_by": "actions",
        "files": [
            "exports/breve/markets.json",
            "exports/breve/wire_since.json",
            "exports/breve/desk_stocks.json",
            "exports/breve/fincept_corporate.json",
        ],
        "rows": {"wire": min(len(combined_wire), 150), "desk_stocks": len(desk_entries), "fincept_stocks": len(fincept_corp)},
        "unreachable": [],
        "notes": "",
    }
    with open(f"data/_ready/breve-export/{today}.json", "w", encoding="utf-8") as f:
        json.dump(flag, f, indent=2)
    print(f"Exported Breve Matutinum handoff files ({len(desk_entries)} desk stocks).")


if __name__ == "__main__":
    main()
