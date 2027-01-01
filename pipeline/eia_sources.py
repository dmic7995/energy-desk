#!/usr/bin/env python3
"""Weekly inventory numbers, direct from EIA, with checks before they are used.

Sources (both are EIA's own; there is no mirror in between):
1. EIA API v2 (api.eia.gov): full weekly history for each series. Needs EIA_API_KEY.
2. EIA's weekly natural-gas storage release (ir.eia.gov/ngs/wngsr.json): the current and previous
   week as published that morning. Used to add a week the API does not have yet, and to check it.

Found 2026-12-23 with `--probe` from a GitHub runner:
- EIA's CDN refused the bare user agent "dmic7995-energy-desk/1.0" ("Access Denied"), but accepted
  the same request with a contact URL in the user agent, or Python's default. Keep UA below.
- FRED does not carry these series (WCESTUS1, WCSSTUS1, WGTSTUS1, WDISTUS1: "series does not exist"),
  and has no weekly gas storage series, so it is not a fallback here.
- ir.eia.gov/wpsr/* (the petroleum tables) is refused from GitHub runners; the gas JSON is not.

Checks follow ml4t-validate-data (gaps, duplicates, stale runs, outliers, units) and the retrieval
contract of database-lookup (units, frequency, seasonal adjustment, vintage, provenance).

    python3 pipeline/eia_sources.py --probe        # which sources answer, and what they return
"""
from __future__ import annotations

import json
import os
import statistics
import sys
from datetime import date
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode
from urllib.request import Request, urlopen

UA = {"User-Agent": "dmic7995-energy-desk/1.0 (+https://github.com/dmic7995/energy-desk)", "Accept": "application/json"}
Rows = List[Tuple[str, float]]   # (YYYY-MM-DD week ending, value), oldest first

EXPECTED_UNITS = {"thousand barrels": {"MBBL", "THOUSAND BARRELS"}, "Bcf": {"BCF", "BILLION CUBIC FEET"},
                  "thousand barrels per day": {"MBBL/D", "THOUSAND BARRELS PER DAY", "MBBLD"}, "percent": {"%", "PERCENT", "PCT"}}
WEEK_GAP_DAYS = 8          # weekly data: a step longer than this is a missing week
STALE_RUN = 5              # this many identical values in a row: a dead feed, not a flat market
OUTLIER_Z = 8.0            # week-over-week change this many robust SDs from the median change


def get(url: str, timeout: int = 30) -> bytes:
    with urlopen(Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def error_text(exc: Exception, *secrets: str) -> str:
    msg = str(exc)
    if hasattr(exc, "read"):
        try:
            body = exc.read().decode("utf-8", "replace")
            msg += " " + ("(CDN 'Access Denied' page)" if "Access Denied" in body else body[:240])
        except Exception:
            pass
    for s in secrets:
        if s:
            msg = msg.replace(s, "***")
    return msg


# ---- 1. EIA API v2 ----------------------------------------------------------------------------------

def eia_api(key: str, route: str, series_id: str, start: str, end: str) -> Tuple[Rows, Optional[str], Dict[str, Any]]:
    q = [("api_key", key), ("frequency", "weekly"), ("data[0]", "value"), ("facets[series][]", series_id),
         ("start", start), ("end", end), ("sort[0][column]", "period"), ("sort[0][direction]", "asc"), ("length", "5000")]
    payload = json.loads(get(f"https://api.eia.gov/v2/{route}?{urlencode(q)}"))
    resp = payload.get("response") or {}
    rows: Rows = []
    unit = None
    for r in resp.get("data") or []:
        try:
            rows.append((str(r["period"])[:10], float(r["value"])))
        except (KeyError, TypeError, ValueError):
            continue
        unit = unit or (str(r.get("units")).strip() if r.get("units") else None)
    total = resp.get("total")
    meta = {"source": "eia_api", "url": f"https://api.eia.gov/v2/{route}", "series_id": series_id,
            "server_total": int(total) if str(total or "").isdigit() else total, "retrieved": len(rows)}
    return rows, unit, meta


# ---- 2. EIA weekly gas storage release ------------------------------------------------------------

WNGSR = "https://ir.eia.gov/ngs/wngsr.json"
WNGSR_L48 = "png.nw2_epg0_swo_r48_bcf.w"


def eia_release_gas() -> Tuple[Rows, Optional[str], Dict[str, Any]]:
    d = json.loads(get(WNGSR).decode("utf-8-sig"))
    for s in d.get("series") or []:
        if str(s.get("series_id", "")).lower() == WNGSR_L48:
            pts = sorted((str(p[0])[:10], float(p[1])) for p in s.get("data") or [] if p and p[1] is not None)
            # the file holds the current week, the week before and the year-ago week: keep the recent two
            return pts[-2:], s.get("unitsshort") or s.get("units"), {
                "source": "eia_release", "url": WNGSR, "series_id": WNGSR_L48, "release_date": d.get("release_date")}
    raise ValueError(f"{WNGSR_L48} not in {WNGSR}")


# ---- checks -----------------------------------------------------------------------------------------

def merge_release(rows: Rows, release: Rows) -> Tuple[Rows, Dict[str, Any]]:
    """Compare the release weeks with the API; add a release week the API does not have yet."""
    api = dict(rows)
    compared, added, mismatched = [], [], []
    for wk, v in release:
        if wk in api:
            compared.append(wk)
            if abs(api[wk] - v) > 0.5:          # both are whole Bcf; anything else is a real difference
                mismatched.append({"week": wk, "api": api[wk], "release": v})
        elif not rows or wk > rows[-1][0]:
            added.append(wk)
            api[wk] = v
    merged = sorted(api.items())
    return merged, {"compared_weeks": compared, "added_from_release": added, "mismatches": mismatched,
                    "status": "mismatch" if mismatched else ("ok" if compared or added else "no overlap")}


def validate(rows: Rows, unit: Optional[str], expected_unit: str, server_total: Any = None,
             retrieved: Optional[int] = None) -> Dict[str, Any]:
    issues: List[str] = []
    dates = [d for d, _ in rows]
    dupes = sorted({d for d in dates if dates.count(d) > 1})
    if dupes:
        issues.append(f"duplicate weeks {dupes[:5]}")
    gaps = []
    for (a, _), (b, _) in zip(rows, rows[1:]):
        step = (date.fromisoformat(b) - date.fromisoformat(a)).days
        if step > WEEK_GAP_DAYS:
            gaps.append({"after": a, "before": b, "days": step})
    nonpos = [d for d, v in rows if v <= 0]
    if nonpos:
        issues.append(f"{len(nonpos)} non-positive values")
    stale, run = [], 1
    for i in range(1, len(rows)):
        run = run + 1 if rows[i][1] == rows[i - 1][1] else 1
        if run == STALE_RUN:
            stale.append(rows[i - STALE_RUN + 1][0])
    outliers = []
    ch = [b[1] - a[1] for a, b in zip(rows, rows[1:])]
    if len(ch) >= 20:
        med = statistics.median(ch)
        dev = [abs(c - med) for c in ch]
        mad = statistics.median(dev) or statistics.fmean(dev)   # fall back when most moves are identical
        for (wk, _), c in (zip(rows[1:], ch) if mad > 0 else []):
            z = abs(c - med) / (1.4826 * mad)
            if z > OUTLIER_Z:
                outliers.append({"week": wk, "change": round(c, 1), "robust_z": round(z, 1)})
    unit_ok = unit is None or unit.strip().upper() in EXPECTED_UNITS.get(expected_unit, {expected_unit.upper()})
    if not unit_ok:
        issues.append(f"unit {unit!r}, expected {expected_unit}")
    got = len(rows) if retrieved is None else retrieved          # rows the API returned, before any release week
    if isinstance(server_total, int) and server_total != got and server_total < 5000:
        issues.append(f"server reported {server_total} rows, retrieved {got}")
    return {"rows": len(rows), "duplicates": dupes, "gaps": gaps, "stale_runs": stale, "outliers": outliers,
            "unit": unit, "unit_ok": unit_ok, "issues": issues,
            "status": "fail" if issues else ("warn" if gaps or stale or outliers else "ok")}


# ---- probe --------------------------------------------------------------------------------------------

def probe() -> int:
    key = (os.environ.get("EIA_API_KEY") or os.environ.get("EIA_USER_AGENT") or "").strip()
    out: Dict[str, Any] = {}
    for name, fn in (
        ("eia_api WCESTUS1", lambda: eia_api(key, "petroleum/stoc/wstk/data/", "WCESTUS1", "2026-10-01", "2026-12-31")),
        ("eia_api WCRRIUS2", lambda: eia_api(key, "petroleum/pnp/wiup/data/", "WCRRIUS2", "2026-10-01", "2026-12-31")),
        ("eia_api WPULEUS3", lambda: eia_api(key, "petroleum/pnp/wiup/data/", "WPULEUS3", "2026-10-01", "2026-12-31")),
        ("eia_api NW2_EPG0_SWO_R48_BCF", lambda: eia_api(key, "natural-gas/stor/wkly/data/", "NW2_EPG0_SWO_R48_BCF", "2026-10-01", "2026-12-31")),
        ("eia_release gas", eia_release_gas),
    ):
        try:
            rows, unit, meta = fn()
            out[name] = {"ok": True, "last": rows[-2:], "unit": unit, **meta}
        except Exception as e:
            out[name] = {"ok": False, "error": error_text(e, key)}
    print(json.dumps(out, indent=1))
    return 0 if all(v["ok"] for v in out.values()) else 1


if __name__ == "__main__":
    sys.exit(probe() if "--probe" in sys.argv else (print(__doc__) or 2))
