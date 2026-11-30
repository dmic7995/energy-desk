#!/usr/bin/env python3
"""T04: Pull energy RSS feeds (EIA, OilPrice, Rigzone, gCaptain) into work/rss_<ts>.json."""
import json, os, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import feedparser

FEEDS = [
    ("EIA", "https://www.eia.gov/rss/todayinenergy.xml", "Newswire"),
    ("OilPrice", "https://oilprice.com/rss/main", "Specialist"),
    ("Rigzone", "https://www.rigzone.com/news/rss/rigzone_latest.aspx", "Specialist"),
    ("gCaptain", "https://gcaptain.com/feed/", "Specialist"),
]

def main():
    cutoff = sys.argv[1] if len(sys.argv) > 1 else ""
    items, unreachable = [], []
    for name, url, tier in FEEDS:
        try:
            d = feedparser.parse(url)
            if d.bozo and not d.entries:
                unreachable.append(f"{name}: parse error")
                continue
            for e in d.entries[:25]:
                pub = e.get("published", e.get("updated", ""))
                items.append({
                    "source": name,
                    "tier": tier,
                    "title": e.get("title", "").strip(),
                    "link": e.get("link", "").strip(),
                    "published": pub,
                    "summary": e.get("summary", "")[:600],
                })
        except Exception as exc:
            unreachable.append(f"{name}: {exc}")

    now_utc = datetime.now(timezone.utc)
    ts = now_utc.strftime("%Y%m%dT%H%M%SZ")
    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    os.makedirs("work", exist_ok=True)
    out_path = f"work/rss_{ts}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"cutoff": cutoff, "fetched_at": now_utc.isoformat(), "items": items}, f, indent=2, ensure_ascii=False)

    os.makedirs("data/_ready/rss", exist_ok=True)
    flag = {
        "stage": "rss",
        "date": today,
        "tz": "America/New_York",
        "produced_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "produced_by": "actions",
        "files": [out_path],
        "rows": {"items": len(items)},
        "unreachable": unreachable,
        "notes": "",
    }
    with open(f"data/_ready/rss/{today}.json", "w", encoding="utf-8") as f:
        json.dump(flag, f, indent=2)
    print(f"Fetched {len(items)} RSS items -> {out_path}")

if __name__ == "__main__":
    main()
