#!/usr/bin/env python3
"""Build exports/breve/desk_index.json for Breve Matutinum cross-repo brief retrieval.

Reads data/stocks.json, optional data/summary.json, data/briefs/pdf/, and
data/workbooks/xlsx/, and writes a public-safe ticker index so Breve Matutinum
can offer one-click brief retrieval or generation whenever a covered/queued
Energy Desk stock is mentioned in Nuntii or Fluxus.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "exports" / "breve" / "desk_index.json"

REPO = "dmic7995/energy-desk"
DEFAULT_DESK_URL = os.environ.get("ENERGY_DESK_URL", "http://localhost:8770").rstrip("/")


def _load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _latest_matching(folder: Path, ticker: str, ext: str) -> str | None:
    if not folder.exists():
        return None
    norm = ticker.upper().replace(":", "_")
    candidates = [
        p for p in folder.iterdir()
        if p.is_file()
        and p.suffix.lower() == ext
        and (p.stem.upper().startswith(norm + "_") or p.stem.upper() == norm)
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0].relative_to(ROOT).as_posix()


def main() -> None:
    stocks_doc = _load_json(DATA / "stocks.json", {"stocks": []})
    summary_doc = _load_json(DATA / "summary.json", {"series": {}})
    series_map = summary_doc.get("series", {}) if isinstance(summary_doc, dict) else {}

    pdf_dir = DATA / "briefs" / "pdf"
    wb_dir = DATA / "workbooks" / "xlsx"

    entries: dict[str, dict] = {}
    for row in stocks_doc.get("stocks", []):
        tk = str(row.get("ticker", "")).strip().upper()
        if not tk:
            continue
        series_key = "S_" + tk.replace(":", "_")
        s = series_map.get(series_key, {}) if isinstance(series_map, dict) else {}

        pdf_rel = _latest_matching(pdf_dir, tk, ".pdf")
        wb_rel = _latest_matching(wb_dir, tk, ".xlsx")
        q_title = quote(f"Brief: {tk}")
        request_url = f"https://github.com/{REPO}/issues/new?template=brief-request.yml&title={q_title}"

        entries[tk] = {
            "ticker": tk,
            "name": row.get("name") or s.get("name") or tk,
            "group": row.get("group") or s.get("group") or "Coverage",
            "close": s.get("close"),
            "chg_pct": s.get("chg_pct"),
            "as_of": s.get("date"),
            "has_pdf": bool(pdf_rel),
            "pdf_path": pdf_rel,
            "github_pdf_url": f"https://github.com/{REPO}/blob/main/{pdf_rel}" if pdf_rel else None,
            "has_workbook": bool(wb_rel),
            "workbook_path": wb_rel,
            "github_workbook_url": f"https://github.com/{REPO}/blob/main/{wb_rel}" if wb_rel else None,
            "request_brief_url": request_url,
            "desk_brief_hash": f"#briefs?ticker={quote(tk)}",
            "desk_tabula_hash": f"#tabula?ticker={quote(tk)}",
        }

    payload = {
        "schema": "energy-desk.breve-link.v1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "desk_repo": REPO,
        "default_desk_url": DEFAULT_DESK_URL,
        "count": len(entries),
        "stocks": entries,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT} ({len(entries)} stocks)")


if __name__ == "__main__":
    main()
