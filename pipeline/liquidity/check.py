#!/usr/bin/env python3
"""Gates for the liquidity chains (.agents/hierarchy.yml). Exit 1 on a failure; never loosened without Daniel.

    python -m pipeline.liquidity.check data       # sources answered, cross-checks hold, nothing stale
    python -m pipeline.liquidity.check buybacks   # top 50 found, windows for most of them, shares read
    python -m pipeline.liquidity.check study      # pre-registration lock, test count, MIN_OBS, BH applied
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "liquidity"
CORE = ("td_auctions", "tga", "flows", "sofr", "rrp", "fomc")
MIN_CORR = 0.90
MAX_STALE_DAYS = 5


def load(name):
    p = DATA / name
    return json.loads(p.read_text()) if p.exists() else None


def check_data():
    st, fails, warns = load("status.json") or {}, [], []
    src = st.get("sources") or {}
    for k in CORE:
        if not (src.get(k) or {}).get("ok"):
            fails.append(f"{k}: {(src.get(k) or {}).get('error') or 'missing'}")
    c = (st.get("checks") or {}).get("settle_vs_dts")
    if not c:
        fails.append("no settlement cross-check")
    elif c["corr"] < MIN_CORR:
        fails.append(f"auction-based net settlement vs DTS net debt cash: corr {c['corr']} < {MIN_CORR}")
    t = (st.get("checks") or {}).get("tga_h41_vs_dts")
    if t and t["median_abs_diff_bn"] > 5:
        warns.append(f"H.4.1 Wednesday TGA differs from the DTS by a median ${t['median_abs_diff_bn']} bn")
    if st.get("stale"):
        fails.append(f"stale: {st['stale']}")
    for name in ("calendar.json", "regime.json"):
        if not load(name):
            fails.append(f"{name} missing")
    an = load("analytics.json")
    if not an:
        warns.append("analytics.json missing (pipeline/liquidity/analytics.py)")
    else:
        for c in an.get("stress") or []:
            if not c.get("source"):
                fails.append(f"analytics: {c.get('key')} has no source")
            if c.get("stress") is not None and not (0 <= c["stress"] <= 100):
                fails.append(f"analytics: {c.get('key')} stress {c['stress']} outside 0-100")
            if c.get("value") is None:
                warns.append(f"analytics: {c.get('label')} has no value yet ({c.get('note') or 'no data'})")
    return fails, warns


def check_buybacks():
    bb, fails, warns = load("buybacks.json"), [], []
    if not bb:
        return ["buybacks.json missing"], warns
    top = [c for c in bb["companies"] if c.get("rank") and c["rank"] <= 50]
    if len(top) < 50:
        fails.append(f"only {len(top)} ranked companies (need 50)")
    nowin = [c["ticker"] for c in top if not c.get("windows")]
    if len(nowin) > 5:
        fails.append(f"{len(nowin)} of the top 50 have no window estimate: {nowin[:8]}")
    noshares = [c["ticker"] for c in top if not (c.get("shares") or {}).get("shares")]
    if noshares:
        fails.append(f"no cover-page shares for {noshares}")
    if bb.get("largest_excluded_bn") and bb.get("smallest_top50_bn") and bb["largest_excluded_bn"] > bb["smallest_top50_bn"]:
        fails.append("ranking error: an excluded company is larger than the 50th")
    ranked = [c for c in bb["companies"] if c.get("rank")]
    if len(ranked) and ranked[-1]["rank"] < 60:
        warns.append(f"candidate pool ranks only {ranked[-1]['rank']} US companies; widen CANDIDATES so the 50th sits well inside it")
    return fails, warns


def check_study():
    st, fails, warns = load("swing_study.json"), [], []
    lock = json.loads((ROOT / "research" / "liquidity" / "PREREG_LOCK.json").read_text())
    h = hashlib.sha256((ROOT / "research" / "liquidity" / "prereg.yml").read_bytes()).hexdigest()
    if h != lock["sha256"]:
        fails.append("prereg.yml no longer matches its lock")
    if not st:
        return fails + ["swing_study.json missing"], warns
    if st.get("prereg_sha256") != lock["sha256"]:
        fails.append("results were computed on a different pre-registration")
    if st.get("primary_tests") != 6 * 9 * 3:
        fails.append(f"{st.get('primary_tests')} primary tests, pre-registered 162")
    for t in st["tests"]:
        if t["primary"] and t["verdict"] in ("replicated", "not replicated") and t["discovery"]["n"] < 30:
            fails.append(f"{t['contract']} {t['event']} {t['window']}: judged with n={t['discovery']['n']} < 30")
        if t["primary"] and "q_bh" not in t["discovery"]:
            fails.append(f"{t['contract']} {t['event']} {t['window']}: no BH q-value")
    age = (dt.date.today() - dt.date.fromisoformat(st["data_through"])).days
    if age > 7:
        warns.append(f"study data ends {st['data_through']} ({age} days ago)")
    return fails, warns


def main(argv=None) -> int:
    what = (argv or sys.argv[1:] or ["data"])[0]
    fails, warns = {"data": check_data, "buybacks": check_buybacks, "study": check_study}[what]()
    for w in warns:
        print("warn:", w)
    for f in fails:
        print("FAIL:", f)
    print(f"liquidity {what} gate: {'FAIL' if fails else 'PASS'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
