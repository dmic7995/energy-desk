#!/usr/bin/env python3
"""Export Breve Matutinum handoff files from dmic7995/energy-desk (T17 / W12).

Writes three public-safe JSON files under exports/breve/:
  - markets.json     : summary.json + stocks.json for Tabula Mercatuum
  - wire_since.json  : recent triaged news rows from data/news/feed.json
  - desk_stocks.json : ticker directory + brief retrieval / request links
                       for Breve Matutinum's news-to-desk bridge
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
EXPORTS = ROOT / "exports" / "breve"
READY_DIR = DATA / "_ready" / "breve-export"

REPO_SLUG = os.environ.get("ENERGY_DESK_REPO", "dmic7995/energy-desk")
REPO_URL = f"https://github.com/{REPO_SLUG}"
DESK_LOCAL_URL = os.environ.get("ENERGY_DESK_LOCAL_URL", "http://localhost:8770")


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def find_latest_file(directory: Path, patterns: list[str]) -> str | None:
    if not directory.exists():
        return None
    matches: list[Path] = []
    for pat in patterns:
        matches.extend(directory.glob(pat))
    if not matches:
        return None
    matches.sort(key=lambda p: (p.stat().st_mtime, p.name), reverse=True)
    return matches[0].relative_to(ROOT).as_posix()


def build_desk_stocks(summary: dict, stocks_doc: dict) -> dict:
    series_map = summary.get("series", {}) if isinstance(summary, dict) else {}
    raw_stocks = stocks_doc.get("stocks", []) if isinstance(stocks_doc, dict) else []

    briefs_pdf_dir = DATA / "briefs" / "pdf"
    briefs_data_dir = DATA / "briefs" / "data"
    workbooks_dir = DATA / "workbooks" / "xlsx"
    research_tickers_dir = ROOT / "research" / "tickers"

    out_stocks: dict[str, dict] = {}

    for item in raw_stocks:
        tk = str(item.get("ticker", "")).strip().upper()
        if not tk:
            continue
        safe_tk = tk.replace(":", "_")
        series_key = f"S_{safe_tk}"
        sdata = series_map.get(series_key) or {}

        pdf_rel = find_latest_file(
            briefs_pdf_dir,
            [f"{tk}_*.pdf", f"{safe_tk}_*.pdf", f"{tk}.pdf", f"{safe_tk}.pdf"],
        )
        writeup_rel = find_latest_file(
            research_tickers_dir / safe_tk / "writeups",
            ["*.md"],
        )
        has_brief_data = (briefs_data_dir / f"{tk}.json").exists() or (
            briefs_data_dir / f"{safe_tk}.json"
        ).exists()
        wb_rel = find_latest_file(
            workbooks_dir,
            [f"{tk}*.xlsx", f"{safe_tk}*.xlsx"],
        )

        q_tk = quote(tk, safe="")
        title_brief = quote(f"Brief: {tk}", safe="")
        title_chart = quote(f"Charts: {tk}", safe="")

        retrieve_url = (
            f"{REPO_URL}/blob/main/{pdf_rel}"
            if pdf_rel
            else (
                f"{REPO_URL}/blob/main/{writeup_rel}"
                if writeup_rel
                else f"{REPO_URL}/tree/main/data/briefs"
            )
        )

        out_stocks[tk] = {
            "ticker": tk,
            "name": item.get("name") or sdata.get("name") or tk,
            "group": item.get("group") or sdata.get("group") or "Desk",
            "brief_pdf": pdf_rel,
            "writeup_md": writeup_rel,
            "workbook_xlsx": wb_rel,
            "has_brief_data": has_brief_data,
            "brief_ready": bool(pdf_rel or writeup_rel),
            "latest_close": sdata.get("close"),
            "chg_pct": sdata.get("chg_pct"),
            "as_of": sdata.get("date"),
            "urls": {
                "retrieve_brief": retrieve_url,
                "request_brief": f"{REPO_URL}/issues/new?template=brief-request.yml&title={title_brief}&ticker={q_tk}",
                "request_charts": f"{REPO_URL}/issues/new?template=chart-request.yml&title={title_chart}&ticker={q_tk}",
                "research_dir": f"{REPO_URL}/tree/main/research/tickers/{quote(safe_tk, safe='')}",
                "local_desk_briefs": f"{DESK_LOCAL_URL}/#briefs",
                "local_tabula": f"{DESK_LOCAL_URL}/tabula/#{safe_tk.lower()}-weekly",
            },
        }

    return {
        "repo": REPO_SLUG,
        "repo_url": REPO_URL,
        "desk_local_url": DESK_LOCAL_URL,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(out_stocks),
        "stocks": out_stocks,
    }


def main() -> None:
    EXPORTS.mkdir(parents=True, exist_ok=True)
    READY_DIR.mkdir(parents=True, exist_ok=True)

    summary = load_json(DATA / "summary.json", {"series": {}, "errors": {}})
    stocks_doc = load_json(DATA / "stocks.json", {"stocks": []})
    feed = load_json(DATA / "news" / "feed.json", [])

    markets = {
        "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": summary,
        "stocks": stocks_doc,
    }
    (EXPORTS / "markets.json").write_text(
        json.dumps(markets, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    wire_rows = feed if isinstance(feed, list) else feed.get("items", [])
    (EXPORTS / "wire_since.json").write_text(
        json.dumps(
            {
                "exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "count": len(wire_rows),
                "items": wire_rows[:250],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    desk_stocks = build_desk_stocks(summary, stocks_doc)
    (EXPORTS / "desk_stocks.json").write_text(
        json.dumps(desk_stocks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ready_payload = {
        "stage": "breve-export",
        "date": today,
        "tz": "America/New_York",
        "produced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "produced_by": "actions",
        "files": [
            "exports/breve/markets.json",
            "exports/breve/wire_since.json",
            "exports/breve/desk_stocks.json",
        ],
        "rows": {
            "desk_stocks": desk_stocks["count"],
            "wire_items": len(wire_rows),
        },
        "unreachable": [],
        "notes": "Includes desk_stocks.json for Breve Matutinum news-to-brief linking.",
    }
    (READY_DIR / f"{today}.json").write_text(
        json.dumps(ready_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Exported Breve handoff ({desk_stocks['count']} desk stocks, {len(wire_rows)} wire items).")


if __name__ == "__main__":
    main()
