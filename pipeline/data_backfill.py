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
  6b fit        deflator_fit.py                       deflator choice for tickers without one (--refit: all given)
 7 dossier     render_mensura_brief.py               summaries for tickers with a data file but no summary, or
                                                  whose summary deflates with another series than the recorded one
  8 workbooks   build_workbooks_sec.py --only-missing deflator choice and reconciliation workbooks;
                              --keep-deflator     workbooks that lag the history are rebuilt, kept only if
                                                  at least as complete as the stored one
  8b gates      brief_gates.py recon / summary        per-ticker results kept in the report
  9 quants      quants/run_quants.py                  diagnostics a brief may cite
 10 figures     brief_figures.py                      derived figures for every coverage ticker
 11 check       check_history_2018.py                 the history floor (CONTRACTS.md §E.1)

Every step only adds or fills. quarterly_history_2018.py merges into the stored file (pipeline/history_merge.py)
and, after the SEC steps, any ticker left with more missing quarters than before has the committed file merged
back (the history guard). Workbooks built from older history are rebuilt with their recorded deflator.
  --steps history,fills      run only those steps;  --force  rebuild prep, workbook and dossier for --tickers
A failed step is recorded and the run goes on; data/_state/backfill_report.json lists what was missing before and after.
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


def history_json() -> Dict[str, Any]:
    out = Path("/tmp/history_backfill.json")
    subprocess.run([PY, str(ROOT / "pipeline" / "check_history_2018.py"), "--json", str(out)], cwd=ROOT,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    try:
        return {v["ticker"]: v for v in json.loads(out.read_text()).get("tickers") or []}
    except (OSError, ValueError):
        return {}


def _size(m: Dict[str, Any]) -> int:
    return sum(99 if v == "all" else v for v in m.values())


def stale_workbooks(js: Dict[str, Any]) -> List[str]:
    """Tickers whose workbook lacks quarters the history file now has (the workbook was built from older history)."""
    out = []
    for tk, v in js.items():
        hist = v.get("missing") or {}
        for f, qs in (v.get("wb_missing") or {}).items():
            if set(qs) - set(hist.get(f) or []) and hist.get(f) != ["all"]:
                out.append(tk)
                break
    return sorted(out)


def history_gaps(js: Dict[str, Any] | None = None) -> Dict[str, Any]:
    js = history_json() if js is None else js
    gaps = {}
    for v in js.values():
        m = {k: len(q) if q != ["all"] else "all" for k, q in (v.get("missing") or {}).items() if q}
        if m:
            gaps[v["ticker"]] = m
    return gaps


def survey(tickers: List[str]) -> Dict[str, Any]:
    safe = lambda t: t.replace(":", "_")  # noqa: E731
    sets = {k: have(k) for k in ("data", "summaries", "deflators", "figures", "quants", "quarterly")}
    missing = {k: [t for t in tickers if safe(t) not in v] for k, v in sets.items()}
    js = history_json()
    missing["history_gaps"] = history_gaps(js)
    missing["stale_workbooks"] = stale_workbooks(js)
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


STEPS = ("deflators", "history", "foreign", "fills", "actions", "fit", "prep", "dossier", "workbooks", "gates", "quants", "figures")


def instance_rule_tickers() -> set:
    """Tickers xbrl_instance_fill.py has rules for (any other ticker raises KeyError there)."""
    import ast
    tree = ast.parse((ROOT / "pipeline" / "xbrl_instance_fill.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "RULES" for t in node.targets) and isinstance(node.value, ast.Dict):
            return {k.value for k in node.value.keys if isinstance(k, ast.Constant)}
    return set()


def summary_deflator_stale(tk: str) -> bool:
    """The summary deflates with a different series than the recorded deflator choice."""
    safe = tk.replace(":", "_")
    try:
        d = json.loads((ROOT / "data" / "briefs" / "deflators" / f"{safe}.json").read_text())
        sm = json.loads((ROOT / "data" / "briefs" / "summaries" / f"{safe}.json").read_text())
    except (OSError, ValueError):
        return False
    return bool(d.get("series_id")) and sm.get("ppi_series") != d["series_id"]


def gate_results(tickers: List[str]) -> Dict[str, Any]:
    """Run the recon and summary gates and keep each ticker's failures in the report (the run folder is not committed)."""
    import tempfile
    t0 = time.time()
    out: Dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as d:
        for g in ("recon", "summary"):
            subprocess.run([sys.executable, str(ROOT / "pipeline" / "brief_gates.py"), g, "--tickers", *tickers, "--run-dir", d],
                           cwd=ROOT, capture_output=True, text=True, timeout=1800)
            try:
                rep = json.loads((Path(d) / f"{g}_gate.json").read_text())
            except (OSError, ValueError):
                out[g] = {"status": "not run"}
                continue
            out[g] = {"status": rep["status"], "passed": len(rep["tickers"]) - len(rep["failed"]),
                      "failed": {t: rep["tickers"][t]["fail"] for t in rep["failed"]},
                      "deflator": {t: r.get("deflator") for t, r in rep["tickers"].items() if "deflator" in r}}
    tail = "; ".join(f"{g} {v['status']} ({v.get('passed', 0)}/{len(tickers)})" for g, v in out.items())
    print(f"== gates: {tail}", flush=True)
    return {"step": "gates", "ok": all(v.get("status") == "pass" for v in out.values()), "seconds": round(time.time() - t0),
            "tail": tail, "gates": out}


def guard_history(before: Dict[str, Any], log: List[Dict[str, Any]]) -> None:
    """A fill must never leave a ticker with fewer quarters than it had: merge the committed file back for any that shrank."""
    sys.path.insert(0, str(ROOT / "pipeline"))
    from history_merge import restore
    now = history_gaps()
    worse = sorted(t for t in now if _size(now[t]) > _size(before.get(t) or {}))
    if worse:
        done = restore("HEAD", worse)
        log.append({"step": "history-guard", "ok": True, "seconds": 0,
                    "tail": f"gaps grew for {' '.join(worse)}; merged the committed history back into {' '.join(done) or 'none'}"})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tickers", nargs="*")
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--steps", default=",".join(STEPS), help=f"comma list from {','.join(STEPS)}")
    ap.add_argument("--refit", action="store_true", help="refit the deflator for every ticker given, not only those without one")
    ap.add_argument("--force", action="store_true",
                    help="rebuild prep, workbook (recorded deflator kept) and dossier for every ticker given, not only missing ones")
    a = ap.parse_args(argv)
    want = {x.strip() for x in a.steps.split(",") if x.strip()}
    bad = want - set(STEPS)
    if bad:
        ap.error(f"unknown steps: {' '.join(sorted(bad))}")
    cov = coverage()
    tickers = [t.upper() for t in a.tickers] if a.tickers else cov
    before = survey(tickers)
    print(json.dumps({k: (v if isinstance(v, list) else sorted(v)) for k, v in before.items()}, indent=1))
    if a.plan:
        return 0
    log: List[Dict[str, Any]] = []
    s = lambda *x: [PY, str(ROOT / "pipeline" / x[0]), *x[1:]]  # noqa: E731
    sec_ok = bool(os.environ.get("SEC_USER_AGENT"))
    if "deflators" in want:
        run("deflators", s("fincept_macro.py", "--refresh"), log, 600)
    sec_steps = want & {"history", "foreign", "fills", "actions"}
    if sec_ok and sec_steps:
        hist_targets = [t for t in tickers if t not in TSX_ONLY]
        if "history" in want:
            run("history", s("quarterly_history_2018.py", "--tickers", *hist_targets), log, 3600)
        if "foreign" in want:
            run("foreign", s("sec_6k_quarterly.py", "--auto"), log, 2400)
        if "fills" in want:
            gap_tks = [t for t in before["history_gaps"] if t in tickers and t not in TSX_ONLY and t in instance_rule_tickers()]
            run("fill-tags", s("xbrl_gap_fill.py"), log, 1800)
            if gap_tks:
                run("fill-instances", s("xbrl_instance_fill.py", *gap_tks), log, 2400)
            for f in ("pbt_text_fill.py", "dht_revenue_fill.py", "apa_instance_fill.py"):
                run(f"fill-{f.split('_')[0]}", s(f), log, 1200)
        if "actions" in want:
            run("actions", s("corporate_actions.py", *tickers), log, 1800)
        guard_history(before["history_gaps"], log)
    elif sec_steps:
        log.append({"step": "sec", "ok": False, "tail": "SEC_USER_AGENT not set: SEC steps skipped"})
    have_fit = have("deflators")
    fit_tks = [t for t in tickers if t not in TSX_ONLY and (a.refit or t.replace(":", "_") not in have_fit)
               and (ROOT / "data" / "briefs" / "quarterly" / f"{t.replace(':', '_')}.json").exists()]
    if "fit" in want and sec_ok and fit_tks:  # brief-reconciliation step 1: the company's own output-price index
        run("fit", s("deflator_fit.py", *fit_tks), log, 1800)
    prep_tks = [t for t in tickers if t not in TSX_ONLY] if a.force else before["data"]
    if "prep" in want and prep_tks and os.environ.get("FINCEPT_SCRIPTS_DIR"):
        run("prep", s("fincept_brief_prep.py", "--tickers", *prep_tks), log, 3600)
    with_data = [t for t in tickers if t.replace(":", "_") in have("data")]
    need_summary = with_data if a.force else [t for t in with_data if t.replace(":", "_") not in have("summaries")
                                              or summary_deflator_stale(t)]
    if "dossier" in want and need_summary:
        run("dossier", s("render_mensura_brief.py", "--tickers", *need_summary), log, 2400)
    if "workbooks" in want and sec_ok:  # after the dossier, so the fitted deflator and the completeness guard have the last word
        run("workbooks", s("build_workbooks_sec.py", "--only-missing", *tickers), log, 2400)
        stale = sorted(set(stale_workbooks(history_json())) & set(tickers) | (set(tickers) if a.force else set()))
        if stale:
            run("workbooks-stale", s("build_workbooks_sec.py", "--keep-deflator", *stale), log, 2400)
        refit = sorted(set(fit_tks) - set(stale))
        if "fit" in want and refit:  # a new deflator choice needs its workbook rebuilt (brief-reconciliation step 2)
            run("workbooks-fit", s("build_workbooks_sec.py", "--keep-deflator", *refit), log, 2400)
    if "gates" in want:  # brief-reconciliation step 3 and the summary gate; a fail is reported here and stops any brief
        gated = [t for t in tickers if t.replace(":", "_") in have("deflators")]
        if gated:
            log.append(gate_results(gated))
    if "quants" in want:
        run("quants", s("quants/run_quants.py"), log, 2400)
    if "figures" in want:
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
