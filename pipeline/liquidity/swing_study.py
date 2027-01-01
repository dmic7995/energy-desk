#!/usr/bin/env python3
"""Pre-registered test: are multi-day ranges wider around scheduled liquidity events? (research/liquidity/prereg.yml)

    python -m pipeline.liquidity.swing_study          # needs data/liquidity/{history.csv,bars/,buybacks.json}

Stops if prereg.yml does not match the hash in PREREG_LOCK.json. Writes data/liquidity/swing_study.json.
Skills applied: ml4t-continuous-futures (roll-immune daily range; swings across roll gaps dropped),
ml4t-calendar-ops (sessions are the contract's own bar dates), ml4t-point-in-time and ml4t-lookahead-bias
(event deciles from the previous 252 business days only; baselines end three sessions before the event),
ml4t-backtest-overfitting (every primary test counted; Benjamini-Hochberg; discovery and holdout).
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import sys
from bisect import bisect_left
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
PRE = ROOT / "research" / "liquidity" / "prereg.yml"
LOCK = ROOT / "research" / "liquidity" / "PREREG_LOCK.json"
DATA = ROOT / "data" / "liquidity"
OUT = DATA / "swing_study.json"


# Choices the pre-registration does not spell out, and corrections made after an independent review
# (2026-12-31) so the code does what prereg.yml says. Results always carry this list.
IMPLEMENTATION_NOTES = [
    "E1/E2 start once the full previous 252 business days exist (first eligible date about Oct 2018).",
    "Dedupe drops an event within 5 sessions of the previous event of its class (not of the last kept one).",
    "Controls exclude sessions within 3 of any event of any class before dedupe.",
    "E7 is the first crossing above 50% in each calendar quarter; E8 the first fall below 30% after it.",
    "Tax due dates skip DC Emancipation Day (April 18 in 2022 and 2023); the 2020 and 2021 IRS postponements are not applied (statutory dates).",
    "The secondary swing needs at least 30 roll-free baseline swings; the roll-gap rule flags about 20 sessions a year on ES, so some volatile windows drop out of the secondary only.",
    "Bars with high <= low (CL on 2020-04-20/21, negative prices) are excluded.",
    "E7/E8 use today's top 50 and today's market caps for all years (survivorship; not point in time).",
    "v1 results computed before the review were superseded on 2026-12-31 by this corrected run; the pre-registration file itself did not change.",
]


class PreregMismatch(SystemExit):
    pass


def load_prereg() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    raw = PRE.read_bytes()
    lock = json.loads(LOCK.read_text())
    h = hashlib.sha256(raw).hexdigest()
    if h != lock["sha256"]:
        raise PreregMismatch(f"FAIL: research/liquidity/prereg.yml changed after it was locked (sha256 {h[:12]} != {lock['sha256'][:12]}). "
                             "A change needs Daniel's approval and a new lock.")
    return yaml.safe_load(raw), lock


# ---------------------------------------------------------------- data
def read_bars(code: str) -> Dict[str, np.ndarray]:
    with (DATA / "bars" / f"{code}.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if float(r["high"]) > float(r["low"]) > 0]
    return {"date": np.array([r["date"] for r in rows]), **{k: np.array([float(r[k]) for r in rows]) for k in ("open", "high", "low", "close")}}


def read_panel() -> List[Dict[str, Any]]:
    with (DATA / "history.csv").open() as f:
        return list(csv.DictReader(f))


def fnum(v: str) -> Optional[float]:
    return float(v) if v not in ("", None) else None


def event_dates(panel: List[Dict[str, Any]], buy: Optional[Dict[str, Any]], pre: Dict[str, Any]) -> Dict[str, List[str]]:
    ev: Dict[str, List[str]] = {k: [] for k in pre["events"] if k != "dedupe_sessions"}
    settle_idx = [i for i, r in enumerate(panel) if (fnum(r["settle_gross_mn"]) or 0) > 0]
    nets = {i: fnum(panel[i]["settle_net_mn"]) or 0.0 for i in settle_idx}
    for i in settle_idx:
        if i < 252:          # the decile needs the full previous 252 business days (prereg: E1/E2)
            continue
        past = [nets[j] for j in settle_idx if i - 252 <= j < i]
        if len(past) < 20:
            continue
        hi, lo = np.quantile(past, 0.9), np.quantile(past, 0.1)
        if nets[i] > 0 and nets[i] > hi:
            ev["E1_settle_drain"].append(panel[i]["date"])
        if nets[i] < 0 and nets[i] < lo:
            ev["E2_settle_add"].append(panel[i]["date"])
    for r in panel:
        d = r["date"]
        if r["tax_day"] == "1":
            ev["E3_tax_date"].append(d)
        if r["quarter_end"] == "1":
            ev["E4_quarter_end"].append(d)
        elif r["month_end"] == "1":
            ev["E5_month_end"].append(d)
        if r["fomc_day"] == "1":
            ev["E6_fomc"].append(d)
    if buy:
        rows = [(r["date"], (r.get("top50") or {}).get("share_cap")) for r in buy.get("daily", []) if (r.get("top50") or {}).get("share_cap") is not None]
        armed, prev, quarters = False, None, set()
        for d, sh in rows:
            q = (d[:4], (int(d[5:7]) - 1) // 3)
            if prev is not None and prev <= 0.5 < sh and q not in quarters:   # first crossing of each calendar quarter
                ev["E7_blackout_heavy"].append(d)
                quarters.add(q)
                armed = True
            elif armed and sh < 0.3:
                ev["E8_window_reopen"].append(d)
                armed = False
            prev = sh
    ev["C1_scheduled_drains"] = sorted(set(ev["E1_settle_drain"]) | set(ev["E3_tax_date"]) | set(ev["E4_quarter_end"]))
    return ev


# ---------------------------------------------------------------- outcomes
def outcomes(b: Dict[str, np.ndarray], pre: Dict[str, Any]) -> Dict[str, np.ndarray]:
    n = len(b["date"])
    lhl = np.log(b["high"] / b["low"])
    b0, b1 = pre["outcome"]["baseline"]
    base = np.full(n, np.nan)
    for s in range(n):
        lo, hi = s + b0, s + b1
        if lo >= 0 and hi < n:
            base[s] = np.median(lhl[lo:hi + 1])
    out: Dict[str, np.ndarray] = {}
    for w, (a, z) in pre["outcome"]["windows"].items():
        v = np.full(n, np.nan)
        for s in range(n):
            if s + a >= 0 and s + z < n and np.isfinite(base[s]) and base[s] > 0:
                v[s] = np.log(lhl[s + a:s + z + 1].mean() / base[s])
        out[w] = v
    # secondary: 3-session swing over t0..t0+2 against the median 3-session swing over the baseline
    gap = np.abs(np.log(b["open"][1:] / b["close"][:-1]))
    gap = np.concatenate([[0.0], gap])
    roll = np.zeros(n, bool)
    for s in range(61, n):
        med = np.median(gap[s - 60:s])
        roll[s] = med > 0 and gap[s] > 5 * med
    swing = np.full(n, np.nan)
    for s in range(n - 2):
        if not roll[s + 1] and not roll[s + 2]:
            swing[s] = np.log(b["high"][s:s + 3].max() / b["low"][s:s + 3].min())
    sec = np.full(n, np.nan)
    for s in range(n):
        lo, hi = s + b0, s + b1 - 2   # baseline swings must end by t0-3
        if lo >= 0 and s + 2 < n and np.isfinite(swing[s]):
            ref = swing[lo:hi + 1]
            ref = ref[np.isfinite(ref)]
            if len(ref) >= 30:
                sec[s] = np.log(swing[s] / np.median(ref))
    out["swing3"] = sec
    out["_roll_gaps"] = roll
    out["_lhl"] = lhl
    return out


def to_index(dates: np.ndarray, d: str) -> Optional[int]:
    i = bisect_left(list(dates), d)
    return i if i < len(dates) else None


def dedupe(idx: List[int], k: int) -> List[int]:
    """Drop an event within k sessions of the previous event of its class (prereg: dedupe_sessions)."""
    out: List[int] = []
    prev = None
    for i in sorted(set(idx)):
        if prev is None or i - prev > k:
            out.append(i)
        prev = i
    return out


# ---------------------------------------------------------------- statistics
def boot_ci(d: np.ndarray, rng: np.random.Generator, draws: int) -> Tuple[float, float]:
    m = rng.choice(d, size=(draws, len(d)), replace=True).mean(axis=1)
    return float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def signflip_p(d: np.ndarray, rng: np.random.Generator, draws: int, one_sided: Optional[float] = None) -> float:
    obs = d.mean()
    sims = (rng.choice([-1.0, 1.0], size=(draws, len(d))) * np.abs(d)).mean(axis=1)
    if one_sided is None:
        return float((np.sum(np.abs(sims) >= abs(obs)) + 1) / (draws + 1))
    sgn = np.sign(one_sided) or 1.0
    return float((np.sum(sgn * sims >= sgn * obs) + 1) / (draws + 1))


def bh(pvals: List[float], q: float) -> Tuple[List[bool], List[float]]:
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m)
    prev = 1.0
    for rank, i in reversed(list(enumerate(order, 1))):
        prev = min(prev, pvals[i] * m / rank)
        adj[i] = prev
    return [bool(a <= q) for a in adj], [float(a) for a in adj]


# ---------------------------------------------------------------- the study
def run() -> Dict[str, Any]:
    pre, lock = load_prereg()
    inf = pre["inference"]
    rng = np.random.default_rng(int(inf["seed"]))
    draws = 10000
    panel = read_panel()
    buy = json.loads((DATA / "buybacks.json").read_text()) if (DATA / "buybacks.json").exists() else None
    evd = event_dates(panel, buy, pre)
    rrp_prev = {}
    for i in range(1, len(panel)):
        rrp_prev[panel[i]["date"]] = fnum(panel[i - 1]["rrp_bn"])
    disc0, disc1 = pre["periods"]["discovery"]
    hold0 = pre["periods"]["holdout"][0]
    k_dedupe = int(pre["events"]["dedupe_sessions"])
    lock_day = str(lock.get("locked_at") or "")[:10]
    excl = int(pre["controls"]["exclude_within"])
    pool = 30
    min_ctrl = int(pre["controls"]["min_controls"])
    tests: List[Dict[str, Any]] = []
    per_contract: Dict[str, Any] = {}
    overlaps: Dict[str, Any] = {}
    for code in pre["contracts"]:
        b = read_bars(code)
        dates = b["date"]
        oc = outcomes(b, pre)
        raw_idx = {c: [i for i in (to_index(dates, d) for d in ds) if i is not None] for c, ds in evd.items()}
        idx = {c: dedupe(v, k_dedupe) for c, v in raw_idx.items()}
        all_ev = set()
        for c, ii in raw_idx.items():      # every event of every class, before dedupe, blocks controls (prereg)
            if c.startswith("E"):
                all_ev |= set(ii)
        blocked = np.zeros(len(dates), bool)
        for i in all_ev:
            blocked[max(0, i - excl):i + excl + 1] = True
        per_contract[code] = {"sessions": int(len(dates)), "first": str(dates[0]), "last": str(dates[-1]),
                              "roll_gaps_flagged": int(oc["_roll_gaps"].sum()),
                              "median_daily_range_pts_60": float(np.median((b["high"] - b["low"])[-60:])),
                              "median_daily_range_pct_60": float(100 * np.median(oc["_lhl"][-60:])),
                              "last_close": float(b["close"][-1])}
        for c, ii in idx.items():
            if code == pre["contracts"][0] and c.startswith("E"):
                others = set().union(*[set(v) for k, v in idx.items() if k != c and k.startswith("E")])
                near = sum(1 for i in ii if any(abs(i - j) <= 2 for j in others))
                overlaps[c] = {"events": len(ii), "share_near_other_class": round(near / len(ii), 2) if ii else None}
            for w in list(pre["outcome"]["windows"]) + ["swing3"]:
                v = oc[w]
                rows = []
                for i in ii:
                    if not np.isfinite(v[i]):
                        continue
                    lo, hi = max(0, i - pool), min(len(dates) - 1, i + pool)
                    ctrl = [v[s] for s in range(lo, hi + 1) if s != i and not blocked[s] and np.isfinite(v[s])]
                    if len(ctrl) < min_ctrl:
                        continue
                    rows.append((str(dates[i]), float(v[i] - np.median(ctrl)), rrp_prev.get(str(dates[i]))))
                disc = np.array([r[1] for r in rows if disc0 <= r[0] <= disc1])
                hold = np.array([r[1] for r in rows if r[0] >= hold0])
                t: Dict[str, Any] = {"contract": code, "event": c, "window": w, "primary": w != "swing3"}
                if len(disc) >= 2:
                    lo_ci, hi_ci = boot_ci(disc, rng, draws)
                    t["discovery"] = {"n": int(len(disc)), "effect": float(disc.mean()), "pct": float(100 * (np.exp(disc.mean()) - 1)),
                                      "ci95_pct": [float(100 * (np.exp(lo_ci) - 1)), float(100 * (np.exp(hi_ci) - 1))],
                                      "p": signflip_p(disc, rng, draws)}
                else:
                    t["discovery"] = {"n": int(len(disc)), "p": 1.0}
                if len(hold) >= 3:
                    direction = t["discovery"].get("effect", 0.0) or 0.0
                    t["holdout"] = {"n": int(len(hold)), "effect": float(hold.mean()), "pct": float(100 * (np.exp(hold.mean()) - 1)),
                                    "p_one_sided": signflip_p(hold, rng, draws, one_sided=direction) if direction else None}
                else:
                    t["holdout"] = {"n": int(len(hold))}
                # monitoring, not a test: events after the pre-registration was locked (part of the holdout; no new p-value)
                live = np.array([r[1] for r in rows if r[0] > lock_day])
                t["live"] = {"since": lock_day, "n": int(len(live)), "wider": int((live > 0).sum()),
                             "pct": float(100 * (np.exp(live.mean()) - 1)) if len(live) else None}
                if c in ("E1_settle_drain", "E2_settle_add") and w == "event":
                    hi_r = np.array([r[1] for r in rows if r[2] is not None and r[2] > 200])
                    lo_r = np.array([r[1] for r in rows if r[2] is not None and r[2] <= 200])
                    t["descriptive_rrp_split"] = {"rrp_above_200bn": {"n": int(len(hi_r)), "pct": float(100 * (np.exp(hi_r.mean()) - 1)) if len(hi_r) else None},
                                                  "rrp_200bn_or_less": {"n": int(len(lo_r)), "pct": float(100 * (np.exp(lo_r.mean()) - 1)) if len(lo_r) else None}}
                tests.append(t)
    prim = [t for t in tests if t["primary"]]
    sig, adj = bh([t["discovery"].get("p", 1.0) for t in prim], float(str(inf["multiple_testing"]).split("q = ")[-1]))
    for t, s, a in zip(prim, sig, adj):
        t["discovery"]["q_bh"] = a
        t["discovery"]["bh_significant"] = s
    for t in tests:
        n = t["discovery"]["n"]
        h = t["holdout"]
        if n < int(inf["min_obs"]):
            t["verdict"] = "too few to judge"
        elif not t["primary"]:
            t["verdict"] = "secondary (no verdict)"
        elif not t["discovery"].get("bh_significant"):
            t["verdict"] = "not significant"
        elif h.get("n", 0) < int(inf["holdout_min_obs"]):
            t["verdict"] = "holdout too small"
        elif h.get("p_one_sided") is not None and h["p_one_sided"] < 0.10 and np.sign(h["effect"]) == np.sign(t["discovery"]["effect"]):
            t["verdict"] = "replicated"
        else:
            t["verdict"] = "not replicated"
    for code, pc in per_contract.items():
        pc["findings"] = [{"event": t["event"], "window": t["window"], "pct": round(t["discovery"]["pct"], 1),
                           "holdout_pct": round(t["holdout"]["pct"], 1) if "pct" in t["holdout"] else None,
                           "points_at_current_range": round(pc["median_daily_range_pts_60"] * t["discovery"]["pct"] / 100, 4),
                           "verdict": t["verdict"], "n": t["discovery"]["n"], "n_holdout": t["holdout"]["n"]}
                          for t in tests if t["contract"] == code and t["verdict"] in ("replicated", "not replicated", "holdout too small")]
    counts: Dict[str, int] = {}
    for t in prim:
        counts[t["verdict"]] = counts.get(t["verdict"], 0) + 1
    return {"prereg_version": pre["version"], "prereg_sha256": lock["sha256"], "prereg_commit": lock["committed_in"],
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "data_through": max(pc["last"] for pc in per_contract.values()), "primary_tests": len(prim), "verdict_counts": counts,
            "events": {c: {"n": len(v), "first": v[0] if v else None, "last": v[-1] if v else None} for c, v in evd.items()},
            "event_dates": evd, "overlaps": overlaps, "contracts": per_contract, "tests": tests,
            "notes": ["Effects are log ratios against matched ordinary days; pct = exp(effect) - 1.",
                      "Ranges, not direction. A replicated widening says the swing tends to be larger, not which way it goes.",
                      f"Benjamini-Hochberg over all {len(prim)} primary tests (q = 0.10); tests with fewer than 2 events count with p = 1."],
            "implementation_notes": IMPLEMENTATION_NOTES}


def main() -> int:
    try:
        res = run()
    except PreregMismatch as e:
        print(e)
        return 2
    OUT.write_text(json.dumps(res, indent=1, default=float))
    print(f"{res['primary_tests']} primary tests, data through {res['data_through']}: {res['verdict_counts']}")
    for code, pc in res["contracts"].items():
        for f in pc["findings"]:
            print(f"  {code} {f['event']} {f['window']}: {f['pct']:+.1f}% (n={f['n']}, holdout {f['holdout_pct']}% n={f['n_holdout']}) -> {f['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
