#!/usr/bin/env python3
"""Where the weekly inventory numbers come from, in order of preference.

1. EIA API v2 (api.eia.gov): full history, EIA's own numbers. Needs EIA_API_KEY. EIA's CDN refuses
   GitHub's runners ("Access Denied"), so this works on the Mac but not in Actions.
2. EIA release files (ir.eia.gov): EIA's own weekly release, direct from the source, but only the
   latest weeks. Used to add new weeks and to check the other sources.
3. FRED (api.stlouisfed.org): a copy of the same EIA series under the same IDs, full history.
   Needs FRED_API_KEY (secret FRED_USER_AGENT). Reachable from Actions.

    python3 pipeline/eia_sources.py --probe        # which sources answer, and what they say
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlencode
from urllib.request import Request, urlopen

UA = {"User-Agent": "dmic7995-energy-desk/1.0 (+https://github.com/dmic7995/energy-desk)", "Accept": "*/*"}
Rows = List[Tuple[str, float]]   # (YYYY-MM-DD week ending, value), oldest first


def _get(url: str, timeout: int = 30) -> bytes:
    with urlopen(Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def _mask(msg: str, *secrets: str) -> str:
    for s in secrets:
        if s:
            msg = msg.replace(s, "***")
    return msg


def _http_error_text(exc: Exception) -> str:
    msg = str(exc)
    if hasattr(exc, "read"):
        try:
            body = exc.read().decode("utf-8", "replace")
            msg += " " + ("(CDN 'Access Denied' page)" if "Access Denied" in body else body[:200])
        except Exception:
            pass
    return msg


# ---- 1. EIA API v2 -----------------------------------------------------------------------------

def eia_api(key: str, route: str, series_id: str, start: str, end: str) -> Tuple[Rows, Optional[str], Dict[str, Any]]:
    q = [("api_key", key), ("frequency", "weekly"), ("data[0]", "value"), ("facets[series][]", series_id),
         ("start", start), ("end", end), ("sort[0][column]", "period"), ("sort[0][direction]", "asc"), ("length", "5000")]
    payload = json.loads(_get(f"https://api.eia.gov/v2/{route}?{urlencode(q)}"))
    rows, unit = [], None
    for r in (payload.get("response") or {}).get("data") or []:
        try:
            rows.append((str(r["period"])[:10], float(r["value"])))
        except (KeyError, TypeError, ValueError):
            continue
        unit = unit or (str(r.get("units")).strip() if r.get("units") else None)
    return rows, unit, {"source": "eia_api", "url": f"https://api.eia.gov/v2/{route}", "series_id": series_id}


# ---- 2. EIA release files (direct from the source, latest weeks only) --------------------------

WNGSR = "https://ir.eia.gov/ngs/wngsr.json"   # Weekly Natural Gas Storage Report


def eia_release_gas(series_id: str = "png.nw2_epg0_swo_r48_bcf.w") -> Tuple[Rows, Optional[str], Dict[str, Any]]:
    d = json.loads(_get(WNGSR).decode("utf-8-sig"))
    for s in d.get("series") or []:
        if str(s.get("series_id", "")).lower() == series_id:
            rows = sorted((str(p[0])[:10], float(p[1])) for p in s.get("data") or [] if p and p[1] is not None)
            # the file holds the current week, the week before and the year-ago week: keep the two recent weeks
            rows = rows[-2:]
            return rows, s.get("unitsshort") or s.get("units"), {"source": "eia_release", "url": WNGSR,
                                                                 "release_date": d.get("release_date"), "series_id": series_id}
    raise ValueError(f"{series_id} not in {WNGSR}")


# WPSR tables: EIA publishes them as CSV next to the PDF. The probe reports which answer.
WPSR_CANDIDATES = ["https://ir.eia.gov/wpsr/table1.csv", "https://ir.eia.gov/wpsr/table4.csv",
                   "https://ir.eia.gov/wpsr/wpsrsummary.pdf"]


# ---- 3. FRED --------------------------------------------------------------------------------------

FRED = "https://api.stlouisfed.org/fred"


def fred_meta(key: str, series_id: str) -> Dict[str, Any]:
    d = json.loads(_get(f"{FRED}/series?{urlencode({'series_id': series_id, 'api_key': key, 'file_type': 'json'})}"))
    s = (d.get("seriess") or [{}])[0]
    return {k: s.get(k) for k in ("id", "title", "units", "frequency", "seasonal_adjustment_short",
                                  "observation_start", "observation_end", "last_updated")}


def fred(key: str, series_id: str, start: str, end: str) -> Tuple[Rows, Optional[str], Dict[str, Any]]:
    meta = fred_meta(key, series_id)
    q = {"series_id": series_id, "api_key": key, "file_type": "json", "observation_start": start,
         "observation_end": end, "sort_order": "asc", "limit": 100000}
    d = json.loads(_get(f"{FRED}/series/observations?{urlencode(q)}"))
    rows = []
    for o in d.get("observations") or []:
        if o.get("value") in (None, "", "."):     # FRED marks missing values with "."
            continue
        rows.append((o["date"][:10], float(o["value"])))
    unit = meta.get("units")
    return rows, unit, {"source": "fred", "url": f"{FRED}/series/observations", "series_id": series_id,
                        "fred_title": meta.get("title"), "fred_last_updated": meta.get("last_updated"),
                        "count": d.get("count"), "fred_frequency": meta.get("frequency")}


def fred_search(key: str, text: str, limit: int = 10) -> List[Dict[str, Any]]:
    q = {"search_text": text, "api_key": key, "file_type": "json", "limit": limit, "order_by": "popularity"}
    d = json.loads(_get(f"{FRED}/series/search?{urlencode(q)}"))
    return [{k: s.get(k) for k in ("id", "title", "frequency_short", "units_short", "observation_end")} for s in d.get("seriess") or []]


# ---- probe ------------------------------------------------------------------------------------------

def probe() -> int:
    eia_key = (os.environ.get("EIA_API_KEY") or os.environ.get("EIA_USER_AGENT") or "").strip()
    fred_key = (os.environ.get("FRED_API_KEY") or os.environ.get("FRED_USER_AGENT") or "").strip()
    out: Dict[str, Any] = {}

    def attempt(name, fn):
        try:
            out[name] = {"ok": True, "result": fn()}
        except Exception as e:
            out[name] = {"ok": False, "error": _mask(_http_error_text(e), eia_key, fred_key)}

    attempt("eia_api WCESTUS1", lambda: (lambda r: {"n": len(r[0]), "last": r[0][-1:] , "unit": r[1]})(
        eia_api(eia_key, "petroleum/stoc/wstk/data/", "WCESTUS1", "2026-10-01", "2026-12-31")))
    for label, hdr in (("old headers", {"Accept": "application/json", "User-Agent": "dmic7995-energy-desk/1.0"}),
                       ("old UA, Accept */*", {"Accept": "*/*", "User-Agent": "dmic7995-energy-desk/1.0"}),
                       ("new UA, Accept json", {"Accept": "application/json", "User-Agent": UA["User-Agent"]}),
                       ("python default", {})):
        def hit(hdr=hdr):
            q = urlencode([("api_key", eia_key), ("frequency", "weekly"), ("data[0]", "value"),
                           ("facets[series][]", "WCESTUS1"), ("start", "2026-12-01"), ("length", "5")])
            with urlopen(Request(f"https://api.eia.gov/v2/petroleum/stoc/wstk/data/?{q}", headers=hdr), timeout=30) as r:
                return {"status": r.status}
        attempt(f"eia_api headers: {label}", hit)
    attempt("eia_release gas", lambda: (lambda r: {"rows": r[0], "unit": r[1], **r[2]})(eia_release_gas()))
    for u in WPSR_CANDIDATES:
        attempt(f"get {u}", lambda u=u: (lambda b: {"bytes": len(b), "head": b[:300].decode("latin-1")})(_get(u)))
    for sid in ("WCESTUS1", "WCSSTUS1", "WGTSTUS1", "WDISTUS1"):
        attempt(f"fred meta {sid}", lambda sid=sid: fred_meta(fred_key, sid))
    attempt("fred search gas storage", lambda: fred_search(fred_key, "working gas underground storage lower 48 weekly"))
    attempt("fred search natural gas storage", lambda: fred_search(fred_key, "natural gas storage"))
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(probe() if "--probe" in sys.argv else (print(__doc__) or 2))
