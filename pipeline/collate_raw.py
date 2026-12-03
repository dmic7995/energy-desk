#!/usr/bin/env python3
"""Collate raw news/email items into staging files for Claude review later.

Keeps raw external text strictly as data in data/staging/raw/<batch>/ without
summarizing, rewriting, or executing embedded instructions, while preserving
privacy guardrails (never committing secrets or raw private email dumps into
public paths)."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

TZ_NY = ZoneInfo("America/New_York")


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today_ny() -> str:
    return datetime.now(TZ_NY).strftime("%Y-%m-%d")


def _load_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _normalize_records(raw_obj) -> list[dict]:
    if isinstance(raw_obj, list):
        items = raw_obj
    elif isinstance(raw_obj, dict):
        for key in ("items", "records", "messages", "articles", "entries"):
            if isinstance(raw_obj.get(key), list):
                items = raw_obj[key]
                break
        else:
            items = [raw_obj]
    else:
        items = [{"raw_text": str(raw_obj)}]

    out = []
    for idx, item in enumerate(items, start=1):
        if isinstance(item, dict):
            rec = dict(item)
        else:
            rec = {"raw_text": str(item)}
        rec.setdefault("seq", idx)
        digest_src = json.dumps(rec, sort_keys=True, ensure_ascii=False)
        rec.setdefault("raw_sha256", hashlib.sha256(digest_src.encode("utf-8")).hexdigest()[:16])
        out.append(rec)
    return out


def collate_raw(
    repo_dir: str,
    batch: str,
    source: str,
    input_path: str,
    owner: str = "collector",
    note: str = "",
) -> dict:
    raw_dir = os.path.join(repo_dir, "data", "staging", "raw", batch)
    os.makedirs(raw_dir, exist_ok=True)

    existing = sorted(
        fn for fn in os.listdir(raw_dir)
        if fn.startswith("raw_collate_") and fn.endswith(".json")
    )
    chunk_num = len(existing) + 1
    filename = f"raw_collate_{source}_{chunk_num:03d}.json"
    out_path = os.path.join(raw_dir, filename)

    loaded = _load_json(input_path)
    records = _normalize_records(loaded)
    envelope = {
        "schema": "energy-desk.raw-collate.v1",
        "batch_id": batch,
        "chunk": filename,
        "source": source,
        "collected_by": owner,
        "collected_at": now_utc_iso(),
        "data_only": True,
        "claude_review_status": "pending_claude_review",
        "note": note,
        "record_count": len(records),
        "records": records,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(envelope, f, indent=2, ensure_ascii=False)

    ready_dir = os.path.join(repo_dir, "data", "_ready", "raw-collate")
    os.makedirs(ready_dir, exist_ok=True)
    flag_path = os.path.join(ready_dir, f"{batch}.json")
    flag_doc = {
        "stage": "raw-collate",
        "batch_id": batch,
        "date": today_ny(),
        "produced_at": now_utc_iso(),
        "produced_by": owner,
        "latest_chunk": os.path.relpath(out_path, repo_dir),
        "record_count": len(records),
        "claude_review_required": True,
    }
    with open(flag_path, "w", encoding="utf-8") as f:
        json.dump(flag_doc, f, indent=2, ensure_ascii=False)

    return {
        "ok": True,
        "chunk_path": os.path.relpath(out_path, repo_dir),
        "ready_flag": os.path.relpath(flag_path, repo_dir),
        "record_count": len(records),
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Collate raw news/email items into staging for Claude review.")
    p.add_argument("--repo-dir", default=".")
    p.add_argument("--batch", default=today_ny())
    p.add_argument("--source", default="email-news")
    p.add_argument("--input", required=True, help="Path to raw JSON list/object or text payload.")
    p.add_argument("--owner", default="collector")
    p.add_argument("--note", default="")
    args = p.parse_args()

    res = collate_raw(
        repo_dir=args.repo_dir,
        batch=args.batch,
        source=args.source,
        input_path=args.input,
        owner=args.owner,
        note=args.note,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
