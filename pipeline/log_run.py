#!/usr/bin/env python3
"""Append one Contract G run record to data/runs/task-runs.jsonl."""
import argparse, json, os
from datetime import datetime, timezone

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--task", required=True)
    p.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", "local"))
    p.add_argument("--owner", default="actions", choices=["actions", "gemini", "claude", "claude-mac"])
    p.add_argument("--started-at", required=True)
    p.add_argument("--status", required=True, choices=["ok", "failed", "skipped"])
    p.add_argument("--notes", default="")
    args = p.parse_args()

    fin = datetime.now(timezone.utc)
    st = datetime.fromisoformat(args.started_at.replace("Z", "+00:00"))
    mins = round(max(0.0, (fin - st).total_seconds() / 60.0), 2)

    rec = {
        "task": args.task,
        "run_id": str(args.run_id),
        "owner": args.owner,
        "started_at": args.started_at,
        "finished_at": fin.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "status": args.status,
        "minutes": mins,
        "tokens_in": None,
        "tokens_out": None,
        "notes": args.notes,
    }
    os.makedirs("data/runs", exist_ok=True)
    with open("data/runs/task-runs.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("Logged run:", rec["task"], rec["status"], f"{mins}m")

if __name__ == "__main__":
    main()
