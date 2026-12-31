#!/usr/bin/env python3
"""Gates between brief stages (the `gate` commands in .agents/hierarchy.yml).

Each gate checks one stage's output for the requested tickers, writes a JSON report and exits 1 if
anything blocks the next stage. Later gates read earlier reports from the same run folder.

    python3 pipeline/brief_gates.py history --tickers XOM PSX   # prep: Q1 2018 history floor
    python3 pipeline/brief_gates.py quant   --tickers XOM       # quant: what the brief may cite
    python3 pipeline/brief_gates.py recon   --tickers XOM       # reconciliation: deflator and workbook
    python3 pipeline/brief_gates.py summary --tickers XOM       # dossier: summary uses the checked deflator
    python3 pipeline/brief_gates.py draft   --tickers XOM       # draft: numbers traced, no buy/sell wording

--run-dir (default $BRIEF_RUN_DIR, else data/briefs/runs/latest) is where reports are written and read.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

BRIEFS = ROOT / "data" / "briefs"
MIN_OBS = 30            # fewer observations than this: "too few to judge"
STALE_DAYS = 7          # quant as_of more than this many days before the last bar: rerun
WEIGHT_TOL = 0.01


def safe(tk: str) -> str:
    return tk.replace(":", "_")


def load(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def run_dir(arg: Optional[str]) -> Path:
    d = Path(arg or os.environ.get("BRIEF_RUN_DIR") or (BRIEFS / "runs" / "latest"))
    if not d.is_absolute():
        d = ROOT / d
    d.mkdir(parents=True, exist_ok=True)
    return d


def finish(name: str, rdir: Path, per: Dict[str, Dict[str, Any]], extra: Optional[Dict[str, Any]] = None) -> int:
    failed = sorted(t for t, r in per.items() if r["fail"])
    report = {"gate": name, "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "status": "fail" if failed else "pass", "failed": failed, "tickers": per, **(extra or {})}
    (rdir / f"{name}_gate.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    for t, r in per.items():
        print(f"{'FAIL' if r['fail'] else 'ok  '} {t:8} " + "; ".join(r["fail"] + [f"warn: {w}" for w in r.get("warn", [])]))
    print(f"{name} gate: {'FAIL' if failed else 'PASS'} ({len(per) - len(failed)}/{len(per)} tickers)")
    return 1 if failed else 0


# --------------------------------------------------------------------------------------------------
# history (prep) and the workbook half of the history rule (recon)

def history_report() -> Dict[str, Any]:
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        out = f.name
    subprocess.run([sys.executable, str(ROOT / "pipeline" / "check_history_2018.py"), "--json", out],
                   check=True, capture_output=True, text=True, cwd=ROOT)
    rep = json.load(open(out))
    os.unlink(out)
    return rep


def history_check(tickers: List[str], with_workbook: bool) -> Dict[str, Dict[str, Any]]:
    rep = history_report()
    by = {r["ticker"].upper(): r for r in rep.get("tickers", [])}
    per: Dict[str, Dict[str, Any]] = {}
    for tk in tickers:
        r = by.get(tk.upper()) or by.get(safe(tk).upper())
        fail, warn = [], []
        if not r:
            fail.append("no data/briefs/quarterly file (run the prep stage)")
        else:
            miss = {k: v for k, v in (r.get("missing") or {}).items() if v}
            if miss:
                fail.append("history below the Q1 2018 floor: " + ", ".join(f"{k} {len(v) if v != ['all'] else 'all'}" for k, v in miss.items()))
            if r.get("floor") != "2018Q1":
                warn.append(f"floor {r.get('floor')} ({r.get('floor_basis') or 'no basis recorded'})")
            if with_workbook:
                if r.get("wb_workbook") == "missing":
                    fail.append("no reconciliation workbook")
                wmiss = {k: v for k, v in (r.get("wb_missing") or {}).items() if v}
                if wmiss:
                    fail.append("workbook below the floor: " + ", ".join(wmiss))
                if r.get("wb_deflator_base_row") is False:
                    fail.append("workbook has no deflator base row")
        per[tk] = {"fail": fail, "warn": warn}
    return per


def gate_history(a) -> int:
    return finish("history", run_dir(a.run_dir), history_check(a.tickers, with_workbook=False))


# --------------------------------------------------------------------------------------------------
# quant: decide what each quant result may be cited as (ml4t-lookahead-bias, -transaction-costs,
# -triple-barrier, -information-coefficient), and fail on stale or impossible results

def last_bar_date(tk: str) -> Optional[str]:
    for name in (f"S_{safe(tk)}.csv", f"{safe(tk)}.csv"):
        p = ROOT / "data" / "bars" / name
        if p.exists():
            last = None
            with p.open(newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    if row.get("date"):
                        last = row["date"][:10]
            return last
    return None


def days_between(a: str, b: str) -> int:
    return (date.fromisoformat(b[:10]) - date.fromisoformat(a[:10])).days


def cite_rules(mods: Dict[str, Any], ic: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}

    def put(key, ok, why=""):
        out[key] = {"citable": ok, "caveat" if ok else "reason": why}

    for key, m in mods.items():
        st = m.get("status", "ok" if m.get("as_of") else "unknown")
        n = m.get("bars_count") or m.get("sessions") or m.get("observations") or m.get("overlap_obs") or m.get("events_labeled")
        if key.startswith("02") or key.startswith("04") or st not in ("ok", "not_cointegrated"):
            put(key, False, m.get("reason") or f"status {st}")
        elif n is not None and n < MIN_OBS:
            put(key, False, f"too few to judge ({n} observations)")
        elif key.startswith("03"):
            if m.get("cointegrated"):
                put(key, True, f"half-life from {m.get('overlap_obs')} overlapping days")
            else:
                put(key, True, "only as 'not cointegrated'; no half-life")
        elif key.startswith("07"):
            k = len(m.get("decay_curve") or [])
            put(key, True, f"peak horizon picked in-sample from {k} horizons: descriptive, not a forecast")
        elif key.startswith("08"):
            put(key, bool(m.get("scenarios")), "gross is before costs: cite a net-of-cost scenario with it"
                if m.get("scenarios") else "no cost scenarios")
        elif key.startswith("10"):
            put(key, True, f"overlapping {m.get('max_holding_days')}-day labels "
                           f"(barriers {m.get('upper_vol_mult')}x {m.get('vol_window')}-day vol): hit rates are not independent")
        else:
            put(key, True, "")
    if ic:
        months = ic.get("months_evaluated") or 0
        out["09_cross_sectional_ic"] = ({"citable": False, "reason": f"too few to judge ({months} monthly ICs; need {MIN_OBS})"}
                                        if months < MIN_OBS else
                                        {"citable": True, "caveat": f"{months} monthly ICs, universe {ic.get('universe_size')}"})
    return out


def gate_quant(a) -> int:
    q = load(BRIEFS / "quants.json")
    if not q:
        print("FAIL: data/briefs/quants.json missing (run pipeline/quants/run_quants.py)")
        return 1
    rows = {t["symbol"].upper(): t for t in q.get("tickers", [])}
    missing_listed = {s.upper() for s in q.get("missing_bar_tickers") or []}
    per: Dict[str, Dict[str, Any]] = {}
    for tk in a.tickers:
        fail, warn = [], []
        row = rows.get(tk.upper())
        bars_last = last_bar_date(tk)
        detail = load(BRIEFS / "quants" / f"{safe(tk)}.json") or {}
        mods = detail.get("modules") or {}
        if not row:
            fail.append("not in quants.json (run the quant stage)")
        elif bars_last and not row.get("has_bars"):
            fail.append("bar file exists but the quant run saw no bars")
        elif not bars_last and tk.upper() not in missing_listed:
            fail.append("no bar file and not listed as missing")
        elif not bars_last:
            warn.append("no daily bars: no quant results to cite")
        for key, m in mods.items():
            as_of = m.get("as_of")
            if not as_of or not bars_last:
                continue
            gap = days_between(as_of, bars_last)
            if gap < 0:
                fail.append(f"{key} as_of {as_of} is after the last bar {bars_last} (lookahead)")
            elif gap > STALE_DAYS:
                fail.append(f"{key} as_of {as_of} is {gap} days before the last bar {bars_last}: rerun the quant stage")
        rules = cite_rules(mods, q.get("cross_sectional_ic") or {}) if row and row.get("has_bars") else {}
        per[tk] = {"fail": sorted(set(fail)), "warn": warn, "bars_last": bars_last, "cite": rules}
    return finish("quant", run_dir(a.run_dir), per, {"min_obs": MIN_OBS, "stale_days": STALE_DAYS})


# --------------------------------------------------------------------------------------------------
# recon: industry match, confirmed choices, weights, circularity (in-sample flag + out-of-sample
# check of fitted composites), history incl. workbook

def allowed_series() -> Set[str]:
    import deflator_fit as df
    allowed = set(df.SEG.values()) | set(df.CONFIRMED.values())
    try:
        from fincept_valuation import SUBSECTOR_SPECS
        allowed |= {s["ppi_series"] for s in SUBSECTOR_SPECS.values() if s.get("ppi_series")}
    except Exception:
        pass
    return allowed


def holdout_check(tk: str, comps: List[Dict[str, Any]], generic: str) -> Dict[str, Any]:
    """Fit the composite's weights on the first two thirds of quarters; score both it and the
    generic index on the last third. A fitted mix that loses out of sample is fitted noise."""
    import numpy as np
    from scipy.optimize import nnls
    import deflator_fit as df
    macro = json.loads(df.MACRO.read_text())["series"]
    q = json.loads((df.QDIR / f"{safe(tk)}.json").read_text())
    y_all = df.yoy({r["qkey"]: r["revenue"] for r in q.get("quarterly", []) if r.get("revenue")})
    series = [c["series"] for c in comps]
    if any(s not in macro for s in series + [generic]):
        return {"ok": None, "why": "series not in macro_deflators.json"}
    xs = {s: df.yoy(df.quarterly(df.monthly(macro[s]))) for s in set(series + [generic])}
    ks = sorted(set(y_all).intersection(*[set(xs[s]) for s in xs]))
    if len(ks) < 15:
        return {"ok": None, "why": f"only {len(ks)} quarters: too few for a holdout"}
    cut = int(len(ks) * 2 / 3)
    tr, te = ks[:cut], ks[cut:]
    X = np.column_stack([[xs[s][k] for k in tr] for s in series])
    y = np.array([y_all[k] for k in tr])
    w, _ = nnls(X - X.mean(0), y - y.mean())
    if w.sum() <= 0:
        return {"ok": False, "why": "no positive weights on the first two thirds", "n_test": len(te)}
    w = w / w.sum()
    yt = np.array([y_all[k] for k in te])
    xc = sum(wi * np.array([xs[s][k] for k in te]) for s, wi in zip(series, w))
    r_fit, _ = df.r2(yt, xc)
    r_gen, _ = df.r2(yt, np.array([xs[generic][k] for k in te]))
    return {"ok": bool(r_fit >= r_gen), "r2_holdout_fit": round(float(r_fit), 3), "r2_holdout_generic": round(float(r_gen), 3),
            "n_train": len(tr), "n_test": len(te), "train_weights": {s: round(float(x), 3) for s, x in zip(series, w)}}


DISCLOSE = [  # (flag text marker, words the draft must use, label)
    ("R² >= 0.95", ["volume"], "deflated revenue is almost pure volume"),
    ("Pass-through beta", ["leverage"], "revenue swings more than the price index (operating leverage)"),
    ("Reported in", ["exchange", "FX", "currency"], "USD index on non-USD reporting mixes in FX"),
    ("Weak price pass-through", ["fee", "contract"], "real series mainly reflects the industry price level"),
    ("No output-price index", ["CPI"], "no industry PPI: CPI used"),
]


def gate_recon(a) -> int:
    import deflator_fit as df
    allowed = allowed_series() | {"CPIAUCSL"}
    hist = history_check(a.tickers, with_workbook=True)
    per: Dict[str, Dict[str, Any]] = {}
    for tk in a.tickers:
        fail, warn = list(hist[tk]["fail"]), list(hist[tk]["warn"])
        d = load(BRIEFS / "deflators" / f"{safe(tk)}.json")
        must = []
        hold = None
        if not d:
            fail.append("no data/briefs/deflators file (run deflator_fit.py)")
        else:
            sid = d.get("series_id")
            comps = d.get("components") or []
            pool = d.get("pool") or []
            conf = df.CONFIRMED.get(tk.upper())
            if conf and sid != conf:
                fail.append(f"confirmed deflator is {conf}, recorded {sid}")
            bad_pool = [s for s in pool if s not in allowed]
            if bad_pool:
                fail.append(f"candidate pool has non-output-price series {bad_pool}")
            used = [c["series"] for c in comps]
            outside = [s for s in used if s not in pool and s != conf and not (s == "CPIAUCSL" and any("No output-price" in f for f in d.get("flags") or []))]
            if outside:
                fail.append(f"deflator uses series outside the company's industry pool: {outside}")
            wsum = sum(float(c.get("weight") or 0) for c in comps)
            if comps and (abs(wsum - 1) > WEIGHT_TOL or any(float(c.get("weight") or 0) < 0 for c in comps)):
                fail.append(f"weights must be non-negative and sum to 1 (sum {wsum:.3f})")
            if d.get("method") == "custom-fitted composite":
                hold = holdout_check(tk, comps, (d.get("generic") or {}).get("series") or pool[0])
                if hold.get("ok") is False:
                    fail.append(f"fitted composite fails out of sample (R² {hold.get('r2_holdout_fit')} vs generic "
                                f"{hold.get('r2_holdout_generic')} on the last {hold.get('n_test')} quarters): use the generic index")
                elif hold.get("ok") is None:
                    warn.append("holdout not run: " + hold["why"])
            for marker, words, label in DISCLOSE:
                if any(marker in f for f in d.get("flags") or []):
                    must.append({"why": label, "any_of": words})
            s = load(BRIEFS / "summaries" / f"{safe(tk)}.json") or {}
            for k in s.get("dual_deflator", {}).get("recent_quarters", [])[:1]:
                if any(re.search(r"real_eps_(ppi|naics)", kk) for kk in k):
                    fail.append("EPS is deflated by a PPI; EPS uses CPIAUCSL only")
        per[tk] = {"fail": fail, "warn": warn, "deflator": (d or {}).get("series_id"), "method": (d or {}).get("method"),
                   "must_disclose": must, "holdout": hold}
    return finish("recon", run_dir(a.run_dir), per)


# --------------------------------------------------------------------------------------------------
# summary (dossier): the summary the draft reads uses the checked deflator

def gate_summary(a) -> int:
    per: Dict[str, Dict[str, Any]] = {}
    for tk in a.tickers:
        fail, warn = [], []
        s = load(BRIEFS / "summaries" / f"{safe(tk)}.json")
        d = load(BRIEFS / "deflators" / f"{safe(tk)}.json") or {}
        if not s:
            fail.append("no data/briefs/summaries file (run the dossier stage)")
        else:
            if d.get("series_id") and s.get("ppi_series") != d["series_id"]:
                fail.append(f"summary deflates with {s.get('ppi_series')}, the checked deflator is {d['series_id']}")
            if not s.get("deflator_rationale"):
                fail.append("summary has no deflator_rationale")
            if not (s.get("quarterly_coverage") or {}).get("start_q"):
                warn.append("summary has no quarterly_coverage")
        per[tk] = {"fail": fail, "warn": warn}
    return finish("summary", run_dir(a.run_dir), per)


# --------------------------------------------------------------------------------------------------
# draft: every number traced to a data file, no buy/sell wording, disclosures present,
# no quant result cited beyond what the quant gate allows

RECO = re.compile(r"\b(strong\s+buy|strong\s+sell|buy|sell|outperform|underperform|overweight|underweight|accumulate|"
                  r"we\s+recommend|recommend(?:ed)?\s+(?:buying|selling))\b(?!-side)", re.I)
RECO_OK = re.compile(r"\b(sell-side|buy-side|buyback|buybacks|sell-off|selloff)\b", re.I)
NUM = re.compile(r"(?<![\w.])([-−+]?\$?\d[\d,]*(?:\.\d+)?)\s*(%|percent|bps|[kKmMbB](?:n|illion)?\b|x\b)?")
SKIP_CONTEXT = re.compile(r"(RSI|MACD|DMA|Ichimoku|EMA|SMA|Q[1-4]|FY|H[12]|\b(19|20)\d\dQ[1-4])\s*\(?$", re.I)


def flatten_numbers(obj: Any, out: List[float]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        if math.isfinite(obj):
            out.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            flatten_numbers(v, out)
    elif isinstance(obj, list):
        for v in obj:
            flatten_numbers(v, out)
    elif isinstance(obj, str):
        for m in re.finditer(r"[-+]?\d+(?:\.\d+)?", obj.replace(",", "")):
            try:
                out.append(float(m.group(0)))
            except ValueError:
                pass


def source_numbers(tk: str) -> List[float]:
    vals: List[float] = []
    for p in (BRIEFS / "summaries" / f"{safe(tk)}.json", BRIEFS / "data" / f"{safe(tk)}.json",
              BRIEFS / "quants" / f"{safe(tk)}.json", BRIEFS / "deflators" / f"{safe(tk)}.json",
              BRIEFS / "quarterly" / f"{safe(tk)}.json", BRIEFS / "figures" / f"{safe(tk)}.json",
              BRIEFS / "liquidity" / f"{safe(tk)}.json"):
        flatten_numbers(load(p), vals)
    q = load(BRIEFS / "quants.json") or {}
    flatten_numbers(q.get("cross_sectional_ic"), vals)
    return vals


def parse_written(tok: str, unit: Optional[str]) -> Tuple[float, int, List[float]]:
    t = tok.replace("−", "-").replace("$", "").replace(",", "").lstrip("+")
    x = float(t)
    dec = len(t.split(".")[1]) if "." in t else 0
    u = (unit or "").lower()
    scales = [1.0]
    if u in ("%", "percent"):
        scales = [1.0, 0.01]                      # stored as 12.3 or as 0.123
    elif u.startswith("b"):
        scales = [1e9, 1e3]                       # dollars, or $ millions
    elif u.startswith("m"):
        scales = [1e6, 1.0]
    elif u.startswith("k"):
        scales = [1e3]
    return x, dec, scales


def matches(x: float, dec: int, scales: List[float], vals: List[float]) -> bool:
    half = 0.5 * 10 ** (-dec) + 1e-9
    for sc in scales:
        target = x * sc
        tol = half * sc
        for v in vals:
            if abs(v - target) <= tol or abs(abs(v) - abs(target)) <= tol:
                return True
    return False


SKIP_AFTER = re.compile(r"^\s*[-‑]?\s*(DMA|day|week|month|period|bar|EMA|SMA)\b", re.I)


def exempt(text: str, start: int, end: int, x: float, dec: int, unit: Optional[str]) -> bool:
    """Numbers that are labels, not figures: indicator settings, years, quarter names, small counts."""
    if SKIP_CONTEXT.search(text[max(0, start - 12):start]) or SKIP_AFTER.match(text[end:end + 12]):
        return True
    if re.search(r"\(\s*[\d,\s]*$", text[max(0, start - 14):start]) and re.match(r"[\d,\s]*\)", text[end:end + 14]):
        return True                                      # indicator parameters such as (9,26,52,26) or RSI(14)
    if dec == 0 and not unit and 1990 <= x <= 2100:      # a year
        return True
    if dec == 0 and not unit and 0 <= x <= 10:           # small counts and ordinals
        return True
    return False


def svg_text_numbers(tk: str) -> List[float]:
    """Numbers printed on the brief's own charts (the <text> labels only, not coordinates)."""
    vals: List[float] = []
    for p in (BRIEFS / "charts").glob(f"S_{safe(tk)}_*.svg"):
        for t in re.findall(r"<text[^>]*>([^<]*)</text>", p.read_text(encoding="utf-8", errors="replace")):
            flatten_numbers(t, vals)
    return vals


def gate_draft(a) -> int:
    rdir = run_dir(a.run_dir)
    qg = (load(rdir / "quant_gate.json") or {}).get("tickers", {})
    rg = (load(rdir / "recon_gate.json") or {}).get("tickers", {})
    per: Dict[str, Dict[str, Any]] = {}
    for tk in a.tickers:
        fail, warn = [], []
        parts = sorted((BRIEFS / "parts").glob(f"{safe(tk)}_part*.md"))
        if not parts:
            per[tk] = {"fail": ["no drafted parts (run the draft stage)"], "warn": []}
            continue
        vals = source_numbers(tk) + svg_text_numbers(tk)
        unmatched: List[str] = []
        wording: List[str] = []
        full = ""
        for p in parts:
            text = p.read_text(encoding="utf-8")
            full += "\n" + text
            for m in RECO.finditer(text):
                ctx = text[max(0, m.start() - 15):m.end() + 6]
                if not RECO_OK.search(ctx):
                    wording.append(f"{p.name}: '{ctx.strip()}'")
            for m in NUM.finditer(text):
                tok, unit = m.group(1), m.group(2)
                try:
                    x, dec, scales = parse_written(tok, unit)
                except ValueError:
                    continue
                if exempt(text, m.start(1), m.end(1), x, dec, unit):
                    continue
                if not matches(x, dec, scales, vals):
                    unmatched.append(f"{p.name}: {tok}{unit or ''}")
        if wording:
            fail.append(f"buy/sell or recommendation wording ({len(wording)})")
        if unmatched:
            fail.append(f"{len(unmatched)} number(s) not in the ticker's data files or chart labels (computed in the draft, or from another ticker)")
        for item in (rg.get(tk) or {}).get("must_disclose") or []:
            if not any(w.lower() in full.lower() for w in item["any_of"]):
                fail.append(f"must disclose: {item['why']} (none of {item['any_of']} in the draft)")
        cite = (qg.get(tk) or {}).get("cite") or {}
        ic_rule = cite.get("09_cross_sectional_ic") or {}
        if ic_rule.get("citable") is False and re.search(r"\bICIR\b|\bIC\b|information coefficient", full) \
                and "too few to judge" not in full.lower():
            fail.append(f"cites the cross-sectional IC although the quant gate says {ic_rule['reason']}")
        for key, rule in cite.items():
            if key.startswith("08") and rule.get("citable") and re.search(r"\bgross\b", full, re.I) \
                    and not re.search(r"\bnet\b|after costs|net of", full, re.I):
                fail.append("cites a gross quant return without a net-of-cost figure")
        if not qg:
            warn.append("no quant_gate.json in this run: quant citations not checked")
        if not rg:
            warn.append("no recon_gate.json in this run: disclosures not checked")
        per[tk] = {"fail": fail, "warn": warn, "unmatched_numbers": unmatched, "wording": wording}
    return finish("draft", rdir, per)


# --------------------------------------------------------------------------------------------------
# liquidity: the per-ticker context (equity briefs), the contract briefs and the morning brief
LIQ = ROOT / "data" / "liquidity"
LABELS = {"known", "announced", "estimated"}
NOT_FIGURES = re.compile(
    r"\b\d{4}-\d{2}-\d{2}\b|\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) \d{2}-\d{2}\b|\b\d{2}-\d{2}:|\b[A-Z]{1,5}(?:-[A-Z])? \d{2}-\d{2}\b|"
    r"\b\d{1,2}:\d{2}\s*(?:AM|PM)\b|\bv\d+\b|\b(?:2018-23|2024-26|2018-2023|2024 onward)\b|"
    r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}, \d{4}\b|"
    r"\b(?:10|60|252)\s+(?:sessions?|business days?)\b|\b(?:14|75)\s+(?:calendar )?days\b|\bq = 0\.10\b|\bQ[1-4] \d{4}\b|"
    r"\b(?:E[1-8]|C1)\b|\b(?:50|30)% (?:up|down)\b|\b\d+-(?:Week|Year|Month)\b|\bITEM 2\.02\b|\bItem 2\.02\b|\b10b5-1\b|\b8-K\b|\b10-[QK]\b|"
    r"\bH\.4\.1\b|\b6J\b|\bUS10Y\b|\bJP10Y\b|\btop 50\b|\bNasdaq-100\b|\bS&P 500\b|\b10-year\b|\b[0-9]+(?:st|nd|rd|th)\b", re.I)


def _signed_match(x: float, dec: int, scales: List[float], vals: List[Any], unit: Optional[str] = None) -> bool:
    """vals: numbers, or (number, unit) pairs; with pairs, a printed bn/mn must match a figure in the same unit."""
    half = 0.5 * 10 ** (-dec) + 1e-9
    u = (unit or "").lower()
    want = "bn" if u.startswith("b") else "mn" if u.startswith("m") else None
    for item in vals:
        v, vu = (item if isinstance(item, tuple) else (item, None))
        if want and vu is not None and want not in str(vu).lower().replace("billion", "bn").replace("million", "mn"):
            continue
        if any(abs(v - x * sc) <= half * sc for sc in scales):
            return True
    return False


def trace_text(md: str, vals: List[float]) -> List[str]:
    """Every number printed in a liquidity brief must equal one of the brief's own figures, sign included
    (a drain printed as an add fails). Dates, clock times, version tags and labels are not figures; a
    comma-free four-digit number from 1990 to 2100 is read as a year."""
    text = NOT_FIGURES.sub(" ", md)
    text = re.sub(r"https?://\S+|research/\S+|data/\S+|pipeline/\S+", " ", text)
    bad = []
    for m in NUM.finditer(text):
        tok, unit = m.group(1), m.group(2)
        try:
            x, dec, scales = parse_written(tok, unit)
        except ValueError:
            continue
        if dec == 0 and not unit and "," not in tok and 1990 <= x <= 2100:
            continue
        if dec == 0 and not unit and 0 <= x <= 10 and not tok.startswith(("+", "-", "−", "$")):
            continue                                       # ordinals and small counts in prose
        if SKIP_CONTEXT.search(text[max(0, m.start(1) - 12):m.start(1)]):
            continue
        if not _signed_match(x, dec, scales + [1.0], vals, unit):
            bad.append(f"{tok}{unit or ''}")
    return bad


def _source_numbers(src: str, cache: Dict[str, List[float]]) -> Optional[List[float]]:
    m = re.match(r"(data/\S+?\.(?:json|csv))", src or "")
    if not m:
        return None
    path = m.group(1)
    if path not in cache:
        p = ROOT / path
        vals: List[float] = []
        if p.suffix == ".json" and p.exists():
            flatten_numbers(load(p), vals)
        elif p.suffix == ".csv" and p.exists():
            for line in p.read_text(encoding="utf-8").splitlines()[-400:]:
                for cell in line.split(","):
                    try:
                        vals.append(float(cell))
                    except ValueError:
                        pass
        cache[path] = vals
    return cache[path]


def figure_check(doc: Dict[str, Any]) -> List[str]:
    """Labels and sources present, and every figure that is not marked derived found again in its source file."""
    fails = []
    figs = doc.get("figures") or []
    cache: Dict[str, List[float]] = {}
    unfound = []
    for f in figs:
        v = f.get("value")
        if f.get("derived") or isinstance(v, bool) or not isinstance(v, (int, float)):
            continue
        nums = _source_numbers(f.get("source", ""), cache)
        if nums is None:
            continue
        dec = len(repr(float(v)).split(".")[1].rstrip("0")) if "." in repr(float(v)) else 0
        tol = 0.5 * 10 ** (-min(dec, 6)) + 1e-9
        if not any(abs(n - v) <= max(tol, 1e-9 * abs(v)) for n in nums):
            unfound.append(f"{f['label']}={v}")
    if unfound:
        fails.append(f"{len(unfound)} figure(s) not found in their source file: {unfound[:5]}")
    nolab = [f["label"] for f in figs if f.get("confidence") not in LABELS]
    nosrc = [f["label"] for f in figs if not f.get("source")]
    if nolab:
        fails.append(f"{len(nolab)} figure(s) without a known/announced/estimated label: {nolab[:4]}")
    if nosrc:
        fails.append(f"{len(nosrc)} figure(s) without a source: {nosrc[:4]}")
    for f in doc.get("sources") or []:
        if not (ROOT / f).exists():
            fails.append(f"source file missing: {f}")
    return fails


def wording_check(text: str) -> List[str]:
    out = []
    for m in RECO.finditer(text):
        ctx = text[max(0, m.start() - 15):m.end() + 6]
        if not RECO_OK.search(ctx):
            out.append(ctx.strip())
    return out


def freshness(max_days: int = 4) -> List[str]:
    fails = []
    reg = load(LIQ / "regime.json") or {}
    cal = load(LIQ / "calendar.json") or {}
    today = datetime.now(timezone.utc).date()
    for name, d in (("regime (SOFR)", reg.get("as_of")), ("calendar", cal.get("as_of"))):
        if not d:
            fails.append(f"{name}: missing")
        elif (today - datetime.fromisoformat(d).date()).days > max_days:
            fails.append(f"{name} is from {d}, more than {max_days} days old")
    study = load(LIQ / "swing_study.json")
    lock = load(ROOT / "research" / "liquidity" / "PREREG_LOCK.json") or {}
    if study and study.get("prereg_sha256") != lock.get("sha256"):
        fails.append("the swing study was run on a pre-registration that does not match the lock")
    return fails


def gate_liquidity(a) -> int:
    """Per-ticker liquidity context for equity briefs (data/briefs/liquidity/<TK>.json)."""
    rdir = run_dir(a.run_dir)
    common = freshness()
    per: Dict[str, Dict[str, Any]] = {}
    for tk in a.tickers:
        doc = load(BRIEFS / "liquidity" / f"{safe(tk)}.json")
        if not doc:
            per[tk] = {"fail": ["no liquidity context (run: python -m pipeline.liquidity.briefs tickers " + tk + ")"], "warn": []}
            continue
        fail = list(common) + figure_check(doc)
        words = wording_check(" ".join(doc.get("text") or []))
        if words:
            fail.append(f"buy/sell wording: {words[:2]}")
        warn = [] if doc.get("company") else ["no SEC quarterly filer under this ticker: context has the calendar and regime only"]
        per[tk] = {"fail": fail, "warn": warn, "figures": len(doc.get("figures") or [])}
    return finish("liquidity", rdir, per)


def gate_contract(a) -> int:
    """Contract briefs (data/liquidity/contracts/<C>.json) and the morning brief (name: morning)."""
    rdir = run_dir(a.run_dir)
    common = freshness()
    per: Dict[str, Dict[str, Any]] = {}
    for name in a.tickers:
        p = LIQ / "brief" / "latest.json" if name.lower() == "morning" else LIQ / "contracts" / f"{name.upper()}.json"
        doc = load(p)
        if not doc:
            per[name] = {"fail": [f"missing {p.relative_to(ROOT)} (run: python -m pipeline.liquidity.briefs {'morning' if name.lower() == 'morning' else 'contracts ' + name})"], "warn": []}
            continue
        vals: List[Any] = []
        for f in doc.get("figures") or []:                                         # the brief's own figures only, with units
            nums: List[float] = []
            flatten_numbers(f.get("value"), nums)
            vals += [(n, f.get("unit") or "") for n in nums]
        flatten_numbers((load(LIQ / "buybacks.json") or {}).get("rule"), vals)      # the stated blackout rule (14 days)
        md = doc.get("markdown") or ""
        fail = list(common) + figure_check(doc)
        bad = trace_text(md, vals)
        if bad:
            fail.append(f"{len(bad)} number(s) not traced to a figure or data file: {bad[:6]}")
        words = wording_check(md)
        if words:
            fail.append(f"buy/sell wording: {words[:2]}")
        per[name] = {"fail": fail, "warn": [], "figures": len(doc.get("figures") or []), "untraced": bad}
    return finish("contract", rdir, per)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("gate", choices=["history", "quant", "recon", "summary", "draft", "liquidity", "contract"])
    ap.add_argument("--tickers", nargs="+", required=True)
    ap.add_argument("--run-dir")
    a = ap.parse_args(argv)
    a.tickers = [t for tk in a.tickers for t in tk.split(",") if t]
    return {"history": gate_history, "quant": gate_quant, "recon": gate_recon,
            "summary": gate_summary, "draft": gate_draft, "liquidity": gate_liquidity, "contract": gate_contract}[a.gate](a)


if __name__ == "__main__":
    sys.exit(main())
