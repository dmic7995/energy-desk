#!/usr/bin/env python3
"""Fill the desk's missing data, one documented step at a time, and report what is still missing.

    python pipeline/data_backfill.py                 # every coverage ticker that lacks something
    python pipeline/data_backfill.py --tickers XOM PSX
    python pipeline/data_backfill.py --plan          # print what is missing, run nothing

Runs in W6 (weekly, and on demand). Needs SEC_USER_AGENT; FINCEPT_SCRIPTS_DIR for the Fincept prep step.
The order follows runbooks/claude/history_backfill.md and runbooks/claude/brief_build.md:

  1 deflators   fincept_macro.py --refresh            BLS PPI/CPI deflators (source of record)
  2 history     quarterly_history_2018.py             SEC XBRL quarters from Q1 2018 (10-Q/10-K filers)
  3 foreign     sec_6k_quarterly.py --auto            6-K earnings releases (20-F/40-F filers)
  4 fills       xbrl_gap_fill, xbrl_instance_fill,    alternative tags, filing instances, trust and
                pbt_text_fill, dht_revenue_fill,      company-specific readers (empty cells only)
                apa_instance_fill
  5 actions     corporate_actions.py                  mergers, renames, delistings from filings
  6 prep        fincept_brief_prep.py                 per-ticker fundamentals for tickers with no data file
  7 workbooks   build_workbooks_sec.py --only-missing deflator choice and reconciliation workbooks
  8 dossier     render_mensura_brief.py               summaries for tickers with a data file but no summary
  9 quants      quants/run_quants.py                  diagnostics a brief may cite
 10 figures     brief_figures.py                      derived figures for every coverage ticker
 11 check       check_history_2018.py                 the history floor (CONTRACTS.md §E.1)

Every step only adds or fills: none of the scripts replaces stored values with blanks. A failed step is
recorded and the run goes on; data/_state/backfill_report.json lists what was missing before and after.
TSX-only issuers need SEDAR+ (a browser run on the Mac) and royalty trusts need text reading; the report
says so rather than leaving them looking complete.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
REPORT = ROOT / "data" / "_state" / "backfill_report.json"
TSX_ONLY = {"AETUF", "ALVOF", "TVK:CA", "GEI:CA", "SGY:CA", "SOIL:CA", "RGSI:CA", "JRNGF", "TWMIF", "VLERF", "PCCYF"}


def coverage() -> List[str]:
    js = json.loads((ROOT / "data" / "stocks.json").read_text())
    return [s["ticker"] for s in js.get("stocks", []) if s.get("group") == "Coverage"]


def have(folder: str) -> set:
    return {Path(f).stem for f in glob.glob(str(ROOT / "data" / "briefs" / folder / "*.json")) if not Path(f).stem.startswith("_")}


def history_gaps() -> Dict[str, Any]:
    out = Path("/tmp/history_backfill.json")
    subprocess.run([PY, str(ROOT / "pipeline" / "check_history_2018.py"), "--json", str(out)], cwd=ROOT,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    try:
        js = json.loads(out.read_text())
    except (OSError, ValueError):
        return {}
    gaps = {}
    for v in js.get("tickers") or []:
        m = {k: len(q) if q != ["all"] else "all" for k, q in (v.get("missing") or {}).items() if q}
        if m:
            gaps[v["ticker"]] = m
    return gaps


def survey(tickers: List[str]) -> Dict[str, Any]:
    safe = lambda t: t.replace(":", "_")  # noqa: E731
    sets = {k: have(k) for k in ("data", "summaries", "deflators", "figures", "quants", "quarterly")}
    missing = {k: [t for t in tickers if safe(t) not in v] for k, v in sets.items()}
    missing["history_gaps"] = history_gaps()
    return missing


def run(name: str, cmd: List[str], log: List[Dict[str, Any]], timeout: int = 1800) -> None:
    t0 = time.time()
    print(f"\n== {name}: {' '.join(cmd[1:])[:200]}", flush=True)
    try:
        p = subprocess.run(cmd, cwd=ROOT, timeout=timeout, text=True, capture_output=True)
        tail = (p.stdout or "")[-1200:] + ("\nSTDERR: " + p.stderr[-600:] if p.returncode and p.stderr else "")
        ok = p.returncode == 0
    except subprocess.TimeoutExpired:
        ok, tail = False, f"timed out after {timeout} s"
    print(tail[-800:], flush=True)
    log.append({"step": name, "ok": ok, "seconds": round(time.time() - t0), "tail": tail[-400:]})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tickers", nargs="*")
    ap.add_argument("--plan", action="store_true")
    a = ap.parse_args(argv)
    cov = coverage()
    tickers = [t.upper() for t in a.tickers] if a.tickers else cov
    before = survey(tickers)
    print(json.dumps({k: (v if isinstance(v, list) else sorted(v)) for k, v in before.items()}, indent=1))
    if a.plan:
        return 0
    log: List[Dict[str, Any]] = []
    s = lambda *x: [PY, str(ROOT / "pipeline" / x[0]), *x[1:]]  # noqa: E731
    sec_ok = bool(os.environ.get("SEC_USER_AGENT"))
    run("deflators", s("fincept_macro.py", "--refresh"), log, 600)
    if sec_ok:
        hist_targets = [t for t in tickers if t not in TSX_ONLY]
        run("history", s("quarterly_history_2018.py", "--tickers", *hist_targets), log, 3600)
        run("foreign", s("sec_6k_quarterly.py", "--auto"), log, 2400)
        gap_tks = [t for t in before["history_gaps"] if t in tickers and t not in TSX_ONLY]
        run("fill-tags", s("xbrl_gap_fill.py"), log, 1800)
        if gap_tks:
            run("fill-instances", s("xbrl_instance_fill.py", *gap_tks), log, 2400)
        for f in ("pbt_text_fill.py", "dht_revenue_fill.py", "apa_instance_fill.py"):
            run(f"fill-{f.split('_')[0]}", s(f), log, 1200)
        run("actions", s("corporate_actions.py", *tickers), log, 1800)
    else:
        log.append({"step": "sec", "ok": False, "tail": "SEC_USER_AGENT not set: SEC steps skipped"})
    if before["data"] and os.environ.get("FINCEPT_SCRIPTS_DIR"):
        run("prep", s("fincept_brief_prep.py", "--tickers", *before["data"]), log, 3600)
    if sec_ok:
        run("workbooks", s("build_workbooks_sec.py", "--only-missing", *tickers), log, 2400)
    need_summary = [t for t in tickers if t.replace(":", "_") in have("data") and t.replace(":", "_") not in have("summaries")]
    if need_summary:
        run("dossier", s("render_mensura_brief.py", "--tickers", *need_summary), log, 2400)
    run("quants", s("quants/run_quants.py"), log, 2400)
    run("figures", s("brief_figures.py", "--tickers", *tickers), log, 1200)
    after = survey(tickers)
    fixed = {k: sorted(set(before[k]) - set(after[k])) for k in before}
    report = {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "tickers": len(tickers),
              "steps": log, "missing_before": {k: (v if isinstance(v, list) else sorted(v)) for k, v in before.items()},
              "missing_after": {k: (v if isinstance(v, list) else sorted(v)) for k, v in after.items()},
              "history_gaps_after": after["history_gaps"], "filled": fixed,
              "not_automatable_here": {"tsx_only_sedar": sorted(TSX_ONLY & set(tickers)),
                                       "note": "SEDAR+ needs a browser run on the Mac (runbooks/claude/history_backfill.md)"}}
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=1))
    print("\nfilled:", json.dumps({k: len(v) for k, v in fixed.items()}), "| still missing:",
          json.dumps({k: len(v) for k, v in report["missing_after"].items()}))
    print("failed steps:", [x["step"] for x in log if not x["ok"]] or "none")
    return 0


if __name__ == "__main__":
    sys.exit(main())
