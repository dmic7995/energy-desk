#!/usr/bin/env python3
"""Load American Petroleum Institute (API) Weekly Statistical Bulletin data into one normalized file.

API sells the bulletin only through its redistributors (LSEG and ICE), so the data is licensed:
the output goes to data/api/private/ (git-ignored) and reaches the public site only if
config "publish_to_site" is true AND the build runs with API_WSB_PUBLISH=1.

Two ways in (choose one):
  1. Database / file injection (works now):
       python3 pipeline/api_wsb.py --from-db path/to/file.sqlite   (table from config db.table)
       python3 pipeline/api_wsb.py --from-db path/to/file.csv      (columns as data/api/inject_template.csv)
  2. Key-based feed (wire up once the vendor's format is known):
       API_WSB_URL=<feed address> API_WSB_KEY=<key> python3 pipeline/api_wsb.py --from-http
     The key is sent only in the auth header named in config http.auth_header and is never printed.
     Vendor field names are mapped with config http.field_map; JSON (records list) or CSV.
Check an existing output:  python3 pipeline/api_wsb.py --check

Input rows (long format): period (week-ending Friday), series (key or alias in config), value (level)
and/or change (build + / draw -), optional units, release_date, consensus.
Units: config units_in ("kbbl" or "mbbl"); output is thousand barrels, matching data/eia.
If only levels are given, the change is computed from consecutive weeks; nothing is filled in otherwise.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG = REPO_ROOT / "data" / "api" / "config.json"
OUT = REPO_ROOT / "data" / "api" / "private" / "wsb_weekly.json"
SCALE = {"kbbl": 1.0, "mbbl": 1000.0, "bbl": 0.001}


def load_config(path: Path = CONFIG) -> Dict[str, Any]:
    return json.loads(path.read_text())


def _num(v: Any) -> float | None:
    if v is None:
        return None
    s = str(v).strip().replace(",", "")
    if s == "" or s.lower() in {"na", "n/a", "null", "none", "-"}:
        return None
    return float(s)


def _day(v: Any) -> str:
    s = str(v).strip()[:10]
    date.fromisoformat(s)  # raises on bad dates
    return s


def _alias_map(cfg: Dict[str, Any]) -> Dict[str, str]:
    m = {}
    for key, spec in cfg["series"].items():
        m[key.lower()] = key
        for a in spec.get("aliases", []):
            m[a.lower()] = key
    return m


def normalize(rows: Iterable[Dict[str, Any]], cfg: Dict[str, Any], field_map: Dict[str, str]) -> Dict[str, Any]:
    """Map vendor rows to {series_key: [rows sorted by period]} in thousand barrels."""
    aliases = _alias_map(cfg)
    default_units = cfg.get("units_in", "kbbl")
    offset = int(cfg.get("release_offset_days", 4))
    out: Dict[str, Dict[str, Dict[str, Any]]] = {}
    skipped: List[str] = []
    for i, raw in enumerate(rows):
        r = {k: raw.get(v) for k, v in field_map.items()}
        name = str(r.get("series") or "").strip().lower()
        key = aliases.get(name)
        if not key:
            skipped.append(f"row {i}: unknown series {name!r}")
            continue
        try:
            period = _day(r["period"])
        except Exception:
            skipped.append(f"row {i}: bad period {r.get('period')!r}")
            continue
        units = str(r.get("units") or default_units).strip().lower()
        if units not in SCALE:
            raise ValueError(f"row {i}: unknown units {units!r} (use kbbl, mbbl or bbl)")
        k = SCALE[units]
        value, change, cons = _num(r.get("value")), _num(r.get("change")), _num(r.get("consensus"))
        if value is None and change is None:
            skipped.append(f"row {i}: no value or change")
            continue
        rel = r.get("release_date")
        release = _day(rel) if rel not in (None, "") else (date.fromisoformat(period) + timedelta(days=offset)).isoformat()
        out.setdefault(key, {})[period] = {
            "period": period, "release_date": release,
            "value": None if value is None else round(value * k, 3),
            "change": None if change is None else round(change * k, 3),
            "consensus": None if cons is None else round(cons * k, 3),
            "release_assumed": rel in (None, ""),
        }
    series: Dict[str, List[Dict[str, Any]]] = {}
    for key, by_period in out.items():
        rows_sorted = [by_period[p] for p in sorted(by_period)]
        prev = None
        for row in rows_sorted:  # change from levels only where the source gave none and weeks are consecutive
            if row["change"] is None and prev and prev["value"] is not None and row["value"] is not None \
                    and (date.fromisoformat(row["period"]) - date.fromisoformat(prev["period"])).days == 7:
                row["change"] = round(row["value"] - prev["value"], 3)
                row["change_derived"] = True
            prev = row
        series[key] = rows_sorted
    return {"series": series, "skipped": skipped}


def read_db(path: Path, cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    if path.suffix.lower() in {".csv", ".txt"}:
        with path.open(newline="") as f:
            return list(csv.DictReader(f))
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    table = cfg["db"]["table"]
    if not table.replace("_", "").isalnum():
        raise ValueError("db.table must be a plain table name")
    try:
        return [dict(r) for r in con.execute(f"SELECT * FROM {table}")]
    finally:
        con.close()


def read_http(cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    url, key = os.environ.get("API_WSB_URL"), os.environ.get("API_WSB_KEY")
    if not url or not key:
        raise SystemExit("API_WSB_URL and API_WSB_KEY must both be set (as secrets/env), see data/api/README.md")
    h = cfg["http"]
    req = Request(url, headers={h["auth_header"]: h.get("auth_prefix", "") + key, "Accept": "application/json, text/csv"})
    with urlopen(req, timeout=60) as resp:  # nosec: address comes from the desk's own secret
        body = resp.read().decode("utf-8")
    if h.get("format", "json") == "csv":
        return list(csv.DictReader(io.StringIO(body)))
    data: Any = json.loads(body)
    for part in [p for p in h.get("records_path", "").split(".") if p]:
        data = data[part]
    if not isinstance(data, list):
        raise ValueError("feed did not return a list of records; set http.records_path in data/api/config.json")
    return data


def check(doc: Dict[str, Any]) -> List[str]:
    problems = []
    for key, rows in doc.get("series", {}).items():
        seen = set()
        for r in rows:
            if r["period"] in seen:
                problems.append(f"{key}: duplicate {r['period']}")
            seen.add(r["period"])
            if date.fromisoformat(r["period"]).weekday() != 4:
                problems.append(f"{key}: {r['period']} is not a Friday week-end")
            if r["release_date"] <= r["period"]:
                problems.append(f"{key}: release {r['release_date']} not after week end {r['period']}")
            if r.get("value") is None and r.get("change") is None:
                problems.append(f"{key}: {r['period']} has no value or change")
    return problems


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--from-db", type=Path, help="SQLite (.sqlite/.db) or CSV file to inject")
    g.add_argument("--from-http", action="store_true", help="Fetch from API_WSB_URL with API_WSB_KEY")
    g.add_argument("--check", action="store_true", help="Validate the existing output")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--config", type=Path, default=CONFIG)
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    if a.check:
        if not a.out.exists():
            print(f"no API data yet at {a.out}")
            return 0
        problems = check(json.loads(a.out.read_text()))
        print("\n".join(problems) or "API data OK")
        return 1 if problems else 0
    rows = read_db(a.from_db, cfg) if a.from_db else read_http(cfg)
    fmap = cfg["db" if a.from_db else "http"]["field_map"]
    norm = normalize(rows, cfg, fmap)
    doc = {
        "source": "American Petroleum Institute, Weekly Statistical Bulletin",
        "license_note": "Licensed data (API via LSEG/ICE). Do not redistribute or publish.",
        "units": "thousand barrels",
        "release_time_et": "16:30 (normally Tuesday)",
        "loaded_via": "db" if a.from_db else "http",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "labels": {k: v["label"] for k, v in cfg["series"].items()},
        "series": norm["series"],
    }
    problems = check(doc)
    if problems:
        print("refusing to write, problems found:\n" + "\n".join(problems[:20]), file=sys.stderr)
        return 1
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(doc, indent=1))
    n = sum(len(v) for v in doc["series"].values())
    print(f"wrote {n} rows across {len(doc['series'])} series to {a.out}; skipped {len(norm['skipped'])}")
    for s in norm["skipped"][:10]:
        print("  skipped", s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
