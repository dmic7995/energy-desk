#!/usr/bin/env python3
"""Merge validated Gemini-triaged items into data/news/feed.json and data/news/wire/YYYY-MM-DD.jsonl."""
import argparse, json, os, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import jsonschema

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True, help="Path to triaged JSON array from Gemini (T06)")
    args = p.parse_args()

    schema = json.load(open("pipeline/schemas/feed_row.json", encoding="utf-8"))
    incoming = json.load(open(args.input, encoding="utf-8"))
    if isinstance(incoming, dict):
        incoming = incoming.get("items", [])

    feed_path = "data/news/feed.json"
    existing = json.load(open(feed_path, encoding="utf-8")) if os.path.exists(feed_path) else []
    seen_urls = {r.get("url") for r in existing if r.get("url")}
    seen_ids = {r.get("id") for r in existing if r.get("id")}

    accepted, rejected = [], []
    for row in incoming:
        try:
            jsonschema.validate(row, schema)
        except jsonschema.ValidationError as exc:
            rejected.append({"row": row, "error": exc.message})
            continue
        if row.get("url") in seen_urls or row.get("id") in seen_ids:
            continue
        seen_urls.add(row.get("url"))
        seen_ids.add(row.get("id"))
        accepted.append(row)

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    if accepted:
        merged = accepted + existing
        merged.sort(key=lambda r: r.get("ts", ""), reverse=True)
        os.makedirs("data/news/wire", exist_ok=True)
        with open(feed_path, "w", encoding="utf-8") as f:
            json.dump(merged, f, indent=2, ensure_ascii=False)
        with open(f"data/news/wire/{today}.jsonl", "a", encoding="utf-8") as f:
            for r in accepted:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    if rejected:
        os.makedirs("work/rejected", exist_ok=True)
        with open(f"work/rejected/triage_{today}.json", "w", encoding="utf-8") as f:
            json.dump(rejected, f, indent=2, ensure_ascii=False)

    os.makedirs("data/_ready/triage", exist_ok=True)
    with open(f"data/_ready/triage/{today}.json", "w", encoding="utf-8") as f:
        json.dump({
            "stage": "triage",
            "date": today,
            "tz": "America/New_York",
            "produced_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "produced_by": "gemini",
            "files": [feed_path, f"data/news/wire/{today}.jsonl"],
            "rows": {"accepted": len(accepted), "rejected": len(rejected)},
            "unreachable": [],
            "notes": "",
        }, f, indent=2)
    print(f"wire.py: accepted={len(accepted)} rejected={len(rejected)}")
    if rejected:
        sys.exit(2)

if __name__ == "__main__":
    main()
