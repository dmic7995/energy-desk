#!/usr/bin/env python3
"""Fetch & cache macro deflators (CPI, full NAICS/WPU Energy PPIs from 2017-01 through
latest 2026 print, PLUS business-model-calibrated Custom Composite & Spliced Deflators)
using BLS Public API v1 (single fast batch request, zero key) + Fincept scripts.

Caches to data/fincept/macro_deflators.json with explicit vintage_date, component series,
weights, and normalization base (2018-01 = 100 for custom composites) so every Mensura
brief and PPI Reconciliation workbook records exact BLS/FRED series IDs and construction math.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline.fincept_bridge import find_scripts_dir, run_fincept_script

CACHE_PATH = REPO_ROOT / "data" / "fincept" / "macro_deflators.json"
BLS_PUBLIC_V1_URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"

# Canonical key -> (native BLS series ID, human title)
# All fetched from 2017-01 through current year (10-year BLS Public v1 window -> 118+ months)
BLS_DEFLATOR_MAP: Dict[str, Tuple[str, str]] = {
    "CPIAUCSL": ("CUSR0000SA0", "CPI-U All Urban Consumers SA (BLS CUSR0000SA0 / FRED CPIAUCSL)"),
    "CPI_WATER_SEWER": ("CUSR0000SEHG", "CPI-U: Water, Sewer & Trash Collection Services (BLS CUSR0000SEHG)"),
    "PCU21112111": ("PCU2111--2111--", "PPI: Oil & Gas Extraction Blended (BLS PCU2111--2111-- / FRED PCU21112111)"),
    "WPU0561": ("WPU0561", "PPI: Crude Petroleum Domestic Production (BLS WPU0561)"),
    "PCU211211": ("WPU0531", "PPI: Natural Gas Wellhead Commodity (BLS WPU0531)"),
    "WPU0532": ("WPU0532", "PPI: Natural Gas Liquids / LPG (BLS WPU0532)"),
    "PCU324110324110": ("PCU324110324110", "PPI: Petroleum Refineries (NAICS 324110)"),
    "PCU213111213111": ("PCU213111213111", "PPI: Drilling Oil & Gas Wells (NAICS 213111)"),
    "PCU213112213112": ("PCU213112213112", "PPI: Support Activities for Oil & Gas Operations (NAICS 213112)"),
    "PCU486110486110": ("PCU486110486110", "PPI: Pipeline Transportation of Crude Oil (NAICS 486110)"),
    "PCU486210486210": ("PCU486210486210", "PPI: Pipeline Transportation of Natural Gas (NAICS 486210, begins 2022-05)"),
    "PCU221210221210": ("PCU221210221210", "PPI: Natural Gas Distribution (NAICS 221210)"),
    "PCU483111483111": ("PCU483111483111", "PPI: Deep Sea Freight Transportation (NAICS 483111)"),
    "WPUIP2311001": ("WPUIP2311001", "PPI: Inputs to Nonresidential Construction (BLS WPUIP2311001)"),
    "PCU325193325193": ("PCU325193325193", "PPI: Ethyl Alcohol / Ethanol Manufacturing (NAICS 325193)"),
    "PCU325180325180": ("PCU325180325180", "PPI: Other Basic Inorganic Chemicals (NAICS 325180)"),
    "PCU481211481211": ("PCU481211481211", "PPI: Nonscheduled Chartered Air Transportation (NAICS 481211)"),
    # Coal: NACCO (NC) mines lignite under contracts priced per ton, so its own output price is coal.
    "PCU21212121": ("PCU2121--2121--", "PPI: Coal Mining (BLS PCU2121--2121-- / NAICS 2121)"),
    "WPU051": ("WPU051", "PPI: Coal (BLS commodity WPU051)"),
    "PCU531120531120": ("PCU531120531120", "PPI: Lessors of Nonresidential Buildings / Surface Leasing (NAICS 531120)"),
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
        timeout=25,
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
                d = (row.get("date") or row.get("DATE") or row.get("observation_date") or row.get("month") or "").strip()
                v = (row.get("cpi") or row.get("CPIAUCSL") or row.get("value") or "").strip()
                if d and v:
                    try:
                        out[d[:7]] = float(v)
                    except ValueError:
                        pass
    except Exception:
        pass
    return out


def _build_spliced_gas_pipe(series_out: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Splice PCU486210486210 (begins 2022-05) smoothly back to 2017-01 using PCU221210221210
    at the exact 2022-05 overlap ratio so Q1 2018-Q1 2022 gas midstream quarters have full coverage."""
    pipe = (series_out.get("PCU486210486210") or {}).get("monthly") or {}
    dist = (series_out.get("PCU221210221210") or {}).get("monthly") or {}
    if not pipe and not dist:
        return None
    if not pipe:
        monthly = dict(dist)
    elif not dist:
        monthly = dict(pipe)
    else:
        first_pipe = sorted(pipe.keys())[0]
        anchor_pipe = pipe[first_pipe]
        anchor_dist = dist.get(first_pipe)
        scale = (anchor_pipe / anchor_dist) if (anchor_dist and anchor_dist > 0) else 1.0
        monthly = {}
        for ym, val in sorted(dist.items()):
            if ym < first_pipe:
                monthly[ym] = round(val * scale, 4)
        for ym, val in sorted(pipe.items()):
            monthly[ym] = val
    dates = sorted(monthly.keys())
    return {
        "title": "Spliced Gas Pipeline & Storage PPI (PCU486210486210 2022-05+ spliced onto PCU221210221210 2017-01..2022-04)",
        "bls_id": "CUSTOM_GAS_PIPE_SPLICED",
        "provider": "custom_spliced_bls",
        "is_custom": True,
        "components": [
            {"series": "PCU486210486210", "weight": 1.0, "window": "2022-05+", "label": "Pipeline Transportation of Natural Gas (NAICS 486210)"},
            {"series": "PCU221210221210", "weight": 1.0, "window": "2017-01..2022-04 (ratio-spliced)", "label": "Natural Gas Distribution (NAICS 221210)"},
        ],
        "start": dates[0],
        "end": dates[-1],
        "latest": monthly[dates[-1]],
        "monthly": monthly,
    }


def _build_composite(
    series_out: Dict[str, Dict[str, Any]],
    canon_id: str,
    title: str,
    weights: List[Tuple[str, float, str]],
    base_ym: str = "2018-01",
) -> Optional[Dict[str, Any]]:
    """Construct a scale-invariant custom composite deflator by rebasing each component
    to 100.0 at `base_ym` (2018-01) before computing the weighted average."""
    comp_maps: List[Tuple[str, float, str, Dict[str, float], float]] = []
    common_yms: Optional[set] = None
    for sid, w, label in weights:
        m = (series_out.get(sid) or {}).get("monthly") or {}
        if not m:
            return None
        bval = m.get(base_ym) or m.get(sorted(m.keys())[0])
        if not bval or bval <= 0:
            return None
        comp_maps.append((sid, w, label, m, bval))
        yms = set(m.keys())
        common_yms = yms if common_yms is None else (common_yms & yms)
    if not common_yms:
        return None
    w_sum = sum(w for _, w, _, _, _ in comp_maps)
    monthly: Dict[str, float] = {}
    for ym in sorted(common_yms):
        val = sum((w / w_sum) * (m[ym] / bval * 100.0) for _, w, _, m, bval in comp_maps)
        monthly[ym] = round(val, 4)
    dates = sorted(monthly.keys())
    return {
        "title": title,
        "bls_id": canon_id,
        "provider": f"custom_composite_bls (base {base_ym}=100)",
        "is_custom": True,
        "base_ym": base_ym,
        "components": [
            {"series": sid, "weight": round(w / w_sum, 4), "label": label}
            for sid, w, label, _, _ in comp_maps
        ],
        "start": dates[0],
        "end": dates[-1],
        "latest": monthly[dates[-1]],
        "monthly": monthly,
    }


def _add_custom_composites(series_out: Dict[str, Dict[str, Any]]) -> None:
    spliced = _build_spliced_gas_pipe(series_out)
    if spliced:
        series_out["CUSTOM_GAS_PIPE_SPLICED"] = spliced

    composites = [
        (
            "CUSTOM_GAS_NGL",
            "Custom Gas + NGL Producer PPI (65% WPU0531 Natural Gas + 35% WPU0532 NGLs, 2018-01=100)",
            [
                ("PCU211211", 0.65, "Natural Gas Wellhead (WPU0531)"),
                ("WPU0532", 0.35, "Natural Gas Liquids / LPG (WPU0532)"),
            ],
        ),
        (
            "CUSTOM_OIL_GAS_ROYALTY",
            "Custom Oil & Gas Royalty Basket PPI (70% WPU0561 Crude + 30% WPU0531 Natural Gas, 2018-01=100)",
            [
                ("WPU0561", 0.70, "Crude Petroleum Domestic (WPU0561)"),
                ("PCU211211", 0.30, "Natural Gas Wellhead (WPU0531)"),
            ],
        ),
        (
            "CUSTOM_INTEGRATED_OG",
            "Custom Integrated Oil & Refining PPI (65% WPU0561 Crude + 35% PCU324110324110 Refining, 2018-01=100)",
            [
                ("WPU0561", 0.65, "Crude Petroleum Domestic (WPU0561)"),
                ("PCU324110324110", 0.35, "Petroleum Refineries (NAICS 324110)"),
            ],
        ),
        (
            "CUSTOM_CHEM_OFS",
            "Custom Completion Fluids & Oilfield Services PPI (50% PCU325180325180 Inorganic Chemicals + 50% PCU213112213112 OFS, 2018-01=100)",
            [
                ("PCU325180325180", 0.50, "Basic Inorganic Chemicals / Brines (NAICS 325180)"),
                ("PCU213112213112", 0.50, "Support Activities for Oil & Gas (NAICS 213112)"),
            ],
        ),
        (
            "CUSTOM_OFFSHORE_AVIATION",
            "Custom Offshore Energy Aviation PPI (60% PCU481211481211 Nonscheduled Air Charter + 40% PCU213112213112 OFS, 2018-01=100)",
            [
                ("PCU481211481211", 0.60, "Nonscheduled Chartered Air Transport (NAICS 481211)"),
                ("PCU213112213112", 0.40, "Support Activities for Oil & Gas (NAICS 213112)"),
            ],
        ),
        (
            "CUSTOM_GAS_PIPE_NGL",
            "Custom Gas Pipeline + NGL Processing PPI (55% Spliced Gas Pipeline + 45% WPU0532 NGLs, 2018-01=100)",
            [
                ("CUSTOM_GAS_PIPE_SPLICED", 0.55, "Gas Pipeline & Distribution Spliced PPI"),
                ("WPU0532", 0.45, "Natural Gas Liquids / LPG (WPU0532)"),
            ],
        ),
        (
            "CUSTOM_MIDSTREAM_REFINING",
            "Custom Midstream + Refining PPI (50% PCU324110324110 Refining + 50% Spliced Gas Pipeline, 2018-01=100)",
            [
                ("PCU324110324110", 0.50, "Petroleum Refineries (NAICS 324110)"),
                ("CUSTOM_GAS_PIPE_SPLICED", 0.50, "Gas Pipeline & Distribution Spliced PPI"),
            ],
        ),
        (
            "CUSTOM_WATER_MIDSTREAM",
            "Custom Produced-Water Midstream PPI (60% PCU213112213112 Oilfield Ops Support + 40% CUSR0000SEHG Water Services, 2018-01=100)",
            [
                ("PCU213112213112", 0.60, "Support Activities for Oil & Gas (NAICS 213112)"),
                ("CPI_WATER_SEWER", 0.40, "Water & Sewer Infrastructure Services (CUSR0000SEHG)"),
            ],
        ),
        (
            "CUSTOM_SURFACE_LAND_WATER",
            "Custom Permian Surface & Water Land Management PPI (50% PCU531120531120 Commercial Leasing + 50% CUSR0000SEHG Water Services, 2018-01=100)",
            [
                ("PCU531120531120", 0.50, "Lessors of Nonresidential Real Estate (NAICS 531120)"),
                ("CPI_WATER_SEWER", 0.50, "Water & Sewer Infrastructure Services (CUSR0000SEHG)"),
            ],
        ),
        (
            "CUSTOM_PIPE_CONSTRUCTION",
            "Custom Pipeline & Energy Construction PPI (65% WPUIP2311001 Nonresidential Construction Inputs + 35% PCU213112213112 OFS, 2018-01=100)",
            [
                ("WPUIP2311001", 0.65, "Inputs to Nonresidential Construction (WPUIP2311001)"),
                ("PCU213112213112", 0.35, "Support Activities for Oil & Gas (NAICS 213112)"),
            ],
        ),
    ]
    for cid, title, weights in composites:
        built = _build_composite(series_out, cid, title, weights)
        if built:
            series_out[cid] = built


def get_macro_deflators(force_refresh: bool = False, max_age_hours: int = 24) -> Dict[str, Any]:
    """Load cached macro deflators or refresh via BLS Public API v1 + custom composites."""
    if not force_refresh and CACHE_PATH.exists():
        try:
            doc = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
            ts = doc.get("fetched_at")
            if ts:
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                age_h = (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0
                if (
                    age_h < max_age_hours
                    and isinstance(doc.get("series"), dict)
                    and "CUSTOM_GAS_PIPE_SPLICED" in doc["series"]
                    and "PCU325193325193" in doc["series"]
                ):
                    return doc
        except Exception:
            pass

    sdir = find_scripts_dir()
    series_out: Dict[str, Dict[str, Any]] = {}
    errors: Dict[str, str] = {}

    cur_year = datetime.now(timezone.utc).year
    start_year = min(2017, cur_year - 9)
    bls_ids = [bls_id for bls_id, _ in BLS_DEFLATOR_MAP.values()]
    bls_fetched: Dict[str, Dict[str, float]] = {}
    try:
        bls_fetched = _fetch_bls_public_batch(bls_ids, start_year, cur_year)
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
                "is_custom": False,
                "start": dates[0],
                "end": dates[-1],
                "latest": data_map[dates[-1]],
                "monthly": data_map,
            }
        else:
            errors[canon_id] = f"No observations returned for {bls_id}"

    # Build all spliced & custom business-model composite deflators (2017-01..latest)
    _add_custom_composites(series_out)

    # Optional M2SL via Fincept fred_data.py if FRED_API_KEY is configured
    if os.environ.get("FRED_API_KEY") and sdir:
        res = run_fincept_script("fred_data.py", ["series", "M2SL", "2017-01-01"], timeout=20, scripts_dir=sdir)
        if res["ok"] and isinstance(res["data"], dict):
            m2_m = {str(o["date"])[:7]: float(o["value"]) for o in (res["data"].get("observations") or []) if o.get("date") and o.get("value") is not None}
            if m2_m:
                ds = sorted(m2_m.keys())
                series_out["M2SL"] = {
                    "title": "M2 Money Stock (Billions USD, SA)",
                    "provider": "fincept_fred_data.py",
                    "is_custom": False,
                    "start": ds[0],
                    "end": ds[-1],
                    "latest": m2_m[ds[-1]],
                    "monthly": m2_m,
                }

    now = datetime.now(timezone.utc)
    doc = {
        "fetched_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "vintage_date": now.strftime("%Y-%m-%d"),
        "series": series_out,
        "errors": errors,
    }
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return doc


if __name__ == "__main__":
    force = "--refresh" in sys.argv
    d = get_macro_deflators(force_refresh=force)
    print(f"Macro deflators vintage {d['vintage_date']}: {len(d['series'])} series (errors={len(d['errors'])})")
    for k, v in sorted(d["series"].items()):
        tag = "CUSTOM" if v.get("is_custom") else "BLS   "
        print(f"  [{tag}] {k:26s}: {v['start']} -> {v['end']} ({len(v['monthly']):3d} mos, latest={v['latest']:.2f})")
    if d["errors"]:
        print("Errors:", d["errors"])
