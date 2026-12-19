#!/usr/bin/env python3
"""Write a ready flag (pipeline/schemas/ready_flag.json) for a stage that just finished.

  python pipeline/ready_flag.py prices-evening --date 2026-12-18 --files data/manifest.json data/setups.json
Rows are taken from data/manifest.json when it is among the files (series and rows counts).
"""
import argparse
import json
import os
from datetime import datetime, timezone


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("stage")
    ap.add_argument("--date", required=True, help="session date (YYYY-MM-DD, America/New_York)")
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--by", default="actions")
    ap.add_argument("--notes", default="")
    a = ap.parse_args(argv)
    rows, unreachable = {}, []
    if "data/manifest.json" in a.files and os.path.exists("data/manifest.json"):
        m = json.load(open("data/manifest.json", encoding="utf-8"))
        ser = m.get("series", [])
        rows = {"series": len(ser), "rows": sum(int(x.get("rows") or 0) for x in ser)}
        unreachable = sorted(x["key"] for x in ser if x.get("error"))
    flag = {"stage": a.stage, "date": a.date, "tz": "America/New_York",
            "produced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "produced_by": a.by,
            "files": [f for f in a.files if os.path.exists(f)], "rows": rows, "unreachable": unreachable, "notes": a.notes}
    os.makedirs(f"data/_ready/{a.stage}", exist_ok=True)
    path = f"data/_ready/{a.stage}/{a.date}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(flag, f, indent=2)
        f.write("\n")
    print(f"ready flag: {path}")


if __name__ == "__main__":
    main()
