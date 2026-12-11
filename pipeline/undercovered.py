#!/usr/bin/env python3
"""T14 (L1): Screen & archive Seeking Alpha undercovered CSVs for trend analysis.

Reads all CSVs in data/undercovered/raw/*.csv, normalizes list dates
(YYYY-MM-DD, YY-MM-DD, or MM-DD-YY), filters Energy & Covered names against
data/exclusions.json, and writes a rich chronological archive + trend metrics
to data/undercovered/history.json so the Energy Desk web UI displays multi-date
trends, new entrants, dropouts, payout shifts, and persistence streaks across
every device.
"""
from __future__ import annotations

import glob
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo
import pandas as pd

ENERGY_RE = re.compile(
    r"energy|oil|gas|petrol|refin|pipeline|midstream|drilling|coal|uranium|tanker|\blng\b",
    re.I,
)
ALIAS_MAP = {"HLX": "HOS", "ARX": "AETUF", "ARX:CA": "AETUF", "AE": "AMPY"}


def extract_date_from_filename(path: str) -> str:
    name = os.path.basename(path)
    # YYYY-MM-DD / YYYY_MM_DD / YYYY.MM.DD
    m = re.search(r"(20\d{2})[-_.](\d{1,2})[-_.](\d{1,2})", name)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    # YY-MM-DD or MM-DD-YY
    m = re.search(r"(?<!\d)(\d{1,2})[-_.](\d{1,2})[-_.](\d{2})(?!\d)", name)
    if m:
        a, b, c = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a >= 20 and b <= 12 and c <= 31:
            return f"20{a:02d}-{b:02d}-{c:02d}"
        if c >= 20 and a <= 12 and b <= 31:
            return f"20{c:02d}-{a:02d}-{b:02d}"
    # Fallback to file mtime
    ts = os.path.getmtime(path)
    return datetime.fromtimestamp(ts, tz=ZoneInfo("America/New_York")).strftime("%Y-%m-%d")


def find_col(cols_lower: Dict[str, str], patterns: List[str]) -> Optional[str]:
    for pat in patterns:
        rx = re.compile(pat, re.I)
        for k, orig in cols_lower.items():
            if rx.search(k):
                return orig
    return None


def parse_pay(val: Any) -> Optional[float]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).replace(",", "")
    m = re.search(r"\d+(?:\.\d+)?", s)
    return float(m.group(0)) if m else None


def parse_int(val: Any) -> Optional[int]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = re.sub(r"[^\d.-]", "", str(val))
    try:
        return int(float(s)) if s else None
    except ValueError:
        return None


def load_covered_tickers() -> set[str]:
    out: set[str] = set()
    for p in ("data/stocks.json", "data/coverage/coverage.json"):
        if not os.path.exists(p):
            continue
        try:
            doc = json.load(open(p, encoding="utf-8"))
            items = doc.get("stocks") or doc.get("covered") or (doc if isinstance(doc, list) else [])
            for it in items:
                if isinstance(it, dict) and it.get("ticker"):
                    out.add(str(it["ticker"]).strip().upper())
        except Exception:
            pass
    return out


def read_raw_csv(path: str) -> pd.DataFrame:
    for sep in (None, ",", "\t", ";"):
        try:
            if sep is None:
                df = pd.read_csv(path, sep=None, engine="python")
            else:
                df = pd.read_csv(path, sep=sep)
            if len(df.columns) >= 2:
                return df
        except Exception:
            continue
    return pd.DataFrame()


def main() -> None:
    raw_files = sorted(glob.glob("data/undercovered/raw/*.csv"))
    excl_path = "data/exclusions.json"
    exclusions = (
        {str(x).strip().upper() for x in json.load(open(excl_path, encoding="utf-8")).get("tickers", [])}
        if os.path.exists(excl_path)
        else set()
    )
    covered = load_covered_tickers()

    # Parse all CSVs and deduplicate by date (latest filename wins if duplicate date)
    by_date: Dict[str, Dict[str, Any]] = {}
    for path in raw_files:
        df = read_raw_csv(path)
        if df.empty:
            continue
        cols_lower = {str(c).strip().lower(): c for c in df.columns}
        c_tk = find_col(cols_lower, [r"^(ticker|symbol)$", r"ticker|symbol"])
        if not c_tk:
            continue
        c_name = find_col(cols_lower, [r"^(company|name|company name)$", r"company|name"])
        c_sec = find_col(cols_lower, [r"sector"])
        c_ind = find_col(cols_lower, [r"industry"])
        c_pay = find_col(cols_lower, [r"current payment", r"payment|payout|\bpay\b|rate"])
        c_last = find_col(cols_lower, [r"last.*(cover|article|publish)", r"cover.*date|date.*cover", r"date"])
        c_pv = find_col(cols_lower, [r"page ?views?|\bpvs?\b", r"views"])
        c_pend = find_col(cols_lower, [r"pending"])

        list_date = extract_date_from_filename(path)
        list_file = os.path.basename(path)
        has_sector = bool(c_sec or c_ind)

        all_rows = []
        energy_rows = []
        seen_tks = set()
        for _, row in df.iterrows():
            raw_tk = row.get(c_tk)
            if raw_tk is None or (isinstance(raw_tk, float) and pd.isna(raw_tk)):
                continue
            tk = str(raw_tk).strip().upper()
            if not tk or tk == "NAN" or tk in seen_tks:
                continue
            seen_tks.add(tk)
            canon = ALIAS_MAP.get(tk, tk)
            name = "" if not c_name or pd.isna(row.get(c_name)) else str(row.get(c_name)).strip()
            sec = "" if not c_sec or pd.isna(row.get(c_sec)) else str(row.get(c_sec)).strip()
            ind = "" if not c_ind or pd.isna(row.get(c_ind)) else str(row.get(c_ind)).strip()
            pay = parse_pay(row.get(c_pay)) if c_pay else None
            pay_txt = "" if not c_pay or pd.isna(row.get(c_pay)) else str(row.get(c_pay)).strip()
            last_txt = "" if not c_last or pd.isna(row.get(c_last)) else str(row.get(c_last)).strip()
            pv = parse_int(row.get(c_pv)) if c_pv else None
            pend_raw = "" if not c_pend or pd.isna(row.get(c_pend)) else str(row.get(c_pend)).strip().lower()
            pending = pend_raw in ("true", "yes", "1")

            is_cov = tk in covered or canon in covered
            is_energy = (not has_sector) or bool(ENERGY_RE.search(f"{sec} {ind}"))
            rec = {
                "ticker": tk,
                "name": name,
                "sector": sec,
                "industry": ind,
                "pay": pay,
                "payTxt": pay_txt,
                "lastTxt": last_txt,
                "pv": pv,
                "pending": pending,
            }
            all_rows.append(rec)
            if is_energy or is_cov:
                energy_rows.append(rec)

        pays = [r["pay"] for r in energy_rows if r["pay"] is not None]
        pvs = [r["pv"] for r in energy_rows if r["pv"] is not None]
        by_date[list_date] = {
            "date": list_date,
            "file": list_file,
            "source": "github",
            "hasSector": has_sector,
            "total_rows": len(all_rows),
            "energy_rows": len(energy_rows),
            "eligible_energy": sum(
                1 for r in energy_rows
                if not r["pending"] and r["ticker"] not in exclusions and ALIAS_MAP.get(r["ticker"], r["ticker"]) not in exclusions
            ),
            "avg_pay": round(sum(pays) / len(pays), 2) if pays else None,
            "max_pay": max(pays) if pays else None,
            "avg_pv": round(sum(pvs) / len(pvs), 1) if pvs else None,
            "rows": energy_rows,
        }

    ordered_dates = sorted(by_date.keys())
    snapshots: List[Dict[str, Any]] = []
    ticker_hist: Dict[str, Dict[str, Any]] = {}
    prev_energy_set: Optional[set[str]] = None
    prev_pay_map: Dict[str, Optional[float]] = {}

    for idx, d in enumerate(ordered_dates):
        snap = by_date[d]
        cur_set = {r["ticker"] for r in snap["rows"]}
        cur_pay_map = {r["ticker"]: r["pay"] for r in snap["rows"]}

        if prev_energy_set is not None:
            new_entrants = sorted(cur_set - prev_energy_set)
            dropped = sorted(prev_energy_set - cur_set)
            pay_changes = []
            for tk in sorted(cur_set & prev_energy_set):
                p0, p1 = prev_pay_map.get(tk), cur_pay_map.get(tk)
                if p0 is not None and p1 is not None and abs(p1 - p0) >= 0.01:
                    pay_changes.append({"ticker": tk, "from": p0, "to": p1, "delta": round(p1 - p0, 2)})
        else:
            new_entrants, dropped, pay_changes = [], [], []

        snap["new_entrants"] = new_entrants
        snap["dropped"] = dropped
        snap["pay_changes"] = pay_changes
        snapshots.append(snap)

        for r in snap["rows"]:
            tk = r["ticker"]
            th = ticker_hist.setdefault(tk, {
                "ticker": tk,
                "name": r["name"],
                "sector": r["sector"],
                "industry": r["industry"],
                "appearances": 0,
                "first_seen": d,
                "last_seen": d,
                "dates": [],
                "pay_series": [],
                "pv_series": [],
                "latest_pay": None,
                "first_pay": None,
                "latest_pv": None,
                "pending": r["pending"],
            })
            th["appearances"] += 1
            th["last_seen"] = d
            th["dates"].append(d)
            if r["name"]:
                th["name"] = r["name"]
            if r["industry"]:
                th["industry"] = r["industry"]
            if r["pay"] is not None:
                if th["first_pay"] is None:
                    th["first_pay"] = r["pay"]
                th["latest_pay"] = r["pay"]
                th["pay_series"].append([d, r["pay"]])
            if r["pv"] is not None:
                th["latest_pv"] = r["pv"]
                th["pv_series"].append([d, r["pv"]])
            th["pending"] = r["pending"]

        prev_energy_set = cur_set
        prev_pay_map = cur_pay_map

    # Compute current streak & pay delta for each ticker
    latest_date = ordered_dates[-1] if ordered_dates else None
    trends_list = []
    for tk, th in ticker_hist.items():
        date_set = set(th["dates"])
        streak = 0
        for d in reversed(ordered_dates):
            if d in date_set:
                streak += 1
            else:
                break
        th["active"] = (th["last_seen"] == latest_date) if latest_date else False
        th["streak"] = streak
        th["pay_delta"] = (
            round(th["latest_pay"] - th["first_pay"], 2)
            if (th["latest_pay"] is not None and th["first_pay"] is not None)
            else None
        )
        trends_list.append(th)

    trends_list.sort(
        key=lambda x: (
            0 if x["active"] else 1,
            -(x["appearances"]),
            -(x["latest_pay"] or -1),
            -(x["latest_pv"] or -1),
        )
    )

    # Backward-compatible shortlist from latest snapshot
    shortlist: List[str] = []
    if snapshots:
        for r in snapshots[-1]["rows"]:
            tk = r["ticker"]
            canon = ALIAS_MAP.get(tk, tk)
            if tk in exclusions or canon in exclusions or r["pending"]:
                continue
            shortlist.append(tk)

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out_doc = {
        "updated_at": now_utc,
        "lists": len(snapshots),
        "tickers": len(ticker_hist),
        "date_range": [ordered_dates[0], ordered_dates[-1]] if ordered_dates else [],
        "shortlist": shortlist[:50],
        "snapshots": snapshots,
        "trends": trends_list[:300],
    }

    os.makedirs("data/undercovered", exist_ok=True)
    with open("data/undercovered/history.json", "w", encoding="utf-8") as f:
        json.dump(out_doc, f, separators=(",", ":"))
        f.write("\n")

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    os.makedirs("data/_ready/undercovered", exist_ok=True)
    with open(f"data/_ready/undercovered/{today}.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "stage": "undercovered",
                "date": today,
                "tz": "America/New_York",
                "produced_at": now_utc,
                "produced_by": "actions",
                "files": ["data/undercovered/history.json"],
                "rows": {"lists": len(snapshots), "shortlist": len(shortlist), "unique_energy": len(ticker_hist)},
                "unreachable": [],
                "notes": f"Archived {len(snapshots)} list(s) across {ordered_dates[0]}..{ordered_dates[-1]}" if ordered_dates else "No raw CSVs yet",
            },
            f,
            indent=2,
        )
        f.write("\n")
    print(f"Screened & archived {len(snapshots)} list(s) -> {len(ticker_hist)} unique energy tickers, {len(shortlist)} active shortlist candidates")


if __name__ == "__main__":
    main()
