#!/usr/bin/env python3
"""Add named BLS series to data/fincept/macro_deflators.json without touching the others.

A full `fincept_macro.py --refresh` replaces every series with a new vintage, which would move
deflators the desk has already reviewed. This fetches only the canonical keys given, using the
registered BLS API v2 (key from the BLS_API_KEY or BLS_USER_AGENT environment variable; the key
is never printed or written), and merges them in the same entry format fincept_macro.py writes.

Usage: python pipeline/add_bls_series.py PCU21212121 WPU051
Exit code 1 if any requested series comes back empty.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fincept_macro import BLS_DEFLATOR_MAP, CACHE_PATH  # noqa: E402

V2 = "https://api.bls.gov/publicAPI/v2/timeseries/data/"


def fetch(bls_ids, key, start=2017, end=None):
    end = end or date.today().year
    body = requests.post(V2, json={"seriesid": bls_ids, "startyear": str(start), "endyear": str(end),
                                   "registrationkey": key},
                         headers={"Content-Type": "application/json"}, timeout=40).json()
    if body.get("status") != "REQUEST_SUCCEEDED":
        raise SystemExit(f"BLS refused: {body.get('status')} {body.get('message')}")
    out = {}
    for s in (body.get("Results") or {}).get("series") or []:
        m = {}
        for row in s.get("data") or []:
            per = str(row.get("period") or "")
            if per.startswith("M") and per != "M13":
                try:
                    m[f"{row['year']}-{int(per[1:]):02d}"] = float(row["value"])
                except (KeyError, TypeError, ValueError):
                    pass
        out[s.get("seriesID")] = dict(sorted(m.items(), reverse=True))
    return out


def main(keys):
    api_key = (os.environ.get("BLS_API_KEY") or os.environ.get("BLS_USER_AGENT") or "").strip()
    if not api_key:
        raise SystemExit("set BLS_API_KEY (or BLS_USER_AGENT) to a registered BLS key")
    wanted = {k: BLS_DEFLATOR_MAP[k] for k in keys}
    got = fetch([bid for bid, _ in wanted.values()], api_key)
    doc = json.loads(CACHE_PATH.read_text())
    missing = []
    for canon, (bid, title) in wanted.items():
        m = got.get(bid) or {}
        if not m:
            missing.append(f"{canon} ({bid})")
            continue
        dates = sorted(m)
        doc["series"][canon] = {"title": title, "bls_id": bid, "provider": f"bls_api_v2 ({bid})", "is_custom": False,
                                "start": dates[0], "end": dates[-1], "latest": m[dates[-1]], "monthly": m,
                                "added_on": date.today().isoformat()}
        print(f"{canon}: {bid} {dates[0]} -> {dates[-1]} ({len(m)} months, latest {m[dates[-1]]})")
    CACHE_PATH.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    if missing:
        raise SystemExit("no data for: " + ", ".join(missing))


if __name__ == "__main__":
    main(sys.argv[1:] or ["PCU21212121", "WPU051"])
