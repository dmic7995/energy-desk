#!/usr/bin/env python3
"""Fetch the liquidity sources and write data/liquidity/.

    python -m pipeline.liquidity.build              # fetch, then build calendar, regime and the history panel
    python -m pipeline.liquidity.build --no-fetch   # rebuild from data/liquidity/raw/ only
    python -m pipeline.liquidity.build --today 2026-12-31

Writes
  raw/<source>.json      the fetched rows with provenance (kept when a fetch fails or comes back shorter)
  bars/<code>.csv        ES NQ CL GC ZN 6J daily bars, finished sessions only
  history.csv            one row per business day since 2017-10: the study's point-in-time panel
  calendar.json          the last 5 and next 10 business days, events and net amounts with labels
  regime.json            SOFR, IORB, standing repo, ON RRP, reserves, TGA against Treasury's assumption
  status.json            what answered, how many rows, the latest date per source
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline.liquidity import liq_calendar as lc  # noqa: E402
from pipeline.liquidity import regime as rg  # noqa: E402
from pipeline.liquidity import sources as src  # noqa: E402

OUT = ROOT / "data" / "liquidity"
RAW = OUT / "raw"
BARS = OUT / "bars"
CT = ZoneInfo("America/Chicago")
REGRESSION_SHARE = 0.95   # a refetch with fewer rows than this share of the stored rows is not saved


def load_raw(name: str) -> Tuple[Any, Dict[str, Any]]:
    p = RAW / f"{name}.json"
    if not p.exists():
        return [], {}
    js = json.loads(p.read_text())
    return js.get("rows", []), js.get("provenance", {})


def save_raw(name: str, rows: Any, prov: Dict[str, Any], status: Dict[str, Any], date_key: str = "date") -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    old, _ = load_raw(name)
    n_old, n_new = len(old or []), len(rows or [])
    st: Dict[str, Any] = {"ok": True, "rows": n_new, "provenance": prov}
    if n_old and n_new < REGRESSION_SHARE * n_old:
        st.update(ok=False, error=f"refetch returned {n_new} rows against {n_old} stored; kept the stored rows", rows=n_old)
    else:
        (RAW / f"{name}.json").write_text(json.dumps({"provenance": prov, "rows": rows}, separators=(",", ":"), default=str))
    if isinstance(rows, list) and rows and isinstance(rows[-1], dict):
        st["latest"] = max((r.get(date_key) or "") for r in rows)
    status[name] = st


def fetch_all(today: dt.date, status: Dict[str, Any]) -> None:
    start = src.HISTORY_START
    end = today.isoformat()
    jobs = {
        "auctions": lambda: src.auctions(start),
        "upcoming": lambda: src.upcoming_auctions(),
        "td_auctions": lambda: src.treasurydirect((today - dt.timedelta(days=200)).isoformat(), (today + dt.timedelta(days=60)).isoformat()),
        "tga": lambda: src.dts_tga(start),
        "flows": lambda: src.dts_flows(start),
        "sofr": lambda: src.nyfed_rate("sofr", "2018-04-02", end),
        "effr": lambda: src.nyfed_rate("effr", start, end),
        "rrp": lambda: src.nyfed_repo_ops("reverserepo", start, end),
        "fomc": lambda: src.fomc_calendar(2018),
    }
    for sid in ("WRESBAL", "WRBWFRBL", "WTREGEN", "WDTGAL", "IORB", "DFEDTARU", "DFEDTARL", "RPONTSYD", "RRPONTSYD", "DCPF3M", "DTB3"):
        jobs[f"fred_{sid}"] = (lambda s=sid: src.fred(s, start))
    for name, fn in jobs.items():
        try:
            rows, prov = fn()
            key = "issue_date" if name in ("auctions", "upcoming", "td_auctions") else "date"
            save_raw(name, rows, prov, status, key)
        except Exception as e:  # noqa: BLE001
            old, _ = load_raw(name)
            status[name] = {"ok": False, "error": src._clean(str(e))[:300], "rows": len(old or []), "kept_stored": bool(old)}
        print(f"{'ok ' if status[name]['ok'] else 'ERR'} {name}: {status[name].get('rows')} rows {status[name].get('latest', '')} {status[name].get('error', '')}")
    try:
        hold, prov = src.nyfed_soma_bills_notes()
        save_raw("soma", [{"cusip": k, "par": v} for k, v in hold.items()], prov, status, "cusip")
        status["soma"]["latest"] = prov.get("as_of")
    except Exception as e:  # noqa: BLE001
        status["soma"] = {"ok": False, "error": src._clean(str(e))[:300]}
    try:
        fd, _ = load_raw("auctions")
        covered = max((r["issue_date"] for r in fd if r.get("public_maturing_by_type") is not None and r.get("issue_date")), default="2026-01-01")
        since = (dt.date.fromisoformat(covered) - dt.timedelta(days=14)).isoformat()
        hist, prov = src.nyfed_soma_history(since)
        save_raw("soma_hist", hist, prov, status)
        status["soma_hist"]["latest"] = max(hist) if hist else None
    except Exception as e:  # noqa: BLE001
        status["soma_hist"] = {"ok": False, "error": src._clean(str(e))[:300]}
    try:
        repo, bills, rate, prov = src.nyfed_last_two_weeks()
        save_raw("repo_2w", {"repo": repo, "bills": bills, "srf_rate": rate}, prov, status)
        status["repo_2w"]["latest"] = repo[-1]["date"] if repo else None
    except Exception as e:  # noqa: BLE001
        status["repo_2w"] = {"ok": False, "error": src._clean(str(e))[:300]}
    BARS.mkdir(parents=True, exist_ok=True)
    for code in src.CONTRACTS:
        try:
            rows, prov = src.futures_bars(code, "10y")
            merged = merge_bars(code, rows)
            status[f"bars_{code}"] = {"ok": True, "rows": len(merged), "latest": merged[-1]["date"] if merged else None, "provenance": prov}
        except Exception as e:  # noqa: BLE001
            status[f"bars_{code}"] = {"ok": False, "error": src._clean(str(e))[:300], "rows": len(read_bars(code))}
        print(f"{'ok ' if status[f'bars_{code}']['ok'] else 'ERR'} bars {code}: {status[f'bars_{code}'].get('rows')}")


def read_bars(code: str) -> List[Dict[str, Any]]:
    p = BARS / f"{code}.csv"
    if not p.exists():
        return []
    with p.open() as f:
        return [{k: (v if k == "date" else float(v)) for k, v in r.items()} for r in csv.DictReader(f)]


def merge_bars(code: str, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    have = {r["date"]: r for r in read_bars(code)}
    for r in rows:
        have[r["date"]] = r
    out = [have[d] for d in sorted(have)]
    with (BARS / f"{code}.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "open", "high", "low", "close", "volume"])
        w.writeheader()
        for r in out:
            w.writerow({k: r[k] for k in w.fieldnames})
    return out


# ---------------------------------------------------------------- history panel
def _series(rows: List[Dict[str, Any]], key: str = "value") -> Dict[str, float]:
    return {r["date"]: r[key] for r in rows or [] if r.get(key) is not None}


def _asof(series: Dict[str, float], dates: List[str], lag_days: int = 0) -> Dict[str, Optional[float]]:
    """Value known on each date: the latest observation dated at least lag_days before it."""
    keys = sorted(series)
    out, j, cur = {}, 0, None
    for d in dates:
        lim = (dt.date.fromisoformat(d) - dt.timedelta(days=lag_days)).isoformat()
        while j < len(keys) and keys[j] <= lim:
            cur = series[keys[j]]
            j += 1
        out[d] = cur
    return out


HISTORY_FIELDS = ["date", "settle_gross_mn", "settle_maturing_mn", "settle_net_mn", "settle_label", "dts_debt_net_mn", "tax_receipts_mn",
                  "tga_mn", "tga_change_mn", "rrp_bn", "srf_bn", "reserves_mn", "iorb", "sofr", "sofr_p99", "sofr_iorb_bp", "effr",
                  "month_end", "quarter_end", "year_end", "tax_day", "fomc_day", "fomc_sep"]


def all_auctions() -> List[Dict[str, Any]]:
    """Fiscal Data history plus TreasuryDirect's recent and announced auctions (TreasuryDirect wins a tie)."""
    fd, _ = load_raw("auctions")
    up, _ = load_raw("upcoming")
    td, _ = load_raw("td_auctions")
    best: Dict[Tuple[str, str], Dict[str, Any]] = {}
    flags = ("reopening", "cmb", "frn", "tips")
    for r in fd + up + td:
        k = (r.get("cusip") or "", r.get("issue_date") or "")
        cur = best.get(k)
        if cur is None:
            best[k] = dict(r)
            continue
        newer = (r.get("accepted") is not None and cur.get("accepted") is None) or (r.get("src") == "TreasuryDirect" and
                                                                                    (cur.get("accepted") is None) == (r.get("accepted") is None))
        merged = {**cur, **{f: v for f, v in r.items() if v is not None and f not in flags}} if newer else \
            {**r, **{f: v for f, v in cur.items() if v is not None and f not in flags}}
        for f in flags:   # a flag set by either source stays set (TreasuryDirect's names differ from Fiscal Data's)
            merged[f] = bool(cur.get(f)) or bool(r.get(f))
        best[k] = merged
    return list(best.values())


def soma_history() -> Dict[str, Dict[str, float]]:
    h, _ = load_raw("soma_hist")
    return h if isinstance(h, dict) else {}


def reserves_series() -> Tuple[List[Dict[str, Any]], str]:
    for sid, what in (("WRBWFRBL", "Wednesday level"), ("WRESBAL", "week average")):
        rows, _ = load_raw(f"fred_{sid}")
        if rows:
            return rows, f"FRED {sid} (H.4.1, {what})"
    return [], "unavailable"


def history_panel(today: dt.date) -> List[Dict[str, Any]]:
    auctions = all_auctions()
    upcoming: List[Dict[str, Any]] = []
    flows, _ = load_raw("flows")
    tga, _ = load_raw("tga")
    sofr, _ = load_raw("sofr")
    effr, _ = load_raw("effr")
    rrp, _ = load_raw("rrp")
    fomc, _ = load_raw("fomc")
    res, _ = reserves_series()
    iorb, _ = load_raw("fred_IORB")
    srf, _ = load_raw("fred_RPONTSYD")
    days = [d.isoformat() for d in lc.bdays(dt.date.fromisoformat(src.HISTORY_START), today)]
    sett = lc.settlements(auctions + upcoming, None, None, today, soma_history())
    fl = {r["date"]: r for r in flows}
    tg = _series(tga, "tga_mn")
    sf = {r["date"]: r for r in sofr}
    ef = _series(effr, "rate")
    rr = _series(rrp, "accepted_bn")
    # H.4.1: the Wednesday level is published Thursday 4:30 PM ET, so it is first usable on Friday
    reserves_known = _asof(_series(res), days, lag_days=2)
    iorb_on = _asof(_series(iorb), days)
    srf_d = _series(srf)
    taxd = {d.isoformat() for y in range(2017, today.year + 2) for d, _ in lc.tax_days(y)}
    fomc_by = {r["date"]: r for r in fomc if r.get("kind") == "scheduled"}
    out, prev_tga = [], None
    for d in days:
        s = sett.get(d)
        f = fl.get(d, {})
        t = tg.get(d)
        flags = lc.month_end_flags(dt.date.fromisoformat(d))
        sr = sf.get(d, {})
        io = iorb_on.get(d)
        row = {"date": d,
               "settle_gross_mn": s["gross_mn"] if s else 0.0, "settle_maturing_mn": s["maturing_mn"] if s else 0.0,
               "settle_net_mn": s["net_mn"] if s else 0.0, "settle_label": s["label"] if s else "",
               "dts_debt_net_mn": (f.get("debt_issues", 0) - f.get("debt_redemptions", 0)) if f else None,
               "tax_receipts_mn": (f.get("tax_corporate", 0) + f.get("tax_nonwithheld", 0)) if f else None,
               "tga_mn": t, "tga_change_mn": (t - prev_tga) if (t is not None and prev_tga is not None) else None,
               "rrp_bn": rr.get(d), "srf_bn": srf_d.get(d), "reserves_mn": reserves_known.get(d), "iorb": io,
               "sofr": sr.get("rate"), "sofr_p99": sr.get("p99"),
               "sofr_iorb_bp": round((sr["rate"] - io) * 100, 1) if (sr.get("rate") is not None and io is not None) else None,
               "effr": ef.get(d), **{k: int(v) for k, v in flags.items()},
               "tax_day": int(d in taxd), "fomc_day": int(d in fomc_by), "fomc_sep": int(bool(fomc_by.get(d, {}).get("sep")))}
        if t is not None:
            prev_tga = t
        out.append(row)
    with (OUT / "history.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=HISTORY_FIELDS)
        w.writeheader()
        for r in out:
            w.writerow({k: ("" if r.get(k) is None else r[k]) for k in HISTORY_FIELDS})
    return out


def validate_history(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Cross-checks recorded in status.json: auction-based net settlement against the DTS net debt cash,
    and the weekly TGA from H.4.1 against the DTS daily balance on the same Wednesdays."""
    import numpy as np
    pairs = [(r["settle_net_mn"], r["dts_debt_net_mn"]) for r in rows if r["dts_debt_net_mn"] is not None and r["settle_gross_mn"]]
    out: Dict[str, Any] = {}
    if len(pairs) > 30:
        a, b = np.array(pairs).T
        out["settle_vs_dts"] = {"n": len(pairs), "corr": round(float(np.corrcoef(a, b)[0, 1]), 3),
                                "median_abs_diff_bn": round(float(np.median(np.abs(a - b))) / 1e3, 1)}
    wk, _ = load_raw("fred_WDTGAL")
    w = _series(wk)
    t = {r["date"]: r["tga_mn"] for r in rows if r["tga_mn"] is not None}
    both = [(w[d], t[d]) for d in w if d in t]
    if len(both) > 30:
        a, b = np.array(both).T
        out["tga_h41_vs_dts"] = {"n": len(both), "median_abs_diff_bn": round(float(np.median(np.abs(a - b))) / 1e3, 2)}
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--today")
    a = ap.parse_args(argv)
    now_ct = dt.datetime.now(CT)
    today = dt.date.fromisoformat(a.today) if a.today else now_ct.date()
    OUT.mkdir(parents=True, exist_ok=True)
    prev = json.loads((OUT / "status.json").read_text()) if (OUT / "status.json").exists() else {}
    status: Dict[str, Any] = {} if not a.no_fetch else dict(prev.get("sources") or {})
    if not a.no_fetch:
        fetch_all(today, status)
    rows = history_panel(today)
    checks = validate_history(rows)
    auctions, upcoming = all_auctions(), []
    soma_rows, soma_prov = load_raw("soma")
    soma = {r["cusip"]: r["par"] for r in soma_rows} if soma_rows else None
    flows, _ = load_raw("flows")
    fomc, _ = load_raw("fomc")
    res, res_src = reserves_series()
    rrp, _ = load_raw("rrp")
    reserves_mn = rg.last(res)["value"] if res else None
    rrp_bn = rg.last(rrp, "accepted_bn")["accepted_bn"] if rrp else None
    bb_share = None
    bbp = OUT / "buybacks.json"
    if bbp.exists():
        bb = json.loads(bbp.read_text())
        bb_share = {r["date"]: r for r in bb.get("daily", [])}
    cal = lc.build_calendar(today=today, auctions=auctions + upcoming, soma=soma, soma_asof=soma_prov.get("as_of"), flows=flows, fomc=fomc,
                            reserves_mn=reserves_mn, rrp_bn=rrp_bn, buyback_share=bb_share, soma_hist=soma_history())
    cal["generated_at"] = now_ct.isoformat(timespec="minutes")
    (OUT / "calendar.json").write_text(json.dumps(cal, indent=1))
    r2w, _ = load_raw("repo_2w")
    repo_hist, _ = load_raw("fred_RPONTSYD")
    srf_rows = [{"date": r["date"], "accepted_bn": r["value"]} for r in repo_hist] + ((r2w.get("repo") or []) if isinstance(r2w, dict) else [])
    srf_rows = sorted({r["date"]: r for r in srf_rows}.values(), key=lambda r: r["date"])
    regime = rg.build_regime(today=today, sofr=load_raw("sofr")[0], effr=load_raw("effr")[0], iorb=load_raw("fred_IORB")[0],
                             tgt_hi=load_raw("fred_DFEDTARU")[0], tgt_lo=load_raw("fred_DFEDTARL")[0], rrp=rrp, srf=srf_rows,
                             srf_rate=(r2w or {}).get("srf_rate") if isinstance(r2w, dict) else None, reserves=res,
                             tga=load_raw("tga")[0], reserves_source=res_src, bill_purchases=(r2w or {}).get("bills") if isinstance(r2w, dict) else None)
    regime["generated_at"] = now_ct.isoformat(timespec="minutes")
    (OUT / "regime.json").write_text(json.dumps(regime, indent=1))
    try:  # descriptive analytics on top of the calendar, regime and study (pipeline/liquidity/analytics.py)
        from pipeline.liquidity import analytics as an
        an.build(today)
    except Exception as e:  # noqa: BLE001 - the calendar and regime still publish
        status["analytics"] = {"ok": False, "error": str(e)[:300]}
    stale = {k: v.get("latest") for k, v in status.items() if v.get("latest") and k in ("sofr", "tga", "rrp", "flows")
             and (today - dt.date.fromisoformat(v["latest"][:10])).days > 5}
    (OUT / "status.json").write_text(json.dumps({"generated_at": now_ct.isoformat(timespec="minutes"), "today": today.isoformat(),
                                                 "sources": status, "checks": checks, "stale": stale,
                                                 "errors": {k: v.get("error") for k, v in status.items() if not v.get("ok")}}, indent=1, default=str))
    print("checks:", json.dumps(checks))
    print("regime:", " | ".join(regime["summary"]))
    nxt = [d for d in cal["days"] if not d["past"]][:3]
    for d in nxt:
        print(d["date"], d["weekday"], d["net_bn"], d["net_label"], [e["title"] for e in d["events"]])
    return 0


if __name__ == "__main__":
    sys.exit(main())
