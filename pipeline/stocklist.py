#!/usr/bin/env python3
"""T03: Rebuild data/stocks.json from data/coverage/coverage.json, queue.json,
and energy-sector tickers from undercovered lists with payout >= $65.
Never touches data/lists/tradify247.json."""
from __future__ import annotations

import csv
import glob
import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

MIN_UNDERCOVERED_PAYOUT = 65.0
ENERGY_SECTOR_RE = re.compile(
    r"energy|oil|gas|petrol|refin|pipeline|midstream|drilling|coal|uranium|tanker|lng\b",
    re.IGNORECASE,
)


def _parse_payout(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    m = re.search(r"\d+(?:\.\d+)?", str(raw).replace(",", ""))
    return float(m.group(0)) if m else None


def _is_energy_sector(sector: str, industry: str) -> bool:
    s = (sector or "").strip()
    if s:
        return s.lower() == "energy" or bool(ENERGY_SECTOR_RE.search(s))
    return bool(ENERGY_SECTOR_RE.search(industry or ""))


def _load_exclusions(excl_path: str = "data/exclusions.json") -> set[str]:
    if not os.path.exists(excl_path):
        return set()
    try:
        raw = json.load(open(excl_path, encoding="utf-8"))
        return {str(t).strip().upper() for t in raw.get("tickers", []) if str(t).strip()}
    except Exception:
        return set()


def _collect_undercovered_energy_65(
    raw_dir: str = "data/undercovered/raw",
    min_payout: float = MIN_UNDERCOVERED_PAYOUT,
    exclusions: Optional[set[str]] = None,
) -> List[Dict[str, Any]]:
    """Return energy-sector tickers from the latest undercovered CSV with payout >= min_payout."""
    csv_paths = sorted(glob.glob(os.path.join(raw_dir, "*.csv")))
    if not csv_paths:
        return []
    excl = exclusions or set()
    latest_path = csv_paths[-1]
    out: List[Dict[str, Any]] = []
    seen: set[str] = set()

    with open(latest_path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return []
        cols = {c.lower().strip(): c for c in reader.fieldnames}
        tk_col = next((v for k, v in cols.items() if k in ("ticker", "symbol") or "ticker" in k or "symbol" in k), None)
        name_col = next((v for k, v in cols.items() if k in ("company", "name", "company name") or "company" in k or "name" in k), None)
        sec_col = next((v for k, v in cols.items() if "sector" in k), None)
        ind_col = next((v for k, v in cols.items() if "industry" in k), None)
        pay_col = next((v for k, v in cols.items() if "current payment" in k or "payment" in k or "payout" in k), None)
        pend_col = next((v for k, v in cols.items() if "pending" in k), None)

        if not tk_col or not pay_col:
            return []

        for row in reader:
            tk = str(row.get(tk_col, "")).strip().upper()
            if not tk or tk in excl or tk in seen:
                continue
            if pend_col and str(row.get(pend_col, "")).strip().lower() in ("true", "yes", "1"):
                continue
            sector = str(row.get(sec_col, "")).strip() if sec_col else ""
            industry = str(row.get(ind_col, "")).strip() if ind_col else ""
            if not _is_energy_sector(sector, industry):
                continue
            payout = _parse_payout(row.get(pay_col))
            if payout is None or payout < min_payout:
                continue
            seen.add(tk)
            out.append({
                "ticker": tk,
                "name": str(row.get(name_col, "")).strip() if name_col else "",
                "group": "Undercovered65",
                "payout": payout,
                "source_csv": os.path.basename(latest_path),
            })
    return out


def build_stocklist(
    cov_path: str = "data/coverage/coverage.json",
    q_path: str = "data/coverage/queue.json",
    raw_dir: str = "data/undercovered/raw",
    excl_path: str = "data/exclusions.json",
    min_payout: float = MIN_UNDERCOVERED_PAYOUT,
) -> Tuple[Dict[str, Any], int]:
    cov = json.load(open(cov_path, encoding="utf-8")) if os.path.exists(cov_path) else []
    q = json.load(open(q_path, encoding="utf-8")) if os.path.exists(q_path) else {"tickers": [], "names": {}}
    exclusions = _load_exclusions(excl_path)

    stocks: List[Dict[str, Any]] = []
    seen: set[str] = set()

    for row in cov:
        if row.get("action") == "Retire" or row.get("status") == "Deal closed":
            continue
        tk = str(row.get("ticker", "")).strip().upper()
        if tk and tk not in seen:
            seen.add(tk)
            stocks.append({"ticker": tk, "name": row.get("name", ""), "group": "Coverage"})

    q_names = q.get("names", {}) or {}
    for tk in q.get("tickers", []):
        tk_up = str(tk).strip().upper()
        if tk_up and tk_up not in seen:
            seen.add(tk_up)
            stocks.append({"ticker": tk_up, "name": q_names.get(tk, q_names.get(tk_up, "")), "group": "Queue"})

    uc_rows = _collect_undercovered_energy_65(raw_dir=raw_dir, min_payout=min_payout, exclusions=exclusions)
    uc_added = 0
    for item in uc_rows:
        tk_up = item["ticker"]
        if tk_up not in seen:
            seen.add(tk_up)
            stocks.append({
                "ticker": tk_up,
                "name": item["name"],
                "group": item["group"],
                "payout": item["payout"],
            })
            uc_added += 1

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    out = {
        "source": {
            "built_from": cov_path,
            "queue": q_path,
            "undercovered_dir": raw_dir,
            "undercovered_min_payout": min_payout,
            "read_at": today,
        },
        "stocks": stocks,
    }
    return out, uc_added


def main() -> None:
    out, uc_added = build_stocklist()
    today = out["source"]["read_at"]
    stocks = out["stocks"]

    os.makedirs("data", exist_ok=True)
    with open("data/stocks.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    os.makedirs("data/_ready/stocklist", exist_ok=True)
    flag = {
        "stage": "stocklist",
        "date": today,
        "tz": "America/New_York",
        "produced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "produced_by": "actions",
        "files": ["data/stocks.json"],
        "rows": {"stocks": len(stocks), "undercovered_65_added": uc_added},
        "unreachable": [],
        "notes": f"Included energy-sector undercovered tickers with payout >= ${MIN_UNDERCOVERED_PAYOUT:.0f}",
    }
    with open(f"data/_ready/stocklist/{today}.json", "w", encoding="utf-8") as f:
        json.dump(flag, f, indent=2)
    print(f"Wrote data/stocks.json ({len(stocks)} tickers, +{uc_added} undercovered >= ${MIN_UNDERCOVERED_PAYOUT:.0f})")


if __name__ == "__main__":
    main()
