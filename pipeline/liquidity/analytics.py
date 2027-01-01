#!/usr/bin/env python3
"""Liquidity analytics: what the quant and analytics skills add on top of the calendar, regime and study.

    python -m pipeline.liquidity.analytics          # reads data/liquidity/, writes data/liquidity/analytics.json

  stress          eight funding gauges, each ranked against its own history (percentile of the latest value among
                  every observation since the series starts, oriented so 100 = the tightest it has been). Levels that
                  drift for years (reserves) are ranked as four-week changes instead (ml4t-non-stationarity).
  rate_gauge      SOFR and its 1st/25th/75th/99th percentiles inside the Fed's target range, with IORB and the
                  standing repo minimum bid rate.
  regime_history  the regime's funding and buffer bands (regime.py, METHOD.md §3) applied to every day since 2018,
                  as runs: how long the current state has lasted and how often each state occurred (ml4t-regime-features).
  events          one tile per pre-registered event class: the next date by the study's own definitions
                  (swing_study.event_dates on the calendar extended forward), the replicated results, and the events
                  since the pre-registration was locked (ml4t-drift-detection; monitoring, no new p-values).
  flows_weekly    net Treasury settlement cash per week as a share of reserves since 2018, for the heatmap.

Descriptive only: nothing here changes research/liquidity/prereg.yml or adds a test. Every value names its source.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import sys
from bisect import bisect_right
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline.liquidity import liq_calendar as lc  # noqa: E402
from pipeline.liquidity import regime as rg  # noqa: E402

DATA = ROOT / "data" / "liquidity"
RAW = DATA / "raw"
RATES = ROOT / "data" / "rates"
OUT = DATA / "analytics.json"
SPARK = 30
FORWARD_BDAYS = 140


def raw(name: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    p = RAW / f"{name}.json"
    if not p.exists():
        return [], {}
    js = json.loads(p.read_text())
    return js.get("rows", []), js.get("provenance", {})


def fnum(v: Any) -> Optional[float]:
    try:
        return None if v in (None, "") else float(v)
    except (TypeError, ValueError):
        return None


def read_history() -> List[Dict[str, Any]]:
    with (DATA / "history.csv").open() as fh:
        return list(csv.DictReader(fh))


def rank(series: List[Tuple[str, float]], tighter: str) -> Optional[Dict[str, Any]]:
    """Percentile of the latest value among all observations, oriented so 100 = tightest."""
    if len(series) < 20:
        return None
    vals = sorted(v for _, v in series)
    last_d, last_v = series[-1]
    pr = 100.0 * bisect_right(vals, last_v) / len(vals)
    stress = pr if tighter == "higher" else 100.0 - pr
    q = lambda p: vals[min(len(vals) - 1, int(p * (len(vals) - 1)))]  # noqa: E731
    return {"value": round(last_v, 2), "as_of": last_d, "pct_rank": round(pr, 1), "stress": round(stress, 1),
            "since": series[0][0], "n": len(series), "median": round(q(0.5), 2), "p10": round(q(0.1), 2), "p90": round(q(0.9), 2),
            "spark": [[d, round(v, 2)] for d, v in series[-SPARK:]]}


def stress_components(hist: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    sofr, _ = raw("sofr")
    cp, _ = raw("fred_DCPF3M")
    tb, _ = raw("fred_DTB3")
    comps: List[Dict[str, Any]] = []

    def add(key, label, unit, tighter, series, source, meaning):
        r = rank(series, tighter)
        comps.append({"key": key, "label": label, "unit": unit, "tighter": tighter, "source": source, "meaning": meaning,
                      **(r or {"value": None, "as_of": None, "stress": None, "n": len(series),
                               "note": "fewer than 20 observations so far: no ranking yet"})})

    add("sofr_iorb", "SOFR minus IORB", "bp", "higher",
        [(r["date"], v) for r in hist if (v := fnum(r["sofr_iorb_bp"])) is not None],
        "NY Fed (SOFR), Federal Reserve Board via FRED (IORB)", "Secured overnight funding against the rate the Fed pays on reserves.")
    add("sofr_tail", "SOFR 99th percentile minus SOFR", "bp", "higher",
        [(r["date"], round((r["p99"] - r["rate"]) * 100, 1)) for r in sofr if r.get("p99") is not None and r.get("rate") is not None],
        "NY Fed Markets Data API", "How far the most expensive 1% of repo trades pay above the median: a tail of strained borrowers.")
    add("sofr_iqr", "SOFR 75th minus 25th percentile", "bp", "higher",
        [(r["date"], round((r["p75"] - r["p25"]) * 100, 1)) for r in sofr if r.get("p75") is not None and r.get("p25") is not None],
        "NY Fed Markets Data API", "Dispersion of repo rates across the middle half of the market.")
    add("rrp", "ON RRP balance", "$ bn", "lower",
        [(r["date"], v) for r in hist if (v := fnum(r["rrp_bn"])) is not None],
        "NY Fed reverse repo operation results", "The buffer that absorbs drains before they reach reserves.")
    res = [(r["date"], v / 1e3) for r in hist if (v := fnum(r["reserves_mn"])) is not None]
    add("reserves_4w", "Reserves, change over 4 weeks", "$ bn", "lower",
        [(res[i][0], round(res[i][1] - res[i - 20][1], 1)) for i in range(20, len(res))],
        "Federal Reserve Board H.4.1 via FRED (as first usable, two days after the Wednesday)",
        "Ranked as a change: the level has drifted for years, so its percentile would only say what decade it is.")
    srf = [(r["date"], fnum(r["srf_bn"]) or 0.0) for r in hist if r.get("sofr")]
    add("srf_20d", "Standing repo take-up, last 20 sessions", "$ bn", "higher",
        [(srf[i][0], round(sum(v for _, v in srf[i - 19:i + 1]), 1)) for i in range(19, len(srf))],
        "NY Fed repo operation results; FRED RPONTSYD", "Banks borrowing from the Fed's ceiling facility.")
    tbd = {r["date"]: r["value"] for r in tb if r.get("value") is not None}
    add("cp_bill", "3-month financial CP minus T-bill", "bp", "higher",
        [(r["date"], round((r["value"] - tbd[r["date"]]) * 100, 1)) for r in cp if r.get("value") is not None and r["date"] in tbd],
        "Federal Reserve Board commercial paper release and H.15, via FRED (DCPF3M, DTB3)",
        "What banks pay to borrow unsecured for three months over the Treasury's rate.")
    comps.append(swap_spread())
    return comps


def swap_spread() -> Dict[str, Any]:
    """10-year SOFR swap (DTCC trade reports, median rate) minus the 10-year Treasury par yield."""
    ust: Dict[str, float] = {}
    sw: Dict[str, float] = {}
    try:
        with (RATES / "ust_par.csv").open() as fh:
            for r in csv.DictReader(fh):
                if fnum(r.get("10Y")) is not None:
                    ust[r["date"]] = float(r["10Y"])
        with (RATES / "swaps_history.csv").open() as fh:
            for r in csv.DictReader(fh):
                if r.get("tenor") == "10" and fnum(r.get("median")) is not None:
                    sw[r["date"]] = float(r["median"])
    except OSError:
        pass
    series = [(d, round((sw[d] - ust[d]) * 100, 1)) for d in sorted(sw) if d in ust]
    r = rank(series, "lower")
    return {"key": "swap_10y", "label": "10-year SOFR swap spread", "unit": "bp", "tighter": "lower",
            "source": "DTCC swap trade reports (median 10-year SOFR OIS) and Treasury par yield curve (data/rates/)",
            "meaning": "Swap minus Treasury yield. More negative: dealers have less balance sheet to hold Treasuries.",
            **(r or {"value": series[-1][1] if series else None, "as_of": series[-1][0] if series else None, "stress": None,
                     "n": len(series), "note": "fewer than 20 observations so far: no ranking yet"})}


def rate_gauge() -> Dict[str, Any]:
    sofr, _ = raw("sofr")
    eff, _ = raw("effr")
    s = rg.last(sofr, "rate")
    if not s:
        return {}
    d = s["date"]
    hi, lo, io = (rg.value_on(raw(n)[0], d) for n in ("fred_DFEDTARU", "fred_DFEDTARL", "fred_IORB"))
    r2w, _ = raw("repo_2w")
    srf_rate = r2w.get("srf_rate") if isinstance(r2w, dict) else None
    e = rg.last(eff, "rate")
    return {"date": d, "sofr": s["rate"], "p1": s.get("p1"), "p25": s.get("p25"), "p75": s.get("p75"), "p99": s.get("p99"),
            "effr": e["rate"] if e else None, "iorb": io, "target_low": lo, "target_high": hi,
            "srf_min": srf_rate if srf_rate is not None else hi,
            "source": "NY Fed Markets Data API (SOFR, EFFR, percentiles, standing repo); Federal Reserve Board via FRED (range, IORB)"}


def runs(seq: List[Tuple[str, str]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for d, s in seq:
        if out and out[-1]["state"] == s:
            out[-1]["to"] = d
            out[-1]["n"] += 1
        else:
            out.append({"from": d, "to": d, "state": s, "n": 1})
    return out


def regime_history(hist: List[Dict[str, Any]]) -> Dict[str, Any]:
    tops, _ = raw("fred_DFEDTARU")
    fund, buf = [], []
    for r in hist:
        if r["date"] < "2018-01-01":
            continue
        rrp = fnum(r["rrp_bn"])
        if rrp is not None:
            buf.append((r["date"], rg.buffer_state(rrp)))
        sp, p99, srf = fnum(r["sofr_iorb_bp"]), fnum(r["sofr_p99"]), fnum(r["srf_bn"]) or 0.0
        if sp is None:   # IORB starts 2021-07-29
            continue
        top = rg.value_on(tops, r["date"])
        at_ceiling = bool((p99 is not None and top is not None and p99 >= top) or srf > rg.SRF_BUSY_BN)
        fund.append((r["date"], rg.funding_state(sp, at_ceiling)))
    out: Dict[str, Any] = {"bands": {"funding": f"SOFR - IORB: < {rg.SOFT_BP:+.0f} bp soft; to {rg.PRESSURE_BP:+.0f} bp firm; above, pressure. "
                                                "At the ceiling: SOFR's 99th percentile at the top of the target range or standing repo take-up over $1 bn.",
                                     "buffer": f"ON RRP: above ${rg.RRP_AMPLE_BN:.0f} bn ample; ${rg.RRP_THIN_BN:.0f}-{rg.RRP_AMPLE_BN:.0f} bn thin; below, drained."},
                           "note": "Today's bands applied to every day: the buffer since 2018, funding since IORB began (2021-07-29; the standing "
                                   "repo facility also dates from July 2021). Descriptive, not a forecast."}
    for name, seq in (("funding", fund), ("buffer", buf)):
        rr = runs(seq)
        share: Dict[str, Dict[str, int]] = {}
        for d, s in seq:
            share.setdefault(d[:4], {}).setdefault(s, 0)
            share[d[:4]][s] += 1
        out[name] = {"runs": rr, "current": rr[-1] if rr else None, "days_by_year": share,
                     "since": seq[0][0] if seq else None, "n_days": len(seq)}
    return out


def forward_panel(hist: List[Dict[str, Any]], today: dt.date) -> List[Dict[str, Any]]:
    """history.csv plus the business days ahead, with the fields swing_study.event_dates reads."""
    cal = json.loads((DATA / "calendar.json").read_text()) if (DATA / "calendar.json").exists() else {"days": []}
    fomc, _ = raw("fomc")
    fomc_days = {r["date"] for r in fomc if r.get("kind") == "scheduled"}
    cal_by = {d["date"]: d for d in cal.get("days", [])}
    taxd = {d.isoformat() for y in range(today.year, today.year + 2) for d, _ in lc.tax_days(y)}
    last = hist[-1]["date"] if hist else today.isoformat()
    rows = [dict(r) for r in hist]
    for d in lc.bdays(dt.date.fromisoformat(last) + dt.timedelta(days=1), today + dt.timedelta(days=FORWARD_BDAYS * 7 // 5)):
        ds = d.isoformat()
        c = cal_by.get(ds, {})
        st = [e for e in c.get("events", []) if e.get("kind") == "settlement"]
        gross = sum(e.get("gross_bn") or 0 for e in st) * 1e3
        net = sum(e.get("net_bn") or 0 for e in st) * 1e3
        fl = lc.month_end_flags(d)
        rows.append({"date": ds, "settle_gross_mn": str(gross) if st else "0", "settle_net_mn": str(net) if st else "0",
                     "tax_day": "1" if ds in taxd else "0", "quarter_end": "1" if fl["quarter_end"] else "0",
                     "month_end": "1" if fl["month_end"] else "0", "fomc_day": "1" if ds in fomc_days else "0",
                     "rrp_bn": "", "_forward": True, "_in_calendar": ds in cal_by})
    return rows


def event_tiles(hist: List[Dict[str, Any]], today: dt.date) -> List[Dict[str, Any]]:
    from pipeline.liquidity import swing_study as ss
    pre, lock = ss.load_prereg()
    study = json.loads((DATA / "swing_study.json").read_text()) if (DATA / "swing_study.json").exists() else {"tests": []}
    buy = json.loads((DATA / "buybacks.json").read_text()) if (DATA / "buybacks.json").exists() else None
    panel = forward_panel(hist, today)
    horizon = {r["date"]: r.get("_in_calendar", False) for r in panel if r.get("_forward")}
    evd = ss.event_dates(panel, buy, pre)
    cal_end = max((d for d, inside in horizon.items() if inside), default=None)
    bb_end = max((r["date"] for r in (buy or {}).get("daily", [])), default=None)
    tiles = []
    for cls, definition in pre["events"].items():
        if cls == "dedupe_sessions":
            continue
        nxt = next((d for d in evd.get(cls, []) if d >= today.isoformat()), None)
        if cls in ("E1_settle_drain", "E2_settle_add") and nxt and cal_end and nxt > cal_end:
            nxt = None
        tests = [t for t in study.get("tests", []) if t["event"] == cls and t.get("primary")]
        rep = [{"contract": t["contract"], "window": t["window"], "pct": round(t["discovery"]["pct"], 1),
                "ci95_pct": [round(x, 1) for x in t["discovery"].get("ci95_pct", [])], "holdout_pct": round(t["holdout"]["pct"], 1) if "pct" in t["holdout"] else None,
                "n": t["discovery"]["n"], "n_holdout": t["holdout"].get("n"), "live": t.get("live")}
               for t in tests if t.get("verdict") == "replicated"]
        judged = [t for t in tests if t.get("verdict") not in ("too few to judge",)]
        horizon_note = {"E1_settle_drain": f"settlement amounts are known or announced through {cal_end}",
                        "E2_settle_add": f"settlement amounts are known or announced through {cal_end}",
                        "E7_blackout_heavy": f"estimated blackout shares run through {bb_end}",
                        "E8_window_reopen": f"estimated blackout shares run through {bb_end}"}.get(cls)
        tiles.append({"event": cls, "definition": definition, "next": nxt,
                      "sessions_away": (len([d for d in horizon if today.isoformat() <= d < nxt]) if nxt else None),
                      "today": nxt == today.isoformat(), "horizon_note": horizon_note if not nxt else None,
                      "replicated": rep, "tests_judged": len(judged), "tests_total": len(tests),
                      "past_events": len([d for d in evd.get(cls, []) if d < today.isoformat()])})
    return tiles


def flows_weekly(hist: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    weeks: Dict[str, Dict[str, float]] = {}
    for r in hist:
        net, res = fnum(r["settle_net_mn"]), fnum(r["reserves_mn"])
        if net is None or r["date"] < "2018-01-01":
            continue
        d = dt.date.fromisoformat(r["date"])
        wk = (d - dt.timedelta(days=d.weekday())).isoformat()
        w = weeks.setdefault(wk, {"net_mn": 0.0, "res_mn": 0.0})
        w["net_mn"] += net
        if res:
            w["res_mn"] = res
    return [{"week": k, "net_bn": round(v["net_mn"] / 1e3, 1),
             "pct_reserves": round(100 * v["net_mn"] / v["res_mn"], 2) if v["res_mn"] else None} for k, v in sorted(weeks.items())]


def build(today: Optional[dt.date] = None) -> Dict[str, Any]:
    from zoneinfo import ZoneInfo
    today = today or dt.datetime.now(ZoneInfo("America/Chicago")).date()   # the desk's day is Central time
    hist = read_history()
    res = {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "today": today.isoformat(),
           "stress": stress_components(hist), "rate_gauge": rate_gauge(), "regime_history": regime_history(hist),
           "events": event_tiles(hist, today), "flows_weekly": flows_weekly(hist),
           "notes": ["Descriptive: percentiles rank today against each series' own history; they are not forecasts.",
                     "Event tiles use the pre-registered definitions (research/liquidity/prereg.yml) and add no tests; "
                     "'since the lock' counts events after the pre-registration was locked (part of the holdout)."]}
    ranked = [c["stress"] for c in res["stress"] if c.get("stress") is not None]
    res["stress_summary"] = {"ranked": len(ranked), "of": len(res["stress"]),
                             "tight": [c["label"] for c in res["stress"] if (c.get("stress") or 0) >= 80],
                             "median_stress": round(sorted(ranked)[len(ranked) // 2], 1) if ranked else None}
    OUT.write_text(json.dumps(res, indent=1, default=float))
    return res


def main() -> int:
    r = build()
    for c in r["stress"]:
        print(f"{c['label']:42} {c.get('value')!s:>8} {c['unit']:5} stress {c.get('stress')!s:>5}  n {c.get('n')}  {c.get('note', '')}")
    for t in r["events"]:
        print(f"{t['event']:22} next {t['next']!s:11} replicated {len(t['replicated'])}/{t['tests_judged']} judged  {t['horizon_note'] or ''}")
    f = r["regime_history"]["funding"]["current"]
    b = r["regime_history"]["buffer"]["current"]
    print("funding now", f, "| buffer now", b)
    return 0


if __name__ == "__main__":
    sys.exit(main())
