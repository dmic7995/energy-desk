#!/usr/bin/env python3
"""Liquidity briefs: the weekday morning brief, the six contract briefs, and per-ticker context for equity briefs.

    python -m pipeline.liquidity.briefs morning                 # data/liquidity/brief/latest.{json,md,html} + dated copy
    python -m pipeline.liquidity.briefs contracts [ES NQ ...]   # data/liquidity/contracts/<C>.{json,md,html}
    python -m pipeline.liquidity.briefs tickers [XOM ...]       # data/briefs/liquidity/<TK>.json (default: priority list)
    python -m pipeline.liquidity.briefs priority                # data/lists/priority.json: contracts, then the most affected coverage names

Every number in a brief is read from data/liquidity/ (or the desk files named in `sources`), carries the
label of its source (known / announced / estimated), and is listed under `figures` so the gate
(pipeline/brief_gates.py liquidity|contract) can trace it. No buy/sell language: this is research.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline.liquidity import liq_calendar as lc  # noqa: E402
from pipeline.liquidity.sources import CONTRACTS  # noqa: E402

DATA = ROOT / "data" / "liquidity"
BRIEF = DATA / "brief"
CONTRACT_DIR = DATA / "contracts"
TICKER_DIR = ROOT / "data" / "briefs" / "liquidity"
PRIORITY = ROOT / "data" / "lists" / "priority.json"
CT = ZoneInfo("America/Chicago")
SITE = "https://dmic7995.github.io/energy-desk/#liquidity"
EVENT_NAMES = {"E1_settle_drain": "large net settlement (drain)", "E2_settle_add": "large net paydown (add)", "E3_tax_date": "tax due date",
               "E4_quarter_end": "quarter-end", "E5_month_end": "month-end", "E6_fomc": "FOMC decision",
               "E7_blackout_heavy": "buyback blackout turns heavy", "E8_window_reopen": "buyback window reopens",
               "C1_scheduled_drains": "scheduled drains (pooled)"}
WINDOW_NAMES = {"pre": "the two sessions before", "event": "the event session and the next two", "post": "sessions 3-5 after"}


def load(name: str, default: Any = None) -> Any:
    p = DATA / name
    return json.loads(p.read_text()) if p.exists() else default


def bars(code: str) -> List[Dict[str, Any]]:
    p = DATA / "bars" / f"{code}.csv"
    if not p.exists():
        return []
    with p.open() as f:
        return [{k: (v if k == "date" else float(v)) for k, v in r.items()} for r in csv.DictReader(f)]


def desk_close(key: str) -> Optional[Tuple[str, float]]:
    p = ROOT / "data" / "bars" / f"{key}.csv"
    if not p.exists():
        return None
    with p.open() as f:
        rows = [r for r in csv.DictReader(f) if r.get("final") == "1"]
    return (rows[-1]["date"], float(rows[-1]["close"])) if rows else None


def regime_figures(reg: Dict[str, Any], F: "Figures") -> None:
    for it in reg["items"]:
        F.add(it["label"], it["value"], it["unit"], f"data/liquidity/regime.json ({it['source']}, {it['as_of']})", it.get("confidence", "known"))
        if it.get("change_4w_bn") is not None:
            F.add(it["label"] + " 4-week change", it["change_4w_bn"], "$ bn", "data/liquidity/regime.json", "known")
        if it.get("target_bn") is not None:
            F.add(it["label"] + " target", it["target_bn"], "$ bn", "data/liquidity/regime.json", "announced")
        if it["key"] == "tga_gap" and isinstance(it["value"], (int, float)):
            F.add("TGA gap size", abs(it["value"]), "$ bn", "data/liquidity/regime.json", "announced", derived="abs(gap)")


class Figures:
    """Every number a brief prints, with where it came from. The gate checks the text against this list."""

    def __init__(self) -> None:
        self.items: List[Dict[str, Any]] = []

    def add(self, label: str, value: Any, unit: str, source: str, confidence: str = "known", **kw) -> Any:
        self.items.append({"label": label, "value": value, "unit": unit, "source": source, "confidence": confidence, **kw})
        return value


DECIMALS = {"ES": 2, "NQ": 2, "CL": 2, "GC": 1, "ZN": 4, "6J": 7}


def px(code: str, v: Optional[float]) -> str:
    return "n/a" if v is None else f"{v:,.{DECIMALS.get(code, 2)}f}"


def fmt_bn(v: Optional[float], signed: bool = True) -> str:
    if v is None:
        return "n/a"
    if signed:
        return f"{'+' if v >= 0 else '-'}${abs(v):,.1f} bn"
    return f"${v:,.1f} bn"


def tag(label: Optional[str]) -> str:
    return {"known": "known", "announced": "announced", "estimated": "est."}.get(label or "", label or "")


# ---------------------------------------------------------------- shared pieces
def settle_thresholds() -> Optional[Tuple[float, float]]:
    """Top and bottom deciles of settlement-day nets over the last 252 business days (the E1/E2 rule)."""
    p = DATA / "history.csv"
    if not p.exists():
        return None
    import numpy as np
    cal = load("calendar.json") or {}
    today = cal.get("as_of") or dt.datetime.now(CT).date().isoformat()
    with p.open() as f:
        rows = [r for r in csv.DictReader(f) if r["date"] < today][-252:]   # the previous 252 business days (prereg E1/E2)
    nets = [float(r["settle_net_mn"]) / 1e3 for r in rows if float(r["settle_gross_mn"] or 0) > 0]
    if len(nets) < 60:
        return None
    return float(np.quantile(nets, 0.9)), float(np.quantile(nets, 0.1))


def classify_day(day: Dict[str, Any], thr: Optional[Tuple[float, float]]) -> List[str]:
    out = []
    for e in day["events"]:
        k = e["kind"]
        if k == "settlement" and thr and e.get("net_bn") is not None:
            if e["net_bn"] > 0 and e["net_bn"] > thr[0]:
                out.append("E1_settle_drain")
            if e["net_bn"] < 0 and e["net_bn"] < thr[1]:
                out.append("E2_settle_add")
        elif k == "tax":
            out.append("E3_tax_date")
        elif k == "quarter_end":
            out.append("E4_quarter_end")
        elif k == "month_end":
            out.append("E5_month_end")
        elif k == "fomc":
            out.append("E6_fomc")
    if set(out) & {"E1_settle_drain", "E3_tax_date", "E4_quarter_end"}:
        out.append("C1_scheduled_drains")
    return out


def findings(study: Optional[Dict[str, Any]], code: str) -> Dict[Tuple[str, str], Dict[str, Any]]:
    if not study:
        return {}
    return {(t["event"], t["window"]): t for t in study.get("tests", []) if t["contract"] == code}


def finding_line(t: Dict[str, Any], pts: float, unit: str, code: str = "", F: Optional["Figures"] = None) -> str:
    d, h = t["discovery"], t["holdout"]
    if F is not None:
        F.add(f"{code} {t['event']} {t['window']} points", round(abs(pts * d["pct"] / 100), DECIMALS.get(code, 2) + 1), unit,
              "data/liquidity/swing_study.json pct x the 60-session median range (data/liquidity/bars)", "estimated",
              derived="abs(pct / 100 x median daily range)")
        F.add(f"{code} {t['event']} {t['window']} n", d["n"], "events", "data/liquidity/swing_study.json", "known")
        F.add(f"{code} {t['event']} {t['window']} holdout n", h["n"], "events", "data/liquidity/swing_study.json", "known")
        if "pct" in h:
            F.add(f"{code} {t['event']} {t['window']} holdout pct", round(h["pct"], 1), "%", "data/liquidity/swing_study.json", "known")
    return (f"{EVENT_NAMES[t['event']]}: ranges over {WINDOW_NAMES.get(t['window'], t['window'])} ran {d['pct']:+.0f}% against matched days "
            f"(2018-23, n={d['n']}; 2024-26 {h.get('pct', float('nan')):+.0f}%, n={h['n']}), about {px(code, abs(pts * d['pct'] / 100))} {unit} "
            f"at the current typical daily range; {t['verdict']}")


def contract_state(code: str) -> Dict[str, Any]:
    b = bars(code)
    if len(b) < 61:
        return {}
    import numpy as np
    rng = [r["high"] - r["low"] for r in b[-60:]]
    lhl = [np.log(r["high"] / r["low"]) for r in b[-60:]]
    last3 = b[-3:]
    sw = max(r["high"] for r in last3) - min(r["low"] for r in last3)
    return {"date": b[-1]["date"], "close": b[-1]["close"], "median_range": float(np.median(rng)), "median_range_pct": float(100 * np.median(lhl)),
            "last_range": b[-1]["high"] - b[-1]["low"], "swing3": sw}


def buyback_track(bb: Optional[Dict[str, Any]], today: str, n: int = 10) -> Dict[str, Any]:
    if not bb:
        return {}
    daily = [r for r in bb.get("daily", []) if r["date"] >= today][:n]
    if not daily:
        return {}
    now = daily[0].get("top50") or {}
    path = [(r["date"], (r.get("top50") or {}).get("share_cap")) for r in daily]
    cross = [d for (d, s), (_, p) in zip(path[1:], path[:-1]) if s is not None and p is not None and ((p <= 0.5 < s) or (p >= 0.3 > s))]
    nxt = sorted([c for c in bb.get("companies", []) if c.get("rank") and c["rank"] <= 50 and c.get("next") and today <= c["next"]["release"] <= daily[-1]["date"]],
                 key=lambda c: c["next"]["release"])
    return {"today": now, "path": path, "crossings": cross, "releases": nxt}


# ---------------------------------------------------------------- morning brief
def morning(now: Optional[dt.datetime] = None) -> Dict[str, Any]:
    now = now or dt.datetime.now(CT)
    today = now.date().isoformat()
    cal, reg, bb, study, status = load("calendar.json"), load("regime.json"), load("buybacks.json"), load("swing_study.json"), load("status.json", {})
    F = Figures()
    thr = settle_thresholds()
    days = [d for d in cal["days"] if not d["past"]]
    md: List[str] = [f"# Liquidity brief — {now.strftime('%a %b %-d, %Y')}, {now.strftime('%-I:%M %p')} CT", ""]
    md.append(f"Data as of {reg['as_of']} (SOFR), calendar from {cal['as_of']}. Research, not a recommendation. Labels: known / announced / est.")
    md += ["", "## Regime"]
    regime_figures(reg, F)
    for line in reg["summary"]:
        md.append(f"- {line}")
    if (reg.get("target") or {}).get("stale"):
        md.append("- Treasury's cash assumption is over 100 days old: update research/liquidity/treasury_targets.json after the next refunding.")
    md += ["", "## Today"]
    t0 = days[0] if days else None
    if t0 and t0["date"] == today and t0["events"]:
        for e in t0["events"]:
            md.append("- " + event_text(e, F))
    elif t0 and t0["date"] == today:
        md.append("- No scheduled cash event today.")
    else:
        md.append(f"- Not a Fedwire business day; next is {t0['date'] if t0 else 'n/a'}.")
    md += ["", "## Next 10 sessions", "", "| Date | Events | Net to TGA | Label | % of reserves | RRP can absorb | Study class |", "|---|---|---|---|---|---|---|"]
    for d in days[:10]:
        cls = classify_day(d, thr)
        ev = "; ".join(e["title"] + (f" ({e['detail'][:60]})" if e["kind"] == "settlement" else "") for e in d["events"]) or "—"
        if d["net_bn"] is not None:
            F.add(f"net {d['date']}", d["net_bn"], "$ bn", "data/liquidity/calendar.json", d["net_label"])
        if d.get("pct_of_reserves") is not None:
            F.add(f"pct reserves {d['date']}", d["pct_of_reserves"], "%", "data/liquidity/calendar.json", d["net_label"])
        if d.get("rrp_cover") is not None:
            F.add(f"rrp cover {d['date']}", d["rrp_cover"], "share", "data/liquidity/calendar.json", d["net_label"])
        md.append(f"| {d['weekday']} {d['date'][5:]} | {ev} | {fmt_bn(d['net_bn'])} | {tag(d['net_label'])} | "
                  f"{'' if d.get('pct_of_reserves') is None else f'{d['pct_of_reserves']:+.2f}%'} | "
                  f"{'' if d.get('rrp_cover') is None else f'{100 * d['rrp_cover']:.0f}%'} | {', '.join(EVENT_NAMES[c] for c in cls if not c.startswith('C')) or ''} |")
    if thr:
        F.add("E1 threshold", round(thr[0], 1), "$ bn", "data/liquidity/history.csv (top decile, previous 252 business days)", "known", derived="90th percentile of settlement-day nets")
        F.add("E2 threshold", round(thr[1], 1), "$ bn", "data/liquidity/history.csv (bottom decile, previous 252 business days)", "known", derived="10th percentile of settlement-day nets")
        md.append(f"\nLarge-settlement classes use the last 252 business days: drains above {thr[0]:+,.1f} bn, paydowns below {thr[1]:+,.1f} bn.")
    md += ["", "## Buyback windows (top 50, estimated)"]
    bt = buyback_track(bb, today)
    if bt.get("today"):
        tdy = bt["today"]
        F.add("blackout share cap", tdy.get("share_cap"), "share", "data/liquidity/buybacks.json", "estimated")
        F.add("blackout count", tdy.get("in_blackout"), "companies", "data/liquidity/buybacks.json", "estimated")
        F.add("blackout universe", tdy.get("n"), "companies", "data/liquidity/buybacks.json", "known")
        md.append(f"- {tdy['in_blackout']} of {tdy['n']} companies, {100 * (tdy.get('share_cap') or 0):.0f}% of their market cap, are in an estimated blackout today.")
        for c in bt["crossings"]:
            md.append(f"- The cap-weighted share crosses a study threshold (50% up / 30% down) on {c}.")
        if bt["releases"]:
            rel = ", ".join(f"{c['ticker']} {c['next']['release'][5:]}" for c in bt["releases"][:12])
            md.append(f"- Estimated releases in the next 10 sessions: {rel}.")
        md.append(f"- Rule: {bb['rule']['text']}. 10b5-1 plans keep buying through blackouts.")
    else:
        md.append("- Buyback windows not built yet (data/liquidity/buybacks.json).")
    md += ["", "## Contracts"]
    upcoming = [(d, classify_day(d, thr)) for d in days[:10]]
    for code in CONTRACTS:
        st = contract_state(code)
        if not st:
            continue
        name, unit = CONTRACTS[code][1], CONTRACTS[code][2]
        F.add(f"{code} close", st["close"], unit, f"data/liquidity/bars/{code}.csv ({st['date']})")
        F.add(f"{code} median range", round(st["median_range"], DECIMALS.get(code, 2) + 2), unit, f"data/liquidity/bars/{code}.csv (60 sessions)", derived="median of high - low, last 60 sessions")
        F.add(f"{code} median range pct", round(st["median_range_pct"], 2), "%", f"data/liquidity/bars/{code}.csv (60 sessions)", derived="median of log(high/low) x 100")
        fd = findings(study, code)
        hits = []
        for d, cls in upcoming:
            for c in cls:
                for w in ("pre", "event", "post"):
                    t = fd.get((c, w))
                    if t and t["verdict"] == "replicated":
                        hits.append((d["date"], t))
        line = f"- **{code}** ({name}) {px(code, st['close'])} on {st['date']}; typical daily range {px(code, st['median_range'])} ({st['median_range_pct']:.2f}%)."
        md.append(line)
        seen = set()
        for date, t in hits:
            k = (t["event"], t["window"])
            if k in seen:
                continue
            seen.add(k)
            F.add(f"{code} {t['event']} {t['window']} pct", round(t["discovery"]["pct"], 1), "%", "data/liquidity/swing_study.json", "known")
            md.append(f"  - {date[5:]}: " + finding_line(t, st["median_range"], unit, code, F) + ".")
        if not hits:
            md.append("  - No replicated range effect falls in the next 10 sessions.")
    errs = {k: v for k, v in (status.get("errors") or {}).items() if v}
    md += ["", "## Data notes"]
    def reason(v: str) -> str:
        v = str(v).lower()
        if "connect" in v or "timed out" in v or "max retries" in v:
            return "the source did not answer; the stored rows were kept"
        if "refetch returned" in v:
            return "the refetch came back shorter than the stored rows, which were kept"
        if "http" in v:
            return "the source returned an error; the stored rows were kept"
        return "fetch failed; see data/liquidity/status.json"
    if errs:
        md += [f"- {k}: {reason(v)}." for k, v in list(errs.items())[:6]]
    if status.get("stale"):
        md.append(f"- Stale sources: {', '.join(status['stale'])}.")
    eia_p = ROOT / "data" / "eia" / "inventories_5y.json"
    eia_stale = []
    if eia_p.exists():
        eia_stale = [k for k, v in (json.loads(eia_p.read_text()).get("series") or {}).items() if v.get("stale")]
        if eia_stale:
            md.append(f"- EIA inventories (W18): the latest fetch failed for {', '.join(eia_stale)}; the last good week is kept.")
    chk = status.get("checks", {}).get("settle_vs_dts")
    if chk:
        F.add("settle vs DTS corr", chk["corr"], "corr", "data/liquidity/status.json", "known")
        F.add("settle vs DTS days", chk["n"], "days", "data/liquidity/status.json", "known")
        md.append(f"- Settlement amounts agree with the Daily Treasury Statement at a correlation of {chk['corr']:.2f} over {chk['n']} days.")
    if not errs and not status.get("stale") and not eia_stale:
        md.append("- All sources answered.")
    md += ["", "Sources: TreasuryDirect and Treasury Fiscal Data (auctions, Daily Treasury Statement), NY Fed Markets API, FRED (H.4.1, IORB), "
           "Federal Reserve Board (FOMC calendar), Treasury borrowing estimates, SEC EDGAR, Yahoo Finance (futures bars). "
           f"Method: research/liquidity/METHOD.md. Desk: {SITE}"]
    out = {"kind": "morning", "generated_at": now.isoformat(timespec="minutes"), "date": today, "markdown": "\n".join(md), "figures": F.items,
           "sources": ["data/liquidity/calendar.json", "data/liquidity/regime.json", "data/liquidity/buybacks.json", "data/liquidity/swing_study.json",
                       "data/liquidity/status.json", "data/liquidity/history.csv"] + [f"data/liquidity/bars/{c}.csv" for c in CONTRACTS]}
    BRIEF.mkdir(parents=True, exist_ok=True)
    (BRIEF / "archive").mkdir(exist_ok=True)
    page = to_html(out["markdown"], f"Liquidity brief {today}")
    for p, body in ((BRIEF / "latest.json", json.dumps(out, indent=1)), (BRIEF / "latest.md", out["markdown"]), (BRIEF / "latest.html", page),
                    (BRIEF / "archive" / f"{today}.html", page), (BRIEF / "archive" / f"{today}.json", json.dumps(out, indent=1))):
        p.write_text(body, encoding="utf-8")
    return out


def event_text(e: Dict[str, Any], F: Figures) -> str:
    if e["kind"] == "settlement":
        F.add("settle gross", e["gross_bn"], "$ bn", "data/liquidity/calendar.json", e["label"])
        F.add("settle maturing", e["maturing_bn"], "$ bn", "data/liquidity/calendar.json", e["label"])
        F.add("settle net", e["net_bn"], "$ bn", "data/liquidity/calendar.json", e["label"])
        return (f"Treasury settlement: {fmt_bn(e['gross_bn'], False)} new, {fmt_bn(e['maturing_bn'], False)} maturing, net {fmt_bn(e['net_bn'])} "
                f"to the TGA ({tag(e['label'])}) — {e['detail']}.")
    if e["kind"] == "tax":
        if e.get("net_bn") is not None:
            F.add("tax receipts", e["net_bn"], "$ bn", "data/liquidity/calendar.json", e["label"])
        return f"Tax due date ({e['who']}): {fmt_bn(e.get('net_bn'), False)} ({tag(e['label'])}; {e['detail']})."
    return f"{e['title']} ({tag(e['label'])}): {e['detail']}."


# ---------------------------------------------------------------- contract briefs
def contract_brief(code: str, now: Optional[dt.datetime] = None) -> Dict[str, Any]:
    now = now or dt.datetime.now(CT)
    cal, reg, bb, study = load("calendar.json"), load("regime.json"), load("buybacks.json"), load("swing_study.json")
    F = Figures()
    name, unit = CONTRACTS[code][1], CONTRACTS[code][2]
    st = contract_state(code)
    thr = settle_thresholds()
    md = [f"# {code} — {name}: liquidity brief", "", f"{now.strftime('%b %-d, %Y')}. Research, not a recommendation. Front-month continuous futures (Yahoo {CONTRACTS[code][0]})."]
    if st:
        F.add(f"{code} close", st["close"], unit, f"data/liquidity/bars/{code}.csv ({st['date']})")
        F.add(f"{code} median range", round(st["median_range"], DECIMALS.get(code, 2) + 2), unit, f"data/liquidity/bars/{code}.csv (60 sessions)", derived="median of high - low, last 60 sessions")
        F.add(f"{code} median range pct", round(st["median_range_pct"], 2), "%", f"data/liquidity/bars/{code}.csv (60 sessions)", derived="median of log(high/low) x 100")
        F.add(f"{code} last range", round(st["last_range"], DECIMALS.get(code, 2) + 2), unit, f"data/liquidity/bars/{code}.csv ({st['date']})", derived="high - low")
        F.add(f"{code} swing3", round(st["swing3"], DECIMALS.get(code, 2) + 2), unit, f"data/liquidity/bars/{code}.csv (last 3 sessions)", derived="max high - min low, last 3 sessions")
        md += ["", "## Where it trades", f"- Close {px(code, st['close'])} {unit} on {st['date']}.",
               f"- Typical daily range (median, 60 sessions) {px(code, st['median_range'])} ({st['median_range_pct']:.2f}%); last session {px(code, st['last_range'])}; "
               f"last three sessions' swing {px(code, st['swing3'])}."]
    md += ["", "## Money-market regime"] + [f"- {x}" for x in reg["summary"]]
    regime_figures(reg, F)
    fd = findings(study, code)
    F.add("minimum events to judge", 30, "events", "research/liquidity/prereg.yml (inference.min_obs)", "known")
    md += ["", "## What the study found for this contract",
           f"Pre-registered test (research/liquidity/prereg.yml v{(study or {}).get('prereg_version', '?')}); discovery 2018-2023, holdout 2024 onward; "
           "BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.", "",
           "| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |", "|---|---|---|---|---|---|---|"]
    for (ev, w), t in sorted(fd.items(), key=lambda kv: (list(EVENT_NAMES).index(kv[0][0]), ["pre", "event", "post", "swing3"].index(kv[0][1]))):
        if not t["primary"]:
            continue
        d, h = t["discovery"], t["holdout"]
        F.add(f"{code} {ev} {w} n", d["n"], "events", "data/liquidity/swing_study.json", "known")
        F.add(f"{code} {ev} {w} holdout n", h["n"], "events", "data/liquidity/swing_study.json", "known")
        if "pct" in d:
            F.add(f"{code} {ev} {w} pct", round(d["pct"], 1), "%", "data/liquidity/swing_study.json", "known")
        if "pct" in h:
            F.add(f"{code} {ev} {w} holdout pct", round(h["pct"], 1), "%", "data/liquidity/swing_study.json", "known")
        md.append(f"| {EVENT_NAMES[ev]} | {w} | {'' if 'pct' not in d else f'{d['pct']:+.1f}%'} | {d['n']} | "
                  f"{'' if 'pct' not in h else f'{h['pct']:+.1f}%'} | {h['n']} | {t['verdict']} |")
    md += ["", "## Next 10 sessions for this contract"]
    for d in [x for x in cal["days"] if not x["past"]][:10]:
        cls = classify_day(d, thr)
        rep = [fd[(c, w)] for c in cls for w in ("pre", "event", "post") if (c, w) in fd and fd[(c, w)]["verdict"] == "replicated"]
        evs = "; ".join(e["title"] for e in d["events"]) or "no scheduled event"
        if d["net_bn"] is not None:
            F.add(f"net {d['date']}", d["net_bn"], "$ bn", "data/liquidity/calendar.json", d["net_label"])
        net = f", net {fmt_bn(d['net_bn'])} ({tag(d['net_label'])})" if d["net_bn"] is not None else ""
        md.append(f"- {d['weekday']} {d['date']}: {evs}{net}." + ("" if not rep else " " + " ".join(finding_line(t, st.get('median_range', 0), unit, code, F) + "." for t in rep)))
    extra = contract_extras(code, bb, cal, F)
    if extra:
        md += ["", "## Contract-specific context"] + extra
    md += ["", "Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md."]
    out = {"kind": "contract", "contract": code, "generated_at": now.isoformat(timespec="minutes"), "markdown": "\n".join(md), "figures": F.items,
           "sources": ["data/liquidity/calendar.json", "data/liquidity/regime.json", "data/liquidity/swing_study.json", "data/liquidity/buybacks.json",
                       f"data/liquidity/bars/{code}.csv", "data/liquidity/history.csv"] + extra_sources(code)}
    CONTRACT_DIR.mkdir(parents=True, exist_ok=True)
    (CONTRACT_DIR / f"{code}.json").write_text(json.dumps(out, indent=1))
    (CONTRACT_DIR / f"{code}.md").write_text(out["markdown"])
    (CONTRACT_DIR / f"{code}.html").write_text(to_html(out["markdown"], f"{code} liquidity brief"))
    return out


def extra_sources(code: str) -> List[str]:
    return {"CL": ["data/eia/inventories_5y.json"], "ZN": ["data/bars/US10Y.csv"], "6J": ["data/bars/USDJPY.csv", "data/bars/JP10Y.csv"],
            "GC": ["data/bars/DXY.csv"], "ES": [], "NQ": []}.get(code, [])


def contract_extras(code: str, bb: Optional[Dict[str, Any]], cal: Dict[str, Any], F: Figures) -> List[str]:
    out: List[str] = []
    today = cal["as_of"]
    if code in ("ES", "NQ") and bb:
        grp = "top50" if code == "ES" else "top50_nasdaq"
        row = next((r for r in bb.get("daily", []) if r["date"] >= today), {}).get(grp)
        if row:
            F.add(f"{code} blackout share cap", row.get("share_cap"), "share", "data/liquidity/buybacks.json", "estimated")
            F.add(f"{code} blackout count", row.get("in_blackout"), "companies", "data/liquidity/buybacks.json", "estimated")
            F.add(f"{code} blackout universe", row.get("n"), "companies", "data/liquidity/buybacks.json", "known")
            F.add(f"{code} open-window buybacks ttm", row.get("ttm_buybacks_open_bn"), "$ bn", "data/liquidity/buybacks.json", "estimated")
            who = "the top 50" if code == "ES" else "the Nasdaq-listed members of the top 50 (a proxy for Nasdaq-100 weight)"
            out.append(f"- Buybacks: {row['in_blackout']} of {row['n']} of {who} are in an estimated blackout ({100 * (row.get('share_cap') or 0):.0f}% of their cap); "
                       f"companies with open windows bought back {fmt_bn(row.get('ttm_buybacks_open_bn'), False)} over their last four quarters.")
    if code == "CL":
        p = ROOT / "data" / "eia" / "inventories_5y.json"
        if p.exists():
            inv = json.loads(p.read_text())
            s = (inv.get("series") or {})
            crude = s.get("crude_commercial")
            if crude and crude.get("latest_value") is not None:
                lv, ch, avg = crude["latest_value"], crude.get("wow_delta"), crude.get("seasonal_vs_avg_pct")
                F.add("crude stocks", lv, "thousand bbl", "data/eia/inventories_5y.json", "known")
                if ch is not None:
                    F.add("crude weekly change", ch, "thousand bbl", "data/eia/inventories_5y.json", "known")
                if avg is not None:
                    F.add("crude vs 5y avg", avg, "%", "data/eia/inventories_5y.json", "known")
                out.append(f"- EIA commercial crude stocks (ex-SPR) {lv:,.0f} thousand barrels for the week to {crude['latest_period']}"
                           + (f", {ch:+,.0f} on the week" if ch is not None else "") + (f", {avg:+.2f}% against the 5-year average" if avg is not None else "")
                           + (" (last good week kept: the latest fetch failed)" if crude.get("stale") else "")
                           + ". The weekly report is Wednesday 10:30 AM ET (Thursday after a Monday holiday).")
    if code == "ZN":
        cps = [(d["date"], i) for d in cal["days"] if not d["past"] for e in d["events"] if e["kind"] == "settlement"
               for i in e.get("issues", []) if (i.get("type") or "").lower() in ("note", "bond")]
        nominal = [(d, i) for d, i in cps if not i.get("tips")]
        tips = [(d, i) for d, i in cps if i.get("tips")]
        if nominal:
            out.append("- Nominal coupon supply settling in the next 10 sessions: " + ", ".join(f"{i['term']} {i['type'].lower()} {d[5:]} ({i['offering_mn'] / 1e3:,.0f} bn, {tag(i.get('label'))})" for d, i in nominal) + ".")
        if tips:
            out.append("- TIPS settling: " + ", ".join(f"{i['term']} TIPS {d[5:]} ({i['offering_mn'] / 1e3:,.0f} bn, {tag(i.get('label'))})" for d, i in tips) + ".")
            for d, i in cps:
                F.add(f"coupon {i['term']} {d}", round(i["offering_mn"] / 1e3, 1), "$ bn", "data/liquidity/calendar.json", i.get("label", "announced"), derived="offering_mn / 1000")
        y = desk_close("US10Y")
        if y:
            F.add("US10Y", y[1], "%", "data/bars/US10Y.csv", "known")
            out.append(f"- 10-year Treasury yield {y[1]:.2f}% on {y[0]}.")
    if code == "6J":
        u, j = desk_close("USDJPY"), desk_close("JP10Y")
        if u:
            F.add("USDJPY", u[1], "JPY per USD", "data/bars/USDJPY.csv", "known")
            out.append(f"- USD/JPY {u[1]:.2f} on {u[0]}; 6J moves inversely (USD per JPY).")
        if j:
            F.add("JP10Y", j[1], "%", "data/bars/JP10Y.csv", "known")
            out.append(f"- Japan 10-year yield {j[1]:.2f}% on {j[0]}.")
    if code == "GC":
        x = desk_close("DXY")
        if x:
            F.add("DXY", x[1], "index", "data/bars/DXY.csv", "known")
            out.append(f"- Dollar index {x[1]:.2f} on {x[0]}.")
    return out


# ---------------------------------------------------------------- per-ticker context and priority
def ticker_context(tk: str, bb: Optional[Dict[str, Any]], reg: Dict[str, Any], cal: Dict[str, Any]) -> Dict[str, Any]:
    F = Figures()
    c = next((x for x in (bb or {}).get("companies", []) if x["ticker"] == tk), None)
    ctx: Dict[str, Any] = {"ticker": tk, "generated_at": dt.datetime.now(CT).isoformat(timespec="minutes"), "regime": reg.get("summary"),
                           "sources": ["data/liquidity/buybacks.json", "data/liquidity/regime.json", "data/liquidity/calendar.json"]}
    if c:
        b = c.get("buybacks") or {}
        ctx["company"] = {k: c.get(k) for k in ("name", "rank", "market_cap_bn", "buyback_yield_pct", "status_today", "fiscal_year_end", "note")}
        ctx["next_window"] = c.get("next")
        ctx["current_window"] = c.get("current_window")
        ctx["buybacks"] = {"tag": b.get("tag"), "ttm_usd_bn": round(b["ttm_usd"] / 1e9, 2) if b.get("ttm_usd") else None, "ttm_through": b.get("ttm_through"),
                           "quarters": [{"end": q["end"], "usd_bn": round(q["usd"] / 1e9, 3)} for q in b.get("quarters", [])]}
        if c.get("market_cap_bn"):
            F.add("market cap", c["market_cap_bn"], "$ bn", "data/liquidity/buybacks.json (close x cover shares)", "known")
        if ctx["buybacks"]["ttm_usd_bn"] is not None:
            F.add("buybacks ttm", ctx["buybacks"]["ttm_usd_bn"], "$ bn", f"data/liquidity/buybacks.json (SEC XBRL {b.get('tag')})", "known", derived="ttm_usd / 1e9")
        if c.get("buyback_yield_pct") is not None:
            F.add("buyback yield", c["buyback_yield_pct"], "%", "data/liquidity/buybacks.json", "known")
        if c.get("next"):
            F.add("next release", c["next"]["release"], "date", "data/liquidity/buybacks.json", "estimated")
        lines = [f"Buyback window today: {c.get('status_today')}."]
        if c.get("next"):
            n = c["next"]
            lines.append(f"Next estimated release {n['release']} ({n['release_rule']}); estimated blackout {n['blackout_start']} to {n['blackout_end']}.")
        if ctx["buybacks"]["ttm_usd_bn"] is not None:
            lines.append(f"Repurchases over the four quarters to {b.get('ttm_through')}: {ctx['buybacks']['ttm_usd_bn']:,.2f} bn"
                         + (f", {c['buyback_yield_pct']:.2f}% of market cap." if c.get("buyback_yield_pct") is not None else "."))
        ctx["text"] = lines
    else:
        ctx["text"] = ["No SEC quarterly filings under this ticker (foreign or TSX listing): no buyback window estimate."]
    nxt = [d for d in cal["days"] if not d["past"]][:10]
    ctx["next_sessions"] = [{"date": d["date"], "net_bn": d["net_bn"], "label": d["net_label"], "events": [e["title"] for e in d["events"]]} for d in nxt]
    for d in nxt:
        if d["net_bn"] is not None:
            F.add(f"net {d['date']}", d["net_bn"], "$ bn", "data/liquidity/calendar.json", d["net_label"])
    for it in reg.get("items", []):
        F.add(it["label"], it["value"], it["unit"], f"data/liquidity/regime.json ({it['source']})", it.get("confidence", "known"))
    ctx["figures"] = F.items
    return ctx


def priority_list(bb: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Contracts first, then coverage names by how much the buyback calendar bears on them: top-50 members,
    then trailing buyback yield (repurchases / market cap), then the rest of the coverage list in its order."""
    cov = [s["ticker"] for s in json.loads((ROOT / "data" / "stocks.json").read_text()).get("stocks", []) if s.get("group") == "Coverage"]
    by = {c["ticker"]: c for c in (bb or {}).get("companies", [])}

    def key(tk: str):
        c = by.get(tk) or {}
        return (0 if (c.get("rank") or 999) <= 50 else 1, -(c.get("buyback_yield_pct") or 0.0), cov.index(tk))

    ranked = sorted(cov, key=key)
    affected = [t for t in ranked if ((by.get(t) or {}).get("rank") or 999) <= 50 or ((by.get(t) or {}).get("buyback_yield_pct") or 0) >= 1.0]
    return {"generated_at": dt.datetime.now(CT).isoformat(timespec="minutes"),
            "rule": "contracts ES NQ CL GC ZN 6J first; then coverage names in the top 50 by market cap; then by buyback yield (trailing repurchases / market cap), highest first; then the rest in coverage order",
            "contracts": list(CONTRACTS), "most_affected": affected, "order": list(CONTRACTS) + ranked,
            "reasons": {t: {"rank": (by.get(t) or {}).get("rank"), "buyback_yield_pct": (by.get(t) or {}).get("buyback_yield_pct"),
                            "status_today": (by.get(t) or {}).get("status_today")} for t in ranked}}


def reorder_stocks(order: List[str]) -> None:
    """Put data/stocks.json in the priority order (Coverage first, as stocklist.py does), adding a priority
    field; no entry is added or removed. The futures contracts lead the priority list but are not stocks."""
    p = ROOT / "data" / "stocks.json"
    js = json.loads(p.read_text())
    rank = {t: i for i, t in enumerate(order)}
    before = [s["ticker"] for s in js.get("stocks", [])]
    js["stocks"].sort(key=lambda x: (0 if x.get("group") == "Coverage" else 1, rank.get(x["ticker"], len(rank)), x["ticker"]))
    for x in js["stocks"]:
        if x["ticker"] in rank:
            x["priority"] = rank[x["ticker"]] + 1
    assert sorted(before) == sorted(s["ticker"] for s in js["stocks"])
    p.write_text(json.dumps(js, indent=2) + "\n")


# ---------------------------------------------------------------- html
def to_html(md: str, title: str) -> str:
    """Small Markdown subset (headings, bullets, tables, bold) to an email-safe page with inline styles."""
    css = {"body": "margin:0;background:#F7F0DE;color:#22190F;font:15px/1.5 Georgia,'Times New Roman',serif",
           "wrap": "max-width:760px;margin:0 auto;padding:20px 18px;background:#FDFAF2",
           "h1": "font-size:22px;margin:0 0 6px;border-bottom:2px solid #A11A1E;padding-bottom:6px",
           "h2": "font-size:16px;margin:18px 0 6px;color:#A11A1E;letter-spacing:.02em",
           "table": "border-collapse:collapse;width:100%;font:13px/1.35 -apple-system,Segoe UI,Helvetica,Arial,sans-serif",
           "td": "border-bottom:1px solid #D9CBAE;padding:5px 6px;vertical-align:top", "th": "text-align:left;border-bottom:2px solid #A97C36;padding:5px 6px",
           "p": "margin:6px 0;color:#5A4E3E"}
    out, in_list, table = [f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                           f'<title>{html.escape(title)}</title></head><body style="{css["body"]}"><div style="{css["wrap"]}">'], False, []

    def inline(s: str) -> str:
        s = html.escape(s)
        while "**" in s:
            s = s.replace("**", "<strong>", 1).replace("**", "</strong>", 1)
        return s

    def flush_table():
        nonlocal table
        if table:
            rows = [r for r in table if not set(r.replace("|", "").strip()) <= set("-: ")]
            cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
            h = "".join(f'<th style="{css["th"]}">{inline(c)}</th>' for c in cells[0])
            body = "".join("<tr>" + "".join(f'<td style="{css["td"]}">{inline(c)}</td>' for c in r) + "</tr>" for r in cells[1:])
            out.append(f'<table style="{css["table"]}"><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table>')
            table = []

    for line in md.splitlines():
        if line.startswith("|"):
            table.append(line)
            continue
        flush_table()
        if line.startswith("- ") or line.startswith("  - "):
            if not in_list:
                out.append('<ul style="margin:4px 0 8px;padding-left:20px">')
                in_list = True
            out.append(f'<li style="margin:3px 0{";list-style:circle;margin-left:16px" if line.startswith("  - ") else ""}">{inline(line.strip()[2:])}</li>')
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if line.startswith("# "):
            out.append(f'<h1 style="{css["h1"]}">{inline(line[2:])}</h1>')
        elif line.startswith("## "):
            out.append(f'<h2 style="{css["h2"]}">{inline(line[3:])}</h2>')
        elif line.strip():
            out.append(f'<p style="{css["p"]}">{inline(line)}</p>')
    flush_table()
    if in_list:
        out.append("</ul>")
    out.append("</div></body></html>")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["morning", "contracts", "tickers", "priority", "all"])
    ap.add_argument("names", nargs="*")
    a = ap.parse_args(argv)
    bb = load("buybacks.json")
    if a.what in ("priority", "all", "tickers"):
        pr = priority_list(bb)
        PRIORITY.parent.mkdir(parents=True, exist_ok=True)
        PRIORITY.write_text(json.dumps(pr, indent=1))
        print("priority:", " ".join(pr["order"][:16]), "...")
        reorder_stocks(pr["order"])
    if a.what in ("morning", "all"):
        m = morning()
        print(f"morning brief: {len(m['figures'])} figures -> data/liquidity/brief/latest.html")
    if a.what in ("contracts", "all"):
        for code in (a.names if a.what == "contracts" and a.names else list(CONTRACTS)):
            c = contract_brief(code.upper())
            print(f"contract brief {code}: {len(c['figures'])} figures")
    if a.what in ("tickers", "all"):
        reg, cal = load("regime.json"), load("calendar.json")
        TICKER_DIR.mkdir(parents=True, exist_ok=True)
        names = [n.upper() for n in a.names] if (a.what == "tickers" and a.names) else json.loads(PRIORITY.read_text())["order"][len(CONTRACTS):]
        for tk in names:
            (TICKER_DIR / f"{tk.replace(':', '_')}.json").write_text(json.dumps(ticker_context(tk, bb, reg, cal), indent=1))
        print(f"ticker context: {len(names)} files in data/briefs/liquidity/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
