#!/usr/bin/env python3
"""Fetch named FRED series with the registered key (FRED_API_KEY or FRED_USER_AGENT).

Writes
  data/fincept/fred_series.json  every series in SERIES (observations since 2017-01-01)
and adds to data/fincept/macro_deflators.json, without touching any existing series:
  risk_free_usd   latest 10-year Treasury yield (DGS10), used by the DCF instead of the 4.3% fallback
  series.M2SL     money stock, read by the brief renderer

The key is sent only to api.stlouisfed.org and is never printed: error messages strip URLs.
Exit code 1 if DGS10 cannot be fetched.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "fincept" / "fred_series.json"
MACRO = ROOT / "data" / "fincept" / "macro_deflators.json"
API = "https://api.stlouisfed.org/fred/series/observations"

SERIES = {
    "DGS10": "10-Year Treasury constant maturity yield (%, daily)",
    "DGS3MO": "3-Month Treasury constant maturity yield (%, daily)",
    "M2SL": "M2 money stock (billions of $, monthly, SA)",
    "DCOILWTICO": "WTI crude oil spot, Cushing ($/bbl, daily)",
    "DCOILBRENTEU": "Brent crude oil spot ($/bbl, daily)",
    "DHHNGSP": "Henry Hub natural gas spot ($/MMBtu, daily)",
    "DGASUSGULF": "Gulf Coast conventional regular gasoline spot, EIA ($/gal, daily; 3-2-1 crack in universe_analytics.py)",
    "DDFUELUSGULF": "Gulf Coast ultra-low-sulfur No. 2 diesel spot, EIA ($/gal, daily; 3-2-1 crack)",
}


def fetch(sid: str, key: str):
    try:
        r = requests.get(API, params={"series_id": sid, "api_key": key, "file_type": "json",
                                      "observation_start": "2017-01-01"}, timeout=40)
    except requests.RequestException as exc:
        return None, type(exc).__name__
    if r.status_code != 200:
        try:
            msg = r.json().get("error_message", "")
        except ValueError:
            msg = ""
        return None, f"HTTP {r.status_code} {msg}".strip()
    obs = {}
    for o in r.json().get("observations", []):
        try:
            obs[o["date"]] = float(o["value"])
        except (KeyError, ValueError):
            pass  # FRED marks missing days with "."
    return (obs or None), (None if obs else "no observations")


def main():
    key = (os.environ.get("FRED_API_KEY") or os.environ.get("FRED_USER_AGENT") or "").strip()
    if not key:
        raise SystemExit("set FRED_API_KEY (or FRED_USER_AGENT)")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {"fetched_at": now, "source": "FRED API v1 (api.stlouisfed.org)",
           "notice": "This product uses the FRED API but is not endorsed or certified by the Federal Reserve Bank of St. Louis.",
           "series": {}, "errors": {}}
    for sid, title in SERIES.items():
        obs, err = fetch(sid, key)
        if obs:
            last = max(obs)
            out["series"][sid] = {"title": title, "start": min(obs), "end": last, "latest": obs[last], "observations": obs}
            print(f"{sid:18s} {min(obs)} -> {last} ({len(obs)} obs, latest {obs[last]})")
        else:
            out["errors"][sid] = err
            print(f"{sid:18s} FAILED: {err}")
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    if "DGS10" not in out["series"]:
        raise SystemExit("DGS10 missing; macro_deflators.json left unchanged")
    macro = json.loads(MACRO.read_text())
    d = out["series"]["DGS10"]
    macro["risk_free_usd"] = {"rate_pct": d["latest"], "date": d["end"], "series": "DGS10",
                              "source": "FRED (fetch_fred.py)", "fetched_at": now}
    if "M2SL" in out["series"]:
        m = out["series"]["M2SL"]
        monthly = {k[:7]: v for k, v in sorted(m["observations"].items(), reverse=True)}
        dates = sorted(monthly)
        macro["series"]["M2SL"] = {"title": SERIES["M2SL"], "bls_id": "M2SL", "provider": "fred_api_v1 (M2SL)",
                                   "is_custom": False, "start": dates[0], "end": dates[-1], "latest": monthly[dates[-1]],
                                   "monthly": monthly, "added_on": date.today().isoformat()}
    MACRO.write_text(json.dumps(macro, indent=2, ensure_ascii=False) + "\n")
    print(f"risk_free_usd = {d['latest']}% (DGS10, {d['end']})")


if __name__ == "__main__":
    main()
