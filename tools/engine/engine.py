#!/usr/bin/env python3
"""Zero-dependency cross-repository orchestration engine for dmic7995.

Provides deterministic preflight, ready-flag gating, disjoint Claude/Gemini
chunk emission, mutual cross-check review gates, Breve export sync, and
cross-repo healthchecks without consuming LLM tokens.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

TZ_NY = ZoneInfo("America/New_York")


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today_ny() -> str:
    return datetime.now(TZ_NY).strftime("%Y-%m-%d")


def load_json(path: str, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def cmd_check_ready(args: argparse.Namespace) -> int:
    flag_dir = os.path.join(args.repo_dir, "data", "_ready", args.stage)
    files = sorted(glob.glob(os.path.join(flag_dir, "*.json")))
    if not files:
        print(json.dumps({"ok": False, "stage": args.stage, "reason": "no_flag_found"}))
        return 1

    latest_path = files[-1]
    doc = load_json(latest_path, {})
    if doc.get("status") == "not_reached":
        print(json.dumps({"ok": False, "stage": args.stage, "reason": "not_reached", "file": latest_path}))
        return 2

    produced_at = doc.get("produced_at")
    if not produced_at:
        print(json.dumps({"ok": False, "stage": args.stage, "reason": "missing_produced_at", "file": latest_path}))
        return 1

    ts = datetime.fromisoformat(produced_at.replace("Z", "+00:00"))
    age_h = (datetime.now(timezone.utc) - ts).total_seconds() / 3600.0
    fresh = age_h <= args.max_age_hours
    out = {
        "ok": fresh,
        "stage": args.stage,
        "file": os.path.relpath(latest_path, args.repo_dir),
        "produced_at": produced_at,
        "produced_by": doc.get("produced_by"),
        "age_hours": round(age_h, 2),
        "max_age_hours": args.max_age_hours,
    }
    print(json.dumps(out, indent=2))
    return 0 if fresh else 1


def cmd_emit_chunk(args: argparse.Namespace) -> int:
    raw_dir = os.path.join(args.repo_dir, "data", "staging", "raw", args.batch)
    os.makedirs(raw_dir, exist_ok=True)
    existing = sorted(glob.glob(os.path.join(raw_dir, "chunk-*.json")))
    next_num = len(existing) + 1
    chunk_name = f"chunk-{next_num:03d}.json"
    chunk_path = os.path.join(raw_dir, chunk_name)

    payload = load_json(args.input)
    envelope = {
        "batch_id": args.batch,
        "chunk": chunk_name,
        "source": args.source,
        "emitted_at": now_utc_iso(),
        "emitted_by": args.owner,
        "records": payload,
    }
    save_json(chunk_path, envelope)
    print(json.dumps({"ok": True, "chunk_path": os.path.relpath(chunk_path, args.repo_dir)}))
    return 0


def cmd_pending(args: argparse.Namespace) -> int:
    raw_dir = os.path.join(args.repo_dir, "data", "staging", "raw", args.batch)
    done_dir = os.path.join(args.repo_dir, "data", "staging", "done", args.batch)
    chunks = sorted(glob.glob(os.path.join(raw_dir, "chunk-*.json")))
    pending = []
    for c in chunks:
        base = os.path.basename(c)
        marker = os.path.join(done_dir, base.replace(".json", ".done.json"))
        if not os.path.exists(marker):
            pending.append(os.path.relpath(c, args.repo_dir))
    batch_complete = os.path.exists(os.path.join(raw_dir, "BATCH_COMPLETE.json"))
    print(json.dumps({
        "batch": args.batch,
        "pending_count": len(pending),
        "pending": pending,
        "batch_complete": batch_complete,
    }, indent=2))
    return 0


def cmd_gate(args: argparse.Namespace) -> int:
    rev_dir = os.path.join(args.repo_dir, "data", "staging", "reviews", args.batch)
    os.makedirs(rev_dir, exist_ok=True)
    out_file = os.path.join(rev_dir, f"{args.reviewer}_checked_{args.subject}.json")
    record = {
        "batch_id": args.batch,
        "reviewer": args.reviewer,
        "subject": args.subject,
        "status": args.status,
        "reviewed_at": now_utc_iso(),
        "notes": args.notes,
    }
    save_json(out_file, record)

    c_to_g = load_json(os.path.join(rev_dir, "claude_checked_gemini.json"), {})
    g_to_c = load_json(os.path.join(rev_dir, "gemini_checked_claude.json"), {})
    mutual_ok = (c_to_g.get("status") == "approved") and (g_to_c.get("status") == "approved")
    print(json.dumps({
        "ok": True,
        "review_file": os.path.relpath(out_file, args.repo_dir),
        "mutual_signoff_complete": mutual_ok,
    }, indent=2))
    return 0


def cmd_export_breve_sync(args: argparse.Namespace) -> int:
    energy_dir = os.path.expanduser(args.energy_dir)
    breve_dir = os.path.expanduser(args.breve_dir)
    src_desk = os.path.join(energy_dir, "exports", "breve", "desk_stocks.json")
    dst_desk = os.path.join(breve_dir, "data", "energy_desk_index.json")
    if not os.path.exists(src_desk):
        print(json.dumps({"ok": False, "reason": "missing_source", "src": src_desk}))
        return 1
    os.makedirs(os.path.dirname(dst_desk), exist_ok=True)
    shutil.copy2(src_desk, dst_desk)

    for fn in ("markets.json", "wire_since.json"):
        s = os.path.join(energy_dir, "exports", "breve", fn)
        if os.path.exists(s):
            d = os.path.join(breve_dir, "data", "energy_desk", fn)
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)

    print(json.dumps({"ok": True, "synced_to": dst_desk, "synced_at": now_utc_iso()}))
    return 0


def cmd_healthcheck(args: argparse.Namespace) -> int:
    base = os.path.expanduser(args.base_dir)
    specs = [
        ("energy-desk", "prices-evening", 26, True),
        ("energy-desk", "triage", 8, True),
        ("energy-desk", "breve-export", 26, True),
        ("energy-desk", "mac-news", 12, False),
        ("breve-matutinum", "gather", 26, True),
        ("breve-matutinum", "assemble", 26, True),
    ]
    now = datetime.now(timezone.utc)
    report = {"checked_at": now_utc_iso(), "failures": [], "warnings": [], "ok_stages": []}

    for repo, stage, max_h, critical in specs:
        repo_path = os.path.join(base, repo)
        if not os.path.isdir(repo_path):
            report["warnings"].append(f"{repo}:{stage} (local clone not found at {repo_path})")
            continue
        flags = sorted(glob.glob(os.path.join(repo_path, "data", "_ready", stage, "*.json")))
        if not flags:
            msg = f"{repo}:{stage} missing ready flag"
            (report["failures"] if critical else report["warnings"]).append(msg)
            continue
        doc = load_json(flags[-1], {})
        ts_str = doc.get("produced_at")
        if not ts_str:
            (report["failures"] if critical else report["warnings"]).append(f"{repo}:{stage} missing produced_at")
            continue
        age_h = (now - datetime.fromisoformat(ts_str.replace("Z", "+00:00"))).total_seconds() / 3600.0
        if age_h > max_h:
            msg = f"{repo}:{stage} stale ({age_h:.1f}h > {max_h}h)"
            (report["failures"] if critical else report["warnings"]).append(msg)
        else:
            report["ok_stages"].append(f"{repo}:{stage} ({age_h:.1f}h)")

    print(json.dumps(report, indent=2))
    return 1 if report["failures"] else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Cross-repository orchestration CLI for dmic7995.")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_cr = sub.add_parser("check-ready", help="Verify stage ready flag exists and is fresh.")
    p_cr.add_argument("--repo-dir", default=".")
    p_cr.add_argument("--stage", required=True)
    p_cr.add_argument("--max-age-hours", type=float, default=26.0)
    p_cr.set_defaults(func=cmd_check_ready)

    p_em = sub.add_parser("emit-chunk", help="Emit a raw collection chunk into disjoint staging.")
    p_em.add_argument("--repo-dir", default=".")
    p_em.add_argument("--batch", required=True)
    p_em.add_argument("--source", required=True)
    p_em.add_argument("--input", required=True)
    p_em.add_argument("--owner", default="claude")
    p_em.set_defaults(func=cmd_emit_chunk)

    p_pd = sub.add_parser("pending", help="List raw staging chunks lacking a .done.json marker.")
    p_pd.add_argument("--repo-dir", default=".")
    p_pd.add_argument("--batch", required=True)
    p_pd.set_defaults(func=cmd_pending)

    p_gt = sub.add_parser("gate", help="Write mutual Claude/Gemini cross-check approval record.")
    p_gt.add_argument("--repo-dir", default=".")
    p_gt.add_argument("--batch", required=True)
    p_gt.add_argument("--reviewer", required=True, choices=["claude", "gemini"])
    p_gt.add_argument("--subject", required=True, choices=["claude", "gemini"])
    p_gt.add_argument("--status", required=True, choices=["approved", "rejected", "needs_fix"])
    p_gt.add_argument("--notes", default="")
    p_gt.set_defaults(func=cmd_gate)

    p_sy = sub.add_parser("export-breve-sync", help="Sync Energy Desk exports into Breve Matutinum.")
    p_sy.add_argument("--energy-dir", default="~/energy-desk")
    p_sy.add_argument("--breve-dir", default="~/breve-matutinum")
    p_sy.set_defaults(func=cmd_export_breve_sync)

    p_hc = sub.add_parser("healthcheck", help="Check cross-repo ready-flag SLAs.")
    p_hc.add_argument("--base-dir", default="~")
    p_hc.set_defaults(func=cmd_healthcheck)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
