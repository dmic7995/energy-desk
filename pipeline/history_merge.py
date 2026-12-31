#!/usr/bin/env python3
"""Merge a freshly built quarterly history into the stored one without losing anything.

quarterly_history_2018.py rebuilds a ticker's file from SEC company facts. The stored file also carries what
the other fills wrote (6-K releases, filing instances, prospectus quarters, trust text, StockAnalysis gaps),
the evidenced earliest public quarter, and recorded corrections. Overwriting it threw those away (2026-12-31:
16 tickers lost quarters and their floor evidence). The rule (energy-data-pipeline): a fetch never replaces
stored data with older or shorter data.

  * a stored non-empty cell wins (it may be a correction or a better source); the rebuild fills empty cells
    and adds quarters the stored file lacks, with that cell's provenance keys;
  * stored top-level keys the rebuild does not produce (earliest_public_q, earliest_public_basis,
    corrections, history_note, entity_note, *_note) are kept; sources are unioned;
  * counts, start and end are recomputed; the coverage note is the stored one when a floor is evidenced.

    python pipeline/history_merge.py --restore <git-rev> [--tickers ...]   # undo a rebuild's losses since <git-rev>
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
QDIR = ROOT / "data" / "briefs" / "quarterly"
ROW_META = {"qkey", "end"}
REBUILD_KEYS = {"ticker", "safe_ticker", "company_name", "currency", "ciks", "sources", "collected_at", "start_q", "end_q",
                "n_quarters", "n_rev_quarters", "n_ocf_quarters", "n_fcf_quarters", "coverage_note", "quarterly"}


def _provenance_keys(field: str) -> List[str]:
    short = {"revenue": "rev", "operating_cash_flow": "ocf"}.get(field, field)
    return [f"{short}_source", f"{field}_source", f"{field}_xbrl", f"{field}_fix", f"{field}_src"]


def merge(stored: Optional[Dict[str, Any]], fresh: Dict[str, Any]) -> Dict[str, Any]:
    if not stored:
        return fresh
    rows: Dict[str, Dict[str, Any]] = {r["qkey"]: dict(r) for r in stored.get("quarterly") or [] if r.get("qkey")}
    for r in fresh.get("quarterly") or []:
        k = r.get("qkey")
        if not k:
            continue
        if k not in rows:
            rows[k] = dict(r)
            continue
        cur = rows[k]
        for f, v in r.items():
            if f in ROW_META or v is None:
                continue
            if cur.get(f) is None:
                cur[f] = v
                for pk in _provenance_keys(f):
                    if pk in r and pk not in cur:
                        cur[pk] = r[pk]
        if cur.get("end") is None and r.get("end"):
            cur["end"] = r["end"]
    ordered = [rows[k] for k in sorted(rows)]
    out = dict(fresh)
    for k, v in stored.items():
        if k not in REBUILD_KEYS and k not in out:
            out[k] = v
    out["sources"] = list(dict.fromkeys((stored.get("sources") or []) + (fresh.get("sources") or [])))
    out["quarterly"] = ordered
    out["start_q"] = ordered[0]["qkey"] if ordered else None
    out["end_q"] = ordered[-1]["qkey"] if ordered else None
    out["n_quarters"] = len(ordered)
    out["n_rev_quarters"] = sum(1 for r in ordered if r.get("revenue") is not None)
    out["n_ocf_quarters"] = sum(1 for r in ordered if r.get("operating_cash_flow") is not None)
    out["n_fcf_quarters"] = sum(1 for r in ordered if r.get("fcf") is not None)
    if stored.get("earliest_public_q") or (stored.get("coverage_note") and "GAP" not in str(stored.get("coverage_note"))
                                           and "GAP" in str(fresh.get("coverage_note"))):
        out["coverage_note"] = stored.get("coverage_note")
    return out


def restore(rev: str, tickers: Optional[List[str]] = None) -> List[str]:
    """Merge each history file as it stood at <rev> back into the current file (current values fill gaps only)."""
    changed = subprocess.check_output(["git", "diff", "--name-only", rev, "--", "data/briefs/quarterly/"], cwd=ROOT, text=True).split()
    done = []
    for path in changed:
        name = Path(path).stem
        if name.startswith("_") or (tickers and name not in {t.replace(":", "_") for t in tickers}):
            continue
        try:
            old = json.loads(subprocess.check_output(["git", "show", f"{rev}:{path}"], cwd=ROOT, text=True))
        except subprocess.CalledProcessError:
            continue
        p = ROOT / path
        if not p.exists():
            continue
        cur = json.loads(p.read_text())
        merged = merge(old, cur)
        if merged != cur:
            p.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            done.append(name)
    return done


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--restore", required=True, help="git revision whose history files to merge back")
    ap.add_argument("--tickers", nargs="*")
    a = ap.parse_args(argv)
    done = restore(a.restore, a.tickers)
    print(f"restored {len(done)} files: {' '.join(done)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
