#!/usr/bin/env python3
"""Fetch & cache macro deflators (CPI, NAICS Energy PPIs) and live commodity/rate
benchmarks using Fincept scripts (fred_data.py, bls_data.py, equity_research_data.py,
yfinance_data.py) plus BLS Public API v1 (single fast batch request, zero key).

Caches to data/fincept/macro_deflators.json with explicit vintage_date so every
Mensura brief records exact BLS/FRED series IDs and download vintage.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.fincept_bridge import find_scripts_dir, run_fincept_script

CACHE_PATH = REPO_ROOT / "data" / "fincept" / "macro_deflators.json"
BLS_PUBLIC_V1_URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"

# Canonical key -> (native BLS series ID, human title)
# Canonical keys match Daniel's Seeking Alpha workbooks (CPIAUCSL, PCU324110324110, PCU21112111, etc.)
BLS_DEFLATOR_MAP: Dict[str, tuple[str, str]] = {
    "CPIAUCSL": ("CUSR0000SA0", "CPI-U All Urban Consumers SA (BLS CUSR0000SA0 / FRED CPIAUCSL)"),
    "PCU324110324110": ("PCU324110324110", "PPI: Petroleum Refineries (NAICS 324110)"),
    "PCU21112111": ("PCU2111--2111--", "PPI: Oil & Gas Extraction (BLS PCU2111--2111-- / FRED PCU21112111)"),
    "PCU211211": ("WPU0531", "PPI: Natural Gas Extraction / Commodity (BLS WPU0531)"),
    "WPU0561": ("WPU0561", "PPI: Crude Petroleum Domestic Production (BLS WPU0561)"),
    "PCU213112213112": ("PCU213112213112", "PPI: Support Activities for Oil & Gas Operations (NAICS 213112)"),
    "PCU483111483111": ("PCU483111483111", "PPI: Deep Sea Freight Transportation (NAICS 483111)"),
    "PCU486210486210": ("PCU486210486210", "PPI: Pipeline Transportation of Natural Gas (NAICS 486210)"),
}


def _fetch_bls_public_batch(bls_ids: List[str], start_year: int, end_year: int) -> Dict[str, Dict[str, float]]:
    """Fetch up to 25 BLS series in one fast POST (10-year window max on public v1)."""
    payload = {
        "seriesid": bls_ids,
        "startyear": str(start_year),
        "endyear": str(end_year),
    }
    resp = requests.post(
        BLS_PUBLIC_V1_URL,
        json=payload,
        headers={"User-Agent": "EnergyDeskResearch/1.0", "Content-Type": "application/json"},
        timeout=20,
    )
    resp.raise_for_status()
    body = resp.json()
    out: Dict[str, Dict[str, float]] = {}
    for s in (body.get("Results") or {}).get("series") or []:
        sid = s.get("seriesID")
        if not sid:
            continue
        m: Dict[str, float] = {}
        for row in s.get("data") or []:
            yr = str(row.get("year") or "")
            per = str(row.get("period") or "")
            if not (per.startswith("M") and per != "M13"):
                continue
            try:
                mo = int(per[1:])
                val = float(row.get("value"))
            except (TypeError, ValueError):
                continue
            m[f"{yr}-{mo:02d}"] = val
        if m:
            out[sid] = m
    return out


def _load_local_cpi_fallback() -> Dict[str, float]:
    p = REPO_ROOT / "data" / "cpi.csv"
    out: Dict[str, float] = {}
    if not p.exists():
        return out
    try:
        with p.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                d = (row.get("date") or row.get("DATE") or row.get("observation_date") or "").strip()
                v = (row.get("cpi") or row.get("CPIAUCSL") or row.get("value") or "").strip()
                if d and v:
                    try:
                        out[d[:7]] = float(v)
                    except ValueError:
                        pass
    except Exception:
        pass
    return out


def get_macro_deflators(force_refresh: bool = False, max_age_hours: int = 24) -> Dict[str, Any]:
    """Load cached macro deflators or refresh via BLS Public API v1 + Fincept scripts."""
    if not force_refresh and CACHE_PATH.exists():
        try:
            doc = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
            ts = doc.get("fetched_at")
            if ts:
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                age_h = (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0
                if age_h < max_age_hours and isinstance(doc.get("series"), dict) and len(doc["series"]) >= 6:
                    return doc
        except Exception:
            pass

    sdir = find_scripts_dir()
    series_out: Dict[str, Dict[str, Any]] = {}
    errors: Dict[str, str] = {}

    cur_year = datetime.now(timezone.utc).year
    bls_ids = [bls_id for bls_id, _ in BLS_DEFLATOR_MAP.values()]
    bls_fetched: Dict[str, Dict[str, float]] = {}
    try:
        bls_fetched = _fetch_bls_public_batch(bls_ids, cur_year - 8, cur_year)
    except Exception as exc:
        errors["bls_batch"] = str(exc)

    for canon_id, (bls_id, title) in BLS_DEFLATOR_MAP.items():
        data_map = bls_fetched.get(bls_id) or {}
        provider = f"bls_public_v1 ({bls_id})" if data_map else None
        if not data_map and canon_id == "CPIAUCSL":
            data_map = _load_local_cpi_fallback()
            provider = "local_data_cpi_csv"
        if data_map:
            dates = sorted(data_map.keys())
            series_out[canon_id] = {
                "title": title,
                "bls_id": bls_id,
                "provider": provider,
                "start": dates[0],
                "end": dates[-1],
                "latest": data_map[dates[-1]],
                "monthly": data_map,
            }
        else:
            errors[canon_id] = f"No observations returned for {bls_id}"

    # Optional M2SL via Fincept fred_data.py if FRED_API_KEY is configured
    if os.environ.get("FRED_API_KEY") and sdir:
        res = run_fincept_script("fred_data.py", ["series", "M2SL", "2018-01-01"], timeout=20, scripts_dir=sdir)
        if res["ok"] and isinstance(res["data"], dict):
            m2_m = {str(o["date"])[:7]: float(o["value"]) for o in (res["data"].get("observations") or []) if o.get("date") and o.get("value") is not None}
            if m2_m:
                ds = sorted(m2_m.keys())
                series_out["M2SL"] = {
                    "title": "M2 Money Stock (Billions USD, SA)",
                    "provider": "fincept_fred_data.py",
                    "start": ds[0],
                    "end": ds[-1],
                    "latest": m2_m[ds[-1]],
                    "monthly": m2_m,
                }

    # Fetch live 10Y US Treasury risk-free rate via Fincept equity_research_data.py
    rf_info: Dict[str, Any] = {}
    if sdir:
        rfr = run_fincept_script("equity_research_data.py", ["risk_free", "USD"], timeout=25, scripts_dir=sdir)
        if rfr["ok"] and isinstance(rfr["data"], dict):
            rf_info = rfr["data"]

    # Fetch live commodity & ETF benchmarks via Fincept yfinance_data.py batch_quotes
    bench_syms = ["CL=F", "BZ=F", "NG=F", "GC=F", "SI=F", "XLE", "XOP", "OIH", "SPY", "RSP", "^TNX", "DX-Y.NYB"]
    bench_quotes: Dict[str, Any] = {}
    if sdir:
        bq = run_fincept_script("yfinance_data.py", ["batch_quotes", *bench_syms], timeout=35, scripts_dir=sdir)
        if bq["ok"] and isinstance(bq["data"], list):
            for row in bq["data"]:
                if isinstance(row, dict) and row.get("symbol"):
                    bench_quotes[row["symbol"]] = row

    now_utc = datetime.now(timezone.utc)
    doc = {
        "vintage_date": now_utc.strftime("%Y-%m-%d"),
        "fetched_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "risk_free_usd": rf_info,
        "benchmarks": bench_quotes,
        "series": series_out,
        "errors": errors,
    }
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return doc


if __name__ == "__main__":
    doc = get_macro_deflators(force_refresh="--force" in sys.argv)
    print(f"Macro deflators vintage {doc['vintage_date']}: {len(doc['series'])} series, {len(doc['benchmarks'])} benchmarks, errors={list(doc['errors'].keys())}")
