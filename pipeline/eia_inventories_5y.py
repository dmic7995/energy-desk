#!/usr/bin/env python3
"""Fetch 5-year EIA petroleum & natural gas inventory history using EIA_API_KEY
from the environment (never hardcoding or logging secrets).

Reads EIA_API_KEY from the environment and queries EIA API v2 endpoints for
commercial crude stocks, SPR crude stocks, total motor gasoline, distillate fuel oil,
and working natural gas in underground storage over a rolling 5-year window.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = REPO_ROOT / "data" / "eia" / "inventories_5y.json"
READY_DIR = REPO_ROOT / "data" / "_ready" / "eia_inventories"

EIA_SERIES = [
    {
        "id": "crude_commercial",
        "label": "US Commercial Crude Oil Stocks (ex-SPR)",
        "route": "petroleum/stoc/wstl/data/",
        "params": {
            "frequency": "weekly",
            "data[0]": "value",
            "facets[product][]": "EPC0",
            "facets[process][]": "SAX",
        },
        "unit_fallback": "thousand barrels",
    },
    {
        "id": "crude_spr",
        "label": "US Strategic Petroleum Reserve (SPR)",
        "route": "petroleum/stoc/wstl/data/",
        "params": {
            "frequency": "weekly",
            "data[0]": "value",
            "facets[product][]": "EPC0",
            "facets[process][]": "SAS",
        },
        "unit_fallback": "thousand barrels",
    },
    {
        "id": "gasoline_total",
        "label": "US Total Motor Gasoline Stocks",
        "route": "petroleum/stoc/wstl/data/",
        "params": {
            "frequency": "weekly",
            "data[0]": "value",
            "facets[product][]": "EPM0F",
        },
        "unit_fallback": "thousand barrels",
    },
    {
        "id": "distillate_total",
        "label": "US Distillate Fuel Oil Stocks",
        "route": "petroleum/stoc/wstl/data/",
        "params": {
            "frequency": "weekly",
            "data[0]": "value",
            "facets[product][]": "EPD0",
        },
        "unit_fallback": "thousand barrels",
    },
    {
        "id": "natural_gas_working",
        "label": "US Working Natural Gas in Underground Storage",
        "route": "natural-gas/stor/wkly/data/",
        "params": {
            "frequency": "weekly",
            "data[0]": "value",
        },
        "unit_fallback": "Bcf",
    },
]


def _fetch_series(api_key: str, spec: Dict[str, Any], start_date: str, end_date: str) -> Dict[str, Any]:
    query: List[tuple[str, str]] = [
        ("api_key", api_key),
        ("frequency", spec["params"]["frequency"]),
        ("data[0]", spec["params"]["data[0]"]),
        ("start", start_date),
        ("end", end_date),
        ("sort[0][column]", "period"),
        ("sort[0][direction]", "asc"),
        ("length", "5000"),
    ]
    for k, v in spec["params"].items():
        if k not in ("frequency", "data[0]"):
            query.append((k, v))

    url = f"https://api.eia.gov/v2/{spec['route']}?{urlencode(query)}"
    req = Request(url, headers={"Accept": "application/json", "User-Agent": "dmic7995-energy-desk/1.0"})
    with urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    rows_raw = ((payload.get("response") or {}).get("data")) or []
    observations: List[Dict[str, Any]] = []
    unit_detected: Optional[str] = None

    for r in rows_raw:
        period = str(r.get("period") or "").strip()
        val_raw = r.get("value")
        if not period or val_raw is None:
            continue
        try:
            val = float(val_raw)
        except (TypeError, ValueError):
            continue
        if not unit_detected and r.get("units"):
            unit_detected = str(r["units"]).strip()
        observations.append({"period": period, "value": val})

    # Deduplicate by period preserving last observation
    by_period: Dict[str, float] = {}
    for obs in observations:
        by_period[obs["period"]] = obs["value"]
    deduped = [{"period": p, "value": by_period[p]} for p in sorted(by_period.keys())]

    latest = deduped[-1] if deduped else None
    yoy_delta = None
    yoy_pct = None
    if len(deduped) >= 52:
        prev_yr = deduped[-52]["value"]
        if latest and prev_yr != 0:
            yoy_delta = round(latest["value"] - prev_yr, 2)
            yoy_pct = round(((latest["value"] - prev_yr) / abs(prev_yr)) * 100.0, 2)

    vals = [x["value"] for x in deduped]
    return {
        "id": spec["id"],
        "label": spec["label"],
        "route": spec["route"],
        "unit": unit_detected or spec["unit_fallback"],
        "observations_count": len(deduped),
        "latest_period": latest["period"] if latest else None,
        "latest_value": latest["value"] if latest else None,
        "min_5y": round(min(vals), 2) if vals else None,
        "max_5y": round(max(vals), 2) if vals else None,
        "avg_5y": round(sum(vals) / len(vals), 2) if vals else None,
        "yoy_delta": yoy_delta,
        "yoy_pct": yoy_pct,
        "series": deduped,
    }


def main() -> int:
    api_key = (os.environ.get("EIA_API_KEY") or "").strip()
    if not api_key:
        print("ERROR: EIA_API_KEY environment variable is not set.", file=sys.stderr)
        return 2

    now_utc = datetime.now(timezone.utc)
    end_dt = now_utc.date()
    start_dt = end_dt - timedelta(days=365 * 5 + 14)
    start_str = start_dt.isoformat()
    end_str = end_dt.isoformat()

    series_map: Dict[str, Any] = {}
    errors: List[Dict[str, str]] = []

    for spec in EIA_SERIES:
        try:
            series_map[spec["id"]] = _fetch_series(api_key, spec, start_str, end_str)
        except Exception as exc:
            errors.append({"id": spec["id"], "error": str(exc)})
            series_map[spec["id"]] = {
                "id": spec["id"],
                "label": spec["label"],
                "route": spec["route"],
                "unit": spec["unit_fallback"],
                "observations_count": 0,
                "latest_period": None,
                "latest_value": None,
                "min_5y": None,
                "max_5y": None,
                "avg_5y": None,
                "yoy_delta": None,
                "yoy_pct": None,
                "series": [],
                "status": "error",
            }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    output_doc = {
        "generated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window_start": start_str,
        "window_end": end_str,
        "source": "U.S. Energy Information Administration (EIA) Open Data API v2",
        "series": series_map,
        "errors": errors,
    }
    OUT_JSON.write_text(json.dumps(output_doc, indent=2), encoding="utf-8")

    READY_DIR.mkdir(parents=True, exist_ok=True)
    ready_doc = {
        "stage": "eia_inventories",
        "date": end_str,
        "produced_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "produced_by": "eia_inventories_5y",
        "files": ["data/eia/inventories_5y.json"],
        "series_count": len(series_map),
        "error_count": len(errors),
        "ready": len(errors) < len(EIA_SERIES),
    }
    (READY_DIR / f"{end_str}.json").write_text(json.dumps(ready_doc, indent=2), encoding="utf-8")

    print(
        f"Fetched EIA 5-year inventories ({start_str} to {end_str}): "
        f"{len(EIA_SERIES) - len(errors)}/{len(EIA_SERIES)} series succeeded -> {OUT_JSON}"
    )
    return 1 if errors and len(errors) == len(EIA_SERIES) else 0


if __name__ == "__main__":
    raise SystemExit(main())
