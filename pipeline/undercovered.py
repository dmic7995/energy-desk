#!/usr/bin/env python3
"""T14 (L1): Screen Seeking Alpha undercovered CSVs using pandas + data/exclusions.json,
highlighting energy-sector tickers with payout >= $65 for data acquisition."""
from __future__ import annotations

import glob
import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo
import pandas as pd

MIN_PAYOUT_USD = 65.0


def _parse_payout(val: Any) -> Optional[float]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    m = re.search(r"\d+(?:\.\d+)?", str(val).replace(",", ""))
    return float(m.group(0)) if m else None


def main() -> None:
    raw_files = sorted(glob.glob("data/undercovered/raw/*.csv"))
    excl_path = "data/exclusions.json"
    exclusions = (
        {str(t).strip().upper() for t in json.load(open(excl_path, encoding="utf-8")).get("tickers", [])}
        if os.path.exists(excl_path)
        else set()
    )

    history: Dict[str, List[Dict[str, Any]]] = {}
    shortlist: List[str] = []
    payout_65_energy: List[Dict[str, Any]] = []

    for path in raw_files:
        df = pd.read_csv(path)
        cols = {c.lower(): c for c in df.columns}
        tk_col = next((v for k, v in cols.items() if "ticker" in k or "symbol" in k), None)
        if not tk_col:
            continue
        list_name = os.path.basename(path)
        for _, row in df.iterrows():
            tk = str(row[tk_col]).strip().upper()
            if not tk or tk == "NAN":
                continue
            history.setdefault(tk, []).append({
                "file": list_name,
                "row": {k: (None if pd.isna(v) else v) for k, v in row.items()},
            })

    if raw_files:
        latest = pd.read_csv(raw_files[-1])
        cols = {c.lower(): c for c in latest.columns}
        tk_col = next((v for k, v in cols.items() if "ticker" in k or "symbol" in k), None)
        name_col = next((v for k, v in cols.items() if "company" in k or "name" in k), None)
        sec_col = next((v for k, v in cols.items() if "sector" in k), None)
        pay_col = next((v for k, v in cols.items() if "current payment" in k or "payment" in k or "payout" in k), None)
        pend_col = next((v for k, v in cols.items() if "pending" in k), None)

        seen_65: set[str] = set()
        for _, row in latest.iterrows():
            tk = str(row[tk_col]).strip().upper() if tk_col else ""
            if not tk or tk == "NAN" or tk in exclusions:
                continue
            if sec_col and "energy" not in str(row[sec_col]).lower():
                continue
            if pend_col and str(row[pend_col]).strip().lower() in ("true", "yes", "1"):
                continue
            shortlist.append(tk)

            pay_val = _parse_payout(row[pay_col]) if pay_col else None
            if pay_val is not None and pay_val >= MIN_PAYOUT_USD and tk not in seen_65:
                seen_65.add(tk)
                payout_65_energy.append({
                    "ticker": tk,
                    "name": str(row[name_col]).strip() if name_col and not pd.isna(row[name_col]) else "",
                    "payout": pay_val,
                })

    os.makedirs("data/undercovered", exist_ok=True)
    with open("data/undercovered/history.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "lists": len(raw_files),
                "tickers": len(history),
                "shortlist": shortlist[:50],
                "energy_payout_65_plus": payout_65_energy,
            },
            f,
            indent=2,
        )

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    os.makedirs("data/_ready/undercovered", exist_ok=True)
    with open(f"data/_ready/undercovered/{today}.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "stage": "undercovered",
                "date": today,
                "tz": "America/New_York",
                "produced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "produced_by": "actions",
                "files": ["data/undercovered/history.json"],
                "rows": {
                    "shortlist": len(shortlist),
                    "energy_payout_65_plus": len(payout_65_energy),
                },
                "unreachable": [],
                "notes": "",
            },
            f,
            indent=2,
        )
    print(
        f"Screened {len(raw_files)} lists -> {len(shortlist)} energy shortlist candidates "
        f"({len(payout_65_energy)} with payout >= ${MIN_PAYOUT_USD:.0f})"
    )


if __name__ == "__main__":
    main()
