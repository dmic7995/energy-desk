#!/usr/bin/env python3
"""Fetch 5-year EIA petroleum & natural gas inventory history using EIA_API_KEY
from the environment (never hardcoding or logging secrets).

Builds Saxo/Kemp-style inventory analytics over the rolling 5-year window:
- Latest level, 5-year min/max/avg, and 5-year percentile rank
- Seasonal (week-of-year) historical band (min, max, median, 5-year seasonal mean)
  and seasonal surplus/deficit vs. the 5-year seasonal average (Bcf / kbbl and %)
- Week-over-week net build/draw and year-over-year delta/percentage
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional
sys.path.insert(0, str(Path(__file__).resolve().parent))
import eia_sources as src  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = REPO_ROOT / "data" / "eia" / "inventories_5y.json"
READY_DIR = REPO_ROOT / "data" / "_ready" / "eia_inventories"

# Each series is pinned to one U.S.-total EIA series ID, so no regional rows are mixed in.
# The petroleum route was checked with the desk's key on 2026-12-11 (WCESTUS1 returned weekly U.S. data).
HISTORY_YEARS = 10  # weekly history fetched and kept in "history"
STATS_YEARS = 5     # window for the 5-year band, averages, percentiles and the "series" array

EIA_SERIES = [
    {"id": "crude_commercial", "label": "US Commercial Crude Oil Stocks (ex-SPR)", "route": "petroleum/stoc/wstk/data/",
     "params": {"frequency": "weekly", "data[0]": "value", "facets[series][]": "WCESTUS1"}, "unit_fallback": "thousand barrels"},
    {"id": "crude_spr", "label": "US Strategic Petroleum Reserve (SPR)", "route": "petroleum/stoc/wstk/data/",
     "params": {"frequency": "weekly", "data[0]": "value", "facets[series][]": "WCSSTUS1"}, "unit_fallback": "thousand barrels"},
    {"id": "gasoline_total", "label": "US Total Motor Gasoline Stocks", "route": "petroleum/stoc/wstk/data/",
     "params": {"frequency": "weekly", "data[0]": "value", "facets[series][]": "WGTSTUS1"}, "unit_fallback": "thousand barrels"},
    {"id": "distillate_total", "label": "US Distillate Fuel Oil Stocks", "route": "petroleum/stoc/wstk/data/",
     "params": {"frequency": "weekly", "data[0]": "value", "facets[series][]": "WDISTUS1"}, "unit_fallback": "thousand barrels"},
    {"id": "natural_gas_working", "label": "US Working Natural Gas in Underground Storage (Lower 48)", "route": "natural-gas/stor/wkly/data/",
     "params": {"frequency": "weekly", "data[0]": "value", "facets[series][]": "NW2_EPG0_SWO_R48_BCF"}, "unit_fallback": "Bcf"},
]


def _spec(id_, label, series, routes, unit, group, kind):
    return {"id": id_, "label": label, "route": routes[0], "routes": routes, "group": group, "kind": kind,
            "params": {"frequency": "weekly", "data[0]": "value", "facets[series][]": series}, "unit_fallback": unit}


# Weekly Petroleum Status Report flows and regional gas storage (added 2026-12-31 for the inventories synthesis).
# Each tries EIA's Weekly Supply Estimates route first, then the table-specific route; a series that no route
# returns is recorded as an error (the rest still publish). Verify with: python pipeline/eia_sources.py --probe
SNDW = "petroleum/sum/sndw/data/"
KBD, PCT, MB, BCF = "thousand barrels per day", "percent", "thousand barrels", "Bcf"
EIA_SERIES += [
    _spec("crude_cushing", "Cushing, OK Crude Oil Stocks", "W_EPC0_SAX_YCUOK_MBBL", ["petroleum/stoc/wstk/data/"], MB, "Stocks", "stock"),
    _spec("refinery_utilization", "US Refinery Utilization (% of operable capacity)", "WPULEUS3", [SNDW, "petroleum/pnp/wiup/data/"], PCT, "Refining", "rate"),
    _spec("refinery_crude_inputs", "US Refiner Net Input of Crude Oil", "WCRRIUS2", [SNDW, "petroleum/pnp/wiup/data/"], KBD, "Refining", "flow"),
    _spec("crude_production", "US Field Production of Crude Oil", "WCRFPUS2", [SNDW, "petroleum/crd/crpdn/data/"], KBD, "Supply", "flow"),
    _spec("crude_imports", "US Imports of Crude Oil", "WCRIMUS2", [SNDW, "petroleum/move/wkly/data/"], KBD, "Supply", "flow"),
    _spec("crude_exports", "US Exports of Crude Oil", "WCREXUS2", [SNDW, "petroleum/move/wkly/data/"], KBD, "Supply", "flow"),
    _spec("products_supplied", "US Product Supplied, Total Petroleum Products", "WRPUPUS2", [SNDW, "petroleum/cons/wpsup/data/"], KBD, "Demand", "flow"),
    _spec("gasoline_supplied", "US Product Supplied, Finished Motor Gasoline", "WGFUPUS2", [SNDW, "petroleum/cons/wpsup/data/"], KBD, "Demand", "flow"),
    _spec("distillate_supplied", "US Product Supplied, Distillate Fuel Oil", "WDIUPUS2", [SNDW, "petroleum/cons/wpsup/data/"], KBD, "Demand", "flow"),
] + [_spec(f"gas_storage_{k}", f"Working Gas in Storage, {name}", f"NW2_EPG0_SWO_{r}_BCF", ["natural-gas/stor/wkly/data/"], BCF,
           "Gas storage by region", "stock")
     for k, name, r in (("east", "East Region", "R31"), ("midwest", "Midwest Region", "R32"), ("south_central", "South Central Region", "R33"),
                        ("mountain", "Mountain Region", "R34"), ("pacific", "Pacific Region", "R35"))]
for _s in EIA_SERIES:
    _s.setdefault("group", "Gas storage" if _s["id"] == "natural_gas_working" else "Stocks")
    _s.setdefault("kind", "stock")


def _week_key(period_str: str) -> str:
    """Return MM-DD or ISO week-of-year key for seasonal (Kemp-style) banding."""
    s = str(period_str).strip()
    try:
        dt = datetime.strptime(s[:10], "%Y-%m-%d").date()
        iso_wk = dt.isocalendar().week
        return f"W{iso_wk:02d}"
    except ValueError:
        return s[-3:] if len(s) >= 3 else s


def _median(vals: List[float]) -> Optional[float]:
    if not vals:
        return None
    s = sorted(vals)
    mid = len(s) // 2
    if len(s) % 2 == 1:
        return s[mid]
    return (s[mid - 1] + s[mid]) / 2.0


def _percentile(vals: List[float], target: Optional[float]) -> Optional[float]:
    if not vals or target is None:
        return None
    leq = sum(1 for v in vals if v <= target)
    return round((leq / len(vals)) * 100.0, 1)


def build_seasonal_bands(deduped: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Compute historical week-of-year min/max/median/mean range across the window."""
    grouped: Dict[str, List[float]] = defaultdict(list)
    for pt in deduped:
        wk = _week_key(pt["period"])
        grouped[wk].append(float(pt["value"]))

    bands: List[Dict[str, Any]] = []
    for wk in sorted(grouped.keys()):
        arr = grouped[wk]
        avg_v = sum(arr) / len(arr)
        med_v = _median(arr)
        bands.append({
            "week": wk,
            "obs_years": len(arr),
            "min": round(min(arr), 2),
            "max": round(max(arr), 2),
            "median": round(med_v, 2) if med_v is not None else None,
            "mean": round(avg_v, 2),
        })
    return bands


def _fetch_series(api_key: str, spec: Dict[str, Any], start_date: str, end_date: str) -> Dict[str, Any]:
    """Fetch one series direct from EIA, check it, and build the 5-year analytics."""
    series_id = spec["params"]["facets[series][]"]
    rows, unit_detected, meta = [], None, {}
    for route in spec.get("routes") or [spec["route"]]:   # the first route that returns rows for this series
        rows, unit_detected, meta = src.eia_api(api_key, route, series_id, start_date, end_date)
        if rows:
            spec = {**spec, "route": route}
            break
    if not rows:
        raise ValueError(f"{spec['id']}: no rows for {series_id} on {', '.join(spec.get('routes') or [spec['route']])}")
    cross_check = None
    if spec["id"] == "natural_gas_working":
        try:  # EIA's own release file that morning: adds a week the API lacks, and checks the API
            rel_rows, _, rel_meta = src.eia_release_gas()
            rows, cross_check = src.merge_release(rows, rel_rows)
            cross_check.update(source=rel_meta["url"], release_date=rel_meta.get("release_date"))
        except Exception as exc:
            cross_check = {"status": "release unavailable", "error": src.error_text(exc)}
    quality = src.validate(rows, unit_detected, spec["unit_fallback"], meta.get("server_total"), meta.get("retrieved"))
    if quality["status"] == "fail":
        raise ValueError(f"{spec['id']}: data check failed: {'; '.join(quality['issues'])}")
    if cross_check and cross_check.get("status") == "mismatch":
        raise ValueError(f"{spec['id']}: API and the weekly release disagree: {cross_check['mismatches']}")
    observations = [{"period": p, "value": v} for p, v in rows]

    by_period: Dict[str, float] = {}
    for obs in observations:
        if obs["period"] in by_period and by_period[obs["period"]] != obs["value"]:
            raise ValueError(f"{spec['id']}: more than one value for {obs['period']}; the series filter is not specific enough")
        by_period[obs["period"]] = obs["value"]
    history = [{"period": p, "value": by_period[p]} for p in sorted(by_period.keys())]
    return series_stats(spec, history, unit_detected or spec["unit_fallback"], meta, quality, cross_check)


def series_stats(spec: Dict[str, Any], history: List[Dict[str, Any]], unit_detected: Optional[str], meta: Dict[str, Any],
                 quality: Optional[Dict[str, Any]] = None, cross_check: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The 5-year seasonal analytics for one weekly series (fetched or derived): band, latest, changes, percentile."""
    # Statistics and the seasonal band use the latest 5 years; the full 10-year history is kept
    # separately ("history") for longer research charts.
    if history:
        cutoff = (datetime.fromisoformat(history[-1]["period"]) - timedelta(days=365 * STATS_YEARS + 7)).date().isoformat()
        deduped = [x for x in history if x["period"] > cutoff]
    else:
        deduped = []

    latest = deduped[-1] if deduped else None
    prev = deduped[-2] if len(deduped) >= 2 else None
    wow_delta = round(latest["value"] - prev["value"], 2) if (latest and prev) else None

    yoy_delta = None
    yoy_pct = None
    if len(deduped) >= 52:
        prev_yr = deduped[-52]["value"]
        if latest and prev_yr != 0:
            yoy_delta = round(latest["value"] - prev_yr, 2)
            yoy_pct = round(((latest["value"] - prev_yr) / abs(prev_yr)) * 100.0, 2)

    seasonal_bands = build_seasonal_bands(deduped)
    band_by_wk = {b["week"]: b for b in seasonal_bands}

    seasonal_vs_avg = None
    seasonal_vs_avg_pct = None
    seasonal_range_pct = None
    if latest:
        wk = _week_key(latest["period"])
        b_match = band_by_wk.get(wk)
        if b_match and isinstance(b_match.get("mean"), (int, float)) and b_match["mean"] != 0:
            mean_val = float(b_match["mean"])
            seasonal_vs_avg = round(latest["value"] - mean_val, 2)
            seasonal_vs_avg_pct = round(((latest["value"] - mean_val) / abs(mean_val)) * 100.0, 2)
            b_min = float(b_match["min"])
            b_max = float(b_match["max"])
            if b_max > b_min:
                seasonal_range_pct = round(((latest["value"] - b_min) / (b_max - b_min)) * 100.0, 1)

    # Enrich each point with seasonal 5y mean & band bounds for chart rendering
    enriched_series: List[Dict[str, Any]] = []
    for pt in deduped:
        wk = _week_key(pt["period"])
        b_info = band_by_wk.get(wk) or {}
        s_mean = b_info.get("mean")
        s_diff = round(pt["value"] - float(s_mean), 2) if isinstance(s_mean, (int, float)) else None
        enriched_series.append({
            "period": pt["period"],
            "week": wk,
            "value": pt["value"],
            "seasonal_mean_5y": s_mean,
            "seasonal_min_5y": b_info.get("min"),
            "seasonal_max_5y": b_info.get("max"),
            "seasonal_diff_5y": s_diff,
        })

    vals = [x["value"] for x in deduped]
    cur_val = latest["value"] if latest else None
    return {
        "id": spec["id"],
        "label": spec["label"],
        "route": spec.get("route"),
        "group": spec.get("group", "Stocks"),
        "kind": spec.get("kind", "stock"),
        "unit": unit_detected or spec.get("unit_fallback"),
        "observations_count": len(deduped),
        "history_count": len(history),
        "history_start": history[0]["period"] if history else None,
        "latest_period": latest["period"] if latest else None,
        "latest_value": cur_val,
        "wow_delta": wow_delta,
        "min_5y": round(min(vals), 2) if vals else None,
        "max_5y": round(max(vals), 2) if vals else None,
        "avg_5y": round(sum(vals) / len(vals), 2) if vals else None,
        "percentile_5y": _percentile(vals, cur_val),
        "seasonal_vs_avg": seasonal_vs_avg,
        "seasonal_vs_avg_pct": seasonal_vs_avg_pct,
        "seasonal_band_pct": seasonal_range_pct,
        "yoy_delta": yoy_delta,
        "yoy_pct": yoy_pct,
        "seasonal_bands": seasonal_bands,
        "series": enriched_series,
        "history": history,
        "source": meta["source"],
        "provenance": {**meta, "frequency": "weekly (week ending Friday)", "seasonal_adjustment": "not seasonally adjusted",
                       "vintage": "latest published (EIA revises past weeks in place)"},
        "quality": quality,
        "cross_check": cross_check,
    }


def main() -> int:
    api_key = (os.environ.get("EIA_API_KEY") or os.environ.get("EIA_USER_AGENT") or "").strip()
    if not api_key:
        print("ERROR: set EIA_API_KEY (or EIA_USER_AGENT).", file=sys.stderr)
        return 2

    now_utc = datetime.now(timezone.utc)
    end_dt = now_utc.date()
    start_dt = end_dt - timedelta(days=365 * HISTORY_YEARS + 14)
    start_str = start_dt.isoformat()
    end_str = end_dt.isoformat()

    series_map: Dict[str, Any] = {}
    errors: List[Dict[str, str]] = []
    try:  # a failed fetch keeps the last good series instead of blanking it
        previous = (json.loads(OUT_JSON.read_text(encoding="utf-8")).get("series") or {}) if OUT_JSON.exists() else {}
    except Exception:
        previous = {}

    for spec in EIA_SERIES:
        try:
            fresh = _fetch_series(api_key, spec, start_str, end_str)
            prev = previous.get(spec["id"]) or {}
            if prev.get("latest_period") and fresh.get("latest_period") and (
                    fresh["latest_period"] < prev["latest_period"]
                    or (fresh.get("history_count") or 0) < 0.95 * (prev.get("history_count") or 0)):
                raise ValueError(f"{spec['id']}: new data is older or shorter than the stored data "
                                 f"({fresh['latest_period']}, {fresh.get('history_count')} weeks vs "
                                 f"{prev['latest_period']}, {prev.get('history_count')} weeks)")
            series_map[spec["id"]] = fresh
        except Exception as exc:
            errors.append({"id": spec["id"], "error": src.error_text(exc, api_key)})
            prev = previous.get(spec["id"])
            if prev and prev.get("latest_period"):
                series_map[spec["id"]] = {**prev, "stale": True, "stale_reason": "fetch or check failed; last good data kept"}
                continue
            series_map[spec["id"]] = {
                "id": spec["id"],
                "label": spec["label"],
                "route": spec["route"],
                "unit": spec["unit_fallback"],
                "observations_count": 0,
                "latest_period": None,
                "latest_value": None,
                "wow_delta": None,
                "min_5y": None,
                "max_5y": None,
                "avg_5y": None,
                "percentile_5y": None,
                "seasonal_vs_avg": None,
                "seasonal_vs_avg_pct": None,
                "seasonal_band_pct": None,
                "yoy_delta": None,
                "yoy_pct": None,
                "seasonal_bands": [],
                "series": [],
                "status": "error",
            }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    output_doc = {
        "generated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window_start": (end_dt - timedelta(days=365 * STATS_YEARS + 14)).isoformat(),
        "history_start": start_str,
        "window_end": end_str,
        "methodology": "Saxo/Kemp-style 5-year seasonal range/mean banding, weekly build/draw, and surplus/deficit analytics over the latest 5 years; 10 years of weekly history in each series' \"history\"",
        "source": "U.S. Energy Information Administration (EIA) Open Data API v2; natural gas also checked against EIA's Weekly Natural Gas Storage Report (ir.eia.gov/ngs/wngsr.json)",
        "provenance": {"accessed_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"), "user_agent": src.UA["User-Agent"],
                       "api": "https://api.eia.gov/v2/", "release": src.WNGSR,
                       "checks": "duplicates, gaps > 8 days, 5 identical weeks, robust-z > 8 week-over-week moves, units, "
                                 "server row count, release cross-check (gas), never older or shorter than stored data"},
        "series": series_map,
        "errors": errors,
    }
    OUT_JSON.write_text(json.dumps(output_doc, indent=2), encoding="utf-8")

    READY_DIR.mkdir(parents=True, exist_ok=True)
    ready_doc = {
        "stage": "eia_inventories",
        "date": end_str,
        "tz": "UTC",
        "produced_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "produced_by": "actions" if os.environ.get("GITHUB_ACTIONS") else "claude",
        "files": ["data/eia/inventories_5y.json"],
        "rows": {k: v.get("observations_count", 0) for k, v in series_map.items()},
        "unreachable": [e["id"] for e in errors],
        "notes": "EIA Open Data API v2, 5-year weekly window",
    }
    (READY_DIR / f"{end_str}.json").write_text(json.dumps(ready_doc, indent=2), encoding="utf-8")

    print(
        f"Fetched EIA 5-year inventories ({start_str} to {end_str}): "
        f"{len(EIA_SERIES) - len(errors)}/{len(EIA_SERIES)} series succeeded -> {OUT_JSON}"
    )
    for e in errors:  # the key is already masked in each message
        print(f"  {e['id']}: {e['error'][:300]}", file=sys.stderr)
    return 1 if errors and len(errors) == len(EIA_SERIES) else 0


if __name__ == "__main__":
    raise SystemExit(main())
