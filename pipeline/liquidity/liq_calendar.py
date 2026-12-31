#!/usr/bin/env python3
"""Dated cash events that move bank reserves, with net amounts and how sure each figure is.

A dollar paid into the Treasury General Account (TGA) leaves the banking system: it comes out of bank
reserves or the Fed's overnight reverse repo (ON RRP). Treasury settlements where new debt exceeds the debt
that matures, and tax dates, drain; net redemptions add. Month-ends, quarter-ends and FOMC decisions move
no cash by themselves but change how money markets behave, so they are on the calendar as dates.

Labels (research/liquidity/METHOD.md §2):
  known      published after the fact (Daily Treasury Statement, auction results, outstanding debt)
  announced  Treasury or the Fed has published it ahead (auction announcement, FOMC calendar, refunding target)
  estimated  computed here from a stated rule (a bill size repeated from its last auction; a tax receipt
             taken from the same date a year earlier); never shown without the rule
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Optional, Tuple

LABEL_RANK = {"known": 3, "announced": 2, "estimated": 1}


def weakest(labels: Iterable[str]) -> str:
    labels = [l for l in labels if l in LABEL_RANK]
    return min(labels, key=LABEL_RANK.get) if labels else "estimated"


# ---------------------------------------------------------------- Fedwire business days
def _nth_weekday(year: int, month: int, weekday: int, n: int) -> dt.date:
    d = dt.date(year, month, 1)
    d += dt.timedelta(days=(weekday - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def _last_weekday(year: int, month: int, weekday: int) -> dt.date:
    d = dt.date(year + (month == 12), month % 12 + 1, 1) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - weekday) % 7)


def fed_holidays(year: int) -> set:
    """Federal Reserve holidays. A holiday on a Sunday is observed on Monday; one on a Saturday is not
    observed by the Reserve Banks (Fedwire is open on the Friday before)."""
    fixed = [(1, 1), (7, 4), (11, 11), (12, 25)] + ([(6, 19)] if year >= 2022 else [])
    out = set()
    for m, d in fixed:
        h = dt.date(year, m, d)
        if h.weekday() == 6:
            h += dt.timedelta(days=1)
        if h.weekday() < 5:
            out.add(h)
    out |= {_nth_weekday(year, 1, 0, 3), _nth_weekday(year, 2, 0, 3), _last_weekday(year, 5, 0),
            _nth_weekday(year, 9, 0, 1), _nth_weekday(year, 10, 0, 2), _nth_weekday(year, 11, 3, 4)}
    return out


_HOL: Dict[int, set] = {}


def is_bday(d: dt.date) -> bool:
    if d.weekday() >= 5:
        return False
    if d.year not in _HOL:
        _HOL[d.year] = fed_holidays(d.year)
    return d not in _HOL[d.year]


def next_bday(d: dt.date, include: bool = True) -> dt.date:
    d = d if include else d + dt.timedelta(days=1)
    while not is_bday(d):
        d += dt.timedelta(days=1)
    return d


def prev_bday(d: dt.date, include: bool = True) -> dt.date:
    d = d if include else d - dt.timedelta(days=1)
    while not is_bday(d):
        d -= dt.timedelta(days=1)
    return d


def bdays(start: dt.date, end: dt.date) -> List[dt.date]:
    out, d = [], start
    while d <= end:
        if is_bday(d):
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def add_bdays(d: dt.date, n: int) -> dt.date:
    step = 1 if n >= 0 else -1
    for _ in range(abs(n)):
        d = next_bday(d + dt.timedelta(days=step)) if step > 0 else prev_bday(d - dt.timedelta(days=1))
    return d


def month_end_flags(d: dt.date) -> Dict[str, bool]:
    last = prev_bday(dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1) - dt.timedelta(days=1))
    me = d == last
    return {"month_end": me, "quarter_end": me and d.month in (3, 6, 9, 12), "year_end": me and d.month == 12}


# ---------------------------------------------------------------- tax dates
TAX_DATES = [  # (month, day, who pays): IRS due dates for estimated and annual payments
    (1, 15, "individual estimated (Q4)"),
    (4, 15, "individual annual and estimated (Q1); corporate estimated (Q1)"),
    (6, 15, "individual and corporate estimated (Q2)"),
    (9, 15, "individual and corporate estimated (Q3)"),
    (12, 15, "corporate estimated (Q4)"),
]


def emancipation_day(year: int) -> dt.date:
    """DC Emancipation Day (April 16; Saturday -> Friday, Sunday -> Monday) moves the IRS April deadline."""
    d = dt.date(year, 4, 16)
    return d - dt.timedelta(days=1) if d.weekday() == 5 else d + dt.timedelta(days=1) if d.weekday() == 6 else d


def tax_days(year: int) -> List[Tuple[dt.date, str]]:
    """Due dates moved to the next business day when they fall on a weekend, a federal holiday or DC
    Emancipation Day (April 2022 and 2023 fell on the 18th). In 2020 and 2021 the IRS postponed April to
    July 15 and May 17; the swing study keeps the statutory dates and says so."""
    out = []
    for m, d, who in TAX_DATES:
        x = next_bday(dt.date(year, m, d))
        while x == emancipation_day(year):
            x = next_bday(x + dt.timedelta(days=1))
        out.append((x, who))
    return out


# ---------------------------------------------------------------- Treasury settlements
def dedupe_auctions(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Fiscal Data and TreasuryDirect each carry an announcement record and later a results record for the
    same auction. Keep one row per (CUSIP, issue date) - a reopening has its own issue date - preferring the
    results record and filling gaps from the others."""
    best: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for r in rows:
        k = (r.get("cusip") or "", r.get("issue_date") or "")
        if k not in best:
            best[k] = dict(r)
            continue
        cur = best[k]
        if cur.get("accepted") is None and r.get("accepted") is not None:
            merged = dict(r)
            for f, v in cur.items():
                if merged.get(f) is None:
                    merged[f] = v
            best[k] = merged
        else:
            for f, v in r.items():
                if cur.get(f) is None:
                    cur[f] = v
    return list(best.values())


def type_group(r: Dict[str, Any]) -> str:
    """Treasury states the publicly held amount maturing on an issue date twice: once for bills and once for
    notes and bonds together (the same figure sits on every note, bond, TIPS and FRN row of that date)."""
    t = (r.get("type") or "").lower()
    return "bill" if (r.get("cmb") or t in ("cmb",) or t.startswith("bill")) else "coupon"


def outstanding_by_cusip(auctions: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Par issued per CUSIP across the original auction and reopenings (public offering plus SOMA add-ons)."""
    out: Dict[str, Dict[str, Any]] = {}
    for r in auctions:
        c = r.get("cusip")
        if not c or not r.get("maturity_date"):
            continue
        o = out.setdefault(c, {"cusip": c, "maturity_date": r["maturity_date"], "type": type_group(r), "term": r.get("term"),
                               "issued": 0.0, "soma_at_auction": 0.0})
        o["issued"] += (r.get("offering") or 0.0) + (r.get("soma_accepted") or 0.0)
        o["soma_at_auction"] += r.get("soma_accepted") or 0.0
    return out


def _soma_before(soma_hist: Optional[Dict[str, Dict[str, float]]], day: str) -> Tuple[Optional[Dict[str, float]], Optional[str]]:
    if not soma_hist:
        return None, None
    ds = [d for d in soma_hist if d < day]
    if not ds:
        return None, None
    d = max(ds)
    return soma_hist[d], d


def settlements(auctions: List[Dict[str, Any]], soma_par: Optional[Dict[str, float]] = None,
                soma_asof: Optional[str] = None, today: Optional[dt.date] = None,
                soma_hist: Optional[Dict[str, Dict[str, float]]] = None) -> Dict[str, Dict[str, Any]]:
    """Per settlement date: public issuance, public maturities and the net, $ millions.

    Issuance is the public offering amount (Fed add-ons are not new cash). Maturities are Treasury's own figure
    for publicly held securities maturing on the issue date, per group (bills; notes and bonds together), when
    an announcement carries it. Otherwise, per group: par issued for the CUSIPs maturing that day (moved to the
    next business day when they mature on a weekend or holiday) less what the Fed held - from the weekly SOMA
    holdings just before the date, or the latest holdings for dates ahead - labelled estimated."""
    today = today or dt.date.today()
    auctions = dedupe_auctions(auctions)
    by_day: Dict[str, Dict[str, Any]] = {}
    tsy_mat: Dict[str, Dict[str, float]] = defaultdict(dict)
    for r in auctions:
        d = r.get("issue_date")
        if not d or r.get("offering") is None:
            continue
        day = by_day.setdefault(d, {"date": d, "issues": [], "gross_mn": 0.0, "labels": []})
        held = r.get("accepted") is not None
        lab = "known" if held else "announced"
        amt = r["offering"] / 1e6
        day["issues"].append({"cusip": r.get("cusip"), "type": r.get("type"), "term": r.get("term"), "reopening": r.get("reopening"),
                              "cmb": r.get("cmb"), "tips": r.get("tips"), "auction_date": r.get("auction_date"), "offering_mn": round(amt, 1),
                              "label": lab, "high_rate": r.get("high_rate"), "bid_to_cover": r.get("bid_to_cover")})
        day["gross_mn"] += amt
        day["labels"].append(lab)
        pm = r.get("public_maturing_by_type")
        if pm is not None:
            g = type_group(r)
            tsy_mat[d][g] = max(tsy_mat[d].get(g, 0.0), pm / 1e6)
    outs = outstanding_by_cusip(auctions)
    mat_comp: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    mat_list: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    mat_basis: Dict[str, str] = {}
    for c, o in outs.items():
        pay = next_bday(dt.date.fromisoformat(o["maturity_date"])).isoformat()
        hold, asof = _soma_before(soma_hist, pay)
        if hold is None and soma_par is not None and pay >= (soma_asof or ""):
            hold, asof = soma_par, soma_asof
        fed = (hold or {}).get(c) if hold is not None else None
        public = o["issued"] - (fed if fed is not None else (0.0 if hold is not None else o["soma_at_auction"]))
        mat_comp[pay][o["type"]] += public / 1e6
        mat_list[pay].append({"cusip": c, "type": o["type"], "term": o["term"], "public_mn": round(public / 1e6, 1)})
        mat_basis[pay] = (f"par issued less the Fed's holdings as of {asof}" if asof else "par issued less the Fed's auction add-ons")
    # A maturity on a business day with no issue that day is often refunded by the next settlement, and
    # Treasury's maturing figure for that settlement already includes it (the Apr 15 coupons in the Apr 18,
    # 2022 refunding): drop the computed group when an announced figure for it follows within 3 business days.
    for m in list(mat_comp):
        if m in by_day:
            continue
        horizon = {add_bdays(dt.date.fromisoformat(m), k).isoformat() for k in (1, 2, 3)}
        for g in list(mat_comp[m]):
            if any(g in tsy_mat.get(d, {}) for d in horizon):
                del mat_comp[m][g]
        if not mat_comp[m]:
            del mat_comp[m]
    start = dt.date.fromisoformat("2017-10-01").isoformat()
    days = sorted(set(by_day) | {d for d in mat_comp if d >= start})
    out: Dict[str, Dict[str, Any]] = {}
    for d in days:
        day = by_day.get(d, {"date": d, "issues": [], "gross_mn": 0.0, "labels": []})
        groups = set(tsy_mat.get(d, {})) | set(mat_comp.get(d, {}))
        maturing, labs, how = 0.0, [], []
        for g in sorted(groups):
            if g in tsy_mat.get(d, {}):
                maturing += tsy_mat[d][g]
                labs.append("known" if day["labels"] and all(l == "known" for l in day["labels"]) else "announced")
                how.append(f"{g}s: Treasury's announced publicly held amount")
            else:
                maturing += mat_comp[d][g]
                labs.append("estimated")
                how.append(f"{g}s: {mat_basis.get(d, 'par issued')}")
        out[d] = {"date": d, "gross_mn": round(day["gross_mn"], 1), "maturing_mn": round(maturing, 1),
                  "net_mn": round(day["gross_mn"] - maturing, 1), "label": weakest(day["labels"] + labs),
                  "maturing_basis": "; ".join(how) or "nothing maturing", "issues": day["issues"], "maturing_detail": mat_list.get(d, [])[:12],
                  "maturing_by_type_mn": {k: round(v, 1) for k, v in tsy_mat.get(d, {}).items()}}
    return out


def project_unannounced(auctions: List[Dict[str, Any]], known_days: Dict[str, Dict[str, Any]],
                        horizon: List[dt.date]) -> Dict[str, List[Dict[str, Any]]]:
    """Estimated issues for dates in the horizon that Treasury has not announced yet: each bill and coupon
    term repeats on its own cycle (weekly, every four weeks, monthly) at the size of its latest auction.
    Rule (METHOD.md §2.3): cycle = median gap of the last four issue dates; size = latest offering."""
    auctions = [a for a in dedupe_auctions(auctions) if a.get("issue_date") and a.get("offering") and not a.get("cmb")]
    by_term: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for a in auctions:
        by_term[(a.get("type") or "", a.get("term") or "")].append(a)
    end = horizon[-1] if horizon else dt.date.today()
    est: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for (typ, term), rows in by_term.items():
        rows.sort(key=lambda r: r["issue_date"])
        dates = sorted({dt.date.fromisoformat(r["issue_date"]) for r in rows})
        if len(dates) < 4 or (end - dates[-1]).days > 120:
            continue
        gaps = sorted((b - a).days for a, b in zip(dates[-5:], dates[-4:]))
        gap = gaps[len(gaps) // 2]
        last = rows[-1]
        nxt = dates[-1]
        for _ in range(8):
            if gap <= 8:
                nxt = nxt + dt.timedelta(days=7)
            elif gap <= 31 and gap >= 26 and gap % 7 == 0:
                nxt = nxt + dt.timedelta(days=28)
            elif 26 <= gap <= 35:
                # monthly coupons: same day of month, or the month-end for the 2-, 5- and 7-year notes
                y, m = nxt.year + (nxt.month == 12), nxt.month % 12 + 1
                last_dom = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).day
                want = dates[-1].day
                eom = (dates[-1] + dt.timedelta(days=1)).month != dates[-1].month or dates[-1].day >= 28
                nxt = dt.date(y, m, last_dom if eom else min(want, last_dom))
            elif 85 <= gap <= 95:
                y, m = nxt.year + (nxt.month > 9), (nxt.month + 2) % 12 + 1
                nxt = dt.date(y, m, min(dates[-1].day, 28))
            else:
                break
            settle = next_bday(nxt)
            if settle > end:
                break
            ds = settle.isoformat()
            if ds in known_days and any((i.get("term") == term and i.get("type") == typ) for i in known_days[ds]["issues"]):
                continue
            if settle <= dates[-1]:
                continue
            est[ds].append({"type": typ, "term": term, "offering_mn": round(last["offering"] / 1e6, 1), "label": "estimated",
                            "rule": f"repeats the {term} {typ.lower()} cycle ({gap}-day) at its latest size ({last.get('auction_date')})"})
    return est


# ---------------------------------------------------------------- the calendar
def build_calendar(*, today: dt.date, auctions: List[Dict[str, Any]], soma: Optional[Dict[str, float]], soma_asof: Optional[str],
                   flows: List[Dict[str, Any]], fomc: List[Dict[str, Any]], reserves_mn: Optional[float], rrp_bn: Optional[float],
                   ahead: int = 10, back: int = 5, buyback_share: Optional[Dict[str, Dict[str, Any]]] = None,
                   soma_hist: Optional[Dict[str, Dict[str, float]]] = None) -> Dict[str, Any]:
    start = add_bdays(next_bday(today), -back)
    horizon = bdays(next_bday(today), add_bdays(next_bday(today), ahead - 1))
    sett = settlements(auctions, soma, soma_asof, today, soma_hist)
    est = project_unannounced(auctions, sett, horizon)
    flows_by = {r["date"]: r for r in flows}
    fomc_by = {r["date"]: r for r in fomc if r.get("kind") == "scheduled"}
    tax_by = {d.isoformat(): who for y in (today.year - 1, today.year, today.year + 1) for d, who in tax_days(y)}
    days = []
    for d in bdays(start, horizon[-1]):
        ds = d.isoformat()
        past = d < today
        ev: List[Dict[str, Any]] = []
        s = sett.get(ds)
        e = est.get(ds, [])
        f_dts = flows_by.get(ds) if past else None
        if f_dts and (s or e):
            # after the fact the Daily Treasury Statement is the known figure; the auction-based estimate stays in the detail
            dts = (f_dts.get("debt_issues", 0) - f_dts.get("debt_redemptions", 0)) / 1e3
            ev.append({"kind": "settlement", "title": "Treasury settlement", "gross_bn": round(f_dts.get("debt_issues", 0) / 1e3, 1),
                       "maturing_bn": round(f_dts.get("debt_redemptions", 0) / 1e3, 1), "net_bn": round(dts, 1), "label": "known",
                       "detail": "Daily Treasury Statement: public debt cash issues less redemptions"
                                 + (f"; auction-based estimate was {s['net_mn'] / 1e3:+,.1f} bn" if s else ""),
                       "issues": s["issues"] if s else [], "source": "Treasury Daily Treasury Statement (Table IIIB totals)"})
        elif s or e:
            gross = (s["gross_mn"] if s else 0.0) + sum(x["offering_mn"] for x in e)
            mat = s["maturing_mn"] if s else 0.0
            lab = weakest(([s["label"]] if s else []) + ["estimated"] * bool(e))
            parts = [f"{i['term']} {'TIPS' if i.get('tips') else i['type'].lower()}{' (CMB)' if i.get('cmb') else ''}" for i in (s["issues"] if s else [])]
            parts += [f"{x['term']} {x['type'].lower()} (estimated)" for x in e]
            ev.append({"kind": "settlement", "title": "Treasury settlement", "gross_bn": round(gross / 1e3, 1),
                       "maturing_bn": round(mat / 1e3, 1), "net_bn": round((gross - mat) / 1e3, 1), "label": lab,
                       "detail": ", ".join(parts) or "maturities only", "maturing_basis": s["maturing_basis"] if s else None,
                       "estimated_rule": "; ".join(x["rule"] for x in e) or None,
                       "issues": (s["issues"] if s else []) + e,
                       "source": "Treasury Fiscal Data: auctions_query and upcoming_auctions; NY Fed SOMA holdings"})
        if ds in tax_by:
            f = flows_by.get(ds)
            prior = flows_by.get(_same_date_last_year(ds, tax_by))
            if f and past:
                amt, lab, note = (f.get("tax_corporate", 0) + f.get("tax_nonwithheld", 0)) / 1e3, "known", "Daily Treasury Statement"
            elif prior:
                amt, lab = (prior.get("tax_corporate", 0) + prior.get("tax_nonwithheld", 0)) / 1e3, "estimated"
                note = f"same due date a year earlier ({prior['date']}), Daily Treasury Statement"
            else:
                amt, lab, note = None, "estimated", "no prior-year figure"
            ev.append({"kind": "tax", "title": "Tax due date", "who": tax_by[ds], "net_bn": round(amt, 1) if amt is not None else None,
                       "label": lab, "detail": f"corporate and non-withheld individual receipts; {note}",
                       "source": "IRS due dates; Treasury Daily Treasury Statement (deposits)"})
        fl = month_end_flags(d)
        if fl["month_end"]:
            ev.append({"kind": "quarter_end" if fl["quarter_end"] else "month_end",
                       "title": "Year-end" if fl["year_end"] else "Quarter-end" if fl["quarter_end"] else "Month-end",
                       "label": "known", "detail": "balance-sheet date: dealer and bank window dressing; repo rates tend to firm",
                       "source": "calendar (Fedwire business days)"})
        if ds in fomc_by:
            ev.append({"kind": "fomc", "title": "FOMC decision" + (" with projections" if fomc_by[ds].get("sep") else ""),
                       "label": "announced", "detail": "statement 2:00 PM ET (1:00 PM CT)", "source": "Federal Reserve Board, FOMC calendar"})
        net_parts = [x for x in ev if x.get("net_bn") is not None]
        net = round(sum(x["net_bn"] for x in net_parts), 1) if net_parts else None
        row = {"date": ds, "weekday": d.strftime("%a"), "past": past, "events": ev, "net_bn": net,
               "net_label": weakest(x["label"] for x in net_parts) if net_parts else None,
               "direction": None if net is None else ("drain" if net > 0 else "add" if net < 0 else "flat"),
               "pct_of_reserves": round(100 * net * 1e3 / reserves_mn, 2) if (net is not None and reserves_mn) else None,
               "rrp_cover": (None if net is None or net <= 0 or rrp_bn is None else round(min(1.0, rrp_bn / net), 2)),
               "flags": fl}
        if buyback_share and ds in buyback_share:
            row["buyback"] = buyback_share[ds]
        if past and ds in flows_by:
            f = flows_by[ds]
            row["dts_net_debt_bn"] = round((f.get("debt_issues", 0) - f.get("debt_redemptions", 0)) / 1e3, 1)
        days.append(row)
    return {"as_of": today.isoformat(), "sessions_ahead": ahead, "days": days,
            "notes": ["Positive net = cash into the TGA (drains reserves or ON RRP); negative = cash out (adds).",
                      "rrp_cover = share of a drain the ON RRP balance could absorb before reserves fall (1 = fully).",
                      "Labels: known (published), announced (published ahead), estimated (rule stated in the event)."]}


def _same_date_last_year(ds: str, tax_by: Dict[str, str]) -> str:
    d = dt.date.fromisoformat(ds)
    who = tax_by.get(ds)
    for dd, w in tax_days(d.year - 1):
        if w == who:
            return dd.isoformat()
    return (d.replace(year=d.year - 1)).isoformat()
