#!/usr/bin/env python3
"""Buyback windows: the top 50 US companies by market cap, plus the desk's energy coverage list.

Companies usually stop buying their own shares in the weeks before they report (a blackout) and resume a
day or two after the release; purchases under a pre-set Rule 10b5-1 plan can continue through it. Nobody
publishes the windows, so they are estimated from each company's own SEC filings with one stated rule
(research/liquidity/METHOD.md §4):

  blackout  from 14 calendar days before the fiscal quarter-end, through the first business day after the
            earnings release (the window reopens on the second business day after it)
  quarter   period ends from the company's 10-Q and 10-K filings (reportDate); 52/53-week years included
  release   the first 8-K with Item 2.02 (Results of Operations) filed after the quarter-end
  next      the next quarter-end follows the company's own pattern; the next release is the quarter-end
            plus the company's lag for that fiscal quarter a year earlier (or its median interim lag)

Market cap = latest close x shares on the latest 10-Q/10-K cover (dei:EntityCommonStockSharesOutstanding).
Companies with several share classes report the cover count per class, which SEC company facts drops, so
those are read from the filing's own XBRL instance (Berkshire's Class A counts as 1,500 Class B shares).
Buyback dollars: us-gaap PaymentsForRepurchaseOfCommonStock, un-accumulated from year-to-date filings.

    python -m pipeline.liquidity.buybacks            # needs SEC_USER_AGENT; writes data/liquidity/buybacks.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT))
from pipeline.liquidity import liq_calendar as lc  # noqa: E402

OUT = ROOT / "data" / "liquidity" / "buybacks.json"
BLACKOUT_LEAD_DAYS = 14
REOPEN_BDAYS = 2
TOP_N = 50
HISTORY_FROM = "2017-10-01"

# Candidate pool, ranked by computed market cap; companies headquartered outside the US are dropped by
# their SEC business address. Generous on purpose so the 50th company is well inside the pool.
CANDIDATES = """AAPL MSFT NVDA GOOGL AMZN META AVGO TSLA BRK-B LLY JPM WMT V ORCL MA XOM NFLX COST JNJ PG HD ABBV BAC PLTR
KO PM UNH GE CSCO CVX CRM WFC IBM AMD MS GS ABT MCD AXP DIS INTU MRK PEP TMO NOW T VZ CAT RTX ISRG UBER BKNG TXN QCOM ANET
BLK SCHW C SPGI ADBE PGR AMGN BA NEE DHR HON PFE LOW UNP GILD TJX BSX SYK AMAT LRCX KLAC MU ADP DE COP CMCSA APP PANW CRWD
LMT NKE SBUX MO MMC ICE CME PLD AMT WELL VRTX REGN ELV CI CVS HCA BX KKR APO COF USB PNC ORLY AZO HOOD COIN SNPS CDNS DASH
ABNB INTC MSTR CEG VST SO DUK GEV WM MCK COR CL MDLZ TGT GM PYPL ADI MSI APH NOC GD TDG ECL SHW ITW EMR MAR HLT CTAS CSX NSC
FDX UPS EQIX SPG CB AON AJG TRV MET AFL MCO WDAY DDOG SNOW NET FTNT RCL CMG KMI WMB OKE EOG MPC PSX SLB FCX NEM RBLX LIN
ACN MDT ETN MELI""".split()

# share classes that do not convert 1:1 into the priced class: member-name pattern -> multiplier
CLASS_RATIO = {"0001067983": [(re.compile(r"ClassA", re.I), 1500.0)]}   # Berkshire: 1 A = 1,500 B


def _sec():
    import sec_common
    return sec_common


# ---------------------------------------------------------------- filings
def periods_and_releases(sub: Dict[str, Any], since: str = HISTORY_FROM) -> Tuple[List[Dict[str, Any]], List[str]]:
    rows = sub.get("_all") or []
    per: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        if r.get("form") in ("10-Q", "10-K", "10-Q/A", "10-K/A", "10-KT") and r.get("reportDate") and r["reportDate"] >= since:
            k = r["reportDate"]
            if k not in per or r["form"] in ("10-Q", "10-K"):
                per[k] = {"period_end": k, "form": r["form"].replace("/A", ""), "filed": r.get("filingDate")}
    rel = sorted({r["filingDate"] for r in rows if r.get("form") in ("8-K", "8-K/A") and "2.02" in str(r.get("items") or "")
                  and (r.get("filingDate") or "") >= since})
    return [per[k] for k in sorted(per)], rel


def match_releases(periods: List[Dict[str, Any]], releases: List[str]) -> List[Dict[str, Any]]:
    """The release for a quarter is the first Item 2.02 8-K filed after its end and within 75 days.
    Companies that report without an 8-K are left without a release date (no window for that quarter)."""
    out = []
    for p in periods:
        pe = dt.date.fromisoformat(p["period_end"])
        # the results release is the last Item 2.02 8-K between the quarter-end and the 10-Q/10-K itself:
        # earlier 2.02s in the window are deliveries, pre-announcements or charges (TSLA, ABBV)
        filed = dt.date.fromisoformat(p["filed"]) if p.get("filed") else pe + dt.timedelta(days=75)
        inside = [r for r in releases if pe < dt.date.fromisoformat(r) <= min(filed, pe + dt.timedelta(days=75))]
        rel = inside[-1] if inside else next((r for r in releases if pe < dt.date.fromisoformat(r) <= pe + dt.timedelta(days=75)), None)
        how = "Item 2.02 8-K"
        if rel is None and p.get("filed"):
            rel, how = p["filed"], f"{p['form']} filing date (no Item 2.02 8-K)"
        out.append({**p, "release": rel, "release_basis": how, "lag_days": (dt.date.fromisoformat(rel) - pe).days if rel else None})
    return out


def _is_month_end(d: dt.date) -> bool:
    return (d + dt.timedelta(days=1)).month != d.month


def _last_weekday_of_month(y: int, m: int, wd: int) -> dt.date:
    d = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - wd) % 7)


def _nearest_weekday_to_month_end(y: int, m: int, wd: int) -> dt.date:
    end = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
    back = end - dt.timedelta(days=(end.weekday() - wd) % 7)
    fwd = back + dt.timedelta(days=7)
    return back if (end - back) <= (fwd - end) else fwd


def _prev_month(y: int, m: int) -> Tuple[int, int]:
    return (y - 1, 12) if m == 1 else (y, m - 1)


def next_period_end(last: dt.date, history: List[dt.date], fy_ends: Optional[List[dt.date]] = None) -> dt.date:
    """Month-end filers: three months on. 52/53-week filers: the length of the same fiscal quarter a year earlier
    (COST runs 12/12/12/16 weeks; most run 13), except that the fiscal-year quarter ends where the company's year
    ends: the last given weekday of its month (NVDA) or that weekday nearest the month-end (JNJ, DIS; a year-end
    nearest Dec 31 can fall on Jan 1-3). When both rules fit the history, the nearest-to-month-end rule wins only
    if some year-end fell in the following month."""
    if _is_month_end(last):
        y, m = last.year + (last.month > 9), (last.month + 2) % 12 + 1
        return dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
    h = sorted(set(history + [last]))
    step = (h[-3] - h[-4]) if len(h) >= 4 and 77 <= (h[-3] - h[-4]).days <= 119 else dt.timedelta(weeks=13)
    nxt = last + step
    fy = sorted(f for f in (fy_ends or []) if not _is_month_end(f))
    if not fy:
        return nxt
    f = fy[-1]
    wd = f.weekday()
    near_month = lambda x: x.month if x.day > 15 else _prev_month(x.year, x.month)[1]  # noqa: E731
    target_month = near_month(f)
    near_year = lambda x: x.year if x.day > 15 else _prev_month(x.year, x.month)[0]  # noqa: E731
    if abs((nxt - (f + dt.timedelta(weeks=52))).days) > 45 and abs((nxt - (f + dt.timedelta(weeks=104))).days) > 45:
        return nxt                                      # not the fiscal-year quarter
    last_rule = all(_last_weekday_of_month(x.year, x.month, wd) == x for x in fy)
    near_rule = all(_nearest_weekday_to_month_end(near_year(x), near_month(x), wd) == x for x in fy)
    spilled = any(x.day <= 7 for x in fy)               # a year-end in the next month: only "nearest" explains it
    for y in (nxt.year - 1, nxt.year, nxt.year + 1):
        if near_rule and (spilled or not last_rule):
            c = _nearest_weekday_to_month_end(y, target_month, wd)
        elif last_rule:
            c = _last_weekday_of_month(y, target_month, wd)
        else:
            return nxt
        if abs((c - nxt).days) <= 10:
            return c
    return nxt


def blackout_for(pe: dt.date, release: dt.date) -> Tuple[dt.date, dt.date]:
    start = pe - dt.timedelta(days=BLACKOUT_LEAD_DAYS)
    end = lc.add_bdays(lc.next_bday(release), REOPEN_BDAYS - 1)   # last blackout day; open from the next business day
    return start, end


def company_windows(sub: Dict[str, Any], today: dt.date) -> Dict[str, Any]:
    periods, releases = periods_and_releases(sub)
    q = match_releases(periods, releases)
    windows = []
    for p in q:
        if p["release"]:
            s, e = blackout_for(dt.date.fromisoformat(p["period_end"]), dt.date.fromisoformat(p["release"]))
            windows.append({"period_end": p["period_end"], "form": p["form"], "release": p["release"], "release_label": "known",
                            "release_basis": p["release_basis"],
                            "blackout_start": s.isoformat(), "blackout_end": e.isoformat(), "label": "estimated"})
    if not q:
        return {"windows": [], "next": None, "fiscal_year_end": sub.get("fiscalYearEnd"), "note": "no 10-Q or 10-K periods on file"}
    hist = [dt.date.fromisoformat(p["period_end"]) for p in q]
    last = hist[-1]
    lags_fy = [p["lag_days"] for p in q if p["form"] == "10-K" and p["lag_days"] is not None]
    lags_q = [p["lag_days"] for p in q if p["form"] == "10-Q" and p["lag_days"] is not None]
    nxt: Optional[Dict[str, Any]] = None
    # the next quarter not yet reported (a 10-Q or 10-K exists only once it has been)
    fy_ends = [dt.date.fromisoformat(p["period_end"]) for p in q if p["form"] == "10-K"]
    target = next_period_end(last, hist, fy_ends)
    is_fy = any(p["form"] == "10-K" and abs((dt.date.fromisoformat(p["period_end"]) - (target - dt.timedelta(weeks=52))).days) <= 8
                for p in q) or (target.month, target.day) == tuple(int(x) for x in ((sub.get("fiscalYearEnd") or "0000")[:2], (sub.get("fiscalYearEnd") or "0000")[2:]))
    while target < today - dt.timedelta(days=100):
        target = next_period_end(target, hist + [target], fy_ends)
    lag = (lags_fy[-1] if (is_fy and lags_fy) else statistics.median(lags_q[-4:]) if lags_q else statistics.median(lags_fy) if lags_fy else None)
    if lag is not None:
        rel = lc.next_bday(target + dt.timedelta(days=int(lag)))
        s, e = blackout_for(target, rel)
        nxt = {"period_end": target.isoformat(), "period_label": "estimated", "fiscal_year_end_quarter": is_fy,
               "release": rel.isoformat(), "release_label": "estimated", "release_rule": f"quarter-end plus {int(lag)} days "
               + ("(its lag for the same fiscal quarter a year earlier)" if is_fy and lags_fy else "(median of its last four interim lags)"),
               "blackout_start": s.isoformat(), "blackout_end": e.isoformat(), "label": "estimated"}
        windows.append(nxt)
    return {"windows": windows, "next": nxt, "fiscal_year_end": sub.get("fiscalYearEnd"),
            "lags": {"fiscal_year": lags_fy[-4:], "interim": lags_q[-6:]}}


def in_blackout(windows: List[Dict[str, Any]], d: str) -> Optional[Dict[str, Any]]:
    for w in windows:
        if w["blackout_start"] <= d <= w["blackout_end"]:
            return w
    return None


# ---------------------------------------------------------------- shares, prices, buybacks
def _instant_shares_from_instance(cik: str, filing: Dict[str, Any]) -> Tuple[Optional[float], List[Dict[str, Any]]]:
    import xbrl_instance_fill as xif
    h = xif.instance_doc(cik, filing) or ""
    ctx = {}
    for m in re.finditer(r'<(?:xbrli:)?context id="([^"]+)">(.*?)</(?:xbrli:)?context>', h, re.S):
        body = m.group(2)
        inst = re.search(r"instant>([^<]+)<", body)
        if not inst:
            continue
        mems = re.findall(r"explicitMember[^>]*>\s*([^<\s]+)", body)
        ctx[m.group(1)] = (inst.group(1).strip(), mems)
    vals: List[Dict[str, Any]] = []
    for m in re.finditer(r'<dei:EntityCommonStockSharesOutstanding\b([^>]*)>([^<]*)</dei:EntityCommonStockSharesOutstanding>', h):
        c = re.search(r'contextRef="([^"]+)"', m.group(1))
        if c and c.group(1) in ctx and re.fullmatch(r"[\d.]+", m.group(2).strip()):
            vals.append({"date": ctx[c.group(1)][0], "members": ctx[c.group(1)][1], "shares": float(m.group(2))})
    for m in re.finditer(r'<ix:nonFraction([^>]*name="dei:EntityCommonStockSharesOutstanding"[^>]*)>(.*?)</ix:nonFraction>', h, re.S):
        a = m.group(1)
        c = re.search(r'contextRef="([^"]+)"', a)
        txt = re.sub(r"<[^>]+>", "", m.group(2)).replace(",", "").strip()
        if c and c.group(1) in ctx and re.fullmatch(r"[\d.]+", txt):
            sc = int((re.search(r'scale="(-?\d+)"', a) or [0, "0"])[1])
            vals.append({"date": ctx[c.group(1)][0], "members": ctx[c.group(1)][1], "shares": float(txt) * 10 ** sc})
    if not vals:
        return None, []
    latest = max(v["date"] for v in vals)
    vals = [v for v in vals if v["date"] == latest]
    seen, uniq = set(), []
    for v in vals:
        k = (tuple(v["members"]), v["shares"])
        if k not in seen:
            seen.add(k)
            uniq.append(v)
    ratio = CLASS_RATIO.get(cik, [])
    total = 0.0
    for v in uniq:
        mult = next((r for pat, r in ratio if any(pat.search(x) for x in v["members"])), 1.0)
        total += v["shares"] * mult
    return total, uniq


def shares_outstanding(cik: str, sub: Dict[str, Any]) -> Dict[str, Any]:
    sec = _sec()
    js = sec.get(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/dei/EntityCommonStockSharesOutstanding.json", as_json=True, ttl_hours=24 * 3) or {}
    facts = (js.get("units") or {}).get("shares") or []
    filings = sorted([r for r in (sub.get("_all") or []) if r.get("form") in ("10-Q", "10-K")], key=lambda r: r.get("filingDate") or "")
    latest_filing = filings[-1] if filings else None
    if facts:
        f = max(facts, key=lambda x: (x.get("filed") or "", x.get("end") or ""))
        if latest_filing is None or (f.get("filed") or "") >= (latest_filing.get("filingDate") or "")[:10]:
            return {"shares": float(f["val"]), "as_of": f["end"], "source": f"10-Q/10-K cover, SEC company facts ({f.get('form')} filed {f.get('filed')})",
                    "multi_class": False}
    if latest_filing:
        total, parts = _instant_shares_from_instance(cik, latest_filing)
        if total:
            return {"shares": total, "as_of": parts[0]["date"], "multi_class": len(parts) > 1,
                    "source": f"{latest_filing['form']} cover, XBRL instance {latest_filing['accessionNumber']} ({len(parts)} classes)",
                    "classes": [{"members": p["members"], "shares": p["shares"]} for p in parts]}
    return {"shares": None, "source": "no cover-page share count found"}


def derive_quarters(facts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Discrete fiscal quarters from year-to-date facts: for each fiscal year (same start), Q(n) = YTD(n) - YTD(n-1)."""
    by: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for f in facts:
        if not f.get("start") or not f.get("end"):
            continue
        k = (f["start"], f["end"])
        if k not in by or (f.get("filed") or "") > (by[k].get("filed") or ""):
            by[k] = f
    years: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for (s, e), f in by.items():
        years[s].append(f)
    out: Dict[str, Dict[str, Any]] = {}
    for s, fs in years.items():
        fs.sort(key=lambda f: f["end"])
        prev_end, prev_val = None, 0.0
        for f in fs:
            days = (dt.date.fromisoformat(f["end"]) - dt.date.fromisoformat(s)).days
            if days < 70:
                continue
            if prev_end is None and days > 110:
                prev_end, prev_val = f["end"], float(f["val"])   # first fact of the year is not a quarter: cannot difference
                continue
            q_days = (dt.date.fromisoformat(f["end"]) - dt.date.fromisoformat(prev_end or s)).days
            if 70 <= q_days <= 110:
                out[f["end"]] = {"end": f["end"], "usd": float(f["val"]) - prev_val, "filed": f.get("filed"), "form": f.get("form")}
            prev_end, prev_val = f["end"], float(f["val"])
    return [out[k] for k in sorted(out)]


BUYBACK_TAGS = ["PaymentsForRepurchaseOfCommonStock", "PaymentsForRepurchaseOfEquity"]


def trailing_twelve(facts: List[Dict[str, Any]]) -> Tuple[Optional[float], Optional[str], str]:
    """Trailing four quarters from reported facts: the latest year-to-date figure, plus the prior fiscal year,
    less the prior year's same year-to-date (no quarter needs deriving). A full-year latest fact is used as is."""
    by: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for f in facts:
        if f.get("start") and f.get("end"):
            k = (f["start"], f["end"])
            if k not in by or (f.get("filed") or "") > (by[k].get("filed") or ""):
                by[k] = f
    if not by:
        return None, None, "no facts"
    days = lambda s, e: (dt.date.fromisoformat(e) - dt.date.fromisoformat(s)).days  # noqa: E731
    latest = max(by.values(), key=lambda f: (f["end"], days(f["start"], f["end"])))
    n = days(latest["start"], latest["end"])
    if n >= 350:
        return float(latest["val"]), latest["end"], "fiscal year"
    s0 = dt.date.fromisoformat(latest["start"])
    fy = next((f for f in by.values() if abs((dt.date.fromisoformat(f["end"]) - (s0 - dt.timedelta(days=1))).days) <= 7
               and days(f["start"], f["end"]) >= 350), None)
    prior = next((f for f in by.values() if abs((dt.date.fromisoformat(f["end"]) - (dt.date.fromisoformat(latest["end"]) - dt.timedelta(days=364))).days) <= 10
                  and abs(days(f["start"], f["end"]) - n) <= 10), None)
    if fy and prior:
        return float(latest["val"]) + float(fy["val"]) - float(prior["val"]), latest["end"], "YTD + prior year - prior YTD"
    return None, latest["end"], "prior-year facts missing"


def buyback_history(cik: str, today: Optional[dt.date] = None) -> Dict[str, Any]:
    """Repurchases from the first tag the company reports. A trailing figure older than 200 days (a company that
    stopped reporting the line, or a one-off such as SPAC redemptions) is not used for the yield."""
    sec = _sec()
    today = today or dt.date.today()
    found = []
    for tag in BUYBACK_TAGS:
        js = sec.get(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik}/us-gaap/{tag}.json", as_json=True, ttl_hours=24 * 3)
        facts = ((js or {}).get("units") or {}).get("USD") or []
        if facts:
            found.append((tag, facts))
    full = None
    results = []
    for tag, facts in found:
        ttm, through, how = trailing_twelve(facts)
        if ttm is None:
            # the concept endpoint sometimes returns only part of a company's facts; company facts is complete
            if full is None:
                full = sec.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json", as_json=True, ttl_hours=24 * 3) or {}
            ff = (((full.get("facts") or {}).get("us-gaap") or {}).get(tag) or {}).get("units", {}).get("USD") or []
            if len(ff) > len(facts):
                facts = ff
                ttm, through, how = trailing_twelve(facts)
                how += " (company facts)"
        qs = [q for q in derive_quarters(facts) if q["end"] >= HISTORY_FROM]
        if ttm is None and len(qs) >= 4:
            last4 = qs[-4:]
            span = (dt.date.fromisoformat(last4[-1]["end"]) - dt.date.fromisoformat(last4[0]["end"])).days
            if 260 <= span <= 290:   # four consecutive quarters
                ttm, through, how = sum(q["usd"] for q in last4), last4[-1]["end"], "sum of four derived quarters"
        newest = max(f.get("end") or "" for f in facts)
        results.append((newest, ttm is not None, len(facts), tag, facts, qs, ttm, through, how))
    # the tag the company reports now (MS left PaymentsForRepurchaseOfCommonStock in 2013); on a tie, the one
    # that gives a trailing figure and has more facts (XOM files a thin PaymentsForRepurchaseOfEquity too)
    for newest, _, _, tag, facts, qs, ttm, through, how in sorted(results, reverse=True)[:1]:
        stale = through is None or (today - dt.date.fromisoformat(through)).days > 200
        recent = sorted(facts, key=lambda f: (f.get("end") or "", f.get("filed") or ""))[-8:]
        return {"tag": tag, "quarters": qs, "ttm_usd": None if stale else ttm, "ttm_through": through, "ttm_method": how,
                "facts_n": len(facts), "facts_recent": [{k: f.get(k) for k in ("start", "end", "val", "form", "filed")} for f in recent],
                "stale": stale, "latest_quarter_usd": qs[-1]["usd"] if qs else None, "tags_found": [r[3] for r in results]}
    return {"tag": None, "quarters": [], "ttm_usd": None}


def last_close(ticker: str) -> Tuple[Optional[float], Optional[str], str]:
    import csv
    p = ROOT / "data" / "bars" / f"S_{ticker.replace('-', '_').replace(':', '_')}.csv"
    if p.exists():
        with p.open() as f:
            rows = [r for r in csv.DictReader(f) if r.get("final") == "1"]
        if rows:
            return float(rows[-1]["close"]), rows[-1]["date"], "desk bars (Yahoo Finance)"
    import mercatus
    rows = mercatus.fetch_yahoo(ticker.split(":")[0], rng="5d")
    fin = [r for d, r in sorted(rows.items()) if r["final"] == 1]
    if fin:
        return float(fin[-1]["close"]), fin[-1]["date"], "Yahoo Finance chart API"
    return None, None, "no price"


# ---------------------------------------------------------------- universe and daily shares
def build(today: dt.date, coverage: List[str]) -> Dict[str, Any]:
    sec = _sec()
    ciks = sec.cik_map()
    companies: Dict[str, Dict[str, Any]] = {}
    errors: Dict[str, str] = {}
    pool = list(dict.fromkeys(CANDIDATES + coverage))
    for tk in pool:
        base = tk.split(":")[0]
        cik = None if ":" in tk else (ciks.get(base) or ciks.get(base.replace("-", ".")))   # TSX listings are not SEC tickers
        role = ["coverage"] if tk in coverage else []
        if tk in CANDIDATES:
            role.append("candidate")
        if not cik:
            errors[tk] = "no SEC CIK (not an SEC registrant under this ticker)"
            continue
        if cik in companies:
            companies[cik]["tickers_seen"].append(tk)
            companies[cik]["role"] = sorted(set(companies[cik]["role"] + role))
            continue
        try:
            sub = sec.submissions(cik)
            addr = ((sub.get("addresses") or {}).get("business") or {})
            us = not addr.get("isForeignLocation") and (addr.get("stateOrCountry") or "") in US_STATES
            sh = shares_outstanding(cik, sub)
            px, px_date, px_src = last_close(tk)
            files_q_now = any(r.get("form") == "10-Q" and (r.get("filingDate") or "") >= (today - dt.timedelta(days=550)).isoformat()
                              for r in (sub.get("_all") or []))
            # a 20-F/40-F filer's cover counts ordinary shares while the US price is per ADR: no cap without the ratio
            cap = sh["shares"] * px if (sh.get("shares") and px and files_q_now) else None
            win = company_windows(sub, today)
            cutoff = (today - dt.timedelta(days=550)).isoformat()   # banks file thousands of prospectuses between 10-Qs
            files_q = any(r.get("form") == "10-Q" and (r.get("filingDate") or "") >= cutoff for r in (sub.get("_all") or []))
            companies[cik] = {"cik": cik, "ticker": tk, "tickers_seen": [tk], "name": sub.get("name"), "role": role,
                              "exchange": (sub.get("exchanges") or [None])[0], "hq": addr.get("stateOrCountry"), "us_hq": us,
                              "sic": sub.get("sic"), "sic_description": sub.get("sicDescription"),
                              "fiscal_year_end": sub.get("fiscalYearEnd"), "files_10q": files_q,
                              "shares": sh, "price": px, "price_date": px_date, "price_source": px_src,
                              "market_cap_bn": round(cap / 1e9, 1) if cap else None,
                              **(win if files_q else {"windows": [], "next": None, "note": "files 20-F/40-F (no 10-Q): no window estimate"})}
        except Exception as e:  # noqa: BLE001
            errors[tk] = str(e)[:200]
    ranked = sorted([c for c in companies.values() if "candidate" in c["role"] and c["us_hq"] and c["market_cap_bn"]],
                    key=lambda c: -c["market_cap_bn"])
    top = ranked[:TOP_N]
    for i, c in enumerate(ranked, 1):
        c["rank"] = i
        if i <= TOP_N:
            c["role"] = sorted(set(c["role"] + ["top50"]))
    keep = [c for c in companies.values() if "top50" in c["role"] or "coverage" in c["role"]]
    for c in keep:
        c["buybacks"] = buyback_history(c["cik"], today)
        t = c["buybacks"].get("ttm_usd")
        c["buyback_yield_pct"] = round(100 * t / (c["market_cap_bn"] * 1e9), 2) if (t and c.get("market_cap_bn")) else None
    groups = {"top50": [c for c in keep if "top50" in c["role"]],
              "top50_nasdaq": [c for c in keep if "top50" in c["role"] and (c.get("exchange") or "").lower() == "nasdaq"],
              "coverage": [c for c in keep if "coverage" in c["role"]]}
    days = [d.isoformat() for d in lc.bdays(dt.date.fromisoformat("2018-01-02"), lc.add_bdays(today, 15))]
    daily = []
    for d in days:
        row: Dict[str, Any] = {"date": d}
        for g, cs in groups.items():
            have = [c for c in cs if c.get("windows")]
            if not have:
                continue
            inb = [c for c in have if in_blackout(c["windows"], d)]
            cap = sum(c["market_cap_bn"] or 0 for c in have)
            row[g] = {"n": len(have), "in_blackout": len(inb), "share_eq": round(len(inb) / len(have), 3),
                      "share_cap": round(sum(c["market_cap_bn"] or 0 for c in inb) / cap, 3) if cap else None,
                      "ttm_buybacks_open_bn": round(sum((c["buybacks"].get("ttm_usd") or 0) for c in have if c not in inb) / 1e9, 1),
                      "label": "estimated"}
        daily.append(row)
    cycles: Dict[str, List[str]] = defaultdict(list)
    for c in groups["top50"]:
        if c.get("windows"):
            pe = dt.date.fromisoformat(c["windows"][-1]["period_end"])
            m = (pe - dt.timedelta(days=7)).month if pe.day <= 7 else pe.month
            cycles[{1: "Jan/Apr/Jul/Oct", 4: "Jan/Apr/Jul/Oct", 7: "Jan/Apr/Jul/Oct", 10: "Jan/Apr/Jul/Oct",
                    2: "Feb/May/Aug/Nov", 5: "Feb/May/Aug/Nov", 8: "Feb/May/Aug/Nov", 11: "Feb/May/Aug/Nov"}.get(m, "Mar/Jun/Sep/Dec")].append(c["ticker"])
    slim = []
    for c in sorted(keep, key=lambda c: (c.get("rank") or 999, c["ticker"])):
        w = c.get("windows") or []
        cur = in_blackout(w, today.isoformat())
        slim.append({k: c.get(k) for k in ("ticker", "name", "cik", "role", "rank", "exchange", "hq", "us_hq", "fiscal_year_end", "files_10q",
                                           "market_cap_bn", "price", "price_date", "price_source", "buyback_yield_pct", "note")}
                    | {"shares": c["shares"], "status_today": "blackout (estimated)" if cur else ("open (estimated)" if w else "no estimate"),
                       "current_window": cur, "next": c.get("next"), "windows": w[-12:], "lags": c.get("lags"),
                       "buybacks": {k: v for k, v in c["buybacks"].items() if k != "quarters"} | {"quarters": c["buybacks"].get("quarters", [])[-12:]}})
    return {"as_of": today.isoformat(), "rule": {"blackout_lead_days": BLACKOUT_LEAD_DAYS, "reopen_business_days_after_release": REOPEN_BDAYS,
                                                  "text": "blackout from 14 days before the quarter-end through the first business day after the earnings 8-K; open from the second business day after it"},
            "universe_note": f"top {TOP_N} US-headquartered companies by market cap among {len(CANDIDATES)} candidates, ranked by latest close x cover-page shares; plus the energy coverage list",
            "smallest_top50_bn": top[-1]["market_cap_bn"] if len(top) >= TOP_N else None,
            "largest_excluded_bn": ranked[TOP_N]["market_cap_bn"] if len(ranked) > TOP_N else None,
            "cycles": dict(cycles), "companies": slim, "daily": daily, "errors": errors,
            "caveats": ["Blackout dates are estimates from a uniform rule; company policies differ and are rarely published.",
                        "Rule 10b5-1 plans keep buying through blackouts, so a blackout lowers discretionary buying, not all of it.",
                        "History uses today's top 50 (survivorship) and actual 8-K dates (companies announce report dates weeks ahead, so this is close to what was knowable)."]}


US_STATES = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR".split())


def coverage_tickers() -> List[str]:
    js = json.loads((ROOT / "data" / "stocks.json").read_text())
    return [s["ticker"] for s in js.get("stocks", []) if s.get("group") == "Coverage"]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--today")
    a = ap.parse_args(argv)
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    res = build(today, coverage_tickers())
    res["generated_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1, default=str))
    top = [c for c in res["companies"] if c.get("rank") and c["rank"] <= TOP_N]
    print(f"top {len(top)}: smallest ${res['smallest_top50_bn']} bn, largest excluded ${res['largest_excluded_bn']} bn; errors {len(res['errors'])}")
    today_row = next((r for r in res["daily"] if r["date"] >= today.isoformat()), {})
    print("today:", json.dumps({k: v for k, v in today_row.items() if k != "date"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
