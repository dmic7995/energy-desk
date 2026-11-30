#!/usr/bin/env python3
"""T17: Export markets.json and wire_since.json for Breve Matutinum."""
import json, os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

def main():
    summary = json.load(open("data/summary.json", encoding="utf-8")) if os.path.exists("data/summary.json") else {}
    stocks = json.load(open("data/stocks.json", encoding="utf-8")) if os.path.exists("data/stocks.json") else {}
    feed = json.load(open("data/news/feed.json", encoding="utf-8")) if os.path.exists("data/news/feed.json") else []

    os.makedirs("exports/breve", exist_ok=True)
    with open("exports/breve/markets.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "stocks": stocks}, f, indent=2, ensure_ascii=False)
    with open("exports/breve/wire_since.json", "w", encoding="utf-8") as f:
        json.dump(feed[:100], f, indent=2, ensure_ascii=False)

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    os.makedirs("data/_ready/breve-export", exist_ok=True)
    with open(f"data/_ready/breve-export/{today}.json", "w", encoding="utf-8") as f:
        json.dump({
            "stage": "breve-export",
            "date": today,
            "tz": "America/New_York",
            "produced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "produced_by": "actions",
            "files": ["exports/breve/markets.json", "exports/breve/wire_since.json"],
            "rows": {"wire": min(len(feed), 100)},
            "unreachable": [],
            "notes": "",
        }, f, indent=2)
    print("Exported Breve Matutinum handoff files.")

if __name__ == "__main__":
    main()
