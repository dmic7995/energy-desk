#!/usr/bin/env python3
"""Choose each company's inflation adjuster: custom-fitted where the data supports it,
the generic industry index where it does not.

Rules (from the methodology notes):
  * The deflator must be the company's OWN industry output price: never its customers'
    commodity and never an input-cost index. So the candidate pool is built only from
    output-price indices of the segments the company operates in (by SEC SIC code and
    business keywords), e.g. an oilfield-services firm can never be deflated by crude.
  * Confirmed choices are fixed: FRO -> PCU483111483111; HLX/HOS and NESR -> PCU213112213112.
  * EPS is deflated by CPI only (the workbook already does this); this script picks the
    revenue/cash-flow deflator.

Method
  1. Quarterly averages of every candidate monthly index (data/fincept/macro_deflators.json).
  2. y = year-on-year log change of quarterly revenue; x_j = the same for each candidate.
  3. Non-negative least squares on demeaned y and x (weights >= 0, an intercept absorbs volume
     growth). Components under 8% are dropped, at most 3 are kept, weights refit and scaled to
     sum to 1: that is the "custom-fitted composite" (rebased 2018-01 = 100).
  4. Score = R^2 of y on the candidate's own price change. The fitted composite is used only if
     it has >= 12 observations and beats the generic industry index by >= 0.10 R^2 (and reaches
     0.15); otherwise the generic index is kept. A single dominant component (>= 90%) is
     reported as that native index.
  4b. A fitted composite must also win out of sample (weights fitted on the first two thirds of
     quarters, scored on the last third against the generic index), or the generic index is used.
  5. Circularity checks: R^2 >= 0.95 means deflated revenue is almost pure volume (flagged);
     a pass-through beta far above 1 means revenue swings more than price (operating
     leverage; flagged so the reader does not mistake it for real growth).

Output: data/briefs/deflators/<TK>.json (choice, components, stats, rationale, every candidate's
score). build_workbooks_sec.py reads it.

Usage: python pipeline/deflator_fit.py [TICKERS...]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy.optimize import nnls

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
MACRO = ROOT / "data" / "fincept" / "macro_deflators.json"
QDIR = ROOT / "data" / "briefs" / "quarterly"
OUT = ROOT / "data" / "briefs" / "deflators"

SEG = {  # output-price indices only
    "crude": "WPU0561", "gas": "PCU211211", "ngl": "WPU0532", "oilgas": "PCU21112111",
    "refining": "PCU324110324110", "drilling": "PCU213111213111", "ofs": "PCU213112213112",
    "crude_pipe": "PCU486110486110", "gas_pipe": "CUSTOM_GAS_PIPE_SPLICED", "gas_dist": "PCU221210221210",
    "shipping": "PCU483111483111", "ethanol": "PCU325193325193", "chem": "PCU325180325180",
    "aviation": "PCU481211481211", "land": "PCU531120531120",
}
SIC_POOL = [
    (r"^13(11|10)$", ["crude", "gas", "ngl", "oilgas"]),
    (r"^1381$", ["drilling"]), (r"^138[29]$", ["ofs", "drilling"]),
    (r"^29(11|90|92)$", ["refining", "crude_pipe", "gas_pipe", "crude"]),
    (r"^46(10|12|13|19)$", ["crude_pipe", "gas_pipe", "ngl", "refining"]),
    (r"^49(22|23)$", ["gas_pipe", "ngl", "gas_dist"]), (r"^49(24|32|31)$", ["gas_dist", "gas_pipe"]),
    (r"^44\d\d$", ["shipping"]), (r"^28(60|69|19|10)$", ["ethanol", "chem"]),
    (r"^45\d\d$", ["aviation", "ofs"]), (r"^6792$", ["crude", "gas", "ngl"]), (r"^67(95|98)$", ["crude", "gas", "land"]),
    (r"^35(33|59)$", ["ofs", "drilling"]), (r"^16\d\d$", ["ofs"]), (r"^65\d\d$", ["land"]),
]
KEYWORDS = [  # added to the pool when the business description says so
    (r"tanker|shipping|vessel|vlcc|suezmax|lng carrier", "shipping"), (r"refin", "refining"),
    (r"natural gas liquids|\bngl", "ngl"), (r"pipeline", "gas_pipe"), (r"crude oil pipeline|crude gathering", "crude_pipe"),
    (r"drilling rig|contract drilling|offshore drilling", "drilling"), (r"oilfield service|completion|well service|frac", "ofs"),
    (r"ethanol|renewable fuel", "ethanol"), (r"helicopter|aviation", "aviation"), (r"royalt|mineral", "crude"),
    (r"\bgas (producer|production)|dry gas|appalachia|haynesville|marcellus", "gas"), (r"\boil (producer|production)|permian|crude", "crude"),
]
CONFIRMED = {"FRO": "PCU483111483111", "HLX": "PCU213112213112", "HOS": "PCU213112213112", "NESR": "PCU213112213112",
             "NC": "PCU21212121"}  # NC: coal mining is its own output (confirmed 2026-12-10)


def monthly(series: Dict[str, Any]) -> Dict[str, float]:
    m = series.get("monthly") or series.get("observations") or {}
    return {k[:7]: float(v) for k, v in m.items() if v not in (None, "") and re.match(r"\d{4}-\d{2}", k)}


def quarterly(m: Dict[str, float]) -> Dict[str, float]:
    acc: Dict[str, List[float]] = {}
    for ym, v in m.items():
        q = f"{ym[:4]}Q{(int(ym[5:7]) - 1) // 3 + 1}"
        acc.setdefault(q, []).append(v)
    return {q: sum(v) / len(v) for q, v in acc.items() if len(v) == 3}


def yoy(d: Dict[str, float]) -> Dict[str, float]:
    out = {}
    for q, v in d.items():
        p = f"{int(q[:4]) - 1}{q[4:]}"
        if p in d and v and d[p] and v > 0 and d[p] > 0:
            out[q] = math.log(v / d[p])
    return out


def r2(y: np.ndarray, x: np.ndarray) -> Tuple[float, float]:
    if len(y) < 4 or np.std(x) == 0:
        return 0.0, 0.0
    b = np.polyfit(x, y, 1)
    res = y - np.polyval(b, x)
    ss = float(np.sum((y - y.mean()) ** 2)) or 1e-12
    return max(0.0, 1 - float(np.sum(res ** 2)) / ss), float(b[0])


def pool_for(tk: str, sic: str, text: str) -> List[str]:
    segs: List[str] = []
    for pat, s in SIC_POOL:
        if re.match(pat, sic or ""):
            segs += s
    for pat, s in KEYWORDS:
        if re.search(pat, text or "", re.I):
            segs.append(s)
    return list(dict.fromkeys(SEG[s] for s in segs))


def fit(tk: str, sic: str = "", text: str = "", industry_default: Optional[str] = None) -> Dict[str, Any]:
    macro = json.loads(MACRO.read_text())["series"]
    q = json.loads((QDIR / f"{tk.replace(':', '_')}.json").read_text())
    rev = {r["qkey"]: r["revenue"] for r in q.get("quarterly", []) if r.get("revenue")}
    y_all = yoy(rev)
    pool = pool_for(tk, sic, text)
    no_ppi = not pool and (re.match(r"^10\d\d$", sic or "") or re.search(r"uranium|nuclear|lithium|rare earth|gold|copper", text or "", re.I))
    if no_ppi:
        industry_default = "CPIAUCSL"  # no output-price index for this industry in the set: CPI, and say so
    if industry_default and industry_default not in pool and not industry_default.startswith("WPUIP"):
        pool.append(industry_default)
    pool = [s for s in pool if s in macro]
    confirmed = CONFIRMED.get(tk) if CONFIRMED.get(tk) in macro else None
    qs = {s: quarterly(monthly(macro[s])) for s in set(pool + ["CPIAUCSL"] + ([confirmed] if confirmed else []))}
    xs = {s: yoy(v) for s, v in qs.items()}
    common = sorted(set(y_all).intersection(*[set(xs[s]) for s in pool])) if pool else []
    y = np.array([y_all[k] for k in common])

    cands = []
    for s in pool + ["CPIAUCSL"]:
        ks = sorted(set(y_all) & set(xs[s]))
        rr, beta = r2(np.array([y_all[k] for k in ks]), np.array([xs[s][k] for k in ks]))
        cands.append({"series": s, "title": macro[s].get("title"), "r2": round(rr, 3), "beta": round(beta, 2), "n": len(ks)})
    cands.sort(key=lambda c: -c["r2"])

    comp: List[Tuple[str, float]] = []
    fit_r2 = fit_beta = 0.0
    if len(common) >= 12 and len(pool) >= 1:
        X = np.column_stack([[xs[s][k] for k in common] for s in pool])
        w, _ = nnls(X - X.mean(0), y - y.mean())
        if w.sum() > 0:
            keep = [i for i in np.argsort(-w) if w[i] >= 0.08 * w.sum()][:3]
            w2, _ = nnls(X[:, keep] - X[:, keep].mean(0), y - y.mean())
            if w2.sum() > 0:
                comp = [(pool[keep[j]], float(w2[j] / w2.sum())) for j in range(len(keep)) if w2[j] > 0]
                xc = sum(wt * np.array([xs[s][k] for k in common]) for s, wt in comp)
                fit_r2, fit_beta = r2(y, xc)

    generic = industry_default if industry_default in macro else (pool[0] if pool else "CPIAUCSL")
    gen = next((c for c in cands if c["series"] == generic), {"r2": 0.0, "beta": 0.0, "n": 0})
    res: Dict[str, Any] = {"ticker": tk, "sic": sic, "pool": pool, "candidates": cands, "n_obs": len(common),
                           "generic": {"series": generic, **{k: gen.get(k) for k in ("r2", "beta", "n")}}}
    if tk in CONFIRMED and not confirmed:
        raise RuntimeError(f"{tk}: confirmed deflator {CONFIRMED[tk]} is not in macro_deflators.json yet; "
                         "run pipeline/fincept_macro.py first (the workbook keeps its old deflator until then)")
    if confirmed:
        s = confirmed
        c = next((c for c in cands if c["series"] == s), None) or {"r2": None, "beta": None}
        res.update(method="confirmed", series_id=s, components=[{"series": s, "weight": 1.0}], r2=c.get("r2"), beta=c.get("beta"),
                   why=f"Confirmed in the methodology notes for {tk}.")
    elif comp and fit_r2 >= max(0.15, gen["r2"] + 0.10):  # a near-tie usually means collinear indices, not a better product mix
        if comp[0][1] >= 0.9:
            s = comp[0][0]
            res.update(method="fitted (single index)", series_id=s, components=[{"series": s, "weight": 1.0}], r2=round(fit_r2, 3), beta=round(fit_beta, 2),
                       why=f"Of the company's own output-price indices, {macro[s].get('title')} explains its revenue changes best (R² {fit_r2:.2f} vs {gen['r2']:.2f} for the generic index).")
        else:
            sid = f"CUSTOM_FIT_{tk.replace(':', '_')}"
            res.update(method="custom-fitted composite", series_id=sid,
                       components=[{"series": s, "weight": round(wt, 3), "label": macro[s].get("title")} for s, wt in comp],
                       r2=round(fit_r2, 3), beta=round(fit_beta, 2),
                       why="Weights fitted to the company's own revenue changes over the output-price indices of its segments: "
                           + ", ".join(f"{wt:.0%} {macro[s].get('title')}" for s, wt in comp) + f" (R² {fit_r2:.2f} vs {gen['r2']:.2f} generic).")
    else:
        res.update(method="generic industry index", series_id=generic, components=[{"series": generic, "weight": 1.0}],
                   r2=gen["r2"], beta=gen["beta"],
                   why=("Too little history to fit (" + str(len(common)) + " year-on-year quarters)." if len(common) < 12 else
                        f"A fitted composite does not explain revenue clearly better (R² {fit_r2:.2f} vs {gen['r2']:.2f}), so the generic industry index stays."))
    if res["method"] == "custom-fitted composite":  # the recon gate's out-of-sample test, applied at fit time
        hold = holdout_check(tk, res["components"], generic)
        res["holdout"] = hold
        if hold.get("ok") is False:
            res["rejected_fit"] = {k: res[k] for k in ("series_id", "components", "r2", "beta", "why")}
            res.update(method="generic industry index", series_id=generic, components=[{"series": generic, "weight": 1.0}],
                       r2=gen["r2"], beta=gen["beta"],
                       why=(f"The fitted composite (R² {fit_r2:.2f} in sample) fails out of sample: fitted on the first "
                            f"{hold.get('n_train')} quarters it explains R² {hold.get('r2_holdout_fit')} of the last {hold.get('n_test')}, "
                            f"against {hold.get('r2_holdout_generic')} for the generic index, so the generic industry index is used."))
    flags = []
    if no_ppi:
        flags.append("No output-price index for this company's industry is in the deflator set (e.g. uranium/metals): CPI is used; add the BLS series for its product before relying on a 'real revenue' reading.")
    cur = (q.get("currency") or "USD").upper()
    if cur != "USD":
        flags.append(f"Reported in {cur}: the PPIs are US-dollar indices, so deflating {cur} figures mixes in exchange-rate moves (this also weakens the fit). "
                     f"Convert to USD at quarterly average rates first, or use the home-country PPI; the CPI basis has the same caveat.")
    if (res.get("r2") or 0) >= 0.95:
        flags.append("R² >= 0.95: deflated revenue is almost pure volume; say so when presenting it.")
    if (res.get("r2") or 0) < 0.10:
        flags.append("Weak price pass-through (fee-based or contracted revenue): the real series mainly reflects the industry price level, not the company's prices. Read alongside the CPI basis.")
    if res.get("beta") and abs(res["beta"]) > 2.5:
        flags.append(f"Pass-through beta {res['beta']}: revenue swings much more than the price index (operating or hedging leverage).")
    res["flags"] = flags
    if res["series_id"].startswith("CUSTOM_FIT_"):
        res["monthly"] = composite_monthly(macro, res["components"])
    return res


def holdout_check(tk: str, comps: List[Dict[str, Any]], generic: str) -> Dict[str, Any]:
    """Fit the composite's weights on the first two thirds of quarters; score both it and the
    generic index on the last third. A fitted mix that loses out of sample is fitted noise."""
    macro = json.loads(MACRO.read_text())["series"]
    q = json.loads((QDIR / f"{tk.replace(':', '_')}.json").read_text())
    y_all = yoy({r["qkey"]: r["revenue"] for r in q.get("quarterly", []) if r.get("revenue")})
    series = [c["series"] for c in comps]
    if any(s not in macro for s in series + [generic]):
        return {"ok": None, "why": "series not in macro_deflators.json"}
    xs = {s: yoy(quarterly(monthly(macro[s]))) for s in set(series + [generic])}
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
    r_fit, _ = r2(yt, xc)
    r_gen, _ = r2(yt, np.array([xs[generic][k] for k in te]))
    return {"ok": bool(r_fit >= r_gen), "r2_holdout_fit": round(float(r_fit), 3), "r2_holdout_generic": round(float(r_gen), 3),
            "n_train": len(tr), "n_test": len(te), "train_weights": {s: round(float(x), 3) for s, x in zip(series, w)}}


def composite_monthly(macro: Dict[str, Any], comps: List[Dict[str, Any]]) -> Dict[str, float]:
    ms = {c["series"]: monthly(macro[c["series"]]) for c in comps}
    base = {s: m.get("2018-01") for s, m in ms.items()}
    keys = sorted(set.intersection(*[set(m) for m in ms.values()]))
    return {k: round(sum(c["weight"] * ms[c["series"]][k] / base[c["series"]] * 100 for c in comps), 4) for k in keys if all(base.values())}


def override_for(tk: str, choice: Dict[str, Any], macro_series: Dict[str, Any]) -> Dict[str, Any]:
    """The recorded deflator choice as the builders' subsector override (workbook and dossier use the same one).
    A custom composite is added to macro_series (a copy the caller owns) so it can be looked up by its id."""
    sid = choice["series_id"]
    if sid.startswith("CUSTOM_FIT_") and choice.get("monthly"):
        macro_series[sid] = {"title": f"Custom-fitted output-price composite for {tk}", "bls_id": sid, "monthly": choice["monthly"],
                             "components": [{"series": c["series"], "weight": c["weight"], "label": c.get("label") or c["series"]}
                                            for c in choice.get("components") or []]}
    return {
        "ppi_series": sid, "ppi_name": (macro_series.get(sid) or {}).get("title", sid), "deflator_type": choice["method"],
        "deflator_rationale": choice["why"] + (" " + " ".join(choice["flags"]) if choice.get("flags") else "")
                              + " Candidates scored (R² of revenue changes on price changes): "
                              + "; ".join(f"{c['series']} {c['r2']}" for c in (choice.get("candidates") or [])[:6]) + ".",
    }


def main() -> int:
    import sec_common as sec
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*")
    a = ap.parse_args()
    cm = sec.cik_map()
    OUT.mkdir(parents=True, exist_ok=True)
    for tk in a.tickers:
        cik = cm.get(tk.upper())
        sub = sec.submissions(cik) if cik else {}
        text = f"{sub.get('name', '')} {sub.get('sicDescription', '')}"
        r = fit(tk, str(sub.get("sic") or ""), text)
        (OUT / f"{tk.replace(':', '_')}.json").write_text(json.dumps(r, indent=1))
        print(f"{tk:8} {r['method']:26} {r['series_id']:24} R2 {r.get('r2')}  {r['why'][:90]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
