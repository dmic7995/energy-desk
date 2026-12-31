#!/usr/bin/env python3
"""Build briefs stage by stage through the repo's skill chains (.agents/hierarchy.yml).

    python3 pipeline/brief_pipeline.py --tickers XOM PSX --plan        # show stages, skills, commands
    python3 pipeline/brief_pipeline.py --tickers XOM PSX               # run every stage
    python3 pipeline/brief_pipeline.py --tickers XOM --from recon      # start at a stage
    python3 pipeline/brief_pipeline.py --tickers XOM --only quant,recon --gates-only

Stages, in order (each is a chain in .agents/hierarchy.yml):
  prep    brief-prep            company data and SEC quarters; gate: Q1 2018 history floor
  quant   brief-quant           quant suite (ml4t skills); gate: what each result may be cited as
  recon   brief-reconciliation  deflator and workbook; gate: industry match, circularity, holdout
  dossier brief-dossier         Mensura dossier and summary; gate: summary uses the checked deflator
  liquidity brief-liquidity     buyback window, trailing buybacks, cash calendar and regime; gate: labels, freshness
  draft   brief-draft           article parts (packets go into each model's prompt); gate: numbers traced

With --kind contract (tickers ES NQ CL GC ZN 6J) the stages are liqdata (liquidity-data), buybacks
(liquidity-buybacks), study (liquidity-study) and contract (contract-brief); see research/liquidity/METHOD.md.

For each stage it compiles the chain's skill packet with ai-skills-library (pipeline/skills_lib.py),
saves it in the run folder, runs the chain's commands, then its gates. A failed gate stops the run.
Run folder: data/briefs/runs/<run_id>/ (packets, gate reports, run.json); not committed.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import skills_lib  # noqa: E402

STAGES = [("prep", "brief-prep"), ("quant", "brief-quant"), ("recon", "brief-reconciliation"),
          ("dossier", "brief-dossier"), ("liquidity", "brief-liquidity"), ("draft", "brief-draft")]
# --kind contract: the six futures briefs (ES NQ CL GC ZN 6J) from the liquidity desk's own chains
CONTRACT_STAGES = [("liqdata", "liquidity-data"), ("buybacks", "liquidity-buybacks"), ("study", "liquidity-study"),
                   ("contract", "contract-brief")]
READY = {"recon": "recon", "draft": "briefs-draft"}   # CONTRACTS.md §A stages written on a pass
RUNS = ROOT / "data" / "briefs" / "runs"


def chains() -> Dict[str, Any]:
    return (yaml.safe_load((ROOT / ".agents" / "hierarchy.yml").read_text()) or {}).get("chains") or {}


def fill(cmd: str, tickers: List[str]) -> List[str]:
    return [a for part in shlex.split(cmd) for a in (tickers if part == "{tickers}" else [part])]


def packet_for(chain: str, model: str, rdir: Path, stage: str) -> Dict[str, Any]:
    md = skills_lib.packet(chain, model)
    js = json.loads(skills_lib.packet(chain, model, as_json=True))
    (rdir / f"{stage}.packet.md").write_text(md, encoding="utf-8")
    steps = [{"skill": s["skill"], "skill_md": s["skill_md"], "frame": s["frame"]} for s in js.get("steps", [])]
    missing = [s["skill"] for s in steps if not Path(s["skill_md"]).is_file()]
    return {"packet": str((rdir / f"{stage}.packet.md").relative_to(ROOT)), "skills": steps,
            "pruned": [p["skill"] for p in js.get("pruned", [])], "warnings": js.get("warnings", []), "missing_skill_files": missing}


def run_cmd(argv: List[str], env: Dict[str, str], log: Path) -> int:
    with log.open("a", encoding="utf-8") as f:
        f.write(f"\n$ {' '.join(argv)}\n")
        f.flush()
        p = subprocess.run([sys.executable if argv[0] == "python3" else argv[0], *argv[1:]], cwd=ROOT, env=env,
                           stdout=f, stderr=subprocess.STDOUT)
    return p.returncode


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tickers", nargs="+", required=True)
    ap.add_argument("--kind", choices=["equity", "contract"], default="equity")
    ap.add_argument("--from", dest="start", choices=[s for s, _ in STAGES + CONTRACT_STAGES])
    ap.add_argument("--only", help="comma-separated stages")
    ap.add_argument("--plan", action="store_true", help="resolve and print the stages; run nothing")
    ap.add_argument("--gates-only", action="store_true", help="skip the stage commands; run the gates on existing output")
    ap.add_argument("--keep-going", action="store_true", help="continue after a failed gate (the run is still marked failed)")
    ap.add_argument("--model", default="claude", choices=["claude", "gemini", "codex", "agy"])
    ap.add_argument("--run-id")
    a = ap.parse_args(argv)
    tickers = [t.upper() for tk in a.tickers for t in tk.split(",") if t]
    stages = CONTRACT_STAGES if a.kind == "contract" else STAGES

    names = [s for s, _ in stages]
    todo = names[names.index(a.start):] if a.start else names
    if a.only:
        only = [s.strip() for s in a.only.split(",")]
        todo = [s for s in todo if s in only]
    defs = chains()

    lib = skills_lib.usable_library()
    feat = skills_lib.check_features(lib)
    if feat:
        print("FAIL: ai-skills-library at", lib, "is too old:", "; ".join(feat))
        return 1

    run_id = a.run_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + "-".join(tickers)[:40]
    rdir = RUNS / run_id
    rdir.mkdir(parents=True, exist_ok=True)
    record: Dict[str, Any] = {"run_id": run_id, "tickers": tickers, "model": a.model,
                              "library": {"path": str(lib), "commit": skills_lib.library_commit(lib), "pin": skills_lib.pin().get("ref")},
                              "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stages": []}
    env = dict(os.environ, BRIEF_RUN_DIR=str(rdir), BRIEF_TICKERS=" ".join(tickers))
    status = "pass"
    t0 = time.time()
    for stage in todo:
        chain = dict(stages)[stage]
        spec = defs.get(chain)
        if not spec:
            print(f"FAIL: chain {chain} is not in .agents/hierarchy.yml")
            return 1
        pk = packet_for(chain, a.model, rdir, stage)
        entry: Dict[str, Any] = {"stage": stage, "chain": chain, **pk, "commands": [], "gates": []}
        print(f"\n== {stage} ({chain}): skills " + " -> ".join(s["skill"] for s in pk["skills"])
              + (f"  [pruned: {', '.join(pk['pruned'])}]" if pk["pruned"] else ""))
        if pk["missing_skill_files"]:
            print(f"   FAIL: skill files missing for {pk['missing_skill_files']} (see {pk['packet']})")
            entry["status"] = "fail"
            record["stages"].append(entry)
            status = "fail"
            break
        cmds = [] if a.gates_only else [fill(c, tickers) for c in spec.get("run") or []]
        gates = [fill(c, tickers) for c in spec.get("gate") or []]
        for c in cmds:
            print("   run :", " ".join(c))
        for g in gates:
            print("   gate:", " ".join(g))
        if a.plan:
            entry["status"] = "planned"
            record["stages"].append(entry)
            continue
        ok = True
        for c in cmds:
            rc = run_cmd(c, env, rdir / f"{stage}.log")
            entry["commands"].append({"cmd": " ".join(c), "rc": rc})
            if rc != 0:
                print(f"   FAIL: {' '.join(c)} exited {rc} (log: {(rdir / f'{stage}.log').relative_to(ROOT)})")
                ok = False
                break
        if ok:
            for g in gates:
                rc = run_cmd(g, env, rdir / f"{stage}.log")
                entry["gates"].append({"cmd": " ".join(g), "rc": rc})
                tail = (rdir / f"{stage}.log").read_text(encoding="utf-8").strip().splitlines()[-1:]
                print(f"   {'pass' if rc == 0 else 'FAIL'}: {tail[0] if tail else ''}")
                ok = ok and rc == 0
        entry["status"] = "pass" if ok else "fail"
        record["stages"].append(entry)
        if ok and stage in READY:
            day = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
            files = [str(p.relative_to(ROOT)) for p in sorted(rdir.glob("*_gate.json"))]
            subprocess.run([sys.executable, str(ROOT / "pipeline" / "ready_flag.py"), READY[stage], "--date", day,
                            "--files", *files, "--by", "brief_pipeline", "--notes", f"run {run_id}: {' '.join(tickers)}"],
                           cwd=ROOT, capture_output=True)
        if not ok:
            status = "fail"
            if not a.keep_going:
                break
    record.update(status="planned" if a.plan else status, finished_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    (rdir / "run.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    if not a.plan:
        runs = ROOT / "data" / "runs"
        runs.mkdir(parents=True, exist_ok=True)
        with (runs / "task-runs.jsonl").open("a", encoding="utf-8") as f:  # CONTRACTS.md §G
            f.write(json.dumps({"task": "brief_pipeline", "run_id": run_id, "owner": a.model,
                                "started_at": record["started_at"], "finished_at": record["finished_at"], "status": status,
                                "minutes": round((time.time() - t0) / 60, 1), "tokens_in": None, "tokens_out": None,
                                "notes": f"{' '.join(tickers)}; stages {','.join(s['stage'] + ':' + s['status'] for s in record['stages'])}; "
                                         f"library {str(record['library']['commit'])[:7]}"}) + "\n")
    print(f"\nrun {run_id}: {record['status'].upper()}  (record: {(rdir / 'run.json').relative_to(ROOT)})")
    return 0 if record["status"] in ("pass", "planned") else 1


if __name__ == "__main__":
    sys.exit(main())
