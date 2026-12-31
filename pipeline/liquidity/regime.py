#!/usr/bin/env python3
"""The money-market regime the calendar's amounts land in.

The same $100 billion settlement matters more when the ON RRP buffer is empty and SOFR is already trading
at the standing repo rate than when RRP holds $500 billion. Thresholds are fixed in METHOD.md §3 and are
descriptive (they label the state; they are not a forecast):

  funding   SOFR - IORB:  < -5 bp soft;  -5 to +2 bp firm;  > +2 bp pressure.
            "at the ceiling" when SOFR's 99th percentile reaches the standing repo minimum bid rate, or the
            standing repo facility lends more than $1 billion that day.
  buffer    ON RRP:  > $200 bn ample;  $50-200 bn thin;  < $50 bn drained (drains come out of reserves).
  reserves  level ($ bn, H.4.1 Wednesday) and change over four weeks.
  TGA       latest balance against Treasury's assumed end-of-quarter balance: the gap is cash Treasury plans
            to raise (drain) or release (add) before the quarter ends.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
TARGETS = ROOT / "research" / "liquidity" / "treasury_targets.json"

SOFT_BP, PRESSURE_BP = -5.0, 2.0
RRP_AMPLE_BN, RRP_THIN_BN = 200.0, 50.0
SRF_BUSY_BN = 1.0


def last(rows: List[Dict[str, Any]], key: str = "value", on_or_before: Optional[str] = None) -> Optional[Dict[str, Any]]:
    for r in reversed(rows or []):
        if r.get(key) is not None and (on_or_before is None or r["date"] <= on_or_before):
            return r
    return None


def value_on(rows: List[Dict[str, Any]], date: str, key: str = "value") -> Optional[float]:
    r = last(rows, key, date)
    return r[key] if r else None


def funding_state(sofr_iorb_bp: Optional[float], at_ceiling: bool) -> str:
    if sofr_iorb_bp is None:
        return "unknown"
    s = "soft" if sofr_iorb_bp < SOFT_BP else "pressure" if sofr_iorb_bp > PRESSURE_BP else "firm"
    return s + (", at the ceiling" if at_ceiling else "")


def buffer_state(rrp_bn: Optional[float]) -> str:
    if rrp_bn is None:
        return "unknown"
    return "ample" if rrp_bn > RRP_AMPLE_BN else "thin" if rrp_bn >= RRP_THIN_BN else "drained"


def tga_target(today: dt.date) -> Optional[Dict[str, Any]]:
    try:
        js = json.loads(TARGETS.read_text())
    except (OSError, ValueError):
        return None
    best = None
    for ann in js.get("announcements") or []:
        for t in ann.get("targets") or []:
            if t["quarter_end"] >= today.isoformat() and (best is None or t["quarter_end"] < best["quarter_end"]
                                                          or (t["quarter_end"] == best["quarter_end"] and ann["announced"] > best["announced"])):
                best = {**t, "announced": ann["announced"], "source": ann["source"], "url": ann["url"]}
    if best:
        best["age_days"] = (today - dt.date.fromisoformat(best["announced"])).days
        best["stale"] = best["age_days"] > 100
    return best


def build_regime(*, today: dt.date, sofr: List[Dict[str, Any]], effr: List[Dict[str, Any]], iorb: List[Dict[str, Any]],
                 tgt_hi: List[Dict[str, Any]], tgt_lo: List[Dict[str, Any]], rrp: List[Dict[str, Any]],
                 srf: List[Dict[str, Any]], srf_rate: Optional[float], reserves: List[Dict[str, Any]], tga: List[Dict[str, Any]],
                 reserves_source: str = "FRED (H.4.1)", bill_purchases: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    s = last(sofr, "rate")
    e = last(effr, "rate")
    d = s["date"] if s else today.isoformat()
    io = value_on(iorb, d)
    hi, lo = value_on(tgt_hi, d), value_on(tgt_lo, d)
    srf_min = srf_rate if srf_rate is not None else hi   # the facility's minimum bid rate sits at the top of the range
    rr = last(rrp, "accepted_bn")
    sr = last(srf, "accepted_bn")
    res = last(reserves)
    res4 = None
    if res:
        back = (dt.date.fromisoformat(res["date"]) - dt.timedelta(days=28)).isoformat()
        r0 = value_on(reserves, back)
        res4 = (res["value"] - r0) / 1e3 if r0 is not None else None
    tg = last(tga, "tga_mn")
    target = tga_target(today)
    spread = round((s["rate"] - io) * 100, 1) if (s and io is not None) else None
    at_ceiling = bool((s and s.get("p99") is not None and srf_min is not None and s["p99"] >= srf_min)
                      or (sr and sr["date"] >= d and sr["accepted_bn"] > SRF_BUSY_BN))
    items: List[Dict[str, Any]] = []

    def add(key, label, value, unit, as_of, src, lab="known", **kw):
        items.append({"key": key, "label": label, "value": value, "unit": unit, "as_of": as_of, "source": src, "confidence": lab, **kw})

    if s:
        add("sofr", "SOFR", s["rate"], "%", s["date"], "NY Fed", p1=s.get("p1"), p99=s.get("p99"), volume_bn=s.get("volume_bn"))
    if e:
        add("effr", "EFFR", e["rate"], "%", e["date"], "NY Fed")
    if io is not None:
        add("iorb", "IORB", io, "%", d, "FRED (Federal Reserve Board)")
    if hi is not None and lo is not None:
        add("target", "Fed funds target range", f"{lo:.2f}-{hi:.2f}", "%", d, "FRED (Federal Reserve Board)")
    if srf_min is not None:
        add("srf_rate", "Standing repo minimum bid rate", srf_min, "%", (sr or {}).get("date") or d,
            "NY Fed repo operation results" if srf_rate is not None else "top of the target range (FRED)")
    if spread is not None:
        add("sofr_iorb", "SOFR minus IORB", spread, "bp", d, "computed from NY Fed and FRED")
    if sr:
        add("srf_take", "Standing repo take-up", round(sr["accepted_bn"], 1), "$ bn", sr["date"], "NY Fed repo operation results")
    if rr:
        add("rrp", "ON RRP", round(rr["accepted_bn"], 1), "$ bn", rr["date"], "NY Fed reverse repo results")
    if res:
        add("reserves", "Reserve balances", round(res["value"] / 1e3, 1), "$ bn", res["date"], reserves_source,
            change_4w_bn=round(res4, 1) if res4 is not None else None)
    if tg:
        add("tga", "Treasury General Account", round(tg["tga_mn"] / 1e3, 1), "$ bn", tg["date"], "Daily Treasury Statement")
    if tg and target:
        gap = target["cash_balance_bn"] - tg["tga_mn"] / 1e3
        add("tga_gap", f"TGA vs Treasury's {target['quarter_end']} assumption", round(gap, 1), "$ bn", tg["date"], target["source"],
            lab="announced", target_bn=target["cash_balance_bn"], url=target["url"], stale=target["stale"],
            meaning=("Treasury plans to raise this much more cash by the quarter-end (drains reserves)" if gap > 0
                     else "Treasury plans to run this much cash down by the quarter-end (adds reserves)"))
    if bill_purchases:
        recent = [b for b in bill_purchases if b["date"] >= (today - dt.timedelta(days=28)).isoformat()]
        if recent:
            add("fed_bills", "Fed bill purchases, last 4 weeks", round(sum(b["accepted_bn"] for b in recent), 1), "$ bn",
                recent[-1]["date"], "NY Fed Treasury operations (reserve management purchases)")
    state = {"funding": funding_state(spread, at_ceiling), "buffer": buffer_state(rr["accepted_bn"] if rr else None),
             "at_ceiling": at_ceiling}
    lines = []
    if spread is not None:
        lines.append(f"Funding {state['funding']}: SOFR {s['rate']:.2f}% is {spread:+.0f} bp to IORB {io:.2f}%"
                     + (f"; standing repo rate {srf_min:.2f}%" if srf_min is not None else "") + ".")
    if rr:
        lines.append(f"ON RRP buffer {state['buffer']} at ${rr['accepted_bn']:.1f} bn: "
                     + ("drains now fall on reserves." if state["buffer"] == "drained" else "part of a drain can come out of RRP first."))
    if res:
        lines.append(f"Reserves ${res['value'] / 1e3:,.0f} bn on {res['date']}" + (f" ({res4:+,.0f} bn over 4 weeks)." if res4 is not None else "."))
    if tg and target:
        gap = target["cash_balance_bn"] - tg["tga_mn"] / 1e3
        lines.append(f"TGA ${tg['tga_mn'] / 1e3:,.0f} bn vs Treasury's ${target['cash_balance_bn']:,.0f} bn assumption for {target['quarter_end']}: "
                     + (f"${gap:,.0f} bn still to raise (drain)." if gap > 0 else f"${-gap:,.0f} bn to run down (adds)."))
    return {"as_of": d, "state": state, "items": items, "summary": lines,
            "thresholds": {"soft_bp": SOFT_BP, "pressure_bp": PRESSURE_BP, "rrp_ample_bn": RRP_AMPLE_BN, "rrp_thin_bn": RRP_THIN_BN,
                           "srf_busy_bn": SRF_BUSY_BN},
            "target": target}
