#!/usr/bin/env python3
"""T18: Check ready-flag staleness windows (§2.12)."""
import glob, json, os, sys
from datetime import datetime, timezone

# Stages run by people or other agents (Gemini triage, Mac news) only warn: a GitHub check
# cannot make them run, so their absence should not mark every healthcheck as failed.
WARN_ONLY = {"mac-news", "triage"}

WINDOWS_HOURS = {
    "prices-evening": 26,
    "triage": 8,
    "breve-export": 26,
    "mac-news": 12,
}

def main():
    now = datetime.now(timezone.utc)
    failures, warnings = [], []
    for stage, max_h in WINDOWS_HOURS.items():
        paths = sorted(glob.glob(f"data/_ready/{stage}/*.json"))
        if not paths:
            (warnings if stage in WARN_ONLY else failures).append(f"{stage}: no ready flag yet")
            continue
        doc = json.load(open(paths[-1], encoding="utf-8"))
        ts = datetime.fromisoformat(doc["produced_at"].replace("Z", "+00:00"))
        age_h = (now - ts).total_seconds() / 3600.0
        if age_h > max_h:
            msg = f"{stage}: stale ({age_h:.1f}h > {max_h}h)"
            (warnings if stage in WARN_ONLY else failures).append(msg)

    print(json.dumps({"checked_at": now.isoformat(), "failures": failures, "warnings": warnings}, indent=2))
    if failures:
        sys.exit(1)

if __name__ == "__main__":
    main()
