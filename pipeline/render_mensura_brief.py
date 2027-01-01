#!/usr/bin/env python3
"""Render comprehensive Mensura, Numerus, Pondus stock research dossiers structured
like Daniel's Seeking Alpha analytical essays & reconciliation packs, powered by
Fincept Terminal scripts, SEC EDGAR XBRL, FRED/BLS dual deflators, Tabula Mercatuum
bars/TA/fractals/patterns, and Breve Matutinum Memoria letters.

Outputs:
  - data/briefs/html/<TK>.html   (standalone Mensura + Marian Nocturne + Print Letter HTML)
  - data/briefs/index.json       (rebuilt automatically for Energy Desk dashboard)

Usage:
    .venv/bin/python pipeline/render_mensura_brief.py --tickers PSX XOM VLO RRC
    .venv/bin/python pipeline/render_mensura_brief.py --all
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import math
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "pipeline") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "pipeline"))

import basic_ta
import mensura_charts as mc
import pattern_charts
import tri_peak_fractals
from pipeline.fincept_macro import get_macro_deflators
from pipeline.fincept_valuation import (
    build_valuation_bundle,
    classify_subsector,
    compute_dual_deflator_audit,
    is_mining_or_non_energy,
)
from pipeline.news_synthesis import build_news_and_developments_synthesis
from pipeline.company_profile_enricher import build_corporate_profile_intro
try:
    from pipeline.build_ppi_workbook import build_ppi_workbook
except Exception:
    build_ppi_workbook = None


# ── Formatting Helpers ───────────────────────────────────────────────────────

def esc(s: Any) -> str:
    return html.escape("" if s is None else str(s), quote=True)

def load_anomaly_notes(safe_tk: str) -> List[Dict[str, Any]]:
    """Sourced notes for unusual or corrected quarters (pipeline/anomaly_explain.py)."""
    p = REPO_ROOT / "data" / "briefs" / "anomalies" / f"{safe_tk}.json"
    try:
        return json.loads(p.read_text()).get("notes", [])
    except (OSError, ValueError):
        return []


def render_anomaly_notes_html(safe_tk: str) -> str:
    notes = load_anomaly_notes(safe_tk)
    if not notes:
        return ""
    label = {"revenue": "Revenue", "eps_diluted": "Diluted EPS"}
    status = {"corrected": "Corrected", "explained": "Explained", "matches filing": "As filed"}
    rows = "".join(
        f"<tr><td>{esc(n.get('qkey'))}</td><td>{esc(label.get(n.get('field'), n.get('field')))}</td>"
        f"<td>{esc(status.get(n.get('status'), n.get('status')))}</td><td>{esc(n.get('text'))}"
        f"<div class=\"ct-note\">Source: {esc(n.get('source'))}</div></td></tr>"
        for n in notes)
    return ('<div class="exemplum"><h3>Unusual Quarters — Why Revenue or EPS Breaks Its Trend</h3>'
            '<p class="ct-note">Quarters far outside the company\'s own trend (nominal or inflation-adjusted). '
            'Values shown wrong by the filing were corrected; the rest are explained from the filing. '
            'Read the charts above with these in mind.</p>'
            '<table><thead><tr><th>Quarter</th><th>Series</th><th>Status</th><th>Explanation</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')



def num(v: Any) -> Optional[float]:
    try:
        if v is None or isinstance(v, bool):
            return None
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def fmt_money(v: Any, digits: int = 2) -> str:
    f = num(v)
    if f is None:
        return "—"
    return f"-${abs(f):,.{digits}f}" if f < 0 else f"${f:,.{digits}f}"


def fmt_big_usd(v: Any) -> str:
    f = num(v)
    if f is None:
        return "—"
    sign = "-" if f < 0 else ""
    a = abs(f)
    if a >= 1e12:
        return f"{sign}${a / 1e12:,.2f}T"
    if a >= 1e9:
        return f"{sign}${a / 1e9:,.2f}B"
    if a >= 1e6:
        return f"{sign}${a / 1e6:,.1f}M"
    if a >= 1e3:
        return f"{sign}${a / 1e3:,.1f}K"
    return f"{sign}${a:,.0f}"


def fmt_shares(v: Any) -> str:
    f = num(v)
    if f is None:
        return "—"
    a = abs(f)
    if a >= 1e9:
        return f"{f / 1e9:,.2f}B"
    if a >= 1e6:
        return f"{f / 1e6:,.1f}M"
    return f"{f:,.0f}"


def fmt_pct(v: Any, is_ratio: bool = False, digits: int = 1, signed: bool = True) -> str:
    f = num(v)
    if f is None:
        return "—"
    p = f * 100.0 if is_ratio else f
    cls = "pos" if (signed and p > 0.05) else ("neg" if (signed and p < -0.05) else "")
    s = f"{p:+.{digits}f}%" if signed else f"{p:.{digits}f}%"
    return f'<span class="{cls}">{s}</span>' if cls else s


def fmt_pct_plain(v: Any, is_ratio: bool = False, digits: int = 1, signed: bool = True) -> str:
    f = num(v)
    if f is None:
        return "—"
    p = f * 100.0 if is_ratio else f
    return f"{p:+.{digits}f}%" if signed else f"{p:.{digits}f}%"


def fmt_x(v: Any, digits: int = 1) -> str:
    f = num(v)
    return "—" if f is None else f"{f:,.{digits}f}x"


def fmt_num(v: Any, digits: int = 2) -> str:
    f = num(v)
    return "—" if f is None else f"{f:,.{digits}f}"


def fmt_date(raw: Any) -> str:
    s = str(raw or "").strip()
    if not s:
        return "—"
    if s.isdigit() and len(s) >= 9:
        try:
            return datetime.fromtimestamp(int(s), tz=timezone.utc).strftime("%Y-%m-%d")
        except Exception:
            pass
    if len(s) >= 10 and s[4:5] == "-" and s[7:8] == "-":
        return s[:10]
    for fmt in ("%a, %d %b %Y %H:%M:%S %Z", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return s[:16]


def load_json_safe(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


_UC_HISTORY_CACHE: Optional[Dict[str, Any]] = None


def load_undercovered_status(tk_u: str) -> Optional[Dict[str, Any]]:
    global _UC_HISTORY_CACHE
    if _UC_HISTORY_CACHE is None:
        _UC_HISTORY_CACHE = load_json_safe(REPO_ROOT / "data" / "undercovered" / "history.json", {})
    if not isinstance(_UC_HISTORY_CACHE, dict):
        return None
    total_lists = _UC_HISTORY_CACHE.get("lists")
    date_range = _UC_HISTORY_CACHE.get("date_range") or []
    for t in (_UC_HISTORY_CACHE.get("trends") or []):
        if isinstance(t, dict) and str(t.get("ticker", "")).upper() == tk_u:
            return {
                "appearances": t.get("appearances"),
                "total_lists": total_lists,
                "date_range": date_range,
                "streak": t.get("streak"),
                "active": t.get("active"),
                "first_seen": t.get("first_seen"),
                "last_seen": t.get("last_seen"),
                "latest_pay": t.get("latest_pay"),
                "first_pay": t.get("first_pay"),
                "latest_pv": t.get("latest_pv"),
                "pending": t.get("pending"),
            }
    return None


def _md_inline(txt: str) -> str:
    s = esc(txt)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", s)
    return s


def _pick_stmt_val(row: Dict[str, Any], keys: Tuple[str, ...]) -> Optional[float]:
    if not isinstance(row, dict):
        return None
    for k in keys:
        v = num(row.get(k))
        if v is not None:
            return v
    return None


def extract_quarterly_financials(financials: Dict[str, Any], max_q: int = 8) -> List[Dict[str, Any]]:
    """Extract normalized quarterly Income, Cash Flow & Balance Sheet rows (newest first)."""
    qroot = financials.get("quarterly") if isinstance(financials, dict) else None
    if not isinstance(qroot, dict):
        return []
    inc_m = qroot.get("income_statement") if isinstance(qroot.get("income_statement"), dict) else {}
    bs_m = qroot.get("balance_sheet") if isinstance(qroot.get("balance_sheet"), dict) else {}
    cf_m = qroot.get("cash_flow") if isinstance(qroot.get("cash_flow"), dict) else {}
    periods = sorted(set(inc_m.keys()) | set(cf_m.keys()) | set(bs_m.keys()), reverse=True)
    out: List[Dict[str, Any]] = []
    for p in periods[:max_q]:
        ds = str(p)[:10]
        if len(ds) < 7 or not ds[:4].isdigit():
            continue
        mo = int(ds[5:7])
        qnum = (mo - 1) // 3 + 1
        qkey = f"{ds[:4]}Q{qnum}"
        inc = inc_m.get(p) if isinstance(inc_m.get(p), dict) else {}
        bs = bs_m.get(p) if isinstance(bs_m.get(p), dict) else {}
        cf = cf_m.get(p) if isinstance(cf_m.get(p), dict) else {}

        rev = _pick_stmt_val(inc, ("Total Revenue", "Operating Revenue"))
        cor = _pick_stmt_val(inc, ("Reconciled Cost Of Revenue", "Cost Of Revenue"))
        gp = _pick_stmt_val(inc, ("Gross Profit",))
        if gp is None and rev is not None and cor is not None:
            gp = rev - cor
        sga = _pick_stmt_val(inc, ("Selling General And Administration", "General And Administrative Expense"))
        rd = _pick_stmt_val(inc, ("Research And Development", "Exploration Development And Mineral Property Lease Expenses"))
        ot = _pick_stmt_val(inc, ("Other Taxes", "Taxes Other Than Income"))
        oop = _pick_stmt_val(inc, ("Other Operating Expenses",))
        ebitda = _pick_stmt_val(inc, ("EBITDA", "Normalized EBITDA"))
        ebit = _pick_stmt_val(inc, ("EBIT", "Operating Income"))
        dep = _pick_stmt_val(inc, ("Reconciled Depreciation", "Depreciation And Amortization In Income Statement"))
        if dep is None:
            dep = _pick_stmt_val(cf, ("Depreciation And Amortization", "Depreciation Amortization Depletion"))
        int_exp = _pick_stmt_val(inc, ("Interest Expense", "Interest Expense Non Operating"))
        tax = _pick_stmt_val(inc, ("Tax Provision",))
        ni = _pick_stmt_val(inc, ("Net Income", "Net Income Common Stockholders", "Net Income From Continuing Operation Net Minority Interest"))
        eps = _pick_stmt_val(inc, ("Diluted EPS", "Basic EPS"))

        ocf = _pick_stmt_val(cf, ("Operating Cash Flow", "Cash Flow From Continuing Operating Activities"))
        capex_raw = _pick_stmt_val(cf, ("Capital Expenditure", "Purchase Of PPE"))
        capex = abs(capex_raw) if capex_raw is not None else None
        fcf = _pick_stmt_val(cf, ("Free Cash Flow",))
        if fcf is None and ocf is not None and capex is not None:
            fcf = ocf - capex
        div_raw = _pick_stmt_val(cf, ("Cash Dividends Paid", "Common Stock Dividend Paid"))
        div_paid = abs(div_raw) if div_raw is not None else None
        buy_raw = _pick_stmt_val(cf, ("Repurchase Of Capital Stock", "Common Stock Payments"))
        buybacks = abs(buy_raw) if buy_raw is not None else None
        debt_rep_raw = _pick_stmt_val(cf, ("Repayment Of Debt", "Long Term Debt Payments"))
        debt_repaid = abs(debt_rep_raw) if debt_rep_raw is not None else None
        debt_iss = _pick_stmt_val(cf, ("Issuance Of Debt", "Long Term Debt Issuance"))

        cash = _pick_stmt_val(bs, ("Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"))
        tot_debt = _pick_stmt_val(bs, ("Total Debt", "Long Term Debt And Capital Lease Obligation"))
        net_debt = _pick_stmt_val(bs, ("Net Debt",))
        if net_debt is None and tot_debt is not None and cash is not None:
            net_debt = tot_debt - cash
        eq = _pick_stmt_val(bs, ("Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"))
        sh = _pick_stmt_val(bs, ("Ordinary Shares Number", "Share Issued")) or _pick_stmt_val(inc, ("Diluted Average Shares",))

        if rev is None and ocf is None and ni is None:
            continue
        out.append({
            "qkey": qkey,
            "period_end": ds,
            "revenue": rev,
            "cost_of_revenue": cor,
            "gross_profit": gp,
            "sga": sga,
            "rd": rd,
            "other_taxes": ot,
            "other_opex": oop,
            "ebitda": ebitda,
            "ebit": ebit,
            "depreciation": dep,
            "interest_expense": int_exp,
            "tax_provision": tax,
            "net_income": ni,
            "eps_diluted": eps,
            "operating_cash_flow": ocf,
            "ocf": ocf,
            "capex": capex,
            "fcf": fcf,
            "dividends_paid": div_paid,
            "buybacks": buybacks,
            "equity_returns_total": ((div_paid or 0.0) + (buybacks or 0.0)) if (div_paid or buybacks) else None,
            "debt_repaid": debt_repaid,
            "debt_issued": debt_iss,
            "cash": cash,
            "total_debt": tot_debt,
            "net_debt": net_debt,
            "equity": eq,
            "shares": sh,
        })
    return out


def _ratio_pts_to_bars(pts: List[Tuple[str, float]]) -> List[Dict[str, Any]]:
    return [{"date": d, "open": v, "high": v, "low": v, "close": v, "volume": 0.0} for d, v in pts if v is not None and v > 0]


def _summarize_tabula_patterns(
    series_label: str,
    bar_list: List[Dict[str, Any]],
    spot_val: Optional[float],
    unit: str = "$",
    bench_scenarios: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Run Tabula Mercatuum classical pattern + Tri-Peak fractal detectors and compute
    thesis-grouped, color-coded pattern geometry & measured arithmetic/geometric projections."""
    if len(bar_list) < 35 or not spot_val or spot_val <= 0:
        return {"series": series_label, "patterns": [], "pat_result": None, "tp_result": None}
    pat_res = pattern_charts.detect_patterns(bar_list, window=min(120, len(bar_list)))
    tp_res = tri_peak_fractals.detect_tri_peaks(bar_list, window=min(180, len(bar_list)), span=3) if len(bar_list) >= 40 else None

    def _fmt_v(v: Optional[float]) -> str:
        if v is None:
            return "—"
        if unit == "$":
            return fmt_money(v)
        return f"{v:.5f}{unit}" if abs(v) < 0.05 else f"{v:.4f}{unit}"

    def _bench_implied(rv: Optional[float]) -> str:
        if not bench_scenarios or rv is None:
            return ""
        b_lo = bench_scenarios.get("below")
        b_near = bench_scenarios.get("nearest")
        b_hi = bench_scenarios.get("above")
        parts = []
        if b_lo: parts.append(f"{fmt_money(rv * b_lo)} @ ${b_lo:,.0f}")
        if b_near: parts.append(f"{fmt_money(rv * b_near)} @ ${b_near:,.0f}")
        if b_hi: parts.append(f"{fmt_money(rv * b_hi)} @ ${b_hi:,.0f}")
        return " (" + " · ".join(parts) + ")" if parts else ""

    def _r(v: Optional[float]) -> Optional[float]:
        if v is None or not math.isfinite(v):
            return None
        return round(float(v), 5 if unit != "$" else 4)

    items: List[Dict[str, Any]] = []
    p_bars = pat_res.get("bars") or []
    p_n = len(p_bars)

    for p in (pat_res.get("patterns") or []):
        pid = p.get("id")
        pname = p.get("pattern") or "Structure"
        uid = f"p-{len(items)}"
        if pid in ("reg-channel", "reg-envelope"):
            ups = p.get("upper") or []
            los = p.get("lower") or []
            mids = p.get("mid") or []
            up_first, up_last = (ups[0], ups[-1]) if ups else (None, None)
            lo_first, lo_last = (los[0], los[-1]) if los else (None, None)
            mid_first, mid_last = (mids[0], mids[-1]) if mids else (None, None)
            r2 = p.get("r2")
            is_asc = "Ascending" in pname
            is_desc = "Descending" in pname
            group = "bull_breakout" if is_asc else ("bear_breakdown" if is_desc else "range_envelope")
            bias = "Bullish" if is_asc else ("Bearish" if is_desc else "Range-Bound")
            rel = (
                f"120-bar linear regression structure (R²={r2:.2f}); upper rail marks swing resistance and lower rail defines structural trend support."
                if r2 is not None else "120-bar regression trend envelope."
            )
            tgt_val = lo_last if is_desc else up_last
            inv_val = up_last if is_desc else lo_last
            proj_txt = (
                f"{'Lower rail' if is_desc else 'Upper rail'} {_fmt_v(tgt_val)} ({((tgt_val/spot_val)-1)*100:+.1f}%){_bench_implied(tgt_val)}; Mid {_fmt_v(mid_last)}"
                if tgt_val else "—"
            )
            geom = {}
            if p_n >= 2 and up_first and up_last and lo_first and lo_last:
                d0, d1 = str(p_bars[0]["date"])[:10], str(p_bars[-1]["date"])[:10]
                geom = {
                    "upper": [[d0, _r(up_first)], [d1, _r(up_last)]],
                    "mid": [[d0, _r(mid_first)], [d1, _r(mid_last)]] if (mid_first and mid_last) else [],
                    "lower": [[d0, _r(lo_first)], [d1, _r(lo_last)]],
                }
            items.append({
                "id": uid,
                "kind": pid,
                "group": group,
                "pattern": pname,
                "name": pname,
                "bias": bias,
                "relevance": rel,
                "trigger": f"Midline {_fmt_v(mid_last)}",
                "trigger_label": f"Midline {_fmt_v(mid_last)}",
                "trigger_price": _r(mid_last),
                "projection": proj_txt,
                "projection_num": _r(tgt_val),
                "target_arith": _r(tgt_val),
                "target_geom": _r(tgt_val),
                "invalidation": f"{'Upper rail' if is_desc else 'Lower rail'} {_fmt_v(inv_val)}{_bench_implied(inv_val)}",
                "invalidation_label": f"{'Upper rail' if is_desc else 'Lower rail'} {_fmt_v(inv_val)}",
                "invalidation_price": _r(inv_val),
                "implied_note": _bench_implied(tgt_val).strip(" ()"),
                "geometry": geom,
            })
        elif pid == "double-bottom":
            neck = p.get("neckline")
            trough = min(p["p1"]["price"], p["p2"]["price"])
            target = round(neck + max(0.0, neck - trough), 5) if neck else None
            geom_tgt = round(neck * (neck / trough), 5) if (neck and trough and trough > 0) else target
            span_b = abs(int(p["p2"].get("idx", 0)) - int(p["p1"].get("idx", 0)))
            items.append({
                "id": uid,
                "kind": "double-bottom",
                "group": "bull_breakout",
                "pattern": "Double Bottom (W-Reversal)",
                "name": "Double Bottom (W-Reversal)",
                "bias": "Bullish",
                "relevance": f"Twin swing troughs ({p['p1']['date']} & {p['p2']['date']}) absorb supply; decisive close above neckline confirms measured upside reversal.",
                "trigger": f"Neckline {_fmt_v(neck)}",
                "trigger_label": f"Neckline {_fmt_v(neck)}",
                "trigger_price": _r(neck),
                "projection": f"{_fmt_v(target)} ({((target/spot_val)-1)*100:+.1f}%) · Geom {_fmt_v(geom_tgt)}{_bench_implied(target)}" if target else "—",
                "projection_num": _r(target),
                "target_arith": _r(target),
                "target_geom": _r(geom_tgt),
                "invalidation": f"Trough floor {_fmt_v(trough)}",
                "invalidation_label": f"Trough floor {_fmt_v(trough)}",
                "invalidation_price": _r(trough),
                "implied_note": _bench_implied(target).strip(" ()"),
                "geometry": {
                    "pivots": [
                        [str(p["p1"]["date"])[:10], _r(p["p1"]["price"]), "L1"],
                        [str(p["p2"]["date"])[:10], _r(p["p2"]["price"]), "L2"],
                    ],
                    "neckline": _r(neck),
                    "neck_start": str(p["p1"]["date"])[:10],
                    "bar_span": span_b,
                },
            })
        elif pid == "double-top":
            neck = p.get("neckline")
            peak = max(p["p1"]["price"], p["p2"]["price"])
            target = round(max(0.0, neck - max(0.0, peak - neck)), 5) if neck else None
            geom_tgt = round(neck * (neck / peak), 5) if (neck and peak and peak > 0) else target
            span_b = abs(int(p["p2"].get("idx", 0)) - int(p["p1"].get("idx", 0)))
            items.append({
                "id": uid,
                "kind": "double-top",
                "group": "bear_breakdown",
                "pattern": "Double Top (M-Distribution)",
                "name": "Double Top (M-Distribution)",
                "bias": "Bearish",
                "relevance": f"Failed retest across twin swing highs ({p['p1']['date']} & {p['p2']['date']}); break below neckline activates downside measured move.",
                "trigger": f"Neckline {_fmt_v(neck)}",
                "trigger_label": f"Neckline {_fmt_v(neck)}",
                "trigger_price": _r(neck),
                "projection": f"{_fmt_v(target)} ({((target/spot_val)-1)*100:+.1f}%) · Geom {_fmt_v(geom_tgt)}{_bench_implied(target)}" if target else "—",
                "projection_num": _r(target),
                "target_arith": _r(target),
                "target_geom": _r(geom_tgt),
                "invalidation": f"Peak cap {_fmt_v(peak)}",
                "invalidation_label": f"Peak cap {_fmt_v(peak)}",
                "invalidation_price": _r(peak),
                "implied_note": _bench_implied(target).strip(" ()"),
                "geometry": {
                    "pivots": [
                        [str(p["p1"]["date"])[:10], _r(p["p1"]["price"]), "H1"],
                        [str(p["p2"]["date"])[:10], _r(p["p2"]["price"]), "H2"],
                    ],
                    "neckline": _r(neck),
                    "neck_start": str(p["p1"]["date"])[:10],
                    "bar_span": span_b,
                },
            })
        elif pid == "triangle-wedge":
            ul = p.get("upper_line") or {}
            ll = p.get("lower_line") or {}
            u_end = ul.get("y2")
            l_end = ll.get("y2")
            u_start = ul.get("y1")
            l_start = ll.get("y1")
            span_h = abs(u_start - l_start) if (u_start is not None and l_start is not None) else 0.0
            up_t = round(u_end + span_h, 5) if u_end else None
            dn_t = round(max(0.0, l_end - span_h), 5) if l_end else None
            up_geom = round(u_end * (u_start / l_start), 5) if (u_end and u_start and l_start and l_start > 0 and u_start >= l_start) else up_t
            dn_geom = round(l_end * (l_start / u_start), 5) if (l_end and u_start and l_start and u_start > 0 and u_start >= l_start) else dn_t
            is_bull_w = ("Ascending" in pname or "Falling Wedge" in pname)
            is_bear_w = ("Descending" in pname or "Rising Wedge" in pname)
            group = "bull_breakout" if is_bull_w else ("bear_breakdown" if is_bear_w else "compression_coil")
            bias = "Bullish Breakout Bias" if is_bull_w else ("Bearish Breakdown Bias" if is_bear_w else "Compression Squeeze")
            prim_t = dn_t if is_bear_w else up_t
            prim_g = dn_geom if is_bear_w else up_geom
            geom = {}
            if p_n >= 2 and ul and ll:
                ux1 = max(0, min(p_n - 1, int(ul.get("x1", 0))))
                ux2 = max(0, min(p_n - 1, int(ul.get("x2", p_n - 1))))
                lx1 = max(0, min(p_n - 1, int(ll.get("x1", 0))))
                lx2 = max(0, min(p_n - 1, int(ll.get("x2", p_n - 1))))
                geom = {
                    "upper": [[str(p_bars[ux1]["date"])[:10], _r(u_start)], [str(p_bars[ux2]["date"])[:10], _r(u_end)]],
                    "lower": [[str(p_bars[lx1]["date"])[:10], _r(l_start)], [str(p_bars[lx2]["date"])[:10], _r(l_end)]],
                }
            items.append({
                "id": uid,
                "kind": "triangle-wedge",
                "group": group,
                "pattern": pname,
                "name": pname,
                "bias": bias,
                "relevance": "Converging multi-swing volatility compression; breakout through upper or lower rail typically projects the opening pattern height.",
                "trigger": f"Upper {_fmt_v(u_end)} / Lower {_fmt_v(l_end)}",
                "trigger_label": f"Upper {_fmt_v(u_end)} / Lower {_fmt_v(l_end)}",
                "trigger_price": _r(l_end if is_bear_w else u_end),
                "projection": f"Breakout {_fmt_v(up_t)}{_bench_implied(up_t)} | Breakdown {_fmt_v(dn_t)}" if up_t else "—",
                "projection_num": _r(prim_t),
                "target_arith": _r(prim_t),
                "target_geom": _r(prim_g),
                "target_down_arith": _r(dn_t),
                "target_down_geom": _r(dn_geom),
                "invalidation": f"{'Upper rail' if is_bear_w else 'Lower rail'} {_fmt_v(u_end if is_bear_w else l_end)}",
                "invalidation_label": f"{'Upper rail' if is_bear_w else 'Lower rail'} {_fmt_v(u_end if is_bear_w else l_end)}",
                "invalidation_price": _r(u_end if is_bear_w else l_end),
                "implied_note": _bench_implied(prim_t).strip(" ()"),
                "geometry": geom,
            })

    if tp_res:
        tb = tp_res.get("latest_bottom")
        if tb:
            uid = f"p-{len(items)}"
            tgt = tb.get("measured_upside_target")
            neck = tb.get("neckline")
            tr = tb.get("trough_extreme")
            geom_tgt = round(neck * (neck / tr), 5) if (neck and tr and tr > 0) else tgt
            troughs = tb.get("troughs") or []
            peaks_i = tb.get("peaks") or []
            items.append({
                "id": uid,
                "kind": "tri-peak-bottom",
                "group": "bull_breakout",
                "pattern": f"Tri-Peak Base: {tb['subtype']}",
                "name": f"Tri-Peak Base ({tb['subtype'].split('(')[0].strip()})",
                "bias": "Bullish Accumulation",
                "relevance": f"Three-trough fractal base ({tb['breakout_state'].replace('_', ' ')}); clearing the neckline projects base depth above resistance.",
                "trigger": f"Neckline {_fmt_v(neck)}",
                "trigger_label": f"Neckline {_fmt_v(neck)}",
                "trigger_price": _r(neck),
                "projection": f"{_fmt_v(tgt)} ({((tgt/spot_val)-1)*100:+.1f}%) · Geom {_fmt_v(geom_tgt)}{_bench_implied(tgt)}" if tgt else "—",
                "projection_num": _r(tgt),
                "target_arith": _r(tgt),
                "target_geom": _r(geom_tgt),
                "invalidation": f"Base extreme {_fmt_v(tr)}",
                "invalidation_label": f"Base extreme {_fmt_v(tr)}",
                "invalidation_price": _r(tr),
                "implied_note": _bench_implied(tgt).strip(" ()"),
                "geometry": {
                    "pivots": [[str(pt["date"])[:10], _r(pt["price"]), f"B{k}"] for k, pt in enumerate(troughs, 1)],
                    "inter_pivots": [[str(pt["date"])[:10], _r(pt["price"]), f"H{k}"] for k, pt in enumerate(peaks_i, 1)],
                    "neckline": _r(neck),
                    "neck_start": str(troughs[0]["date"])[:10] if troughs else "",
                },
            })
        tt = tp_res.get("latest_top")
        if tt:
            uid = f"p-{len(items)}"
            tgt = tt.get("measured_downside_target")
            neck = tt.get("neckline")
            pk = tt.get("peak_extreme")
            geom_tgt = round(neck * (neck / pk), 5) if (neck and pk and pk > 0) else tgt
            peaks_t = tt.get("peaks") or []
            troughs_i = tt.get("troughs") or []
            items.append({
                "id": uid,
                "kind": "tri-peak-top",
                "group": "bear_breakdown",
                "pattern": f"Tri-Peak Top: {tt['subtype']}",
                "name": f"Tri-Peak Top ({tt['subtype'].split('(')[0].strip()})",
                "bias": "Bearish Exhaustion",
                "relevance": f"Three-peak exhaustion structure ({tt['breakout_state'].replace('_', ' ')}); breakdown below neckline projects peak height downward.",
                "trigger": f"Neckline {_fmt_v(neck)}",
                "trigger_label": f"Neckline {_fmt_v(neck)}",
                "trigger_price": _r(neck),
                "projection": f"{_fmt_v(tgt)} ({((tgt/spot_val)-1)*100:+.1f}%) · Geom {_fmt_v(geom_tgt)}{_bench_implied(tgt)}" if tgt else "—",
                "projection_num": _r(tgt),
                "target_arith": _r(tgt),
                "target_geom": _r(geom_tgt),
                "invalidation": f"Peak cap {_fmt_v(pk)}",
                "invalidation_label": f"Peak cap {_fmt_v(pk)}",
                "invalidation_price": _r(pk),
                "implied_note": _bench_implied(tgt).strip(" ()"),
                "geometry": {
                    "pivots": [[str(pt["date"])[:10], _r(pt["price"]), f"P{k}"] for k, pt in enumerate(peaks_t, 1)],
                    "inter_pivots": [[str(pt["date"])[:10], _r(pt["price"]), f"L{k}"] for k, pt in enumerate(troughs_i, 1)],
                    "neckline": _r(neck),
                    "neck_start": str(peaks_t[0]["date"])[:10] if peaks_t else "",
                },
            })

    return {
        "series": series_label,
        "patterns": items,
        "pat_result": pat_res,
        "tp_result": tp_res,
    }


def _render_tabula_pattern_card(
    pack: Dict[str, Any],
    tabula_slug: str,
    tabula_suffix: str = "-weekly",
    tabula_btn_label: str = "Open Live in Tabula Mercatuum ↗",
    chart_id: str = "",
) -> str:
    items = pack.get("patterns") or []
    if not items:
        return ""
    thesis_order = [
        ("bull_breakout", "Bullish Upside / Breakout Projection Thesis"),
        ("bear_breakdown", "Bearish Downside / Distribution Projection Thesis"),
        ("compression_coil", "Compression / Bidirectional Breakout Thesis"),
        ("range_envelope", "Range / Mean-Reversion Band Thesis"),
    ]
    trs = []
    for gk, glabel in thesis_order:
        grp_items = [it for it in items if it.get("group") == gk]
        if not grp_items:
            continue
        trs.append(f'<tr class="thesis-grp-row g-{gk}"><td colspan="5">● {esc(glabel)} ({len(grp_items)})</td></tr>')
        for it in grp_items:
            b = str(it.get("bias") or "")
            cls = "badge-ok" if gk == "bull_breakout" else ("badge-warn" if gk == "bear_breakdown" else "badge-info")
            focus_btn = (
                f'<br><button type="button" class="bm-focus-btn" data-chart-id="{esc(chart_id)}" data-pat-id="{esc(it["id"])}">Focus on Chart ⌖</button>'
                if chart_id and it.get("id") else ""
            )
            trs.append(
                f'<tr>'
                f'<td><strong>{esc(it["pattern"])}</strong><br><span class="{cls}">{esc(b)}</span>{focus_btn}</td>'
                f'<td>{esc(it["relevance"])}</td>'
                f'<td class="num">{esc(it["trigger"])}</td>'
                f'<td class="num"><strong>{esc(it["projection"])}</strong></td>'
                f'<td class="num">{esc(it["invalidation"])}</td>'
                f'</tr>'
            )
    tab_href = f"../../../tabula/#{tabula_slug}{tabula_suffix}"
    return (
        f'<div class="pattern-card">'
        f'<div class="pattern-card-head"><span>Tabula Mercatuum Detected Patterns — Grouped by Price Projection Thesis ({esc(pack["series"])})</span>'
        f'<a class="btn" href="{esc(tab_href)}" target="_blank" rel="noopener">{esc(tabula_btn_label)}</a></div>'
        f'<div class="bm-table-wrap"><table class="tbl-patterns"><thead><tr>'
        f'<th>Detected Pattern</th><th>Analytical Relevance</th><th class="num">Key Trigger / Rail</th><th class="num">Measured Projection (Arith · Geom)</th><th class="num">Invalidation</th>'
        f'</tr></thead><tbody>{"".join(trs)}</tbody></table></div></div>'
    )


def _build_interactive_chart_cfg(
    chart_id: str,
    title: str,
    bar_list: List[Dict[str, Any]],
    unit: str = "$",
    is_ratio: bool = False,
    pat_pack: Optional[Dict[str, Any]] = None,
    levels: Optional[List[Tuple[str, float]]] = None,
    default_tf: str = "d",
    default_scale: str = "lin",
    default_range: str = "1Y",
    default_ind: Optional[Dict[str, bool]] = None,
    tabula_href: str = "",
    max_bars: int = 1260,
) -> Optional[Dict[str, Any]]:
    if not bar_list or len(bar_list) < 15:
        return None
    dec = 4 if unit == "$" else 5
    tail = bar_list[-max_bars:] if len(bar_list) > max_bars else bar_list
    compact_bars = [
        [
            str(b["date"])[:10],
            round(float(b["open"]), dec),
            round(float(b["high"]), dec),
            round(float(b["low"]), dec),
            round(float(b["close"]), dec),
        ]
        for b in tail
        if b.get("close") and b.get("open") and b.get("high") and b.get("low")
    ]
    if len(compact_bars) < 15:
        return None
    pats_clean = []
    for it in ((pat_pack or {}).get("patterns") or []):
        pats_clean.append({
            "id": it.get("id"),
            "kind": it.get("kind"),
            "group": it.get("group") or "range_envelope",
            "name": it.get("name") or it.get("pattern"),
            "bias": it.get("bias") or "",
            "relevance": it.get("relevance") or "",
            "trigger_label": it.get("trigger_label") or it.get("trigger") or "",
            "trigger_price": it.get("trigger_price"),
            "target_arith": it.get("target_arith"),
            "target_geom": it.get("target_geom"),
            "target_down_arith": it.get("target_down_arith"),
            "target_down_geom": it.get("target_down_geom"),
            "invalidation_label": it.get("invalidation_label") or it.get("invalidation") or "",
            "invalidation_price": it.get("invalidation_price"),
            "implied_note": it.get("implied_note") or "",
            "geometry": it.get("geometry") or {},
        })
    lvls_clean = [
        {"label": str(lbl), "price": round(float(val), dec)}
        for lbl, val in (levels or [])
        if val is not None and math.isfinite(float(val)) and float(val) > 0
    ]
    return {
        "id": chart_id,
        "title": title,
        "unit": unit,
        "is_ratio": is_ratio,
        "default_tf": default_tf,
        "default_scale": default_scale,
        "default_range": default_range,
        "default_indicators": default_ind or {"ichi": False, "ma": True, "rsi": False, "macd": False},
        "tabula_href": tabula_href,
        "bars": compact_bars,
        "levels": lvls_clean,
        "patterns": pats_clean,
    }


def _wrap_interactive_chart(chart_id: str, static_svg_html: str, enabled: bool) -> str:
    if not static_svg_html or not enabled:
        return static_svg_html
    return f'<div class="bm-ic-host" data-chart-id="{esc(chart_id)}"><div class="bm-ic-static">{static_svg_html}</div></div>'


def _dynamic_price_scenarios(spot: Optional[float], near_step: float, bracket_step: float) -> Optional[Dict[str, float]]:
    """Compute exact dynamic scenario anchors: nearest bracket below, nearest round, nearest bracket above."""
    if spot is None or spot <= 0:
        return None
    below = math.floor((spot - 1e-6) / bracket_step) * bracket_step
    if below <= 0:
        below = max(near_step, round(spot * 0.85 / near_step) * near_step)
    nearest = round(spot / near_step) * near_step
    above = math.ceil((spot + 1e-6) / bracket_step) * bracket_step
    return {
        "spot": round(spot, 2),
        "below": round(below, 2),
        "nearest": round(nearest, 2),
        "above": round(above, 2),
    }


def _auto_benchmark_steps(spot: float) -> Tuple[float, float]:
    """Choose clean (nearest_step, bracket_step) for ETF or peer benchmark prices."""
    if spot >= 1000:
        return (100.0, 500.0)
    if spot >= 200:
        return (10.0, 50.0)
    if spot >= 50:
        return (5.0, 20.0)
    if spot >= 15:
        return (1.0, 5.0)
    return (0.5, 2.0)


def _build_ratio_scenario_dict(
    bench_name: str,
    spot_bench: Optional[float],
    cur_ratio: Optional[float],
    stats: Dict[str, Any],
    near_step: Optional[float] = None,
    bracket_step: Optional[float] = None,
) -> Optional[Dict[str, Any]]:
    if not spot_bench or not cur_ratio or not stats or stats.get("ratio_med") is None:
        return None
    if near_step is None or bracket_step is None:
        near_step, bracket_step = _auto_benchmark_steps(spot_bench)
    sc = _dynamic_price_scenarios(spot_bench, near_step, bracket_step)
    if not sc:
        return None
    cols = [
        {"label": f"Below ({bracket_step:g}-step)", "bench_price": sc["below"]},
        {"label": f"Nearest ({near_step:g}-step)", "bench_price": sc["nearest"]},
        {"label": "Spot", "bench_price": sc["spot"]},
        {"label": f"Above ({bracket_step:g}-step)", "bench_price": sc["above"]},
    ]
    anchors = [
        ("1Y Ratio Floor (Support)", stats.get("ratio_min")),
        ("1Y Ratio Median (Fair Anchor)", stats.get("ratio_med")),
        ("Current Spot Ratio", cur_ratio),
        ("1Y Ratio High (Breakout Trigger)", stats.get("ratio_max")),
    ]
    rows = []
    for lbl, rv in anchors:
        if rv is None:
            continue
        rows.append({
            "boundary": lbl,
            "ratio": round(rv, 5),
            "implied": {c["label"]: round(rv * c["bench_price"], 2) for c in cols},
            "implied_by_price": {f"${c['bench_price']:,.2f}".rstrip("0").rstrip("."): round(rv * c["bench_price"], 2) for c in cols},
        })
    return {
        "benchmark": bench_name,
        "spot_benchmark": sc["spot"],
        "scenarios": sc,
        "columns": cols,
        "rows": rows,
    }


def render_sa_essay_markdown(raw_md: str, chart_slots: Optional[Dict[str, str]] = None) -> str:
    """Convert structured Seeking Alpha essay markdown (from multi-model pipeline) to Mensura HTML."""
    lines = raw_md.replace("\r\n", "\n").splitlines()
    slots = chart_slots or {}
    out: List[str] = []
    in_ul = False
    in_ol = False
    lead_used = False
    para_buf: List[str] = []

    def flush_para() -> None:
        nonlocal lead_used
        if not para_buf:
            return
        text = " ".join(x.strip() for x in para_buf).strip()
        para_buf.clear()
        if not text:
            return
        # Standalone italic line right after headline = standfirst deck
        if not lead_used and len(text) > 10 and text.startswith("*") and text.endswith("*") and not text.startswith("**"):
            out.append(f'<p class="sa-deck">{_md_inline(text[1:-1].strip())}</p>')
            return
        if not lead_used:
            lead_used = True
            out.append(f'<p class="lead">{_md_inline(text)}</p>')
        else:
            out.append(f'<p>{_md_inline(text)}</p>')

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    for raw in lines:
        s = raw.strip()
        if not s:
            flush_para()
            close_lists()
            continue
        m_slot = re.match(r"^\{\{CHART:([A-Z0-9_]+)\}\}$", s)
        if m_slot:
            flush_para()
            close_lists()
            slot_html = slots.get(m_slot.group(1), "")
            if slot_html:
                out.append(f'<div class="sa-figure">{slot_html}</div>')
            continue
        if s.startswith("### "):
            flush_para()
            close_lists()
            out.append(f'<h4>{_md_inline(s[4:].strip())}</h4>')
        elif s.startswith("## "):
            flush_para()
            close_lists()
            out.append(f'<h3>{_md_inline(s[3:].strip())}</h3>')
        elif s.startswith("# "):
            flush_para()
            close_lists()
            out.append(f'<div class="sa-headline">{_md_inline(s[2:].strip())}</div>')
        elif s.startswith("> "):
            flush_para()
            close_lists()
            out.append(f'<div class="exemplum">{_md_inline(s[2:].strip())}</div>')
        elif re.match(r"^[-*•]\s+", s):
            flush_para()
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append('<ul class="clean">')
                in_ul = True
            item = re.sub(r"^[-*•]\s+", "", s)
            out.append(f"<li>{_md_inline(item)}</li>")
        elif re.match(r"^\d+\.\s+", s):
            flush_para()
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append('<ol class="items">')
                in_ol = True
            item = re.sub(r"^\d+\.\s+", "", s)
            out.append(f"<li>{_md_inline(item)}</li>")
        else:
            close_lists()
            para_buf.append(s)

    flush_para()
    close_lists()
    return "\n".join(out)


ESSAY_TOPICS = (("financials", re.compile(r"^financ", re.I)),
                ("technicals", re.compile(r"^technical", re.I)),
                ("outlook", re.compile(r"^conclusion|^outlook", re.I)))


def split_sa_essay(raw_md: str) -> Dict[str, str]:
    """Split the essay markdown by topic so each part can sit in the brief section it belongs to.

    Returns markdown for: head (headline and standfirst), thesis (a closing "The thesis ..." paragraph
    of the company section), corporate (the company section without its heading), financials,
    technicals, outlook, and other (any section that matches none, kept in the summary). Section
    headings are dropped: the brief's own headings take their place.
    """
    parts: Dict[str, List[str]] = {k: [] for k in ("head", "thesis", "corporate", "financials", "technicals", "outlook", "other")}
    cur = "head"
    for line in raw_md.replace("\r\n", "\n").splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m and not line.startswith("###"):
            title = m.group(1)
            cur = next((k for k, rx in ESSAY_TOPICS if rx.search(title)), None) or (
                "corporate" if not any(parts["corporate"]) else "other")
            if cur == "other":
                parts["other"].append(line)
            continue
        parts[cur].append(line)
    corp = "\n".join(parts["corporate"]).strip()
    paras = [x for x in re.split(r"\n\s*\n", corp) if x.strip()]
    if paras and re.match(r"^\s*(The|Our)\s+thesis\b", paras[-1], re.I):
        parts["thesis"] = [paras.pop()]
        corp = "\n\n".join(paras)
    out = {k: "\n".join(v).strip() for k, v in parts.items()}
    out["corporate"] = corp
    return out


def load_bars_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    out: List[Dict[str, Any]] = []
    try:
        with path.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                d = (row.get("date") or row.get("Date") or "").strip()[:10]
                c = num(row.get("close") or row.get("Close"))
                if not d or c is None:
                    continue
                out.append({
                    "date": d,
                    "open": num(row.get("open") or row.get("Open")) or c,
                    "high": num(row.get("high") or row.get("High")) or c,
                    "low": num(row.get("low") or row.get("Low")) or c,
                    "close": c,
                    "volume": num(row.get("volume") or row.get("Volume")) or 0.0,
                })
    except Exception:
        return []
    out.sort(key=lambda r: r["date"])
    return out


def load_memoria_mentions(tk: str, company_name: str) -> List[Dict[str, Any]]:
    breve_dir = Path.home() / "breve-matutinum" / "data"
    if not breve_dir.exists():
        return []
    hits: List[Dict[str, Any]] = []
    files = sorted(breve_dir.glob("20*.json"), reverse=True)[:14]
    tk_u = tk.upper()
    name_tok = (company_name.split()[0].lower() if company_name else "")
    for fp in files:
        doc = load_json_safe(fp, {})
        if not isinstance(doc, dict):
            continue
        for item in doc.get("raw_items") or []:
            if not isinstance(item, dict):
                continue
            blob = f"{item.get('subj', '')} {item.get('text', '')}"
            tks = [str(x).upper() for x in (item.get("tickers") or [])]
            if tk_u in tks or (len(name_tok) >= 5 and name_tok in blob.lower()):
                hits.append({
                    "date": item.get("date") or fp.stem,
                    "src": item.get("src") or item.get("from") or "Memoria",
                    "subj": item.get("subj") or "(no subject)",
                    "text": str(item.get("text") or "")[:360],
                })
        if len(hits) >= 8:
            break
    return hits


def compute_returns(bars: List[Dict[str, Any]], cpi_map: Dict[str, float]) -> Dict[str, Optional[float]]:
    if not bars:
        return {}
    last_c = bars[-1]["close"]
    last_d = bars[-1]["date"]
    out: Dict[str, Optional[float]] = {"close": last_c, "date": last_d}

    def back(days: int) -> Optional[float]:
        if len(bars) <= days:
            return None
        base = bars[-1 - days]["close"]
        return ((last_c / base) - 1.0) * 100.0 if base else None

    out["1d"] = back(1)
    out["1w"] = back(5)
    out["1m"] = back(21)
    out["3m"] = back(63)
    out["6m"] = back(126)
    out["1y"] = back(252)
    out["5y"] = back(min(len(bars) - 1, 1260)) if len(bars) > 500 else None

    yr = last_d[:4]
    ytd_bars = [b for b in bars if b["date"].startswith(yr)]
    if ytd_bars and ytd_bars[0]["close"]:
        out["ytd"] = ((last_c / ytd_bars[0]["close"]) - 1.0) * 100.0

    yr_slice = bars[-252:]
    out["hi52"] = max(b["high"] for b in yr_slice)
    out["lo52"] = min(b["low"] for b in yr_slice)
    out["hi52_date"] = max(yr_slice, key=lambda b: b["high"])["date"]
    out["lo52_date"] = min(yr_slice, key=lambda b: b["low"])["date"]

    if cpi_map:
        cpi_dates = sorted(cpi_map.keys())
        cur_cpi = cpi_map.get(last_d[:7]) or (cpi_map[cpi_dates[-1]] if cpi_dates else None)
        if cur_cpi and len(bars) > 252:
            d1y = bars[-253]["date"][:7]
            c1y = cpi_map.get(d1y)
            if c1y and out.get("1y") is not None:
                infl_1y = cur_cpi / c1y
                out["1y_real_cpi"] = (((1.0 + out["1y"] / 100.0) / infl_1y) - 1.0) * 100.0
    return out


def compute_pair_stats(
    stock_bars: List[Dict[str, Any]],
    bench_bars: List[Dict[str, Any]],
    window: int = 252,
) -> Dict[str, Optional[float]]:
    """Compute 1Y correlation of daily returns, stock CV vs bench CV, and ratio stats."""
    bm = {b["date"]: b["close"] for b in bench_bars if b["close"] > 0}
    aligned = [(b["date"], b["close"], bm[b["date"]]) for b in stock_bars if b["date"] in bm and b["close"] > 0][-window:]
    if len(aligned) < 25:
        return {}
    s_px = [x[1] for x in aligned]
    b_px = [x[2] for x in aligned]
    ratios = [s / b for _, s, b in aligned]
    s_ret = [(s_px[i] / s_px[i - 1] - 1.0) for i in range(1, len(s_px))]
    b_ret = [(b_px[i] / b_px[i - 1] - 1.0) for i in range(1, len(b_px))]

    corr = None
    if len(s_ret) >= 20:
        ms, mb = statistics.mean(s_ret), statistics.mean(b_ret)
        cov = sum((a - ms) * (b - mb) for a, b in zip(s_ret, b_ret))
        ds = math.sqrt(sum((a - ms) ** 2 for a in s_ret))
        db = math.sqrt(sum((b - mb) ** 2 for b in b_ret))
        if ds > 0 and db > 0:
            corr = cov / (ds * db)
    s_chg = (s_px[-1] / s_px[0] - 1.0) * 100.0
    b_chg = (b_px[-1] / b_px[0] - 1.0) * 100.0
    r_chg = (ratios[-1] / ratios[0] - 1.0) * 100.0
    return {
        "n": len(aligned),
        "start_date": aligned[0][0],
        "end_date": aligned[-1][0],
        "corr": corr,
        "stock_chg_pct": s_chg,
        "bench_chg_pct": b_chg,
        "rel_spread_pct": s_chg - b_chg,
        "ratio_now": ratios[-1],
        "ratio_med": statistics.median(ratios),
        "ratio_min": min(ratios),
        "ratio_max": max(ratios),
        "ratio_chg_pct": r_chg,
        "ratio_cv": (statistics.stdev(ratios) / statistics.mean(ratios)) if len(ratios) > 2 else None,
        "stock_cv": (statistics.stdev(s_px) / statistics.mean(s_px)) if len(s_px) > 2 else None,
        "bench_cv": (statistics.stdev(b_px) / statistics.mean(b_px)) if len(b_px) > 2 else None,
    }


# ── Main Mensura × Seeking Alpha HTML Renderer ───────────────────────────────

def render_brief_html(tk: str, macro_doc: Optional[Dict[str, Any]] = None) -> Tuple[str, Dict[str, Any]]:
    tk_u = tk.strip().upper()
    safe_tk = tk_u.replace(":", "_")
    now_et = datetime.now(ZoneInfo("America/New_York"))
    today_str = now_et.strftime("%Y-%m-%d")
    today_pretty = now_et.strftime("%-d %B %Y")
    month_pretty = now_et.strftime("%B %Y")

    # 1. Load ALL data facets
    brief_doc = load_json_safe(REPO_ROOT / "data" / "briefs" / "data" / f"{safe_tk}.json", {})
    fincept = brief_doc.get("fincept") if isinstance(brief_doc, dict) else {}
    if not isinstance(fincept, dict):
        fincept = {}

    profile = fincept.get("profile") if isinstance(fincept.get("profile"), dict) else {}
    info = fincept.get("info") if isinstance(fincept.get("info"), dict) else {}
    ratios = fincept.get("ratios") if isinstance(fincept.get("ratios"), dict) else {}
    financials = fincept.get("financials") if isinstance(fincept.get("financials"), dict) else {}
    events = fincept.get("events") if isinstance(fincept.get("events"), dict) else {}
    peers_wrap = fincept.get("peers") if isinstance(fincept.get("peers"), dict) else {}
    peers_list = ((peers_wrap.get("comparison") or {}).get("peers") or []) if isinstance(peers_wrap.get("comparison"), dict) else []
    sec_raw = fincept.get("sec_filings") if isinstance(fincept.get("sec_filings"), dict) else {}
    sec_filings = sec_raw.get("data") if isinstance(sec_raw.get("data"), list) else []
    sec_xbrl = fincept.get("sec_xbrl") if isinstance(fincept.get("sec_xbrl"), dict) else {}
    ins_raw = fincept.get("insider_trading") if isinstance(fincept.get("insider_trading"), dict) else {}
    insiders = ins_raw.get("data") if isinstance(ins_raw.get("data"), list) else []
    analytics = fincept.get("analytics") if isinstance(fincept.get("analytics"), dict) else {}
    quantstats_wrap = fincept.get("quantstats") if isinstance(fincept.get("quantstats"), dict) else {}
    fincept_ticker_news = fincept.get("news") if isinstance(fincept.get("news"), list) else []

    if macro_doc is None:
        macro_doc = load_json_safe(REPO_ROOT / "data" / "fincept" / "macro_deflators.json", {})
        if not macro_doc:
            macro_doc = get_macro_deflators(force_refresh=False)

    macro_series = macro_doc.get("series") if isinstance(macro_doc.get("series"), dict) else {}
    macro_vintage = macro_doc.get("vintage_date") or today_str
    cpi_map = (macro_series.get("CPIAUCSL") or {}).get("monthly") or {}
    m2_map = (macro_series.get("M2SL") or {}).get("monthly") or {}
    rf_info = macro_doc.get("risk_free_usd") if isinstance(macro_doc.get("risk_free_usd"), dict) else {}
    rf_pct = num(rf_info.get("rate_pct") or rf_info.get("yield_pct") or rf_info.get("rate"))
    if rf_pct is not None and rf_pct < 1.0:
        rf_pct *= 100.0
    bench_quotes = macro_doc.get("benchmarks") if isinstance(macro_doc.get("benchmarks"), dict) else {}

    summary_doc = load_json_safe(REPO_ROOT / "data" / "summary.json", {})
    series_map = (summary_doc.get("series") or {}) if isinstance(summary_doc, dict) else {}
    s_key = f"S_{safe_tk}"
    tabula_s = series_map.get(s_key) if isinstance(series_map.get(s_key), dict) else {}

    stocks_doc = load_json_safe(REPO_ROOT / "data" / "stocks.json", {})
    stock_meta = next((x for x in (stocks_doc.get("stocks") or []) if str(x.get("ticker", "")).upper() == tk_u), {})
    corp_snap_doc = load_json_safe(REPO_ROOT / "data" / "fincept" / "corporate_snapshot.json", {})
    corp_snap = (corp_snap_doc.get("stocks") or {}).get(tk_u, {}) if isinstance(corp_snap_doc, dict) else {}

    setups_doc = load_json_safe(REPO_ROOT / "data" / "setups.json", {})
    ticker_setups = [
        it for it in (setups_doc.get("items") or [])
        if isinstance(it, dict) and str(it.get("ticker") or it.get("key") or "").upper().replace("S_", "") == safe_tk
    ]

    fincept_global_news = (load_json_safe(REPO_ROOT / "data" / "news" / "fincept_news.json", {}).get("items") or [])
    feed_news = load_json_safe(REPO_ROOT / "data" / "news" / "feed.json", [])
    developments_all = load_json_safe(REPO_ROOT / "data" / "news" / "developments.json", [])
    if not isinstance(developments_all, list):
        developments_all = []

    company_name = str(profile.get("companyName") or info.get("company_name") or stock_meta.get("name") or corp_snap.get("name") or tk_u)
    sector = str(profile.get("sector") or info.get("sector") or "Energy")
    industry = str(profile.get("industry") or info.get("industry") or "")
    exchange = str(events.get("full_exchange_name") or profile.get("exchange") or info.get("exchange") or "")
    description = str(profile.get("description") or info.get("description") or "")

    sub = classify_subsector(tk_u, industry, description)
    # the recorded deflator choice (pipeline/deflator_fit.py, checked by the recon gate) wins over the subsector default,
    # so the dossier deflates with the same series as the workbook (the summary gate checks this)
    fitted = load_json_safe(REPO_ROOT / "data" / "briefs" / "deflators" / f"{safe_tk}.json", {})
    if isinstance(fitted, dict) and fitted.get("series_id"):
        sys.path.insert(0, str(REPO_ROOT / "pipeline"))
        from deflator_fit import override_for
        macro_series = dict(macro_series)
        sub = {**sub, **override_for(tk_u, fitted, macro_series)}
    ppi_sid = sub.get("ppi_series") or "WPU0561"
    ppi_meta = macro_series.get(ppi_sid) or {}
    ppi_monthly = ppi_meta.get("monthly") or {}
    ext_ppi_monthly = (macro_series.get("WPU0561") or macro_series.get("PCU21112111") or {}).get("monthly") or {}
    q_hist_doc = load_json_safe(REPO_ROOT / "data" / "briefs" / "quarterly" / f"{safe_tk}.json", {})
    q_hist_rows = q_hist_doc.get("quarterly") if isinstance(q_hist_doc, dict) else []

    # 2. Load daily bars (Stock, Gold, Silver, WTI, Brent, NG, Sector ETF, Primary Peer)
    bars_dir = REPO_ROOT / "data" / "bars"
    bars = load_bars_csv(bars_dir / f"{s_key}.csv") or load_bars_csv(bars_dir / f"{safe_tk}.csv")
    gold_bars = load_bars_csv(bars_dir / "GOLD.csv")
    silver_bars = load_bars_csv(bars_dir / "SILVER.csv")
    wti_bars = load_bars_csv(bars_dir / "WTI.csv")
    brent_bars = load_bars_csv(bars_dir / "BRENT.csv")
    ng_bars = load_bars_csv(bars_dir / "NG.csv")
    etf_tk = sub.get("sector_etf") or "XLE"
    etf_bars = load_bars_csv(bars_dir / f"S_{etf_tk}.csv") or load_bars_csv(bars_dir / f"{etf_tk}.csv")
    if not etf_bars and etf_tk != "XLE":
        etf_bars = load_bars_csv(bars_dir / "S_XLE.csv") or load_bars_csv(bars_dir / "XLE.csv")
        if etf_bars:
            etf_tk = "XLE"
    peer_tk = sub.get("primary_peer")
    peer_bars = load_bars_csv(bars_dir / f"S_{peer_tk.replace(':', '_')}.csv") if peer_tk else []

    # Technical analysis, Ichimoku, Tri-Peak Fractals, Mercatuum Patterns
    ta_info = basic_ta.analyze_series(tk_u, s_key, bars, universe=sub["label"], name=company_name) if len(bars) >= 30 else None
    tech_snap = mc.compute_technical_snapshot(bars) if len(bars) >= 35 else {}
    tp_result = tri_peak_fractals.detect_tri_peaks(bars, window=130, span=3) if len(bars) >= 40 else None
    tp_svg = tri_peak_fractals.render_tri_peak_svg(tk_u, tp_result) if tp_result and (tp_result.get("latest_top") or tp_result.get("latest_bottom")) else ""

    pat_chart_meta = None
    pat_svg_inline = ""
    if len(bars) >= 35:
        pat_out_dir = REPO_ROOT / "data" / "briefs" / "charts"
        pat_out_dir.mkdir(parents=True, exist_ok=True)
        try:
            pat_chart_meta = pattern_charts.build_pattern_chart(tk_u, str(bars_dir), str(pat_out_dir), window=120)
            if pat_chart_meta and pat_chart_meta.get("svg_path") and Path(pat_chart_meta["svg_path"]).exists():
                pat_svg_inline = Path(pat_chart_meta["svg_path"]).read_text(encoding="utf-8")
        except Exception:
            pat_chart_meta = None

    # Price & returns
    rets = compute_returns(bars, cpi_map)
    px = num(profile.get("price")) or num(info.get("current_price")) or num(rets.get("close")) or num(tabula_s.get("close"))
    px_date = rets.get("date") or tabula_s.get("date") or today_str
    chg_1d = num(profile.get("changes"))
    if chg_1d is None:
        chg_1d = num(rets.get("1d")) if rets.get("1d") is not None else num(tabula_s.get("chg_pct"))

    # Core valuation & forensic engine (Fincept C++ parity!) + Quarterly Financials (Primary!)
    val_bundle = build_valuation_bundle(profile, info, ratios, financials, events, rf_pct, px)
    fys = val_bundle["fiscal_years"]
    q_fins = extract_quarterly_financials(financials, max_q=8)
    dcf = val_bundle["dcf"]
    ddm = val_bundle["ddm"]
    altman = val_bundle["altman"]
    piotroski = val_bundle["piotroski"]
    beneish = val_bundle["beneish"]
    graham = val_bundle["graham_number"]
    graham_vs_px = val_bundle["graham_vs_price_pct"]

    # Backfill missing quarterly EPS (e.g. Canadian TSX tickers reporting net_income without eps_diluted)
    qf_by_qk = {str(r.get("qkey") or ""): r for r in q_fins if r.get("qkey")}
    sh_fallback = num(info.get("shares_outstanding")) or (num(fys[0].get("shares")) if fys else None)
    q_hist_enriched: List[Dict[str, Any]] = []
    for qr in (q_hist_rows or []):
        row_c = dict(qr)
        if row_c.get("eps_diluted") is None:
            m_qf = qf_by_qk.get(str(row_c.get("qkey") or ""))
            if m_qf and m_qf.get("eps_diluted") is not None:
                row_c["eps_diluted"] = m_qf["eps_diluted"]
            elif row_c.get("net_income") is not None:
                sh_q = num(row_c.get("shares")) or (num(m_qf.get("shares")) if m_qf else None) or sh_fallback
                if sh_q and sh_q > 0:
                    row_c["eps_diluted"] = round(float(row_c["net_income"]) / float(sh_q), 4)
        q_hist_enriched.append(row_c)

    # Dual-deflator real financial & cash-flow audit (Q1 2018+ standalone quarterly history)
    defl_audit = compute_dual_deflator_audit(
        financials,
        sec_xbrl.get("quarterly") or [],
        ppi_monthly,
        cpi_map,
        ext_ppi_monthly,
        sub.get("key", "oil_ep"),
        quarterly_history=q_hist_enriched,
    )

    # Hard-asset & pair ratios (both close tuples and true OHLC ratio bars for Weekly Candlesticks!)
    def _build_ratio_ohlc(s_bars: List[Dict[str, Any]], b_bars: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        bm = {b["date"]: b for b in b_bars if b.get("close", 0) > 0 and b.get("open", 0) > 0 and b.get("high", 0) > 0 and b.get("low", 0) > 0}
        out_r: List[Dict[str, Any]] = []
        for s in s_bars:
            b = bm.get(s["date"])
            if not b or s.get("close", 0) <= 0 or s.get("open", 0) <= 0:
                continue
            ro = s["open"] / b["open"]
            rc = s["close"] / b["close"]
            rh = max(ro, rc, s["high"] / b["high"])
            rl = min(ro, rc, s["low"] / b["low"])
            if rl > 0 and rc > 0:
                out_r.append({"date": s["date"], "open": ro, "high": rh, "low": rl, "close": rc})
        return out_r

    gold_ratio_ohlc = _build_ratio_ohlc(bars, gold_bars)
    silver_ratio_ohlc = _build_ratio_ohlc(bars, silver_bars)
    wti_ratio_ohlc = _build_ratio_ohlc(bars, wti_bars)
    ng_ratio_ohlc = _build_ratio_ohlc(bars, ng_bars)
    etf_ratio_ohlc = _build_ratio_ohlc(bars, etf_bars)
    peer_ratio_ohlc = _build_ratio_ohlc(bars, peer_bars)

    gold_ratio_pts = [(r["date"], r["close"]) for r in gold_ratio_ohlc]
    silver_ratio_pts = [(r["date"], r["close"]) for r in silver_ratio_ohlc]
    wti_ratio_pts = [(r["date"], r["close"]) for r in wti_ratio_ohlc]
    ng_ratio_pts = [(r["date"], r["close"]) for r in ng_ratio_ohlc]
    etf_ratio_pts = [(r["date"], r["close"]) for r in etf_ratio_ohlc]
    peer_ratio_pts = [(r["date"], r["close"]) for r in peer_ratio_ohlc]

    gold_spot = num((bench_quotes.get("GC=F") or {}).get("price")) or (gold_bars[-1]["close"] if gold_bars else None)
    silver_spot = num((bench_quotes.get("SI=F") or {}).get("price")) or (silver_bars[-1]["close"] if silver_bars else None)
    wti_spot = num((bench_quotes.get("CL=F") or {}).get("price")) or (wti_bars[-1]["close"] if wti_bars else None)
    brent_spot = num((bench_quotes.get("BZ=F") or {}).get("price")) or (brent_bars[-1]["close"] if brent_bars else None)
    ng_spot = num((bench_quotes.get("NG=F") or {}).get("price")) or (ng_bars[-1]["close"] if ng_bars else None)

    px_div_gold = (px / gold_spot) if (px and gold_spot) else None
    px_div_silver = (px / silver_spot) if (px and silver_spot) else None
    px_div_wti = (px / wti_spot) if (px and wti_spot) else None

    # Pair statistics
    st_gold = compute_pair_stats(bars, gold_bars)
    st_wti = compute_pair_stats(bars, wti_bars)
    st_ng = compute_pair_stats(bars, ng_bars) if ng_bars else {}
    st_etf = compute_pair_stats(bars, etf_bars) if etf_bars else {}
    st_peer = compute_pair_stats(bars, peer_bars) if peer_bars else {}

    # Core ratios
    mcap = num(profile.get("marketCap")) or num(info.get("market_cap"))
    pe_ttm = num(ratios.get("peRatio")) or num(info.get("pe_ratio"))
    pe_fwd = num(ratios.get("forwardPE")) or num(info.get("forward_pe"))
    ev_ebitda = num(ratios.get("enterpriseToEbitda")) or num(info.get("enterprise_to_ebitda"))
    ev_rev = num(info.get("enterprise_to_revenue"))
    pb = num(ratios.get("priceToBook")) or num(info.get("price_to_book"))
    ps = num(ratios.get("priceToSales"))
    div_yld = num(ratios.get("dividendYield")) or num(events.get("dividend_yield_pct"))
    fcf_ps = num(ratios.get("freeCashFlowPerShare"))
    fcf_yield = (fcf_ps / px * 100.0) if (fcf_ps and px and px > 0) else ((dcf.get("fcf_base") / mcap * 100.0) if (dcf.get("fcf_base") and mcap) else None)
    roe = num(ratios.get("returnOnEquity")) or num(info.get("return_on_equity"))
    roa = num(ratios.get("returnOnAssets")) or num(info.get("return_on_assets"))
    gross_m = num(ratios.get("grossMargin")) or num(info.get("gross_margins"))
    op_m = num(ratios.get("operatingMargin")) or num(info.get("operating_margins"))
    net_m = num(ratios.get("profitMargin")) or num(info.get("profit_margins"))
    d_to_e = num(ratios.get("debtToEquity"))
    beta = num(profile.get("beta")) or num(info.get("beta"))
    next_earn = events.get("next_earnings") or corp_snap.get("next_earnings")

    # Peer medians (ex-subject)
    other_peers = [p for p in peers_list if str(p.get("symbol", "")).upper() != tk_u]

    def peer_med(field: str) -> Optional[float]:
        vs = [num(p.get(field)) for p in other_peers]
        vs = [v for v in vs if v is not None and v > 0]
        return statistics.median(vs) if vs else None

    med_pe = peer_med("pe")
    med_fpe = peer_med("forward_pe")
    med_ev = peer_med("ev_ebitda")
    med_pb = peer_med("pb")
    med_om = peer_med("operating_margin")
    med_roe = peer_med("roe")
    med_div = peer_med("dividend_yield_pct")

    # Earnings surprise history
    earn_hist = [e for e in (events.get("earnings") or []) if isinstance(e, dict) and (num(e.get("eps_actual")) is not None or num(e.get("eps_estimate")) is not None)]
    recent_earn = earn_hist[-8:]
    beats = sum(1 for e in recent_earn if (num(e.get("surprise_pct")) or 0) > 0)
    surps = [num(e.get("surprise_pct")) for e in recent_earn if num(e.get("surprise_pct")) is not None]
    avg_surp = statistics.mean(surps) if surps else None
    last_e = earn_hist[-1] if earn_hist else None

    memoria_hits = load_memoria_mentions(tk_u, company_name)

    # ══════════════════════════════════════════════════════════════════════════
    # §0. VERIFICATION & DATA-INTEGRITY AUDIT
    # ══════════════════════════════════════════════════════════════════════════
    audit_rows: List[Tuple[str, str, str]] = []
    if dcf.get("beta_flag"):
        base_ps = (dcf.get("base") or {}).get("per_share")
        norm_ps = (dcf.get("normalized_beta_dcf") or {}).get("per_share")
        audit_rows.append((
            "CAPM Beta Distortion",
            '<span class="badge-warn">FLAG</span>',
            f"Reported beta is <strong>{beta:.2f}</strong>, producing a low default cost of equity of <strong>{dcf['ke_default']*100:.2f}%</strong> (DCF {fmt_money(base_ps)}). "
            f"At a normalized energy beta of {dcf['beta_norm']:.2f} ({dcf['ke_norm']*100:.2f}% discount rate), implied value drops to <strong>{fmt_money(norm_ps)}</strong>. Treat low-beta DCF upside with caution.",
        ))
    # Check SEC XBRL vs Fincept Vendor variance
    q_audit = defl_audit.get("quarterly") or []
    var_quarters = [q for q in q_audit if q.get("rev_var_pct") is not None and abs(q["rev_var_pct"]) > 2.0]
    eps_var_quarters = [q for q in q_audit if q.get("eps_var") is not None and abs(q["eps_var"]) > 0.05]
    if sec_xbrl.get("ok"):
        if var_quarters or eps_var_quarters:
            audit_rows.append((
                "SEC XBRL vs. Vendor",
                '<span class="badge-warn">VARIANCE</span>',
                f"Cross-checked {len(q_audit)} quarters against SEC CIK {esc(sec_xbrl.get('cik'))}. Detected >2% revenue variance in {len(var_quarters)} quarter(s) and >$0.05 EPS variance in {len(eps_var_quarters)} quarter(s); table prioritizes primary SEC filings [V] where available.",
            ))
        else:
            audit_rows.append((
                "SEC XBRL vs. Vendor",
                '<span class="badge-ok">VERIFIED</span>',
                f"Primary SEC EDGAR XBRL facts (CIK {esc(sec_xbrl.get('cik'))}) reconcile cleanly with Fincept quarterly statements within tolerance.",
            ))
    else:
        audit_rows.append((
            "SEC XBRL Primary Facts",
            '<span class="badge-info">SINGLE SOURCE</span>',
            "Quarterly figures sourced from Fincept Yahoo statements [F] (foreign private issuer or XBRL tag mismatch); cross-check latest 10-Q/6-K before publication.",
        ))

    if info.get("currency") and info.get("financial_currency") and info["currency"] != info["financial_currency"]:
        audit_rows.append((
            "Reporting Currency",
            '<span class="badge-warn">FX CHECK</span>',
            f"Shares trade in <strong>{esc(info['currency'])}</strong> while statements report in <strong>{esc(info['financial_currency'])}</strong>. Verify FX conversion on multiples and per-share DCF.",
        ))
    if next_earn:
        audit_rows.append((
            "Next Earnings Date",
            '<span class="badge-info">VERIFY IR</span>',
            f"Vendor calendar lists <strong>{esc(fmt_date(next_earn))}</strong> — confirm against company IR press release before citing as firm.",
        ))
    n_analysts = num(info.get("number_of_analyst_opinions"))
    if n_analysts is not None and n_analysts <= 3:
        audit_rows.append((
            "Thin Analyst Coverage",
            '<span class="badge-warn">THIN</span>',
            f"Only <strong>{int(n_analysts)}</strong> sell-side analyst(s) in consensus; surprise % and target range can swing sharply on one estimate.",
        ))
    if pe_ttm and med_pe and pe_ttm > med_pe * 1.12:
        audit_rows.append((
            "Multiple Premium",
            '<span class="badge-info">PREMIUM</span>',
            f"Trades at {pe_ttm:.1f}x P/E ({((pe_ttm/med_pe)-1)*100:+.1f}% vs. peer median {med_pe:.1f}x)" + (f" and {ev_ebitda:.1f}x EV/EBITDA vs. {med_ev:.1f}x median." if (ev_ebitda and med_ev) else "."),
        ))
    audit_rows.append((
        "Deflator Vintage & 2020 Rule",
        '<span class="badge-ok">RECORDED</span>',
        f"Revenue deflated by <strong>{esc(ppi_sid)}</strong> ({esc(sub['ppi_name'])}); EPS/Net Income deflated by <strong>CPIAUCSL</strong> (purchasing power — never industry PPI). Vintage: <strong>{esc(macro_vintage)}</strong>. Any 2020 pandemic troughs are flagged, not smoothed.",
    ))

    audit_html = (
        '<div class="bm-table-wrap"><table class="tbl-audit">'
        '<thead><tr><th>Audit Check</th><th>Status</th><th>Finding &amp; Analytical Handling</th></tr></thead><tbody>'
        + "".join(f'<tr><td>{esc(a)}</td><td>{b}</td><td>{c}</td></tr>' for a, b, c in audit_rows)
        + '</tbody></table></div>'
    )

    # ══════════════════════════════════════════════════════════════════════════
    # §1. THE SHORT VERSION & SCORECARD
    # ══════════════════════════════════════════════════════════════════════════
    short_bullets: List[str] = []
    if px is not None:
        s1 = f"<strong>Tape &amp; Hard-Asset Anchor:</strong> {esc(tk_u)} closed at <strong>{fmt_money(px)}</strong> ({fmt_pct(chg_1d)} 1D, {fmt_pct(rets.get('ytd'))} YTD, {fmt_pct(rets.get('1y'))} 1Y nominal"
        if rets.get("1y_real_cpi") is not None:
            s1 += f" / {fmt_pct(rets['1y_real_cpi'])} real CPI"
        s1 += f") on a <strong>{fmt_big_usd(mcap)}</strong> market cap"
        if px_div_gold is not None:
            s1 += f", equal to <strong>{px_div_gold:.4f} oz gold</strong>"
        if px_div_silver is not None:
            s1 += f" and <strong>{px_div_silver:.2f} oz silver</strong>"
        short_bullets.append(s1 + ". <em>[T/F]</em>")

    # Capital allocation verdict
    if fys:
        fy0 = fys[0]
        div0 = fy0.get("dividends_paid") or 0.0
        buy0 = fy0.get("buybacks") or 0.0
        eq_ret0 = div0 + buy0
        eq_yld0 = (eq_ret0 / mcap * 100.0) if (eq_ret0 and mcap) else None
        cap_s = f"<strong>What {esc(tk_u)} Did With Capital (FY{esc(fy0['year'])}):</strong> Generated {fmt_big_usd(fy0.get('operating_cash_flow'))} OCF, spent {fmt_big_usd(fy0.get('capex'))} CapEx → <strong>{fmt_big_usd(fy0.get('fcf'))} FCF</strong>"
        if eq_ret0 > 0:
            cap_s += f"; returned <strong>{fmt_big_usd(eq_ret0)}</strong> directly to equity ({fmt_big_usd(buy0)} buybacks + {fmt_big_usd(div0)} dividends"
            if eq_yld0 is not None:
                cap_s += f", {eq_yld0:.2f}% shareholder yield"
            cap_s += ")"
        if fy0.get("debt_repaid"):
            cap_s += f" while separately retiring {fmt_big_usd(fy0['debt_repaid'])} of debt (creditor return, excluded from equity yield)"
        short_bullets.append(cap_s + ". <em>[F]</em>")

    # Dual-deflator verdict
    dstats = defl_audit.get("stats") or {}
    if dstats.get("cv_ratio") and defl_audit.get("quarterly"):
        q_last = next((q for q in reversed(defl_audit["quarterly"]) if q.get("nom_rev_rank") is not None), None)
        ds_s = f"<strong>Real vs. Nominal Fundamentals ({esc(ppi_sid)}):</strong> Deflating revenue by {esc(sub['ppi_name'])} compresses quarterly revenue volatility by <strong>{dstats['cv_ratio']:.2f}×</strong> (CV {dstats['cv_nominal']:.3f} nominal → {dstats['cv_real']:.3f} real)"
        if q_last:
            ds_s += f". Latest reconciled quarter ({esc(q_last['qkey'])}) ranks <strong>#{q_last['nom_rev_rank']} of {dstats['n_ranked']} nominal</strong> vs. <strong>#{q_last['real_rev_rank']} real</strong>"
        short_bullets.append(ds_s + ". <em>[V/F]</em>")

    # Valuation & forensic quality verdict
    v_parts = []
    if pe_ttm is not None:
        v_parts.append(f"P/E {fmt_x(pe_ttm)}" + (f" vs. {fmt_x(med_pe)} peers" if med_pe else ""))
    if ev_ebitda is not None:
        v_parts.append(f"EV/EBITDA {fmt_x(ev_ebitda)}" + (f" vs. {fmt_x(med_ev)} peers" if med_ev else ""))
    if dcf.get("ok"):
        dcf_show = (dcf.get("normalized_beta_dcf") if dcf.get("beta_flag") else dcf.get("base")) or {}
        if dcf_show.get("per_share"):
            lbl_dcf = f"Norm-β DCF {fmt_money(dcf_show['per_share'])}" if dcf.get("beta_flag") else f"Base DCF {fmt_money(dcf_show['per_share'])}"
            v_parts.append(lbl_dcf)
    if altman.get("ok"):
        v_parts.append(f"Altman Z {altman['z']:.2f} ({altman['z_zone']})")
    if piotroski.get("ok"):
        v_parts.append(f"Piotroski F {piotroski['score']}/9 ({piotroski['zone']})")
    if beneish.get("ok"):
        v_parts.append(f"Beneish M {beneish['m']:.2f}")
    if v_parts:
        short_bullets.append("<strong>Valuation &amp; Forensic Quality:</strong> " + " · ".join(v_parts) + ". <em>[F]</em>")

    # Technical & Ichimoku posture
    if tech_snap:
        t_parts = []
        if tech_snap.get("cloud_posture"):
            t_parts.append(f"Ichimoku {tech_snap['cloud_posture']}")
        if tech_snap.get("sma200") and px:
            t_parts.append(f"{((px/tech_snap['sma200'])-1)*100:+.1f}% vs. 200-DMA ({fmt_money(tech_snap['sma200'])})")
        if tech_snap.get("rsi14") is not None:
            t_parts.append(f"RSI(14) {tech_snap['rsi14']:.1f}")
        if tp_result:
            t_parts.append(f"Tri-Peak Fractals {tp_result.get('top_count', 0)}T/{tp_result.get('bottom_count', 0)}B")
        short_bullets.append("<strong>Technical Frame:</strong> " + "; ".join(t_parts) + ". <em>[T]</em>")

    # Falsification line
    fals_parts = []
    if tech_snap.get("sma200"):
        fals_parts.append(f"sustained close below 200-DMA ({fmt_money(tech_snap['sma200'])})")
    if st_gold.get("ratio_min") and gold_spot:
        fals_parts.append(f"{tk_u}/Gold breaking 1Y floor {st_gold['ratio_min']:.4f} oz (≈ {fmt_money(st_gold['ratio_min']*gold_spot)} at spot gold)")
    if fals_parts:
        short_bullets.append("<strong>Checkable Invalidation Line:</strong> Structural posture weakens on " + " or ".join(fals_parts) + ".")

    # ══════════════════════════════════════════════════════════════════════════
    # §3. COMPREHENSIVE REVENUE & CASH-FLOW ANALYTICS (3-COL SANKEYS + PROSE)
    # ══════════════════════════════════════════════════════════════════════════
    sankey_svg = ""
    cf_sankey_svg = ""
    cost_anatomy_html = ""
    cashflow_narrative_html = ""

    # Subsector-accurate operating revenue source labels (never generic placeholders)
    _REV_SOURCE_LABELS = {
        "refining": "Refined Product & Marketing Sales",
        "integrated": "Upstream Crude/Gas & Refining Sales",
        "oil_ep": "Crude Oil, Condensate & Gas Production",
        "gas_ep": "Natural Gas Production & Sales",
        "gas_ngl_ep": "Natural Gas & NGL Production Sales",
        "royalty_oil_gas": "Oil & Gas Net-Profits Royalty Proceeds",
        "royalty_gas": "Natural Gas Mineral & Royalty Proceeds",
        "contract_drilling": "Contract Rig Day-Rate & Equipment Rev.",
        "oilfield_services": "Oilfield Services & Engineered Tools",
        "chem_ofs": "Completion Brine Fluids & Water Services",
        "offshore_aviation": "Offshore Helicopter & SAR Aviation Fees",
        "crude_midstream": "Crude Terminals, Storage & Marketing",
        "gas_storage_pipe": "Gas Storage & Regulated Pipeline Fees",
        "gas_pipe_ngl": "Gas Pipeline Tariffs & NGL Liquids",
        "midstream_refining": "Gas Processing & Refining Product Sales",
        "water_midstream": "Produced-Water Gathering & Disposal Fees",
        "surface_land_water": "Permian Surface Easements & Water Royalties",
        "pipe_construction": "Pipeline & Utility Construction Contracts",
        "ethanol_biofuels": "Ethanol, Distillers Grains & Corn Oil",
        "midstream_lng": "Fee-Based Midstream & LNG Tolling",
        "tankers": "Crude Oil Tanker Voyage & Charter TCE",
    }
    primary_rev_lbl = _REV_SOURCE_LABELS.get(sub.get("key", "oil_ep"), f"{sub.get('label', 'Operating')} Revenue")

    sankey_src = next((q for q in q_fins if q.get("revenue") and q["revenue"] > 0), None)
    sankey_lbl = sankey_src["qkey"] if sankey_src else (f"FY{fys[0]['year']}" if fys else "")
    if sankey_src is None and fys:
        sankey_src = fys[0]

    rev0 = None
    branches: List[Tuple[str, float, str]] = []
    int0 = tax0 = ni0 = None
    if sankey_src:
        rev0 = sankey_src.get("revenue")
        if rev0 and rev0 > 0:
            cor0 = sankey_src.get("cost_of_revenue")
            sga0 = sankey_src.get("sga")
            rd0 = sankey_src.get("rd")
            ot0 = sankey_src.get("other_taxes")
            oop0 = sankey_src.get("other_opex")
            int0 = sankey_src.get("interest_expense")
            tax0 = sankey_src.get("tax_provision")
            ni0 = sankey_src.get("net_income")
            eq_inc0 = sankey_src.get("equity_income")
            oth_non0 = sankey_src.get("other_non_op")

            # Left inflows: where revenue & income came from
            rev_left: List[Tuple[str, float, str]] = [(primary_rev_lbl, rev0, "var(--azure)")]
            total_inflow_rev = rev0
            if eq_inc0 and eq_inc0 > 0:
                rev_left.append(("Equity Affiliate Income", eq_inc0, "var(--up)"))
                total_inflow_rev += eq_inc0
            if oth_non0 and oth_non0 > 0:
                rev_left.append(("Other / Interest Income", oth_non0, "var(--gold)"))
                total_inflow_rev += oth_non0

            branches = []
            accounted = 0.0
            if cor0 and cor0 > 0:
                branches.append(("Cost of Revenue / Feedstock", cor0, "var(--down)"))
                accounted += cor0
            if sga0 and sga0 > 0:
                branches.append(("SG&A Expense", sga0, "var(--gold)"))
                accounted += sga0
            if ot0 and ot0 > 0:
                branches.append(("Production / Excise Taxes", ot0, "var(--grey)"))
                accounted += ot0
            if rd0 and rd0 > 0:
                branches.append(("R&D / Exploration", rd0, "var(--azure)"))
                accounted += rd0
            if oop0 and oop0 > 0:
                branches.append(("Other Operating Costs", oop0, "var(--soft)"))
                accounted += oop0
            if int0 and int0 > 0:
                branches.append(("Interest Expense", int0, "var(--red)"))
                accounted += int0
            if tax0 and tax0 > 0:
                branches.append(("Income Tax Provision", tax0, "var(--azure)"))
                accounted += tax0
            if ni0 is not None and ni0 > 0:
                branches.append(("Net Income (to Equity)", ni0, "var(--up)"))
                accounted += ni0
            rem = total_inflow_rev - accounted
            if rem > total_inflow_rev * 0.015:
                branches.append(("D&A / Non-Op Residual", rem, "var(--soft)"))

            sankey_svg = mc.svg_three_col_sankey(
                f"{tk_u} · Revenue Sources & Income Waterfall ({sankey_lbl})",
                f"Total Revenue {fmt_big_usd(rev0)} · Where revenue came from & where every dollar went",
                rev_left,
                "Total Revenue",
                total_inflow_rev,
                branches,
                fmt_big_usd,
            )

    # Diagram B: Comprehensive 3-Column Cash Flow Sources-to-Uses Sankey (runs even for pre-revenue developers!)
    cf_src = next((q for q in q_fins if q.get("operating_cash_flow") is not None), None)
    cf_lbl = cf_src["qkey"] if cf_src else (f"FY{fys[0]['year']}" if fys else sankey_lbl)
    if cf_src is None and fys:
        cf_src = fys[0]
    if cf_src is not None:
        ocf_c = num(cf_src.get("operating_cash_flow"))
        ni_c = num(cf_src.get("net_income"))
        dep_c = num(cf_src.get("depreciation"))
        cap_c = abs(num(cf_src.get("capex")) or 0.0)
        div_c = abs(num(cf_src.get("dividends_paid")) or 0.0)
        buy_c = abs(num(cf_src.get("buybacks")) or 0.0)
        dr_c = abs(num(cf_src.get("debt_repaid")) or 0.0)
        di_c = abs(num(cf_src.get("debt_issued")) or 0.0)
        fcf_c = num(cf_src.get("fcf"))
        if fcf_c is None and ocf_c is not None:
            fcf_c = ocf_c - cap_c

        cf_left: List[Tuple[str, float, str]] = []
        cf_right: List[Tuple[str, float, str]] = []

        if ocf_c is not None and ocf_c > 0:
            # Decompose Operating Cash Flow into Net Income + D&A Add-Back + Working Capital/Non-Cash!
            if ni_c is not None and dep_c is not None and dep_c > 0:
                if ni_c > 0:
                    cf_left.append(("GAAP Net Income", ni_c, "var(--up)"))
                cf_left.append(("D&A / Depletion Add-Back", dep_c, "var(--azure)"))
                wc_res = ocf_c - (max(0.0, ni_c) + dep_c)
                if wc_res > ocf_c * 0.02:
                    cf_left.append(("Working Cap & Non-Cash", wc_res, "var(--gold)"))
                elif wc_res < -ocf_c * 0.02:
                    cf_right.append(("Working Cap / Loss Absorb", abs(wc_res), "var(--soft)"))
            else:
                cf_left.append(("Operating Cash Flow (OCF)", ocf_c, "var(--azure)"))
        elif ocf_c is not None and ocf_c < 0:
            cf_right.append(("Operating Cash Burn", abs(ocf_c), "var(--down)"))

        if di_c > 0:
            cf_left.append(("Debt Issued [Financing]", di_c, "var(--gold)"))
        if cap_c > 0:
            cf_right.append(("CapEx / Field & Plant", cap_c, "var(--red)"))
        if div_c > 0:
            cf_right.append(("Dividends [Equity]", div_c, "var(--up)"))
        if buy_c > 0:
            cf_right.append(("Buybacks [Equity]", buy_c, "var(--up)"))
        if dr_c > 0:
            cf_right.append(("Debt Repaid [Creditors]", dr_c, "var(--grey)"))

        sum_in = sum(v for _, v, _ in cf_left)
        sum_out = sum(v for _, v, _ in cf_right)
        if sum_in > sum_out + 1e3:
            cf_right.append(("Net Cash Added / Other", sum_in - sum_out, "var(--azure)"))
        elif sum_out > sum_in + 1e3:
            cf_left.append(("Cash Draw / Equity & Asset Funding", sum_out - sum_in, "var(--soft)"))

        pool_cf = max(sum(v for _, v, _ in cf_left), sum(v for _, v, _ in cf_right))
        if pool_cf > 0 and cf_left and cf_right:
            cf_sankey_svg = mc.svg_three_col_sankey(
                f"{tk_u} · Comprehensive Cash Flow Sources & Uses ({cf_lbl})",
                f"OCF {fmt_big_usd(ocf_c)} · CapEx {fmt_big_usd(cap_c)} · FCF {fmt_big_usd(fcf_c)} · Total Cash Pool {fmt_big_usd(pool_cf)}",
                cf_left,
                "Cash Pool",
                pool_cf,
                cf_right,
                fmt_big_usd,
            )

        # Comprehensive Written Cash-Flow Analytics Narrative (3 rich paragraphs!)
        if rev0 and rev0 > 0:
            cost_only = [(l, v) for l, v, _ in branches if "Net Income" not in l]
            dom_lbl, dom_val = max(cost_only, key=lambda x: x[1]) if cost_only else ("Operating Costs", 0.0)
            q_prev = q_fins[1] if len(q_fins) >= 2 else None
            rev_qoq = ((rev0 / q_prev["revenue"] - 1.0) * 100.0) if (q_prev and q_prev.get("revenue") and q_prev["revenue"] > 0) else None
            p1_rev = (
                f"<p><strong>Where Revenue Comes From ({esc(sankey_lbl)}):</strong> {esc(company_name)} generated <strong>{fmt_big_usd(rev0)}</strong> "
                f"in {esc(sankey_lbl)} revenue"
                + (f" ({rev_qoq:+.1f}% QoQ vs. {esc(q_prev['qkey'])})" if rev_qoq is not None else "")
                + f", primarily derived from <strong>{esc(primary_rev_lbl.lower())}</strong> within the {esc(sub['label'])} segment. "
                f"Across the income statement, <strong>{esc(dom_lbl)}</strong> represented the single largest absorption at <strong>{fmt_big_usd(dom_val)}</strong> "
                f"(<strong>{dom_val / rev0 * 100:.1f}%</strong> of revenue; structural exposure centered on {esc(sub['dominant_cost_hint'])})."
                + (f" After {fmt_big_usd(int0)} in interest and {fmt_big_usd(tax0)} in income taxes, " if (int0 or tax0) else " ")
                + (f"GAAP net income closed at <strong>{fmt_big_usd(ni0)}</strong> ({ni0 / rev0 * 100:.1f}% net margin)." if ni0 is not None else "")
                + "</p>"
            )
        else:
            p1_rev = (
                f"<p><strong>Where Revenue Comes From ({esc(cf_lbl)}):</strong> {esc(company_name)} is currently in a pre-commercial / development phase "
                f"within {esc(sub['label'])} (reporting zero commercial revenue in {esc(cf_lbl)} while funding appraisal, drilling, and infrastructure build-out ahead of first commercial sales)."
                + "</p>"
            )
        ocf_margin = (ocf_c / rev0 * 100.0) if (ocf_c is not None and rev0 and rev0 > 0) else None
        ocf_ni_conv = (ocf_c / ni_c) if (ocf_c is not None and ni_c is not None and ni_c > 0) else None
        p2_conv = (
            f"<p><strong>Earnings-to-Cash Conversion Quality ({esc(cf_lbl)}):</strong> Operating cash flow totaled <strong>{fmt_big_usd(ocf_c)}</strong>"
            + (f" (<strong>{ocf_margin:.1f}%</strong> OCF margin)" if ocf_margin is not None else "")
            + ". Bridging from accounting profit to cash generation, "
            + (f"GAAP net income of {fmt_big_usd(ni_c)} was augmented by <strong>{fmt_big_usd(dep_c)}</strong> in non-cash depreciation, depletion, and amortization (D&amp;A)" if (ni_c is not None and dep_c is not None) else "operating cash inflows reflect underlying cash receipts net of working-capital movements")
            + (f", yielding a cash-conversion ratio of <strong>{ocf_ni_conv:.2f}×</strong> net income" if ocf_ni_conv is not None else "")
            + ". "
            + (
                "Cash generation exceeded GAAP earnings, confirming high earnings quality backed by substantial non-cash DD&amp;A shields."
                if (ocf_c is not None and ni_c is not None and ocf_c > ni_c)
                else "Operating cash trailed GAAP profit in the period, warranting close attention to working-capital absorption and receivable/payable timing."
                if (ocf_c is not None and ni_c is not None)
                else ""
            )
            + "</p>"
        )
        eq_ret_c = div_c + buy_c
        capex_ratio = (cap_c / ocf_c * 100.0) if (ocf_c and ocf_c > 0) else None
        p3_alloc = (
            f"<p><strong>Cash Sources, Reinvestment &amp; Capital Allocation Discipline ({esc(cf_lbl)}):</strong> "
            f"Total period cash sources reached <strong>{fmt_big_usd(pool_cf)}</strong>"
            + (f" (operating inflows plus {fmt_big_usd(di_c)} in debt issuance)" if di_c > 0 else " (funded via operating cash and balance-sheet / financing liquidity without net new debt issuance)" if (ocf_c is None or ocf_c <= 0) else " (internally funded without net new debt issuance)")
            + f". Capital expenditures absorbed <strong>{fmt_big_usd(cap_c)}</strong>"
            + (f" ({capex_ratio:.1f}% of OCF)" if capex_ratio is not None else "")
            + f", leaving <strong>{fmt_big_usd(fcf_c)}</strong> in standalone Free Cash Flow. "
            f"Strictly separating shareholder distributions from creditor obligations, direct <strong>equity returns totaled {fmt_big_usd(eq_ret_c)}</strong> "
            f"(dividends {fmt_big_usd(div_c)} + share repurchases {fmt_big_usd(buy_c)}), while <strong>creditor debt repayments totaled {fmt_big_usd(dr_c)}</strong>. "
            + (
                f"Balance-sheet liquidity stood at {fmt_big_usd(cf_src.get('cash'))} in cash against {fmt_big_usd(cf_src.get('total_debt'))} in total debt (net debt {fmt_big_usd(cf_src.get('net_debt'))})."
                if (cf_src.get("cash") is not None or cf_src.get("total_debt") is not None)
                else ""
            )
            + "</p>"
        )
        cashflow_narrative_html = f'<div class="exemplum">{p1_rev}{p2_conv}{p3_alloc}</div>'

    # Quarterly Income Statement table (fallback to annual only if quarterly unavailable)
    fin_table_html = ""
    fin_table_is_q = bool(q_fins)
    inc_cols = q_fins[:6] if q_fins else fys[:5]
    if inc_cols:
        hdrs = "".join(f'<th class="num">{esc(y["qkey"]) if fin_table_is_q else "FY" + esc(y["year"])}</th>' for y in inc_cols)
        rows_spec = [
            ("Total Revenue", "revenue", fmt_big_usd),
            ("Cost of Revenue", "cost_of_revenue", fmt_big_usd),
            ("Gross Profit", "gross_profit", fmt_big_usd),
            ("EBITDA", "ebitda", fmt_big_usd),
            ("Operating Income (EBIT)", "ebit", fmt_big_usd),
            ("D&A (Cash Flow / Reconciled)", "depreciation", fmt_big_usd),
            ("Interest Expense", "interest_expense", fmt_big_usd),
            ("Income Tax Provision", "tax_provision", fmt_big_usd),
            ("Net Income", "net_income", fmt_big_usd),
            ("Diluted EPS ($)", "eps_diluted", fmt_money),
        ]
        b_rows = []
        for lbl, key, fn in rows_spec:
            vals = [y.get(key) for y in inc_cols]
            if not any(v is not None for v in vals):
                continue
            chg_v = ((vals[0] - vals[1]) / abs(vals[1]) * 100.0) if (len(vals) >= 2 and vals[0] is not None and vals[1] not in (None, 0)) else None
            cells = "".join(f'<td class="num">{fn(v)}</td>' for v in vals)
            b_rows.append(f'<tr><td>{esc(lbl)}</td>{cells}<td class="num">{fmt_pct(chg_v)}</td></tr>')
        fin_table_html = (
            f'<div class="bm-table-wrap"><table class="tbl-fin"><thead><tr><th>{"Quarterly" if fin_table_is_q else "Annual"} Income Statement ($ Reported)</th>{hdrs}<th class="num">{"QoQ" if fin_table_is_q else "YoY"}</th></tr></thead>'
            f'<tbody>{"".join(b_rows)}</tbody></table></div>'
        )

    # ══════════════════════════════════════════════════════════════════════════
    # §4. WHAT <COMPANY> DID WITH THE MONEY (QUARTERLY-FIRST CAPITAL ALLOCATION)
    # ══════════════════════════════════════════════════════════════════════════
    cap_alloc_html = ""
    cap_alloc_svg = ""
    fcf_bars_svg = ""
    cap_is_q = any(q.get("operating_cash_flow") is not None or q.get("fcf") is not None for q in q_fins)
    cap_cols = q_fins[:6] if cap_is_q else fys[:5]
    if cap_cols:
        cap_alloc_svg = mc.svg_capital_allocation_bars(
            f"{tk_u} {'Quarterly' if cap_is_q else 'Annual'} Cash Flow, CapEx, Equity Returns vs. Creditor Debt Paydown",
            cap_cols,
            fmt_big_usd,
            period_key="qkey" if cap_is_q else "year",
            period_prefix="" if cap_is_q else "FY",
        )
        hdrs = "".join(f'<th class="num">{esc(y["qkey"]) if cap_is_q else "FY" + esc(y["year"])}</th>' for y in cap_cols)
        cap_rows = []
        for lbl, fn_row in [
            ("Operating Cash Flow", lambda y: fmt_big_usd(y.get("operating_cash_flow"))),
            ("Capital Expenditure", lambda y: fmt_big_usd(y.get("capex"))),
            ("Free Cash Flow (OCF − CapEx)", lambda y: f'<strong>{fmt_big_usd(y.get("fcf"))}</strong>'),
            ("Dividends Paid [Equity Return]", lambda y: fmt_big_usd(y.get("dividends_paid"))),
            ("Share Buybacks [Equity Return]", lambda y: fmt_big_usd(y.get("buybacks"))),
            ("Total Equity Returns (Div + Buybacks)", lambda y: f'<strong>{fmt_big_usd((y.get("dividends_paid") or 0) + (y.get("buybacks") or 0)) if (y.get("dividends_paid") or y.get("buybacks")) else "—"}</strong>'),
            ("Debt Repaid [Creditor — Excluded]", lambda y: fmt_big_usd(y.get("debt_repaid"))),
            ("Debt Issued", lambda y: fmt_big_usd(y.get("debt_issued"))),
            ("Cash &amp; Equivalents", lambda y: fmt_big_usd(y.get("cash"))),
            ("Total Debt", lambda y: fmt_big_usd(y.get("total_debt"))),
            ("Net Debt", lambda y: fmt_big_usd(y.get("net_debt"))),
            ("Stockholders' Equity", lambda y: fmt_big_usd(y.get("equity"))),
            ("Shares Outstanding (Period End)", lambda y: fmt_shares(y.get("shares"))),
        ]:
            cells = "".join(f'<td class="num">{fn_row(y)}</td>' for y in cap_cols)
            cap_rows.append(f'<tr><td>{lbl}</td>{cells}</tr>')
        cap_alloc_html = (
            f'<div class="bm-table-wrap"><table class="tbl-fin"><thead><tr><th>{"Quarterly" if cap_is_q else "Annual"} Capital Allocation &amp; Balance Sheet</th>{hdrs}</tr></thead>'
            f'<tbody>{"".join(cap_rows)}</tbody></table></div>'
        )
        fcf_pts = [(y["qkey"] if cap_is_q else f"FY{y['year']}", y["fcf"], i == 0) for i, y in enumerate(cap_cols) if y.get("fcf") is not None]
        if fcf_pts:
            fcf_bars_svg = mc.svg_hbars(f"{tk_u} {'Quarterly' if cap_is_q else 'Annual'} Free Cash Flow", list(reversed(fcf_pts)), fmt_big_usd)

        sh_vals = [y.get("shares") for y in cap_cols if y.get("shares")]
        if len(sh_vals) >= 2 and sh_vals[-1] > 0:
            sh_chg = (sh_vals[0] / sh_vals[-1] - 1.0) * 100.0
            sh_word = "retired (net shrink)" if sh_chg < 0 else "expanded (net dilution)"
            p_start = cap_cols[-1]["qkey"] if cap_is_q else f"FY{cap_cols[-1]['year']}"
            p_end = cap_cols[0]["qkey"] if cap_is_q else f"FY{cap_cols[0]['year']}"
            cap_alloc_html += (
                f'<p class="cap"><b>Discipline Note:</b> Equity returns (buybacks + dividends) are tallied strictly separately from creditor debt repayments. '
                f'Over {esc(p_start)}–{esc(p_end)}, share count {sh_word} by <strong>{sh_chg:+.1f}%</strong> ({fmt_shares(sh_vals[-1])} → {fmt_shares(sh_vals[0])}). [F]</p>'
            )

    # ══════════════════════════════════════════════════════════════════════════
    # §5. DUAL-DEFLATOR REAL FINANCIAL AUDIT (NAICS PPI + CPIAUCSL)
    # ══════════════════════════════════════════════════════════════════════════
    defl_html = ""
    defl_svg = ""
    defl_lines_svg = ""
    defl_ocf_svg = ""
    defl_eps_svg = ""
    wb_rel_href = f"../../workbooks/xlsx/{safe_tk}_PPI_Reconciliation.xlsx"
    if defl_audit.get("ok") and defl_audit.get("quarterly"):
        q_all = defl_audit["quarterly"]
        q_rows = q_all
        base_a_q = dstats.get("base_a_ppi_q") or "2018Q1"
        base_ppi_q = dstats.get("base_ppi_q") or q_all[-1]["qkey"]
        base_cpi_q = dstats.get("base_cpi_q") or q_all[-1]["qkey"]
        is_ref = sub.get("key") == "refining"
        crack_th = '<th class="num">Crack Proxy</th>' if is_ref else ""

        comp_list = ppi_meta.get("components") or []
        comp_html = ""
        if comp_list:
            comp_bits = [
                f'<code>{esc(c["series"])}</code> ({int(round(c["weight"]*100))}% — {esc(c["label"])})'
                if c.get("window") is None
                else f'<code>{esc(c["series"])}</code> [{esc(c["window"])}] ({esc(c["label"])})'
                for c in comp_list
            ]
            comp_html = f'<br><strong>Custom / Spliced Construction:</strong> {" + ".join(comp_bits)} (normalized to 2018-01 = 100 before blending).'
        cov_span = q_hist_doc.get("coverage_note") or f"{q_all[0]['qkey']}–{q_all[-1]['qkey']} ({len(q_all)} quarters)"
        defl_audit_card = (
            f'<div class="optio">'
            f'<h3>Business-Model Deflator Selection &amp; Dual-Anchor Audit — {esc(tk_u)}</h3>'
            f'<p><strong>Deflator Applied:</strong> <code>{esc(ppi_sid)}</code> — {esc(sub.get("ppi_name"))} '
            f'<span class="tk">[{esc(sub.get("deflator_type") or "BLS PPI")}]</span>{comp_html}</p>'
            f'<p><strong>Two Constant-Dollar Adjustment Dates (Three Distinct Results):</strong> Every Revenue, EPS, OCF, and FCF observation is reported in '
            f'<strong>(1) Nominal As-Reported Dollars</strong>, <strong>(2) Constant {esc(base_a_q)} (1Q18) Dollars</strong>, and '
            f'<strong>(3) Constant {esc(base_ppi_q)} (Latest Release) Dollars</strong>.</p>'
            f'<p><strong>Why This Deflator Fits {esc(company_name)}:</strong> {esc(sub.get("deflator_rationale") or "")}</p>'
            f'<p><strong>Quarterly Cash-Flow Basis Check (Before Applying to OCF &amp; FCF):</strong> {esc(sub.get("cash_flow_basis_check") or "")}</p>'
            f'<p class="cap"><strong>Quarterly Data Window:</strong> {esc(cov_span)} · '
            f'Revenue quarters: <strong>{dstats.get("n_ranked", 0)}</strong> · '
            f'Operating Cash Flow (OCF) quarters: <strong>{dstats.get("n_ocf_ranked", 0)}</strong> · '
            f'Free Cash Flow (FCF) quarters: <strong>{dstats.get("n_fcf_valid", 0)}</strong> · BLS vintage {esc(macro_vintage)}.</p>'
            f'</div>'
        )

        # Prominent Three-Basis Comparison Matrix: Latest Release + Prior Quarter + Multi-Year Window Mean
        q_snap = next((q for q in reversed(q_all) if q.get("rev_best") is not None or q.get("eps_best") is not None), q_all[-1])
        q_prev_snap = next((q for q in reversed(q_all) if q["qkey"] < q_snap["qkey"] and (q.get("rev_best") is not None or q.get("eps_best") is not None)), None)
        def _mean_col(key_c: str) -> Optional[float]:
            vals_c = [float(r[key_c]) for r in q_all if r.get(key_c) is not None]
            return (sum(vals_c) / len(vals_c)) if vals_c else None

        prev_rev_row = (
            f'<tr><td>Prior Quarter Revenue ({esc(q_prev_snap["qkey"])})</td><td><code>{esc(ppi_sid)}</code></td>'
            f'<td class="num">{fmt_big_usd(q_prev_snap.get("rev_best"))}</td>'
            f'<td class="num">{fmt_big_usd(q_prev_snap.get("real_rev_2018q1"))}</td>'
            f'<td class="num">{fmt_big_usd(q_prev_snap.get("real_rev"))}</td></tr>'
            f'<tr><td>Prior Quarter Diluted EPS ({esc(q_prev_snap["qkey"])})</td><td><code>CPIAUCSL</code></td>'
            f'<td class="num">{fmt_money(q_prev_snap.get("eps_best"))}</td>'
            f'<td class="num">{fmt_money(q_prev_snap.get("real_eps_cpi_2018q1"))}</td>'
            f'<td class="num">{fmt_money(q_prev_snap.get("real_eps_cpi"))}</td></tr>'
        ) if q_prev_snap else ""

        three_basis_html = (
            f'<h3>Three-Basis Inflation Reconciliation — Nominal vs. {esc(base_a_q)} (1Q18) vs. {esc(base_ppi_q)} (Latest Release)</h3>'
            f'<div class="bm-table-wrap"><table class="tbl-matrix"><thead><tr>'
            f'<th>Metric &amp; Period</th><th>Deflator Basis</th>'
            f'<th class="num">(1) Nominal As-Reported</th>'
            f'<th class="num">(2) 1Q18-Adjusted ({esc(base_a_q)} $)</th>'
            f'<th class="num">(3) Latest-Q-Adjusted ({esc(base_ppi_q)} $)</th>'
            f'</tr></thead><tbody>'
            f'<tr class="subject-row"><td><strong>Latest Quarter Revenue ({esc(q_snap["qkey"])})</strong></td><td><code>{esc(ppi_sid)}</code></td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("rev_best"))}</td>'
            f'<td class="num"><strong>{fmt_big_usd(q_snap.get("real_rev_2018q1"))}</strong></td>'
            f'<td class="num"><strong>{fmt_big_usd(q_snap.get("real_rev"))}</strong></td></tr>'
            f'<tr class="subject-row"><td><strong>Latest Quarter Diluted EPS ({esc(q_snap["qkey"])})</strong></td><td><code>CPIAUCSL</code></td>'
            f'<td class="num">{fmt_money(q_snap.get("eps_best"))}</td>'
            f'<td class="num"><strong>{fmt_money(q_snap.get("real_eps_cpi_2018q1"))}</strong></td>'
            f'<td class="num"><strong>{fmt_money(q_snap.get("real_eps_cpi"))}</strong></td></tr>'
            f'{prev_rev_row}'
            f'<tr class="median-row"><td><strong>Window Mean Quarterly Revenue ({esc(q_all[0]["qkey"])}–{esc(q_all[-1]["qkey"])})</strong></td><td><code>{esc(ppi_sid)}</code></td>'
            f'<td class="num">{fmt_big_usd(_mean_col("rev_best"))}</td>'
            f'<td class="num"><strong>{fmt_big_usd(_mean_col("real_rev_2018q1"))}</strong></td>'
            f'<td class="num"><strong>{fmt_big_usd(_mean_col("real_rev"))}</strong></td></tr>'
            f'<tr class="median-row"><td><strong>Window Mean Quarterly Diluted EPS ({esc(q_all[0]["qkey"])}–{esc(q_all[-1]["qkey"])})</strong></td><td><code>CPIAUCSL</code></td>'
            f'<td class="num">{fmt_money(_mean_col("eps_best"))}</td>'
            f'<td class="num"><strong>{fmt_money(_mean_col("real_eps_cpi_2018q1"))}</strong></td>'
            f'<td class="num"><strong>{fmt_money(_mean_col("real_eps_cpi"))}</strong></td></tr>'
            f'<tr><td>Latest Operating Cash Flow — PPI ({esc(q_snap["qkey"])})</td><td><code>{esc(ppi_sid)}</code></td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("ocf_best"))}</td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("real_ocf_ppi_2018q1"))}</td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("real_ocf_ppi"))}</td></tr>'
            f'<tr><td>Latest Operating Cash Flow — CPI ({esc(q_snap["qkey"])})</td><td><code>CPIAUCSL</code></td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("ocf_best"))}</td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("real_ocf_cpi_2018q1"))}</td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("real_ocf_cpi"))}</td></tr>'
            f'<tr><td>Latest Free Cash Flow — PPI ({esc(q_snap["qkey"])})</td><td><code>{esc(ppi_sid)}</code></td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("fcf_best"))}</td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("real_fcf_ppi_2018q1"))}</td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("real_fcf_ppi"))}</td></tr>'
            f'<tr><td>Latest Free Cash Flow — CPI ({esc(q_snap["qkey"])})</td><td><code>CPIAUCSL</code></td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("fcf_best"))}</td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("real_fcf_cpi_2018q1"))}</td>'
            f'<td class="num">{fmt_big_usd(q_snap.get("real_fcf_cpi"))}</td></tr>'
            f'</tbody></table></div>'
            f'<p class="cap"><b>Base-Invariance Note:</b> In the anchor quarter itself ({esc(base_ppi_q)}), the latest-quarter constant-dollar factor is exactly 1.0000 (so Nominal equals {esc(base_ppi_q)} $), whereas across every earlier quarter and multi-year mean all three bases produce distinct constant-dollar figures. Scaling between {esc(base_a_q)} (1Q18) and {esc(base_ppi_q)} applies a fixed ratio ({esc(ppi_sid)} {fmt_num(dstats.get("base_a_ppi"), 2)} vs. {fmt_num(dstats.get("base_b_ppi"), 2)}; CPIAUCSL {fmt_num(dstats.get("base_a_cpi"), 2)} vs. {fmt_num(dstats.get("base_b_cpi"), 2)}), leaving ordinal rankings, YoY growth rates, and CV compression ratios mathematically identical.</p>'
        )

        t_qrows = []
        for r in reversed(q_rows):
            flag_20 = ' <span class="badge-warn">2020</span>' if r.get("is_2020_artifact") else ""
            rk_txt = f"#{r['nom_rev_rank']} → #{r['real_rev_rank']}" if (r.get("nom_rev_rank") and r.get("real_rev_rank")) else "—"
            crack_td = f'<td class="num">{fmt_num(r.get("crack_proxy"), 3)}</td>' if is_ref else ""
            t_qrows.append(
                f'<tr><td>{esc(r["qkey"])}{flag_20}</td>'
                f'<td class="num">{fmt_big_usd(r.get("rev_best"))}</td>'
                f'<td class="num">{fmt_big_usd(r.get("real_rev_2018q1"))}</td>'
                f'<td class="num"><strong>{fmt_big_usd(r.get("real_rev"))}</strong></td>'
                f'<td class="num">{rk_txt}</td>'
                f'<td class="num">{fmt_money(r.get("eps_best"))}</td>'
                f'<td class="num">{fmt_money(r.get("real_eps_cpi_2018q1"))}</td>'
                f'<td class="num"><strong>{fmt_money(r.get("real_eps_cpi"))}</strong></td>'
                f'<td class="num">{fmt_big_usd(r.get("ocf_best"))}</td>'
                f'<td class="num">{fmt_big_usd(r.get("real_ocf_ppi_2018q1"))}</td>'
                f'<td class="num"><strong>{fmt_big_usd(r.get("real_ocf_ppi"))}</strong></td>'
                f'<td class="num">{fmt_big_usd(r.get("fcf_best"))}</td>'
                f'<td class="num">{fmt_big_usd(r.get("real_fcf_ppi_2018q1"))}</td>'
                f'<td class="num"><strong>{fmt_big_usd(r.get("real_fcf_ppi"))}</strong></td>'
                f'{crack_td}'
                f'<td><span class="muted">{esc(r.get("ocf_source") or r.get("rev_source", "—"))}</span></td></tr>'
            )

        cv_parts = []
        if dstats.get("cv_ratio") and dstats.get("cv_nominal") is not None and dstats.get("cv_real") is not None:
            mm_nom = f' (max/min {dstats["nom_max_min"]:.2f}×)' if dstats.get("nom_max_min") is not None else ""
            mm_real = f' (max/min {dstats["real_max_min"]:.2f}×)' if dstats.get("real_max_min") is not None else ""
            cv_parts.append(
                f'<strong>Revenue Volatility Compression ({dstats["n_ranked"]} Qtrs, {q_all[0]["qkey"]}–{q_all[-1]["qkey"]}):</strong> '
                f'Nominal Rev CV = <strong>{dstats["cv_nominal"]:.3f}</strong>{mm_nom} vs. '
                f'<code>{esc(ppi_sid)}</code>-deflated Real Rev CV = <strong>{dstats["cv_real"]:.3f}</strong>{mm_real} '
                f'(<strong>{dstats["cv_ratio"]:.2f}×</strong> compression — identical in both {esc(base_a_q)} and {esc(base_ppi_q)} constant dollars).'
            )
        if dstats.get("ocf_cv_ratio_ppi") and dstats.get("ocf_cv_nominal") is not None and dstats.get("ocf_cv_real_ppi") is not None:
            cv_parts.append(
                f'<strong>Operating Cash Flow Compression ({dstats["n_ocf_ranked"]} Qtrs):</strong> '
                f'Nominal OCF CV = <strong>{dstats["ocf_cv_nominal"]:.3f}</strong> vs. '
                f'Real OCF (<code>{esc(ppi_sid)}</code>) CV = <strong>{dstats["ocf_cv_real_ppi"]:.3f}</strong> '
                f'(<strong>{dstats["ocf_cv_ratio_ppi"]:.2f}×</strong> compression; avg real OCF = <strong>{fmt_big_usd(dstats.get("ocf_mean_real_ppi"))}</strong>/qtr in {esc(base_ppi_q)} $).'
            )
        cv_box = f'<div class="exemplum">{"<br>".join(cv_parts)}</div>' if cv_parts else ""

        # Combined Financial Combo Chart: 3 Grouped Revenue Bars (Nom | 1Q18 | Latest-Q) + 3 Overlaid EPS Lines (Nom | 1Q18 | Latest-Q)
        defl_combo_rev_eps = mc.svg_combo_bars_and_lines(
            f"{tk_u} Quarterly Revenue (Bars) & Diluted EPS (Lines): Nominal vs. {base_a_q} vs. {base_ppi_q} Real ({q_all[0]['qkey']}–{q_all[-1]['qkey']})",
            q_all,
            "rev_best",
            "real_rev",
            "eps_best",
            "real_eps_cpi",
            fmt_big_usd,
            fmt_money,
            bar_nom_lbl="Nom Rev",
            bar_base_a_lbl=f"Real Rev ({base_a_q} $)",
            bar_real_lbl=f"Real Rev ({base_ppi_q} $)",
            line_nom_lbl="Nom EPS",
            line_base_a_lbl=f"Real EPS ({base_a_q} CPI)",
            line_real_lbl=f"Real EPS ({base_cpi_q} CPI)",
            bar_base_a_key="real_rev_2018q1",
            line_base_a_key="real_eps_cpi_2018q1",
        )
        # Matching Cash-Flow Combo Chart: 3 Grouped OCF Bars + 3 Overlaid FCF Lines (Nom | 1Q18 | Latest-Q)
        defl_combo_ocf_fcf = mc.svg_combo_bars_and_lines(
            f"{tk_u} Quarterly OCF (Bars) & FCF (Lines): Nominal vs. {base_a_q} vs. {base_ppi_q} {ppi_sid}-Deflated ({q_all[0]['qkey']}–{q_all[-1]['qkey']})",
            q_all,
            "ocf_best",
            "real_ocf_ppi",
            "fcf_best",
            "real_fcf_ppi",
            fmt_big_usd,
            fmt_big_usd,
            bar_nom_lbl="Nom OCF",
            bar_base_a_lbl=f"Real OCF ({base_a_q} $)",
            bar_real_lbl=f"Real OCF ({base_ppi_q} $)",
            line_nom_lbl="Nom FCF",
            line_base_a_lbl=f"Real FCF ({base_a_q} $)",
            line_real_lbl=f"Real FCF ({base_ppi_q} $)",
            bar_base_a_key="real_ocf_ppi_2018q1",
            line_base_a_key="real_fcf_ppi_2018q1",
        )
        defl_svg = defl_audit_card + three_basis_html + defl_combo_rev_eps + defl_combo_ocf_fcf

        # Comprehensive written Deflator & Three-Basis Narrative
        q_last_rk = next((q for q in reversed(q_all) if q.get("nom_rev_rank") is not None), None)
        q_last_ocf = next((q for q in reversed(q_all) if q.get("ocf_best") is not None and q.get("real_ocf_ppi") is not None), None)
        defl_prose_bits = []
        if q_last_rk:
            rk_shift = q_last_rk["nom_rev_rank"] - q_last_rk["real_rev_rank"]
            rk_read = (
                f"improves {rk_shift} places in constant-dollar terms, indicating real underlying physical activity is stronger than nominal headlines suggest"
                if rk_shift > 0
                else f"slips {abs(rk_shift)} places once stripped of price-level inflation, signaling that nominal revenue gains relied heavily on commodity or selling-price tailwinds"
                if rk_shift < 0
                else "holds the exact same ordinal rank in both nominal and real terms"
            )
            eps_tri = (
                f" Diluted EPS for {esc(q_last_rk['qkey'])} registers three distinct figures: <strong>{fmt_money(q_last_rk['eps_best'])}</strong> nominal, "
                f"<strong>{fmt_money(q_last_rk.get('real_eps_cpi_2018q1'))}</strong> in constant {esc(base_a_q)} CPI purchasing power, and "
                f"<strong>{fmt_money(q_last_rk.get('real_eps_cpi'))}</strong> in constant {esc(base_cpi_q)} CPI dollars."
                if q_last_rk.get("eps_best") is not None
                else ""
            )
            defl_prose_bits.append(
                f"Over the {len(q_all)}-quarter reconciliation window ({esc(q_all[0]['qkey'])}–{esc(q_all[-1]['qkey'])}), "
                f"applying <code>{esc(ppi_sid)}</code> to revenue and <code>CPIAUCSL</code> to diluted EPS across both adjustment dates produces three distinct figures per quarter. "
                f"In the latest reconciled release ({esc(q_last_rk['qkey'])}), revenue stands at <strong>{fmt_big_usd(q_last_rk['rev_best'])}</strong> nominal, "
                f"<strong>{fmt_big_usd(q_last_rk.get('real_rev_2018q1'))}</strong> in constant {esc(base_a_q)} (1Q18) dollars, and "
                f"<strong>{fmt_big_usd(q_last_rk['real_rev'])}</strong> in constant {esc(base_ppi_q)} dollars — ranking <strong>#{q_last_rk['nom_rev_rank']} nominal</strong> "
                f"versus <strong>#{q_last_rk['real_rev_rank']} real</strong> out of {dstats.get('n_ranked', len(q_all))} quarters (invariant across both bases), meaning performance {rk_read}.{eps_tri}"
            )
        if q_last_ocf:
            defl_prose_bits.append(
                f"On a cash-flow basis, {esc(q_last_ocf['qkey'])} Operating Cash Flow equals <strong>{fmt_big_usd(q_last_ocf['ocf_best'])}</strong> nominal, "
                f"<strong>{fmt_big_usd(q_last_ocf.get('real_ocf_ppi_2018q1'))}</strong> in constant {esc(base_a_q)} {esc(ppi_sid)} dollars, and "
                f"<strong>{fmt_big_usd(q_last_ocf['real_ocf_ppi'])}</strong> in constant {esc(base_ppi_q)} {esc(ppi_sid)} dollars "
                f"(CPI purchasing-power equivalents: {fmt_big_usd(q_last_ocf.get('real_ocf_cpi_2018q1'))} in {esc(base_a_q)} $ / {fmt_big_usd(q_last_ocf.get('real_ocf_cpi'))} in {esc(base_cpi_q)} $)"
                + (
                    f", with Free Cash Flow at {fmt_big_usd(q_last_ocf.get('fcf_best'))} nominal, "
                    f"{fmt_big_usd(q_last_ocf.get('real_fcf_ppi_2018q1'))} ({esc(base_a_q)} $), and {fmt_big_usd(q_last_ocf.get('real_fcf_ppi'))} ({esc(base_ppi_q)} $)."
                    if q_last_ocf.get("fcf_best") is not None
                    else "."
                )
            )
        defl_prose_html = f'<p>{" ".join(defl_prose_bits)}</p>' if defl_prose_bits else ""

        # Annual rollup (3 sets: Nominal | 1Q18-Adj | Latest-Q-Adj)
        ann_rows = defl_audit.get("annual") or []
        ann_html = ""
        if ann_rows:
            a_trs = []
            for a in ann_rows:
                crack_td = f'<td class="num">{fmt_num(a.get("crack_proxy"), 3)}</td>' if is_ref else ""
                a_trs.append(
                    f'<tr><td>FY{esc(a["year"])}</td>'
                    f'<td class="num">{fmt_big_usd(a.get("revenue"))}</td>'
                    f'<td class="num">{fmt_big_usd(a.get("real_rev_2018q1"))}</td>'
                    f'<td class="num"><strong>{fmt_big_usd(a.get("real_rev"))}</strong></td>'
                    f'<td class="num">{fmt_money(a.get("eps_diluted"))}</td>'
                    f'<td class="num">{fmt_money(a.get("real_eps_cpi_2018q1"))}</td>'
                    f'<td class="num"><strong>{fmt_money(a.get("real_eps_cpi"))}</strong></td>'
                    f'{crack_td}</tr>'
                )
            ann_html = (
                f'<h3>Annual Three-Basis Rollup (Nominal · {esc(base_a_q)} Constant $ · {esc(base_ppi_q)} Constant $)</h3>'
                f'<div class="bm-table-wrap"><table class="tbl-fin"><thead><tr>'
                f'<th>Fiscal Year</th><th class="num">Nom. Rev</th><th class="num">Real Rev ({esc(base_a_q)} $)</th><th class="num">Real Rev ({esc(base_ppi_q)} $)</th>'
                f'<th class="num">Nom. EPS</th><th class="num">Real EPS ({esc(base_a_q)} $)</th><th class="num">Real EPS ({esc(base_cpi_q)} $)</th>{crack_th}'
                f'</tr></thead><tbody>{"".join(a_trs)}</tbody></table></div>'
            )

        raw_defl_tables = (
            f'<div class="bm-table-wrap"><table class="tbl-wide"><thead><tr>'
            f'<th>Qtr</th><th class="num">Nom. Rev</th><th class="num">Rev ({esc(base_a_q)} $)</th><th class="num">Rev ({esc(base_ppi_q)} $)</th>'
            f'<th class="num">Rank</th><th class="num">Nom. EPS</th><th class="num">EPS ({esc(base_a_q)} $)</th><th class="num">EPS ({esc(base_cpi_q)} $)</th>'
            f'<th class="num">Nom. OCF</th><th class="num">OCF ({esc(base_a_q)} $)</th><th class="num">OCF ({esc(base_ppi_q)} $)</th>'
            f'<th class="num">Nom. FCF</th><th class="num">FCF ({esc(base_a_q)} $)</th><th class="num">FCF ({esc(base_ppi_q)} $)</th>'
            f'{crack_th}<th>Source</th>'
            f'</tr></thead><tbody>{"".join(t_qrows)}</tbody></table></div>'
            + ann_html
        )

        defl_html = (
            defl_audit_card
            + three_basis_html
            + defl_combo_rev_eps
            + defl_combo_ocf_fcf
            + cv_box
            + defl_prose_html
            + f'<p class="cap"><b>Accompanying PPI Reconciliation Spreadsheet ({esc(q_all[0]["qkey"])}–{esc(q_all[-1]["qkey"])}):</b> All {len(q_all)} quarters and annual rollups include three full sets of live-formula figures (<strong>Nominal</strong>, <strong>{esc(base_a_q)}-Adjusted</strong>, and <strong>{esc(base_ppi_q)}-Adjusted</strong>) for every data point in <a href="{esc(wb_rel_href)}" download><strong>{esc(safe_tk)}_PPI_Reconciliation.xlsx ↗</strong></a>.</p>'
            + f'<details class="raw-drawer"><summary>Inspect All {len(q_all)} Quarters ({esc(q_all[0]["qkey"])}–{esc(q_all[-1]["qkey"])}) Three-Basis (Nominal · {esc(base_a_q)} · {esc(base_ppi_q)}) Revenue, EPS &amp; Cash-Flow Schedules</summary>{raw_defl_tables}</details>'
            + f'<p class="cap"><b>Deflator Methodology &amp; Caveat:</b> {esc(sub["ppi_caveat"])} Series vintage: {esc(macro_vintage)}.</p>'
        )

    # ══════════════════════════════════════════════════════════════════════════
    # §6. FINCEPT VALUATION, DCF SENSITIVITY, FORENSIC SCORES & QUANTSTATS RISK
    # ══════════════════════════════════════════════════════════════════════════
    dcf_html = ""
    if dcf.get("ok"):
        base_r, bear_r, bull_r, norm_r = dcf["base"], dcf["bear"], dcf["bull"], dcf["normalized_beta_dcf"]
        def vs_px(val: Optional[float]) -> str:
            if val is None or not px:
                return "—"
            return fmt_pct((val / px - 1.0) * 100.0)

        case_rows = [
            ("Bear Case (Default β +150 bps, lower growth)", bear_r.get("discount"), bear_r.get("growth"), bear_r.get("terminal_growth"), bear_r.get("per_share"), bear_r.get("terminal_fraction")),
            ("Base Case (Fincept Default CAPM)", base_r.get("discount"), base_r.get("growth"), base_r.get("terminal_growth"), base_r.get("per_share"), base_r.get("terminal_fraction")),
            ("Bull Case (Default β −100 bps, higher growth)", bull_r.get("discount"), bull_r.get("growth"), bull_r.get("terminal_growth"), bull_r.get("per_share"), bull_r.get("terminal_fraction")),
            (f"Normalized Energy-Beta Cross-Check (β = {dcf['beta_norm']:.2f})", norm_r.get("discount"), norm_r.get("growth"), norm_r.get("terminal_growth"), norm_r.get("per_share"), norm_r.get("terminal_fraction")),
        ]
        c_trs = []
        for lbl, dr, gr, tg, ps_v, tf in case_rows:
            cls = ' class="subject-row"' if ("Normalized" in lbl and dcf.get("beta_flag")) or ("Base Case" in lbl and not dcf.get("beta_flag")) else ""
            c_trs.append(
                f'<tr{cls}><td>{esc(lbl)}</td>'
                f'<td class="num">{fmt_pct_plain(dr, is_ratio=True, signed=False, digits=2)}</td>'
                f'<td class="num">{fmt_pct_plain(gr, is_ratio=True, digits=1)} → {fmt_pct_plain(tg, is_ratio=True, signed=False, digits=1)}</td>'
                f'<td class="num"><strong>{fmt_money(ps_v)}</strong></td>'
                f'<td class="num">{vs_px(ps_v)}</td>'
                f'<td class="num">{fmt_pct_plain(tf, is_ratio=True, signed=False, digits=0)}</td></tr>'
            )

        # Sensitivity 3x3 grid
        sens = dcf.get("sensitivity") or {}
        tg_grid = sens.get("tg_grid") or []
        s_trs = []
        for srow in sens.get("rows") or []:
            tds = "".join(f'<td class="num">{fmt_money(v)} <span class="muted">({fmt_pct_plain((v/px-1)*100, digits=0) if (v and px) else "—"})</span></td>' for v in srow["values"])
            s_trs.append(f'<tr><td>Discount Rate {srow["discount"]*100:.2f}%</td>{tds}</tr>')

        imp_txt = []
        if dcf.get("implied_growth_default") is not None:
            imp_txt.append(f"At spot {fmt_money(px)}, the market prices in <strong>{dcf['implied_growth_default']*100:+.1f}%/yr</strong> initial FCF growth under default CAPM ({dcf['ke_default']*100:.2f}%)")
        if dcf.get("implied_growth_norm") is not None and dcf.get("beta_flag"):
            imp_txt.append(f"or <strong>{dcf['implied_growth_norm']*100:+.1f}%/yr</strong> under normalized β={dcf['beta_norm']:.2f} ({dcf['ke_norm']*100:.2f}%)")
        if ddm.get("ok"):
            imp_txt.append(f"Dividend Discount Model (DDM) cross-check: <strong>{fmt_money(ddm['per_share'])}</strong> ({vs_px(ddm['per_share'])})")
        if graham is not None:
            imp_txt.append(f"Graham Number: <strong>{fmt_money(graham)}</strong> ({fmt_pct(graham_vs_px)} vs. spot)")

        dcf_html = (
            f'<p><strong>Inputs ({esc(dcf["fcf_source"])}):</strong> Base FCF {fmt_big_usd(dcf["fcf_base"])}, '
            f'Rf = {dcf["rf"]*100:.2f}% (10Y Treasury), ERP = {dcf["erp"]*100:.1f}%, reported β = {fmt_num(beta, 2)}, '
            f'shares = {fmt_shares(dcf["shares"])}, 10-year linear growth fade to terminal growth. [F]</p>'
            f'<div class="bm-table-wrap"><table class="tbl-matrix"><thead><tr><th>DCF Valuation Model</th><th class="num">Discount (Ke)</th><th class="num">FCF Growth Path</th><th class="num">Implied Value</th><th class="num">vs. Spot</th><th class="num">TV Share</th></tr></thead>'
            f'<tbody>{"".join(c_trs)}</tbody></table></div>'
            + (f'<p>{"; ".join(imp_txt)}.</p>' if imp_txt else "")
            + f'<h3>Discount-Rate × Terminal-Growth Sensitivity ({esc(sens.get("centered_on", "").replace("_", " ").title())})</h3>'
            f'<div class="bm-table-wrap"><table class="tbl-matrix"><thead><tr><th>Cost of Equity \\ Terminal g</th>'
            + "".join(f'<th class="num">g = {g*100:.1f}%</th>' for g in tg_grid)
            + f'</tr></thead><tbody>{"".join(s_trs)}</tbody></table></div>'
        )
    else:
        dcf_html = f'<p>Standard FCFE DCF unavailable (negative or missing positive base FCF: {fmt_big_usd(dcf.get("fcf_base"))}). Use EV/EBITDA, P/B, and hard-asset ratio anchors below.</p>'
        if graham is not None:
            dcf_html += f'<p>Graham Number: <strong>{fmt_money(graham)}</strong> ({fmt_pct(graham_vs_px)} vs. spot).</p>'

    # Forensic Quality Scores (Altman Z / Z'', Piotroski F 9-test grid, Beneish M 8 indices)
    forensic_html = ""
    score_cards = []
    if altman.get("ok") or altman.get("z2_ok"):
        z_str = f"{altman['z']:.2f} ({altman['z_zone']})" if altman.get("ok") else "—"
        z2_str = f"{altman['z2']:.2f} ({altman['z2_zone']})" if altman.get("z2_ok") else "—"
        score_cards.append(("Altman Z / Non-Mfg Z″", f"Z = {z_str} · Z″ = {z2_str}", "Safe: Z ≥ 2.99 (Z″ ≥ 2.60); Grey: 1.81–2.99; Distress < 1.81."))
    if piotroski.get("ok"):
        roa_hist = val_bundle.get("roa_history") or []
        roa_note = ""
        if len(roa_hist) >= 3 and roa_hist[0]["roa"] < roa_hist[1]["roa"] < roa_hist[2]["roa"]:
            roa_note = f" ROA declined consecutively ({roa_hist[2]['year']} {roa_hist[2]['roa']*100:.1f}% → {roa_hist[0]['year']} {roa_hist[0]['roa']*100:.1f}%)."
        score_cards.append(("Piotroski F-Score", f"{piotroski['score']} / 9 ({piotroski['zone']})", f"Computed across {piotroski['available']} available YoY tests.{roa_note}"))
    if beneish.get("ok"):
        score_cards.append(("Beneish M-Score", f"{beneish['m']:.2f} ({beneish['zone']})", "Threshold −1.78 (above = elevated manipulation risk; below −2.22 = unlikely)."))
    if analytics.get("quality"):
        q_sum = analytics["quality"].get("summary")
        q_res = analytics["quality"].get("results") or []
        q_bits = []
        for qr in q_res:
            if not isinstance(qr, dict):
                continue
            mn = str(qr.get("metric_name") or "")
            val = num(qr.get("value"))
            if val is not None and any(k in mn for k in ("CFO to Net Income", "FCF to Net Income", "Accrual Ratio", "Days Sales Outstanding")):
                q_bits.append(f"{mn}: {val:.2f}")
        q_desc = " · ".join(q_bits) if q_bits else (str(q_sum)[:180] if q_sum else "Evaluated via Fincept Analytics CLI.")
        score_cards.append(("Fincept Quality CLI", f"{len(q_res)} Metrics Computed", q_desc))

    if score_cards:
        forensic_html += (
            '<h3>Credit &amp; Forensic Quality Scores (Fincept Engine)</h3>'
            '<div class="bm-table-wrap"><table class="tbl-audit"><thead><tr><th>Forensic Model</th><th>Score &amp; Zone</th><th>Diagnostic Reading</th></tr></thead><tbody>'
            + "".join(f'<tr><td>{esc(a)}</td><td><strong>{esc(b)}</strong></td><td>{esc(c)}</td></tr>' for a, b, c in score_cards)
            + '</tbody></table></div>'
        )
    if piotroski.get("tests"):
        p_cells = []
        for t in piotroski["tests"]:
            st = '<span class="pos">PASS</span>' if t["pass"] is True else ('<span class="neg">FAIL</span>' if t["pass"] is False else '<span class="muted">N/A</span>')
            p_cells.append(f'<tr><td>{esc(t["name"])}</td><td class="num">{st}</td></tr>')
        # Pair into 2-column compact table
        paired = []
        for i in range(0, len(p_cells), 2):
            left = p_cells[i].replace("<tr>", "").replace("</tr>", "")
            right = p_cells[i + 1].replace("<tr>", "").replace("</tr>", "") if i + 1 < len(p_cells) else "<td></td><td></td>"
            paired.append(f"<tr>{left}{right}</tr>")
        forensic_html += (
            f'<div class="bm-table-wrap"><table class="tbl-piotroski"><thead><tr><th>Piotroski Test (FY{esc(piotroski["period"][:4])} vs. FY{esc(piotroski["prior_period"][:4])})</th><th class="num">Result</th><th>Piotroski Test</th><th class="num">Result</th></tr></thead>'
            f'<tbody>{"".join(paired)}</tbody></table></div>'
        )
    if beneish.get("components"):
        bc = beneish["components"]
        forensic_html += (
            '<p class="cap"><b>Beneish M-Score Components:</b> '
            + " · ".join(f"<code>{k}</code> {v:.2f}" for k, v in bc.items())
            + f' ({beneish["imputed"]} neutral stand-in(s)). [F]</p>'
        )

    # Fincept QuantStats Risk Table (with local 3Y bar fallback vs SPX & Sector ETF so every ticker is populated)
    qs_html = ""
    qs_spy = quantstats_wrap.get("vs_spy") if isinstance(quantstats_wrap, dict) else None
    qs_sec = quantstats_wrap.get("vs_sector") if isinstance(quantstats_wrap, dict) else None
    spx_bars = load_bars_csv(bars_dir / "SPX.csv")

    def _local_rel(s_bars: List[Dict[str, Any]], b_bars: List[Dict[str, Any]], rf_ann: float) -> Dict[str, Optional[float]]:
        bm = {b["date"]: b["close"] for b in b_bars if b["close"] > 0}
        al = [(b["date"], b["close"], bm[b["date"]]) for b in s_bars if b["date"] in bm and b["close"] > 0][-756:]
        if len(al) < 40:
            return {}
        sr = [al[i][1] / al[i - 1][1] - 1.0 for i in range(1, len(al))]
        br = [al[i][2] / al[i - 1][2] - 1.0 for i in range(1, len(al))]
        ms, mb = statistics.mean(sr), statistics.mean(br)
        vb = sum((x - mb) ** 2 for x in br) / (len(br) - 1)
        vs = sum((x - ms) ** 2 for x in sr) / (len(sr) - 1)
        cov = sum((a - ms) * (b - mb) for a, b in zip(sr, br)) / (len(sr) - 1)
        if vb <= 0 or vs <= 0:
            return {}
        beta_v = cov / vb
        corr_v = cov / math.sqrt(vs * vb)
        rf_d = (1.0 + rf_ann) ** (1.0 / 252.0) - 1.0
        alpha_v = ((ms - rf_d) - beta_v * (mb - rf_d)) * 252.0
        up_p = [a for a, b in zip(sr, br) if b > 0]
        up_b = [b for b in br if b > 0]
        dn_p = [a for a, b in zip(sr, br) if b < 0]
        dn_b = [b for b in br if b < 0]
        up_cap = (statistics.mean(up_p) / statistics.mean(up_b)) if (up_p and statistics.mean(up_b) != 0) else None
        dn_cap = (statistics.mean(dn_p) / statistics.mean(dn_b)) if (dn_p and statistics.mean(dn_b) != 0) else None
        return {"beta": beta_v, "alpha": alpha_v, "correlation": corr_v, "r_squared": corr_v * corr_v, "up_capture": up_cap, "down_capture": dn_cap}

    def _local_qs(s_bars: List[Dict[str, Any]], rf_ann: float) -> Dict[str, Any]:
        sl = s_bars[-756:]
        if len(sl) < 60:
            return {}
        rs = [sl[i]["close"] / sl[i - 1]["close"] - 1.0 for i in range(1, len(sl)) if sl[i - 1]["close"] > 0]
        if len(rs) < 50:
            return {}
        tot = sl[-1]["close"] / sl[0]["close"] - 1.0
        yrs = len(rs) / 252.0
        cagr = (1.0 + tot) ** (1.0 / yrs) - 1.0 if (1.0 + tot) > 0 and yrs > 0 else None
        vol = statistics.stdev(rs) * math.sqrt(252.0)
        rf_d = (1.0 + rf_ann) ** (1.0 / 252.0) - 1.0
        sharpe = ((statistics.mean(rs) - rf_d) / statistics.stdev(rs)) * math.sqrt(252.0) if statistics.stdev(rs) > 0 else None
        dn = [r for r in rs if r < 0]
        ddev = math.sqrt(sum(r * r for r in dn) / len(rs)) * math.sqrt(252.0) if dn else None
        sortino = ((statistics.mean(rs) - rf_d) * 252.0 / ddev) if (ddev and ddev > 0) else None
        pk, mdd = sl[0]["close"], 0.0
        for b in sl:
            pk = max(pk, b["close"])
            mdd = min(mdd, b["close"] / pk - 1.0)
        calmar = (cagr / abs(mdd)) if (cagr is not None and mdd < 0) else None
        srt = sorted(rs)
        var95 = srt[max(0, int(0.05 * len(srt)))]
        return {
            "performance": {"annualized_return": cagr, "total_return": tot},
            "risk": {"annualized_volatility": vol, "max_drawdown": mdd, "var_95_daily": var95},
            "ratios": {"sharpe_ratio": sharpe, "sortino_ratio": sortino, "calmar_ratio": calmar},
            "distribution": {"win_rate": sum(1 for r in rs if r > 0) / len(rs)},
            "drawdowns": [],
        }

    rf_ann = dcf.get("rf") or 0.043
    qs_core = qs_spy if (isinstance(qs_spy, dict) and qs_spy.get("performance")) else _local_qs(bars, rf_ann)
    if isinstance(qs_core, dict) and qs_core.get("performance"):
        perf = qs_core.get("performance") or {}
        rsk = qs_core.get("risk") or {}
        rat = qs_core.get("ratios") or {}
        dist = qs_core.get("distribution") or {}
        rel_spy = (qs_spy.get("relative") if isinstance(qs_spy, dict) else None) or _local_rel(bars, spx_bars, rf_ann)
        rel_sec = (qs_sec.get("relative") if isinstance(qs_sec, dict) else None) or _local_rel(bars, etf_bars, rf_ann)
        dds = (qs_core.get("drawdowns") or [])[:3]
        qs_src = "Fincept <code>quantstats_analysis.py</code>" if (isinstance(qs_spy, dict) and qs_spy.get("performance")) else "Tabula/Fincept 3Y Daily Bars"
        qs_html = f"""
<h3>Fincept QuantStats 3-Year Risk &amp; Factor Profile</h3>
<div class="bm-table-wrap"><table class="tbl-qs">
  <thead><tr><th>Return &amp; Risk</th><th class="num">Value</th><th>vs. SPX / SPY (3Y)</th><th class="num">Value</th><th>vs. {esc(etf_tk)} (3Y)</th><th class="num">Value</th></tr></thead>
  <tbody>
    <tr><td>3Y Annualized Return (Total)</td><td class="num">{fmt_pct(perf.get("annualized_return") or perf.get("cagr"), is_ratio=True)} <span class="muted">({fmt_pct_plain(perf.get("total_return"), is_ratio=True, digits=0)})</span></td><td>Realized Beta</td><td class="num">{fmt_num(rel_spy.get("beta"), 2)}</td><td>Realized Beta</td><td class="num">{fmt_num(rel_sec.get("beta"), 2)}</td></tr>
    <tr><td>Annualized Volatility · VaR 95%</td><td class="num">{fmt_pct(rsk.get("annualized_volatility") or rsk.get("volatility"), is_ratio=True, signed=False)} · {fmt_pct_plain(rsk.get("var_95_daily"), is_ratio=True)}</td><td>Jensen Alpha</td><td class="num">{fmt_pct(rel_spy.get("alpha"), is_ratio=True)}</td><td>Jensen Alpha</td><td class="num">{fmt_pct(rel_sec.get("alpha"), is_ratio=True)}</td></tr>
    <tr><td>Sharpe / Sortino</td><td class="num">{fmt_num(rat.get("sharpe_ratio") or rat.get("sharpe"), 2)} / {fmt_num(rat.get("sortino_ratio") or rat.get("sortino"), 2)}</td><td>Correlation / R²</td><td class="num">{fmt_num(rel_spy.get("correlation"), 2)} / {fmt_pct_plain(rel_spy.get("r_squared"), is_ratio=True, signed=False, digits=0)}</td><td>Correlation / R²</td><td class="num">{fmt_num(rel_sec.get("correlation"), 2)} / {fmt_pct_plain(rel_sec.get("r_squared"), is_ratio=True, signed=False, digits=0)}</td></tr>
    <tr><td>Max Drawdown / Calmar</td><td class="num">{fmt_pct(rsk.get("max_drawdown"), is_ratio=True)} / {fmt_num(rat.get("calmar_ratio") or rat.get("calmar"), 2)}</td><td>Up / Down Capture</td><td class="num">{fmt_num(rel_spy.get("up_capture"), 2)} / {fmt_num(rel_spy.get("down_capture"), 2)}</td><td>Up / Down Capture</td><td class="num">{fmt_num(rel_sec.get("up_capture"), 2)} / {fmt_num(rel_sec.get("down_capture"), 2)}</td></tr>
  </tbody>
</table></div>"""
        if dds:
            dd_str = " · ".join(f"{d['depth']*100:.1f}% ({d['start']} → {d['trough']}, {d['days']}d{', open' if not d.get('end') else ''})" for d in dds if d.get("depth") is not None)
            qs_html += f'<p class="cap"><b>Worst 3-Year Drawdowns ({qs_src}):</b> {esc(dd_str)}. Win rate: {fmt_pct_plain(dist.get("win_rate"), is_ratio=True, signed=False)}. [F]</p>'
        else:
            qs_html += f'<p class="cap"><b>Risk Basis:</b> Computed over trailing 3 years via {qs_src}. Daily win rate: {fmt_pct_plain(dist.get("win_rate"), is_ratio=True, signed=False)}. [F/T]</p>'

    # ══════════════════════════════════════════════════════════════════════════
    # §7. MULTI-TIMEFRAME TECHNICAL, ICHIMOKU & PATTERN-ANNOTATED CANDLESTICKS
    # ══════════════════════════════════════════════════════════════════════════
    price_levels: List[Tuple[str, float]] = []
    if rets.get("hi52"):
        price_levels.append(("52W High", rets["hi52"]))
    if rets.get("lo52"):
        price_levels.append(("52W Low", rets["lo52"]))
    if tech_snap.get("kijun"):
        price_levels.append(("Kijun-sen", tech_snap["kijun"]))

    # Compute Scenario Data & Pattern Packs FIRST so detected patterns are drawn DIRECTLY ON the candlestick charts!
    gold_scenario_data = _build_ratio_scenario_dict("Gold (oz)", gold_spot, px_div_gold, st_gold, near_step=100.0, bracket_step=500.0)
    etf_spot = etf_bars[-1]["close"] if etf_bars else None
    px_div_etf = (px / etf_spot) if (px and etf_spot and etf_spot > 0) else None
    etf_scenario_data = _build_ratio_scenario_dict(etf_tk, etf_spot, px_div_etf, st_etf)
    peer_spot = peer_bars[-1]["close"] if peer_bars else None
    px_div_peer = (px / peer_spot) if (px and peer_spot and peer_spot > 0) else None
    peer_scenario_data = _build_ratio_scenario_dict(peer_tk, peer_spot, px_div_peer, st_peer) if peer_tk else None

    tabula_slug = safe_tk.lower()
    nom_pat_pack = _summarize_tabula_patterns(f"{tk_u} Nominal", bars, px, unit="$")
    etf_pat_pack = _summarize_tabula_patterns(
        f"{tk_u} ÷ {etf_tk}",
        _ratio_pts_to_bars(etf_ratio_pts),
        px_div_etf,
        unit="x",
        bench_scenarios=(etf_scenario_data or {}).get("scenarios"),
    )
    gold_pat_pack = _summarize_tabula_patterns(
        f"{tk_u} ÷ Gold",
        _ratio_pts_to_bars(gold_ratio_pts),
        px_div_gold,
        unit=" oz",
        bench_scenarios=(gold_scenario_data or {}).get("scenarios"),
    )
    nom_pat_card = _render_tabula_pattern_card(nom_pat_pack, tabula_slug, "-weekly", "Open Nominal in Tabula ↗", chart_id="ichi-nominal")
    etf_pat_card = _render_tabula_pattern_card(etf_pat_pack, tabula_slug, "-weekly", "Open in Tabula ↗", chart_id="ratio-etf")
    gold_pat_card = _render_tabula_pattern_card(gold_pat_pack, tabula_slug, "-gold-monthly", "Open ÷ Gold in Tabula ↗", chart_id="ratio-gold")

    interactive_charts: Dict[str, Any] = {}
    nom_ic = _build_interactive_chart_cfg(
        "ichi-nominal",
        f"{tk_u} — Nominal Candlesticks, Ichimoku & Auto-Laid Patterns",
        bars,
        unit="$",
        is_ratio=False,
        pat_pack=nom_pat_pack,
        levels=price_levels[:4],
        default_tf="d",
        default_scale="lin",
        default_range="1Y",
        default_ind={"ichi": True, "ma": True, "rsi": True, "macd": True},
        tabula_href=f"../../../tabula/#{tabula_slug}-weekly",
    )
    if nom_ic:
        interactive_charts["ichi-nominal"] = nom_ic
        classical_pats = [p for p in nom_ic["patterns"] if p.get("kind") in ("reg-channel", "reg-envelope", "double-bottom", "double-top", "triangle-wedge")]
        tripeak_pats = [p for p in nom_ic["patterns"] if p.get("kind") in ("tri-peak-bottom", "tri-peak-top")]
        if classical_pats:
            interactive_charts["pat-classical"] = {
                "id": "pat-classical",
                "title": f"{tk_u} — Classical Pattern Scanner (Grouped by Projection Thesis)",
                "unit": "$",
                "is_ratio": False,
                "default_tf": "d",
                "default_scale": "lin",
                "default_range": "6M",
                "default_indicators": {"ichi": False, "ma": True, "rsi": False, "macd": False},
                "tabula_href": f"../../../tabula/#{tabula_slug}-weekly",
                "bars_ref": "ichi-nominal",
                "levels": nom_ic["levels"],
                "patterns": classical_pats,
            }
        if tripeak_pats:
            interactive_charts["pat-tripeak"] = {
                "id": "pat-tripeak",
                "title": f"{tk_u} — Tri-Peak Fractal Scanner (Accumulation Base vs. Exhaustion Top)",
                "unit": "$",
                "is_ratio": False,
                "default_tf": "d",
                "default_scale": "lin",
                "default_range": "1Y",
                "default_indicators": {"ichi": False, "ma": False, "rsi": False, "macd": False},
                "tabula_href": f"../../../tabula/#{tabula_slug}-weekly",
                "bars_ref": "ichi-nominal",
                "levels": [],
                "patterns": tripeak_pats,
            }

    ichi_svg_raw = mc.svg_ichimoku_price_rsi_macd(tk_u, bars, levels=price_levels[:2], window=252, pattern_pack=nom_pat_pack)
    ichi_svg = _wrap_interactive_chart("ichi-nominal", ichi_svg_raw, "ichi-nominal" in interactive_charts)

    # "What Is Marked, and What Each Mark Is Worth" Table
    marks_rows = []
    if rets.get("hi52") and px:
        marks_rows.append(("52-Week High", f"{fmt_money(rets['hi52'])} ({esc(rets.get('hi52_date'))})", fmt_pct((px/rets["hi52"]-1)*100), "Overhead structural cap / breakout threshold"))
    if tech_snap.get("sma50") and px:
        marks_rows.append(("50-Day SMA", fmt_money(tech_snap["sma50"]), fmt_pct((px/tech_snap["sma50"]-1)*100), "Intermediate swing trend pivot"))
    if tech_snap.get("sma200") and px:
        marks_rows.append(("200-Day SMA", fmt_money(tech_snap["sma200"]), fmt_pct((px/tech_snap["sma200"]-1)*100), "Primary secular trend / invalidation line"))
    if tech_snap.get("span_a") and tech_snap.get("span_b"):
        top_k, bot_k = max(tech_snap["span_a"], tech_snap["span_b"]), min(tech_snap["span_a"], tech_snap["span_b"])
        marks_rows.append(("Ichimoku Kumo Cloud", f"{fmt_money(bot_k)} – {fmt_money(top_k)}", "—", esc(tech_snap.get("cloud_posture") or "")))
    if tech_snap.get("rsi14") is not None:
        rsi_st = "Overbought (>70)" if tech_snap["rsi14"] >= 70 else ("Oversold (<30)" if tech_snap["rsi14"] <= 30 else ("Bullish momentum (>50)" if tech_snap["rsi14"] >= 50 else "Sub-midline (<50)"))
        ma_s = f" vs. MA {tech_snap['rsi_ma14']:.1f}" if tech_snap.get("rsi_ma14") else ""
        marks_rows.append(("RSI (14)", f"{tech_snap['rsi14']:.1f}{ma_s}", "—", rsi_st))
    if tech_snap.get("macd") is not None and tech_snap.get("macd_signal") is not None:
        m_st = "Bullish histogram (>0)" if (tech_snap.get("macd_hist") or 0) >= 0 else "Bearish histogram (<0)"
        marks_rows.append(("MACD (12, 26, 9)", f"{tech_snap['macd']:.2f} / Sig {tech_snap['macd_signal']:.2f}", "—", m_st))
    if rets.get("lo52") and px:
        marks_rows.append(("52-Week Low", f"{fmt_money(rets['lo52'])} ({esc(rets.get('lo52_date'))})", fmt_pct((px/rets["lo52"]-1)*100), "Structural cycle floor"))
    if tp_result:
        marks_rows.append(("Tri-Peak Fractals (180d)", f"{len(tp_result.get('tops', []))} Top / {len(tp_result.get('bottoms', []))} Bottom", "—", "Harmonic 3-peak structural rhythm"))
    if ta_info and ta_info.get("signals"):
        marks_rows.append(("Tabula Signals", esc(", ".join(ta_info["signals"][:5])), "—", esc(ta_info.get("trend") or "Active automated signal")))

    marks_html = (
        '<div class="bm-table-wrap"><table class="tbl-marks"><thead><tr><th>Marked Structure / Indicator</th><th class="num">Level / Reading</th><th class="num">vs. Spot</th><th>Analytical Role [T]</th></tr></thead><tbody>'
        + "".join(f'<tr><td>{esc(a)}</td><td class="num">{b}</td><td class="num">{c}</td><td>{d}</td></tr>' for a, b, c, d in marks_rows)
        + '</tbody></table></div>'
    ) if marks_rows else ""

    # ══════════════════════════════════════════════════════════════════════════
    # §8. HARD-ASSET, SECTOR & PEER-PAIR RATIOS + INDEXED DIVERGENCE
    # ══════════════════════════════════════════════════════════════════════════
    # Single-axis indexed divergence (base = 100 — never dual y-axes)
    div_series: List[Tuple[str, str, List[Tuple[str, float]]]] = [
        (tk_u, "var(--red)", [(b["date"], b["close"]) for b in bars]),
        ("Gold", "var(--gold)", [(b["date"], b["close"]) for b in gold_bars]),
    ]
    if etf_bars:
        div_series.append((etf_tk, "var(--azure)", [(b["date"], b["close"]) for b in etf_bars]))
    elif wti_bars:
        div_series.append(("WTI", "var(--azure)", [(b["date"], b["close"]) for b in wti_bars]))
    divergence_svg = mc.svg_indexed_divergence(f"1-Year Indexed Divergence: {tk_u} vs. Gold &amp; {etf_tk if etf_bars else 'WTI'}", div_series)

    # TK / Gold SVG (with detected Gold-ratio patterns drawn directly onto candlesticks!)
    gold_floor = st_gold.get("ratio_min")
    gold_trig = st_gold.get("ratio_max")
    gold_lvls = [(l, v) for l, v in [("Cycle Floor", gold_floor), ("Cycle Cap", gold_trig)] if v]
    gold_ic = _build_interactive_chart_cfg(
        "ratio-gold",
        f"{tk_u} ÷ Gold Ratio (oz per share) — Interactive Patterns & Targets",
        gold_ratio_ohlc,
        unit=" oz",
        is_ratio=True,
        pat_pack=gold_pat_pack,
        levels=gold_lvls,
        default_tf="w",
        default_scale="log",
        default_range="2Y",
        default_ind={"ichi": False, "ma": True, "rsi": False, "macd": False},
        tabula_href=f"../../../tabula/#{tabula_slug}-gold-monthly",
    )
    if gold_ic:
        interactive_charts["ratio-gold"] = gold_ic
    gold_ratio_svg_raw = mc.svg_ratio_panel(f"{tk_u} ÷ Gold Ratio (oz per share)", gold_ratio_pts, " oz", floor_val=gold_floor, trigger_val=gold_trig, log_scale=True, ohlc_bars=gold_ratio_ohlc, pattern_pack=gold_pat_pack)
    gold_ratio_svg = _wrap_interactive_chart("ratio-gold", gold_ratio_svg_raw, "ratio-gold" in interactive_charts)

    def _render_scenario_matrix_html(title: str, sym_label: str, unit_suffix: str, sc_data: Optional[Dict[str, Any]], note: str) -> str:
        if not sc_data:
            return ""
        # Deduplicate columns while preserving chronological price order (Below, Nearest, Spot if distinct, Above)
        seen_p = set()
        ordered_cols = []
        for c in sorted(sc_data["columns"], key=lambda x: x["bench_price"]):
            p = c["bench_price"]
            if p in seen_p:
                continue
            seen_p.add(p)
            tag = " (Spot)" if abs(p - sc_data["spot_benchmark"]) < 0.01 else (
                " (-500)" if c["label"].startswith("Below") and "500" in c["label"] else (
                    " (+500)" if c["label"].startswith("Above") and "500" in c["label"] else (
                        " (Near 100)" if c["label"].startswith("Nearest") and "100" in c["label"] else ""
                    )
                )
            )
            ordered_cols.append((p, tag))
        hdrs = "".join(f'<th class="num">{esc(sym_label)} ${p:,.0f}{tag}</th>' if p >= 100 else f'<th class="num">{esc(sym_label)} ${p:,.2f}{tag}</th>' for p, tag in ordered_cols)
        trs = []
        for r in sc_data["rows"]:
            cls = ' class="subject-row"' if "Current" in r["boundary"] else ""
            rv = r["ratio"]
            cells = "".join(f'<td class="num">{fmt_money(rv * p)}</td>' for p, _ in ordered_cols)
            r_fmt = f"{rv:.4f}{unit_suffix}" if rv < 1 else f"{rv:.3f}{unit_suffix}"
            trs.append(f'<tr{cls}><td>{esc(r["boundary"])}</td><td class="num">{r_fmt}</td>{cells}</tr>')
        return (
            f'<h3>{esc(title)}</h3>'
            f'<div class="bm-table-wrap"><table class="tbl-matrix"><thead><tr><th>Ratio Boundary</th><th class="num">{esc(tk_u)}/{esc(sym_label)}</th>{hdrs}</tr></thead>'
            f'<tbody>{"".join(trs)}</tbody></table></div>'
            f'<p class="cap">{note}</p>'
        )

    gold_matrix_html = _render_scenario_matrix_html(
        f"{tk_u} ÷ Gold Scenario Matrix — Implied Nominal Share Price",
        "Au",
        " oz",
        gold_scenario_data,
        f"<b>Reading the Matrix:</b> Translates structural {esc(tk_u)}/Gold ratio boundaries into nominal USD prices across dynamic Gold scenarios (nearest multiple of $500 below spot, nearest $100, live spot, and nearest multiple of $500 above spot; arithmetic identity: Share Price = Ratio × Gold).",
    )
    etf_matrix_html = _render_scenario_matrix_html(
        f"{tk_u} ÷ {etf_tk} Benchmark Ratio Scenario Matrix",
        etf_tk,
        "x",
        etf_scenario_data,
        f"<b>Reading the Matrix:</b> Translates {esc(tk_u)} ÷ {esc(etf_tk)} ratio boundaries into implied nominal share prices across clean {esc(etf_tk)} price levels below, near, and above spot.",
    )
    etf_lvls = [(l, v) for l, v in [("Cycle Floor", st_etf.get("ratio_min")), ("Cycle Cap", st_etf.get("ratio_max"))] if v]
    etf_ic = _build_interactive_chart_cfg(
        "ratio-etf",
        f"{tk_u} ÷ {etf_tk} Sector Relative Ratio — Interactive Patterns & Targets",
        etf_ratio_ohlc,
        unit="x",
        is_ratio=True,
        pat_pack=etf_pat_pack,
        levels=etf_lvls,
        default_tf="w",
        default_scale="log",
        default_range="2Y",
        default_ind={"ichi": False, "ma": True, "rsi": False, "macd": False},
        tabula_href=f"../../../tabula/#{tabula_slug}-weekly",
    ) if len(etf_ratio_pts) >= 20 else None
    if etf_ic:
        interactive_charts["ratio-etf"] = etf_ic
    etf_ratio_svg_raw = mc.svg_ratio_panel(f"{tk_u} ÷ {etf_tk} Sector Relative Ratio", etf_ratio_pts, "x", floor_val=st_etf.get("ratio_min"), trigger_val=st_etf.get("ratio_max"), log_scale=True, ohlc_bars=etf_ratio_ohlc, pattern_pack=etf_pat_pack) if len(etf_ratio_pts) >= 20 else ""
    etf_ratio_svg = _wrap_interactive_chart("ratio-etf", etf_ratio_svg_raw, "ratio-etf" in interactive_charts)

    peer_pat_pack = _summarize_tabula_patterns(f"{tk_u} ÷ {peer_tk}", peer_ratio_ohlc, px_div_peer, unit="x", bench_scenarios=(peer_scenario_data or {}).get("scenarios")) if (peer_tk and len(peer_ratio_ohlc) >= 35 and px_div_peer) else None
    peer_lvls = [(l, v) for l, v in [("Cycle Floor", st_peer.get("ratio_min")), ("Cycle Cap", st_peer.get("ratio_max"))] if v]
    peer_ic = _build_interactive_chart_cfg(
        "ratio-peer",
        f"Primary Peer Pair: {tk_u} ÷ {peer_tk} — Interactive Patterns & Targets",
        peer_ratio_ohlc,
        unit="x",
        is_ratio=True,
        pat_pack=peer_pat_pack,
        levels=peer_lvls,
        default_tf="w",
        default_scale="log",
        default_range="2Y",
        default_ind={"ichi": False, "ma": True, "rsi": False, "macd": False},
        tabula_href=f"../../../tabula/#{tabula_slug}-weekly",
    ) if (peer_tk and len(peer_ratio_pts) >= 20) else None
    if peer_ic:
        interactive_charts["ratio-peer"] = peer_ic
    peer_ratio_svg_raw = mc.svg_ratio_panel(f"Primary Peer Pair: {tk_u} ÷ {peer_tk}", peer_ratio_pts, "x", floor_val=st_peer.get("ratio_min"), trigger_val=st_peer.get("ratio_max"), log_scale=True, ohlc_bars=peer_ratio_ohlc, pattern_pack=peer_pat_pack) if (peer_tk and len(peer_ratio_pts) >= 20) else ""
    peer_ratio_svg = _wrap_interactive_chart("ratio-peer", peer_ratio_svg_raw, "ratio-peer" in interactive_charts)

    silver_pat_pack = _summarize_tabula_patterns(f"{tk_u} ÷ Silver", silver_ratio_ohlc, px_div_silver, unit=" oz") if (sub.get("key") == "refining" and len(silver_ratio_ohlc) >= 35 and px_div_silver) else None
    silver_ratio_svg_raw = mc.svg_ratio_panel(f"{tk_u} ÷ Silver Ratio (oz per share — Real Refining Value Lens)", silver_ratio_pts, " oz", log_scale=True, ohlc_bars=silver_ratio_ohlc, pattern_pack=silver_pat_pack) if (sub.get("key") == "refining" and len(silver_ratio_pts) >= 20) else ""

    # Secondary ratio charts (all rendered as Interactive Weekly OHLC Candlesticks with print SVG fallback!)
    secondary_ratio_svgs = []
    if etf_ratio_svg:
        secondary_ratio_svgs.append(etf_ratio_svg)
    if etf_pat_card:
        secondary_ratio_svgs.append(etf_pat_card)
    if etf_matrix_html:
        secondary_ratio_svgs.append(etf_matrix_html)
    if peer_ratio_svg:
        secondary_ratio_svgs.append(peer_ratio_svg)
    if silver_ratio_svg_raw:
        sil_ic = _build_interactive_chart_cfg(
            "ratio-comm",
            f"{tk_u} ÷ Silver Ratio (oz per share) — Interactive Patterns & Targets",
            silver_ratio_ohlc, unit=" oz", is_ratio=True, pat_pack=silver_pat_pack,
            default_tf="w", default_scale="log", default_range="2Y",
            default_ind={"ichi": False, "ma": True, "rsi": False, "macd": False},
            tabula_href=f"../../../tabula/#{tabula_slug}-weekly",
        )
        if sil_ic:
            interactive_charts["ratio-comm"] = sil_ic
        secondary_ratio_svgs.append(_wrap_interactive_chart("ratio-comm", silver_ratio_svg_raw, "ratio-comm" in interactive_charts))
    elif sub.get("primary_commodity") == "NG" and len(ng_ratio_pts) >= 20:
        px_div_ng = (px / ng_spot) if (px and ng_spot and ng_spot > 0) else None
        ng_pat_pack = _summarize_tabula_patterns(f"{tk_u} ÷ Henry Hub NG", ng_ratio_ohlc, px_div_ng, unit=" MMBtu") if (len(ng_ratio_ohlc) >= 35 and px_div_ng) else None
        ng_ic = _build_interactive_chart_cfg(
            "ratio-comm",
            f"{tk_u} ÷ Henry Hub Natural Gas Ratio — Interactive Patterns & Targets",
            ng_ratio_ohlc, unit=" MMBtu", is_ratio=True, pat_pack=ng_pat_pack,
            default_tf="w", default_scale="log", default_range="2Y",
            default_ind={"ichi": False, "ma": True, "rsi": False, "macd": False},
            tabula_href=f"../../../tabula/#{tabula_slug}-weekly",
        )
        if ng_ic:
            interactive_charts["ratio-comm"] = ng_ic
        ng_svg_raw = mc.svg_ratio_panel(f"{tk_u} ÷ Henry Hub Natural Gas Ratio", ng_ratio_pts, " MMBtu", log_scale=True, ohlc_bars=ng_ratio_ohlc, pattern_pack=ng_pat_pack)
        secondary_ratio_svgs.append(_wrap_interactive_chart("ratio-comm", ng_svg_raw, "ratio-comm" in interactive_charts))
    elif len(wti_ratio_pts) >= 20:
        wti_pat_pack = _summarize_tabula_patterns(f"{tk_u} ÷ WTI Crude", wti_ratio_ohlc, px_div_wti, unit=" bbl") if (len(wti_ratio_ohlc) >= 35 and px_div_wti) else None
        wti_ic = _build_interactive_chart_cfg(
            "ratio-comm",
            f"{tk_u} ÷ WTI Crude Ratio (barrels per share) — Interactive Patterns & Targets",
            wti_ratio_ohlc, unit=" bbl", is_ratio=True, pat_pack=wti_pat_pack,
            default_tf="w", default_scale="log", default_range="2Y",
            default_ind={"ichi": False, "ma": True, "rsi": False, "macd": False},
            tabula_href=f"../../../tabula/#{tabula_slug}-weekly",
        )
        if wti_ic:
            interactive_charts["ratio-comm"] = wti_ic
        wti_svg_raw = mc.svg_ratio_panel(f"{tk_u} ÷ WTI Crude Ratio (barrels per share)", wti_ratio_pts, " bbl", log_scale=True, ohlc_bars=wti_ratio_ohlc, pattern_pack=wti_pat_pack)
        secondary_ratio_svgs.append(_wrap_interactive_chart("ratio-comm", wti_svg_raw, "ratio-comm" in interactive_charts))

    interactive_charts_json = json.dumps({"ticker": tk_u, "charts": interactive_charts}, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")

    # Commodity & Benchmark Statistical Table (Correlation, CV, Relative Spread)
    bench_stat_rows = []
    for lbl, st in [
        ("Gold (Hard-Asset Anchor)", st_gold),
        ("WTI Crude Oil", st_wti),
        ("Henry Hub Natural Gas", st_ng),
        (f"{etf_tk} Sector ETF", st_etf),
        (f"{peer_tk} Primary Peer" if peer_tk else "Peer", st_peer),
    ]:
        if not st:
            continue
        bench_stat_rows.append(
            f'<tr><td>{esc(lbl)}</td>'
            f'<td class="num">{fmt_num(st.get("corr"), 2)}</td>'
            f'<td class="num">{fmt_pct(st.get("stock_chg_pct"))}</td>'
            f'<td class="num">{fmt_pct(st.get("bench_chg_pct"))}</td>'
            f'<td class="num">{fmt_pct(st.get("ratio_chg_pct"))}</td>'
            f'<td class="num">{fmt_num(st.get("ratio_cv"), 3)}</td></tr>'
        )
    bench_stats_html = (
        '<h3>1-Year Cross-Asset Correlation, Divergence &amp; Ratio Dispersion</h3>'
        '<div class="bm-table-wrap"><table class="tbl-matrix"><thead><tr><th>Benchmark</th><th class="num">Daily Corr.</th><th class="num">Stock 1Y</th><th class="num">Bench 1Y</th><th class="num">Ratio Chg</th><th class="num">Ratio CV</th></tr></thead>'
        f'<tbody>{"".join(bench_stat_rows)}</tbody></table></div>'
    ) if bench_stat_rows else ""

    # Live commodity tape summary
    comm_chips = []
    if wti_spot: comm_chips.append(f"WTI {fmt_money(wti_spot)}/bbl")
    if brent_spot: comm_chips.append(f"Brent {fmt_money(brent_spot)}/bbl")
    if ng_spot: comm_chips.append(f"Henry Hub {fmt_money(ng_spot)}/MMBtu")
    if gold_spot: comm_chips.append(f"Gold {fmt_money(gold_spot, 0)}/oz")
    if silver_spot: comm_chips.append(f"Silver {fmt_money(silver_spot)}/oz")
    if rf_pct: comm_chips.append(f"US 10Y {rf_pct:.2f}%")
    if m2_map:
        m2_d = sorted(m2_map.keys())[-1]
        comm_chips.append(f"M2SL ${m2_map[m2_d]:,.0f}B ({m2_d})")

    # ══════════════════════════════════════════════════════════════════════════
    # §9. WHAT EVERYONE ELSE EXPECTS & PEER VALUATION MATRIX
    # ══════════════════════════════════════════════════════════════════════════
    consensus_html = ""
    t_lo, t_mean, t_hi = num(info.get("target_low_price")), num(info.get("target_mean_price")), num(info.get("target_high_price"))
    if t_mean is not None or info.get("recommendation_key"):
        consensus_html = (
            f'<div class="optio"><h3>Sell-Side Street Expectations (Consensus Data Only — Not a Recommendation)</h3>'
            f'<p>Consensus rating: <strong>{esc(str(info.get("recommendation_key") or "—").upper())}</strong> '
            f'(mean score {fmt_num(info.get("recommendation_mean"), 2)} across <strong>{int(n_analysts) if n_analysts else "—"}</strong> analysts). '
            f'Street target range: Low <strong>{fmt_money(t_lo)}</strong> · Mean <strong>{fmt_money(t_mean)}</strong> '
            + (f'({fmt_pct((t_mean/px - 1)*100)} vs. spot)' if (t_mean and px) else "")
            + f' · High <strong>{fmt_money(t_hi)}</strong>. '
            + (f'Short interest: {fmt_pct_plain(info.get("short_percent_of_float"), is_ratio=True, signed=False)} of float ({fmt_num(info.get("short_ratio"), 1)} days to cover). ' if info.get("short_percent_of_float") else "")
            + '<em>[F]</em></p></div>'
        )

    # Peer table + EV/EBITDA bar SVG
    peer_html = ""
    peer_ev_svg = ""
    if peers_list:
        p_rows = []
        ev_chart_rows = []
        for pr in peers_list:
            sym = str(pr.get("symbol") or "").upper()
            is_subj = sym == tk_u
            tr_cls = ' class="subject-row"' if is_subj else ""
            p_rows.append(
                f'<tr{tr_cls}>'
                f'<td><strong>{esc(sym)}</strong><br><span class="muted">{esc(str(pr.get("name") or "")[:28])}</span></td>'
                f'<td class="num">{fmt_money(pr.get("price"))}</td>'
                f'<td class="num">{fmt_big_usd(pr.get("market_cap_usd") or pr.get("market_cap"))}</td>'
                f'<td class="num">{fmt_x(pr.get("pe"))}</td>'
                f'<td class="num">{fmt_x(pr.get("forward_pe"))}</td>'
                f'<td class="num">{fmt_x(pr.get("ev_ebitda"))}</td>'
                f'<td class="num">{fmt_x(pr.get("pb"), 2)}</td>'
                f'<td class="num">{fmt_pct(pr.get("operating_margin"), is_ratio=True, signed=False)}</td>'
                f'<td class="num">{fmt_pct(pr.get("roe"), is_ratio=True, signed=False)}</td>'
                f'<td class="num">{fmt_pct(pr.get("dividend_yield_pct"), signed=False)}</td></tr>'
            )
            if num(pr.get("ev_ebitda")) is not None:
                ev_chart_rows.append((sym, float(pr["ev_ebitda"]), is_subj))
        p_rows.append(
            f'<tr class="median-row"><td><em>Peer Median (ex-{esc(tk_u)})</em></td>'
            f'<td class="num">—</td><td class="num">—</td>'
            f'<td class="num">{fmt_x(med_pe)}</td><td class="num">{fmt_x(med_fpe)}</td>'
            f'<td class="num">{fmt_x(med_ev)}</td><td class="num">{fmt_x(med_pb, 2)}</td>'
            f'<td class="num">{fmt_pct(med_om, is_ratio=True, signed=False)}</td>'
            f'<td class="num">{fmt_pct(med_roe, is_ratio=True, signed=False)}</td>'
            f'<td class="num">{fmt_pct(med_div, signed=False)}</td></tr>'
        )
        peer_html = (
            '<div class="bm-table-wrap"><table class="tbl-wide"><thead><tr>'
            '<th>Peer</th><th class="num">Price</th><th class="num">Mkt Cap</th><th class="num">P/E</th><th class="num">Fwd P/E</th>'
            '<th class="num">EV/EBITDA</th><th class="num">P/B</th><th class="num">Op Mgn</th><th class="num">ROE</th><th class="num">Div Yld</th>'
            f'</tr></thead><tbody>{"".join(p_rows)}</tbody></table></div>'
        )
        if ev_chart_rows:
            peer_ev_svg = mc.svg_hbars(f"EV/EBITDA Multiple: {tk_u} vs. Subsector Peers", ev_chart_rows, lambda v: f"{v:.1f}x", median_val=med_ev)

    # Earnings surprise table
    earn_rows_html = ""
    if earn_hist:
        rows_e = []
        for e in reversed(earn_hist[-10:]):
            rows_e.append(
                f'<tr><td>{esc(fmt_date(e.get("report_date")))}</td>'
                f'<td class="num">{fmt_money(e.get("eps_estimate"))}</td>'
                f'<td class="num">{fmt_money(e.get("eps_actual"))}</td>'
                f'<td class="num">{fmt_pct(e.get("surprise_pct"))}</td>'
                f'<td>{esc(e.get("date_source") or "reported")}</td></tr>'
            )
        earn_rows_html = (
            '<h3>Quarterly Earnings Estimate vs. Actual Surprise Record</h3>'
            '<div class="bm-table-wrap"><table class="tbl-matrix"><thead><tr><th>Report Date</th><th class="num">EPS Est.</th><th class="num">EPS Actual</th><th class="num">Surprise</th><th>Date Basis</th></tr></thead>'
            f'<tbody>{"".join(rows_e)}</tbody></table></div>'
        )

    # ══════════════════════════════════════════════════════════════════════════
    # §10. EVERYTHING THAT ACTUALLY HAPPENED, NEWEST FIRST (MASTER CHRONOLOGY)
    # ══════════════════════════════════════════════════════════════════════════
    chron: List[Dict[str, str]] = []
    seen_ch = set()

    def add_chron(dt: str, kind: str, title: str, src: str, tag: str, url: str = "") -> None:
        key = (dt, title[:64].lower())
        if not title or key in seen_ch:
            return
        seen_ch.add(key)
        chron.append({"date": fmt_date(dt), "kind": kind, "title": title, "src": src, "tag": tag, "url": url})

    # Primary SEC filings (10-K, 10-Q, 8-K, DEF 14A, 20-F, 6-K)
    key_forms = [f for f in sec_filings if isinstance(f, dict) and str(f.get("form") or "").upper() in {"10-K", "10-Q", "8-K", "20-F", "6-K", "DEF 14A", "S-3", "SC 13D", "SC 13G"}][:12]
    for fl in key_forms:
        u = fl.get("url") or fl.get("filingUrl") or fl.get("document_url") or ""
        desc = str(fl.get("primaryDocDescription") or fl.get("primaryDocument") or fl.get("accessionNumber") or "")
        add_chron(fl.get("filingDate"), "Corporate Filing", f"SEC Form {fl.get('form')} (period {fmt_date(fl.get('reportDate'))}): {desc[:70]}", "SEC EDGAR", "[V]", u)

    # Form 4 insiders (top 5)
    for ins in insiders[:5]:
        if isinstance(ins, dict):
            u = ins.get("filing_detail_url") or ins.get("document_url") or ""
            add_chron(ins.get("filing_date"), "Insider Form 4", f"Form {ins.get('form') or '4'} insider transaction report ({ins.get('accession_number') or ''})", "SEC EDGAR", "[V]", u)

    # Memoria letters
    for m in memoria_hits:
        add_chron(m.get("date", ""), "Memoria Letter", f"{m.get('subj', '')} — {m.get('text', '')[:130]}", m.get("src", "Memoria"), "[M]")

    # Fincept ticker news & global news
    for n in fincept_ticker_news:
        add_chron(n.get("published", ""), "Company / Market News", n.get("title", ""), n.get("source", "Fincept"), "[F]", n.get("url", ""))
    for n in fincept_global_news:
        if isinstance(n, dict) and (str(n.get("ticker") or "").upper() == tk_u or tk_u in [str(x).upper() for x in (n.get("tickers") or [])]):
            add_chron(n.get("published", ""), "Sector News", n.get("title", ""), n.get("source", "Fincept"), "[F]", n.get("url", ""))
    for n in (feed_news if isinstance(feed_news, list) else []):
        if isinstance(n, dict) and tk_u in [str(x).upper() for x in (n.get("tickers") or [])]:
            add_chron(n.get("ts", ""), "Desk Wire", n.get("summary") or n.get("text", ""), n.get("tier") or n.get("handle") or "Wire", "[S]", n.get("url", ""))

    # Load Public Nuntii, Deep News-Source Excerpts & Official Corporate Website Intel
    corp_intel = load_json_safe(REPO_ROOT / "data" / "briefs" / "corp_intel" / f"{safe_tk}.json", {})
    corp_site = (corp_intel.get("corporate_website") or {}) if isinstance(corp_intel, dict) else {}
    corp_ops_facts = [x for x in (corp_site.get("operations_facts") or []) if isinstance(x, dict) and x.get("text")]
    corp_prs = [x for x in (corp_site.get("press_releases") or []) if isinstance(x, dict) and x.get("title")]
    news_excerpts = [x for x in (corp_intel.get("news_source_excerpts") or []) if isinstance(x, dict) and x.get("excerpt")]
    nuntii_hits = [x for x in (corp_intel.get("nuntii_ticker_hits") or []) if isinstance(x, dict) and x.get("title")]
    nuntii_sector = [x for x in (corp_intel.get("nuntii_sector_context") or []) if isinstance(x, dict) and x.get("title")]

    for nh in nuntii_hits[:10]:
        add_chron(nh.get("date", ""), "Nuntii Wire", nh.get("title", ""), nh.get("source", "Nuntii"), "[N]", nh.get("url", ""))
    for pr in corp_prs[:6]:
        add_chron(pr.get("date", ""), "Corporate IR Release", pr.get("title", ""), "Company Website", "[IR]", pr.get("url", ""))

    chron.sort(key=lambda x: x["date"], reverse=True)
    chron_html = ""
    if chron:
        c_rows = []
        for it in chron[:30]:
            ttl = f'<a href="{esc(it["url"])}" target="_blank" rel="noopener">{esc(it["title"])}</a>' if it["url"] else esc(it["title"])
            c_rows.append(
                f'<tr><td>{esc(it["date"])}</td><td><span class="muted">{esc(it["kind"])}</span></td>'
                f'<td>{ttl}</td><td>{esc(it["src"])} <span class="tk">{esc(it["tag"])}</span></td></tr>'
            )
        chron_html = (
            '<div class="bm-table-wrap"><table class="tbl-chron"><thead><tr><th>Date</th><th>Category</th><th>Event / Filing</th><th>Source</th></tr></thead>'
            f'<tbody>{"".join(c_rows)}</tbody></table></div>'
        )
    else:
        chron_html = f'<p>No recent company filings or news captured; run <code>fincept_brief_prep.py --tickers {esc(tk_u)}</code>.</p>'

    # Build coherent, citation-linked synthesis of public news, developments.json, Nuntii & corporate website
    latest_q_cf = next((q for q in q_fins if q.get("operating_cash_flow") is not None), None) or (fys[0] if fys else {})
    news_synth = build_news_and_developments_synthesis(
        tk_u=tk_u,
        company_name=company_name,
        sub=sub,
        corp_intel=corp_intel if isinstance(corp_intel, dict) else {},
        developments=developments_all,
        fincept_ticker_news=fincept_ticker_news,
        fincept_global_news=fincept_global_news,
        feed_news=feed_news if isinstance(feed_news, list) else [],
        sec_filings=sec_filings,
        px=px,
        rets=rets,
        dstats=dstats,
        ppi_sid=ppi_sid,
        pe_ttm=pe_ttm,
        med_pe=med_pe,
        ev_ebitda=ev_ebitda,
        med_ev=med_ev,
        fcf_latest=num(latest_q_cf.get("fcf")) if isinstance(latest_q_cf, dict) else None,
        ocf_latest=num(latest_q_cf.get("operating_cash_flow")) if isinstance(latest_q_cf, dict) else None,
        rev_latest=num(latest_q_cf.get("revenue")) if isinstance(latest_q_cf, dict) else None,
    )
    corp_site_html = news_synth["ops_intel_html"]
    nuntii_news_html = news_synth["dev_arc_html"] + news_synth["sources_register_html"]

    # ══════════════════════════════════════════════════════════════════════════
    # §11. WHAT WOULD BREAK THIS (FALSIFICATION) & RATIOS WORTH RUNNING NEXT
    # ══════════════════════════════════════════════════════════════════════════
    break_items: List[str] = []
    if tech_snap.get("sma200"):
        break_items.append(f"<strong>Technical Trend Break:</strong> Weekly close below the 200-DMA ({fmt_money(tech_snap['sma200'])}) or breakdown beneath the Ichimoku Kumo cloud invalidates bullish momentum structure.")
    if st_gold.get("ratio_min") and gold_spot:
        break_items.append(f"<strong>Hard-Asset Floor Failure:</strong> {esc(tk_u)} ÷ Gold breaking its 1-year floor of <strong>{st_gold['ratio_min']:.4f} oz</strong> (≈ {fmt_money(st_gold['ratio_min']*gold_spot)} at spot gold, or {fmt_money(st_gold['ratio_min']*4500)} at $4,500 gold) signals nominal gains are purely fiat illusion.")
    if dcf.get("beta_flag"):
        norm_ps = (dcf.get("normalized_beta_dcf") or {}).get("per_share")
        break_items.append(f"<strong>Discount-Rate Repricing:</strong> If market beta mean-reverts toward energy-sector norms (0.75+), cost of equity rises from {dcf['ke_default']*100:.2f}% to {dcf['ke_norm']*100:.2f}% (DCF anchor {fmt_money(norm_ps)}), compressing multiple upside.")
    if pe_ttm and med_pe and pe_ttm > med_pe * 1.1:
        break_items.append(f"<strong>Valuation Compression:</strong> Multiple reversion from {pe_ttm:.1f}x P/E back to peer median ({med_pe:.1f}x) implies {((med_pe/pe_ttm)-1)*100:+.1f}% price drag absent offsetting EPS beats.")
    if piotroski.get("ok") and piotroski["score"] <= 5:
        break_items.append(f"<strong>Profitability Erosion:</strong> Piotroski F-Score is currently {piotroski['score']}/9; further margin or ROA contraction below 4/9 flags fundamental deterioration.")
    break_items.append(f"<strong>Subsector Macro Shock ({esc(sub['label'])}):</strong> Adverse move in {esc(sub['primary_commodity'])} realizations or {esc(sub['dominant_cost_hint'])} inflation that outpaces realized revenue in PPI-deflated terms.")

    next_ratios_rows = "".join(
        f'<tr><td><strong>{esc(r_name)}</strong></td><td>{esc(r_why)}</td></tr>'
        for r_name, r_why in (sub.get("key_ratios_next") or [])
    )

    # Render 2024-2026 SEC Operational Projects Timeline Card for §II
    proj_ctx = load_json_safe(REPO_ROOT / "data" / "briefs" / "projects" / f"{safe_tk}.json", {})
    proj_by_yr = proj_ctx.get("by_year") if isinstance(proj_ctx, dict) else {}
    projects_timeline_html = ""
    if isinstance(proj_by_yr, dict) and any(proj_by_yr.get(y) for y in ("2026", "2025", "2024")):
        yr_blocks = []
        for yr in ("2026", "2025", "2024"):
            items_yr = proj_by_yr.get(yr) or []
            if not items_yr:
                continue
            lis = "".join(
                f'<li><span class="muted">[{esc(it.get("source", "SEC"))}]</span> {esc(it.get("text", ""))}</li>'
                for it in items_yr[:5]
            )
            yr_blocks.append(f'<h4>{yr} Projects, Capital Programs &amp; Operational Milestones</h4><ul class="clean">{lis}</ul>')
        if yr_blocks:
            projects_timeline_html = (
                f'<div class="exemplum"><h3>2024–2026 Operational Projects &amp; SEC Filing Chronology</h3>'
                f'{"".join(yr_blocks)}</div>'
            )

    # Synthesize comprehensive multi-source Corporate Profile introduction (§II)
    enriched_profile = load_json_safe(REPO_ROOT / "data" / "briefs" / "profiles" / f"{safe_tk}.json", {})
    _rev_q_vals = [num(q.get("revenue")) for q in q_fins[:4] if num(q.get("revenue")) is not None]
    _latest_rev_ttm = (
        sum(_rev_q_vals) if len(_rev_q_vals) == 4
        else ((sum(_rev_q_vals) * (4.0 / len(_rev_q_vals))) if _rev_q_vals else (num(fys[0].get("revenue")) if fys else None))
    )
    _latest_q_lbl = str(q_fins[0].get("qkey") or q_fins[0].get("period_end") or "") if q_fins else ""
    profile_intro = build_corporate_profile_intro(
        tk_u=tk_u,
        company_name=company_name,
        sub=sub,
        profile=profile,
        info=info,
        corp_snap=corp_snap,
        corp_intel=corp_intel if isinstance(corp_intel, dict) else {},
        projects=proj_ctx if isinstance(proj_ctx, dict) else {},
        sec_xbrl=sec_xbrl if isinstance(sec_xbrl, dict) else {},
        enriched=enriched_profile,
        latest_rev_ttm=_latest_rev_ttm,
        latest_q_label=_latest_q_lbl,
        exchange=exchange,
    )
    _prof_hq = profile_intro.get("hq") or ", ".join(x for x in [profile.get("city"), profile.get("country")] if x) or "—"
    _prof_emp = profile_intro.get("employees") or profile.get("employees")
    _prof_web = profile_intro.get("website") or profile.get("website") or ""
    _prof_ceo = profile_intro.get("ceo") or "—"
    _prof_founded = profile_intro.get("founded") or "—"

    # Export compact verified summary JSON + build accompanying PPI Reconciliation Excel Workbook
    uc_status = load_undercovered_status(tk_u)
    summaries_dir = REPO_ROOT / "data" / "briefs" / "summaries"
    summaries_dir.mkdir(parents=True, exist_ok=True)
    summary_payload = {
        "ticker": tk_u,
        "safe_ticker": safe_tk,
        "name": company_name,
        "exchange": exchange,
        "sector": sector,
        "industry": industry,
        "subsector": sub.get("label"),
        "ppi_series": ppi_sid,
        "ppi_name": sub.get("ppi_name"),
        "deflator_type": sub.get("deflator_type"),
        "deflator_components": ppi_meta.get("components") or [{"series": ppi_sid, "weight": 1.0, "label": sub.get("ppi_name")}],
        "deflator_rationale": sub.get("deflator_rationale"),
        "cash_flow_basis_check": sub.get("cash_flow_basis_check"),
        "quarterly_coverage": {
            "start_q": q_hist_doc.get("start_q") or dstats.get("start_q"),
            "end_q": q_hist_doc.get("end_q") or dstats.get("end_q"),
            "n_quarters": q_hist_doc.get("n_quarters") or dstats.get("n_quarters"),
            "n_ocf_quarters": q_hist_doc.get("n_ocf_quarters") or dstats.get("n_ocf_ranked"),
            "n_fcf_quarters": q_hist_doc.get("n_fcf_quarters") or dstats.get("n_fcf_valid"),
            "sources": q_hist_doc.get("sources") or [],
            "coverage_note": q_hist_doc.get("coverage_note") or "",
        },
        "ppi_caveat": sub.get("ppi_caveat"),
        "dominant_cost_hint": sub.get("dominant_cost_hint"),
        "primary_commodity": sub.get("primary_commodity"),
        "compiled_date": today_str,
        "price": px,
        "price_date": px_date,
        "currency": info.get("currency"),
        "financial_currency": info.get("financial_currency"),
        "market_cap": mcap,
        "beta": beta,
        "pe_ttm": pe_ttm,
        "pe_fwd": pe_fwd,
        "ev_ebitda": ev_ebitda,
        "ev_rev": ev_rev,
        "pb": pb,
        "div_yield_pct": div_yld,
        "fcf_yield_pct": fcf_yield,
        "gross_margin": gross_m,
        "operating_margin": op_m,
        "profit_margin": net_m,
        "roe": roe,
        "roa": roa,
        "shares_outstanding": info.get("shares_outstanding"),
        "float_shares": info.get("float_shares"),
        "held_pct_institutions": info.get("held_percent_institutions"),
        "held_pct_insiders": info.get("held_percent_insiders"),
        "short_pct_float": info.get("short_percent_of_float"),
        "short_ratio": info.get("short_ratio"),
        "next_earnings": fmt_date(next_earn) if next_earn else None,
        "headquarters": ", ".join(x for x in [profile.get("city"), profile.get("country")] if x),
        "employees": profile.get("employees"),
        "sec_cik": sec_xbrl.get("cik"),
        "description": (description or "")[:1400],
        "undercovered_archive": uc_status,
        "returns": rets,
        "quarterly_financials": q_fins,
        "anomaly_notes": load_anomaly_notes(safe_tk),
        "income_and_capital_fy": [
            {
                "year": y.get("year"),
                "revenue": y.get("revenue"),
                "cost_of_revenue": y.get("cost_of_revenue"),
                "gross_profit": y.get("gross_profit"),
                "ebitda": y.get("ebitda"),
                "ebit": y.get("ebit"),
                "depreciation": y.get("depreciation"),
                "interest_expense": y.get("interest_expense"),
                "tax_provision": y.get("tax_provision"),
                "net_income": y.get("net_income"),
                "eps_diluted": y.get("eps_diluted"),
                "ocf": y.get("operating_cash_flow"),
                "capex": y.get("capex"),
                "fcf": y.get("fcf"),
                "dividends_paid": y.get("dividends_paid"),
                "buybacks": y.get("buybacks"),
                "equity_returns_total": ((y.get("dividends_paid") or 0) + (y.get("buybacks") or 0)) if (y.get("dividends_paid") or y.get("buybacks")) else None,
                "debt_repaid": y.get("debt_repaid"),
                "debt_issued": y.get("debt_issued"),
                "cash": y.get("cash"),
                "total_debt": y.get("total_debt"),
                "net_debt": y.get("net_debt"),
                "equity": y.get("equity"),
                "shares": y.get("shares"),
            }
            for y in fys[:5]
        ],
        "dual_deflator": {
            "ok": defl_audit.get("ok"),
            "macro_vintage": macro_vintage,
            "stats": dstats,
            "recent_quarters": [
                {
                    "qkey": q.get("qkey"),
                    "rev": q.get("rev_best"),
                    "ppi_idx": q.get("ppi_idx"),
                    "real_rev": q.get("real_rev"),
                    "nom_rev_rank": q.get("nom_rev_rank"),
                    "real_rev_rank": q.get("real_rev_rank"),
                    "eps": q.get("eps_best"),
                    "cpi_idx": q.get("cpi_idx"),
                    "real_eps_cpi": q.get("real_eps_cpi"),
                    "is_2020_artifact": q.get("is_2020_artifact"),
                    "crack_proxy": q.get("crack_proxy"),
                    "rev_source": q.get("rev_source"),
                    "rev_var_pct": q.get("rev_var_pct"),
                }
                for q in (defl_audit.get("quarterly") or [])[-8:]
            ],
            "annual": (defl_audit.get("annual") or [])[:5],
        },
        "valuation": {
            "dcf": {
                k: dcf.get(k)
                for k in ("ok", "fcf_base", "ke_default", "ke_norm", "beta_norm", "beta_flag", "bear", "base", "bull", "normalized_beta_dcf", "market_implied_growth")
                if k in dcf
            },
            "altman": altman,
            "piotroski": {k: piotroski.get(k) for k in ("ok", "score", "zone") if k in piotroski},
            "beneish": {k: beneish.get(k) for k in ("ok", "m", "zone") if k in beneish},
        },
        "technicals": {
            **(tech_snap if isinstance(tech_snap, dict) else {}),
            "tri_peak_latest_top": (tp_result.get("latest_top") if isinstance(tp_result, dict) else None),
            "tri_peak_latest_bottom": (tp_result.get("latest_bottom") if isinstance(tp_result, dict) else None),
            "ta_signals": (ta_info.get("signals") or [])[:6] if isinstance(ta_info, dict) else [],
            "ta_trend": ta_info.get("trend") if isinstance(ta_info, dict) else None,
        },
        "tabula_pattern_projections": {
            "nominal": nom_pat_pack.get("patterns") or [],
            "etf_ratio": etf_pat_pack.get("patterns") or [],
            "gold_ratio": gold_pat_pack.get("patterns") or [],
        },
        "hard_asset_and_ratios": {
            "px_div_gold": px_div_gold,
            "px_div_silver": px_div_silver,
            "px_div_wti": px_div_wti,
            "px_div_etf": px_div_etf,
            "px_div_peer": px_div_peer,
            "gold_spot": gold_spot,
            "silver_spot": silver_spot,
            "wti_spot": wti_spot,
            "brent_spot": brent_spot,
            "ng_spot": ng_spot,
            "etf_spot": etf_spot,
            "peer_spot": peer_spot,
            "rf_pct": rf_pct,
            "etf_tk": etf_tk,
            "peer_tk": peer_tk,
            "gold_stats": st_gold,
            "wti_stats": st_wti,
            "ng_stats": st_ng,
            "etf_stats": st_etf,
            "peer_stats": st_peer,
            "gold_scenario_matrix": gold_scenario_data,
            "etf_scenario_matrix": etf_scenario_data,
            "peer_scenario_matrix": peer_scenario_data,
        },
        "consensus_and_peers": {
            "recommendation_key": info.get("recommendation_key"),
            "recommendation_mean": info.get("recommendation_mean"),
            "num_analysts": n_analysts,
            "target_low": t_lo,
            "target_mean": t_mean,
            "target_high": t_hi,
            "peer_medians": {"pe": med_pe, "forward_pe": med_fpe, "ev_ebitda": med_ev, "pb": med_pb, "op_margin": med_om, "roe": med_roe, "div_yield_pct": med_div},
            "earnings_beats_last8": beats,
            "earnings_count_last8": len(recent_earn),
            "avg_surprise_pct": avg_surp,
            "last_earnings": last_e,
        },
        "audit_flags": [
            {"check": a, "detail": re.sub(r"<[^>]+>", "", c)}
            for a, _b, c in audit_rows
        ],
        "recent_events": [
            {"date": it["date"], "kind": it["kind"], "title": it["title"][:140], "src": it["src"]}
            for it in chron[:8]
        ],
        "project_context_2024_2026": proj_ctx.get("by_year") if isinstance(proj_ctx, dict) else {},
        "project_filings_read": proj_ctx.get("filings_read") if isinstance(proj_ctx, dict) else [],
        "corporate_website_intel": {
            "website": corp_site.get("website") or profile.get("website"),
            "status": corp_site.get("status"),
            "pages_fetched": len(corp_site.get("pages_fetched") or []),
            "operations_facts": corp_ops_facts[:8],
            "press_releases": corp_prs[:6],
        },
        "nuntii_and_news_intel": {
            "news_source_excerpts": news_excerpts[:4],
            "nuntii_ticker_hits": [
                {"date": x.get("date"), "source": x.get("source"), "title": x.get("title"), "summary": x.get("summary"), "why": x.get("why"), "url": x.get("url")}
                for x in nuntii_hits[:6]
            ],
            "nuntii_sector_context": [
                {"date": x.get("date"), "source": x.get("source"), "title": x.get("title"), "why": x.get("why"), "url": x.get("url")}
                for x in nuntii_sector[:6]
            ],
        },
        "ppi_workbook_rel": f"data/workbooks/xlsx/{safe_tk}_PPI_Reconciliation.xlsx",
    }
    (summaries_dir / f"{safe_tk}.json").write_text(json.dumps(summary_payload, indent=2, default=str) + "\n", encoding="utf-8")

    # Dual-Base PPI & CPI Reconciliation Workbook (.xlsx): built here only when none exists. Rebuilds belong to
    # pipeline/build_workbooks_sec.py, which applies the fitted deflator and keeps the stored workbook when a rebuild
    # is less complete (2026-12-31: a rebuild here replaced CUSTOM_FIT_WMB with the generic index and dropped quarters).
    if build_ppi_workbook is not None and not (REPO_ROOT / "data" / "workbooks" / "xlsx" / f"{safe_tk}_PPI_Reconciliation.xlsx").exists():
        try:
            build_ppi_workbook(tk_u, fincept_doc=fincept, macro_doc=macro_doc, summary_doc=summary_payload)
        except Exception as _wb_err:
            print(f"  [warn] PPI workbook build failed for {tk_u}: {_wb_err}", flush=True)

    # ══════════════════════════════════════════════════════════════════════════
    # COMPREHENSIVE WRITTEN ANALYTICAL NARRATIVES (UNIFIED TA, VALUATION, OUTLOOK)
    # ══════════════════════════════════════════════════════════════════════════
    # 1. Technical & Ratio Analysis Narrative (§IV)
    ta_paras: List[str] = []
    if tech_snap and px:
        s50, s200 = tech_snap.get("sma50"), tech_snap.get("sma200")
        rsi_v = tech_snap.get("rsi14")
        macd_h = tech_snap.get("macd_hist")
        p_nom_txt = (
            f"<strong>Nominal Candlestick &amp; Momentum Structure:</strong> {esc(company_name)} ({esc(tk_u)}) last closed at "
            f"<strong>{fmt_money(px)}</strong> on {esc(px_date)}"
            + (f" ({fmt_pct(rets.get('1y'))} over 1Y nominal, {fmt_pct(rets.get('1y_real_cpi'))} real CPI-adjusted; 52-week range {fmt_money(rets.get('lo52'))}–{fmt_money(rets.get('hi52'))})" if rets.get("1y") is not None else "")
            + ". "
            + (f"On the daily OHLC candlestick frame, price sits <strong>{esc(tech_snap['cloud_posture'])}</strong>" if tech_snap.get("cloud_posture") else "On the daily OHLC candlestick frame")
            + (f", trading {((px / s50 - 1) * 100):+.1f}% relative to its 50-DMA ({fmt_money(s50)})" if s50 else "")
            + (f" and {((px / s200 - 1) * 100):+.1f}% relative to its 200-DMA ({fmt_money(s200)})" if s200 else "")
            + ". "
            + (
                f"Momentum gauges register RSI(14) at <strong>{rsi_v:.1f}</strong>"
                + (" (overbought territory)" if rsi_v >= 70 else " (oversold territory)" if rsi_v <= 30 else " (neutral/constructive zone)")
                if rsi_v is not None
                else ""
            )
            + (
                f" with a {'positive/building' if macd_h >= 0 else 'negative/contracting'} MACD histogram ({macd_h:+.3f})."
                if macd_h is not None
                else "."
            )
        )
        nom_pats = nom_pat_pack.get("patterns") or []
        if nom_pats:
            p_bits = [
                f"<em>{esc(pt.get('pattern') or '')}</em> ({esc(pt.get('bias') or '')}; target <strong>{esc(pt.get('projection') or '—')}</strong>, invalidation {esc(pt.get('invalidation') or '—')})"
                for pt in nom_pats[:3]
            ]
            p_nom_txt += " Active structural patterns detected on the candlestick series include " + "; ".join(p_bits) + "."
        ta_paras.append(f"<p>{p_nom_txt}</p>")

    # Ratio & Hard-Asset Written Technical Paragraph
    ratio_bits: List[str] = []
    if px_div_gold and gold_spot and st_gold:
        g_pos = (
            "near the upper end of its 1-year hard-asset band"
            if (st_gold.get("ratio_max") and st_gold.get("ratio_min") and (px_div_gold - st_gold["ratio_min"]) / max(1e-9, st_gold["ratio_max"] - st_gold["ratio_min"]) >= 0.65)
            else "compressed toward the lower third of its 1-year hard-asset band"
            if (st_gold.get("ratio_max") and st_gold.get("ratio_min") and (px_div_gold - st_gold["ratio_min"]) / max(1e-9, st_gold["ratio_max"] - st_gold["ratio_min"]) <= 0.35)
            else "mid-range inside its 1-year hard-asset band"
        )
        g_pats = gold_pat_pack.get("patterns") or []
        g_pat_str = (
            f" Ratio pattern scanner flags <em>{esc(g_pats[0].get('pattern') or '')}</em> ({esc(g_pats[0].get('bias') or '')}; target {esc(g_pats[0].get('projection') or '—')}, invalidation {esc(g_pats[0].get('invalidation') or '—')})."
            if g_pats
            else ""
        )
        ratio_bits.append(
            f"<strong>Hard-Asset &amp; Relative-Strength Ratio Candlesticks:</strong> Measured in physical gold, {esc(tk_u)} trades at "
            f"<strong>{px_div_gold:.4f} oz Au</strong> (spot gold {fmt_money(gold_spot, 0)}/oz), sitting {g_pos} "
            f"({st_gold.get('ratio_min', 0):.4f}–{st_gold.get('ratio_max', 0):.4f} oz; 1Y ratio change {fmt_pct(st_gold.get('ratio_chg_pct'))})."
            + g_pat_str
        )
    if px_div_etf and st_etf:
        ratio_bits.append(
            f"Against its sector benchmark <strong>{esc(etf_tk)}</strong>, the stock-to-ETF ratio stands at <strong>{px_div_etf:.4f}×</strong> "
            f"(1Y relative change {fmt_pct(st_etf.get('ratio_chg_pct'))}, daily correlation {fmt_num(st_etf.get('corr'), 2)})"
            + (
                f", while versus primary peer <strong>{esc(peer_tk)}</strong> the pair ratio shifted {fmt_pct(st_peer.get('ratio_chg_pct'))} over the past year."
                if (peer_tk and st_peer)
                else "."
            )
        )
    if ratio_bits:
        ta_paras.append(f'<p>{" ".join(ratio_bits)}</p>')
    ta_narrative_html = f'<div class="exemplum">{"".join(ta_paras)}</div>' if ta_paras else ""

    # 2. Valuation, Forensic Quality & Street Cross-Check Narrative (§V)
    val_paras: List[str] = []
    v_line = f"<strong>Valuation &amp; Forensic Cross-Check:</strong> At {fmt_money(px)} ({fmt_big_usd(mcap)} market cap), {esc(tk_u)} trades at "
    mult_bits = []
    if pe_ttm is not None:
        mult_bits.append(f"{fmt_x(pe_ttm)} trailing P/E" + (f" (peer median {fmt_x(med_pe)})" if med_pe else ""))
    if ev_ebitda is not None:
        mult_bits.append(f"{fmt_x(ev_ebitda)} EV/EBITDA" + (f" (peer median {fmt_x(med_ev)})" if med_ev else ""))
    if pb is not None:
        mult_bits.append(f"{fmt_x(pb, 2)} P/B" + (f" (peer median {fmt_x(med_pb, 2)})" if med_pb else ""))
    v_line += (", ".join(mult_bits) if mult_bits else "non-standard earnings multiples due to cyclical or negative trailing earnings") + ". "
    if dcf.get("ok"):
        dcf_ref = (dcf.get("normalized_beta_dcf") if dcf.get("beta_flag") else dcf.get("base")) or {}
        if dcf_ref.get("per_share"):
            v_line += (
                f"Our Fincept FCFE DCF anchor (using {'normalized β=0.75 to correct low-beta CAPM distortion' if dcf.get('beta_flag') else 'market CAPM'} "
                f"on {esc(dcf.get('fcf_source', 'FCF'))}) indicates <strong>{fmt_money(dcf_ref['per_share'])}</strong>/share. "
            )
    foren_bits = []
    if piotroski.get("ok"):
        foren_bits.append(f"Piotroski F-Score is <strong>{piotroski['score']}/9</strong> ({esc(piotroski['zone'])})")
    if altman.get("ok"):
        foren_bits.append(f"Altman Z-Score is <strong>{altman['z']:.2f}</strong> ({esc(altman['z_zone'])})")
    elif altman.get("z2_ok"):
        foren_bits.append(f"Altman Z″-Score is <strong>{altman['z2']:.2f}</strong> ({esc(altman['z2_zone'])})")
    if beneish.get("ok"):
        foren_bits.append(f"Beneish M-Score is <strong>{beneish['m']:.2f}</strong> ({esc(beneish['zone'])})")
    if foren_bits:
        v_line += "Forensic accounting screens show " + ", ".join(foren_bits) + ". "
    if t_mean is not None and px:
        v_line += (
            f"Sell-side coverage ({int(n_analysts) if n_analysts else 'thin'} analysts) carries a consensus mean target of "
            f"<strong>{fmt_money(t_mean)}</strong> ({((t_mean / px - 1) * 100):+.1f}% vs. spot; range {fmt_money(t_lo)}–{fmt_money(t_hi)})."
        )
    val_paras.append(f"<p>{v_line}</p>")
    valuation_narrative_html = f'<div class="exemplum">{"".join(val_paras)}</div>'

    # 3. Integrated Conclusions & Outlook Narrative (§VII)
    out_bits: List[str] = []
    if px and tech_snap:
        above_200 = bool(tech_snap.get("sma200") and px > tech_snap["sma200"])
        f_strong = bool(piotroski.get("ok") and piotroski["score"] >= 6)
        posture_word = (
            "constructive"
            if (above_200 and f_strong)
            else "cautious / wait-for-confirmation"
            if (not above_200 and piotroski.get("ok") and piotroski["score"] <= 4)
            else "balanced / range-bound pending structural breakout"
        )
        out_bits.append(
            f"Synthesizing {esc(company_name)}'s 2024–2026 operational execution, Q1 2018+ {esc(ppi_sid)}-deflated revenue and cash-flow record, "
            f"and unified nominal/ratio candlestick structure points to a <strong>{posture_word}</strong> analytical posture at {fmt_money(px)}."
        )
    if dstats.get("cv_ratio") and dstats.get("ocf_cv_ratio_ppi"):
        out_bits.append(
            f"Deflation removes {dstats['cv_ratio']:.2f}× of nominal revenue noise and {dstats['ocf_cv_ratio_ppi']:.2f}× of OCF volatility, "
            f"anchoring fundamental judgment on real per-unit cash generation rather than headline commodity swings."
        )
    if t_mean and px:
        out_bits.append(
            f"Against Wall Street's {fmt_money(t_mean)} mean target ({((t_mean / px - 1) * 100):+.1f}% vs. spot), "
            f"investors should enforce the explicit technical and hard-asset falsification triggers below rather than relying on nominal consensus multiples alone."
        )
    outlook_narrative_html = f'<p>{" ".join(out_bits)}</p>' if out_bits else ""

    # ══════════════════════════════════════════════════════════════════════════
    # ASSEMBLE FULL MENSURA, NUMERUS, PONDUS HTML DOCUMENT (DEDUPLICATED 8-SECTION)
    # ══════════════════════════════════════════════════════════════════════════
    # Optional Seeking Alpha Analytical Essay (pure prose — chart_slots={} avoids duplicating
    # canonical charts & pattern cards that appear once in §III–§IV)
    # The essay is split by topic: headline, standfirst and thesis lead §I, and its Corporate,
    # Financials, Technical Analysis and Conclusions sections open §II, §III, §IV and §VII beside the
    # charts and tables for the same topic, so each topic is read once, in one place.
    opus_review_html = ""
    essay_parts: Dict[str, str] = {}
    opus_md_path = REPO_ROOT / "data" / "briefs" / "opus_reviews" / f"{safe_tk}.md"
    if opus_md_path.exists():
        raw_op = opus_md_path.read_text(encoding="utf-8").strip()
        if raw_op:
            split = split_sa_essay(raw_op)
            essay_parts = {k: render_sa_essay_markdown(v, chart_slots={}) for k, v in split.items() if v.strip()}
            head_md = "\n\n".join(x for x in (split["head"], split["thesis"], split["other"]) if x.strip())
            essay_body = render_sa_essay_markdown(head_md, chart_slots={})
            meta_op = load_json_safe(REPO_ROOT / "data" / "briefs" / "opus_reviews" / f"{safe_tk}.meta.json", {})
            model_labels = [x for x in (meta_op.get("labels") or []) if isinstance(x, str) and x.strip()]
            if model_labels:
                model_badge = "Multi-Model (" + " · ".join(dict.fromkeys(model_labels)) + ")"
            else:
                model_badge = "Claude Opus 5.5"
            opus_review_html = (
                f'<section class="sa-essay">'
                f'<div class="sa-kicker">Seeking Alpha Analytical Essay Draft · {esc(model_badge)} · Modeled on M&amp;T Research Group · '
                f'its Corporate, Financials, Technical Analysis and Conclusions sections open §II, §III, §IV and §VII</div>'
                f'{essay_body}'
                f'</section>'
            )

    def essay_part(key: str) -> str:
        body = essay_parts.get(key, "")
        return f'<section class="sa-essay sa-part">{body}</section>' if body else ""

    def readout(html_in: str) -> str:
        """The data-feed narrative, labelled as the companion to the essay when one is present."""
        if not html_in or not essay_parts:
            return html_in
        return f'<div class="readout"><span class="readout-k">Data-feed readout</span>{html_in}</div>'

    # Render Executive Scorecard ONLY when no full Seeking Alpha essay is present (eliminates duplicate summary!)
    exec_scorecard_html = "" if opus_review_html else (
        f'<div class="optio">'
        f'<h3>Executive Scorecard — {esc(tk_u)} ({esc(sub["label"])})</h3>'
        f'<ol class="items">{"".join(f"<li>{b}</li>" for b in short_bullets)}</ol>'
        f'</div>'
    )

    pat_classical_html = (
        '<h3>B. Classical Pattern &amp; Tri-Peak Fractal Candlestick Scanners</h3>'
        + _wrap_interactive_chart("pat-classical", f'<div class="chart-box">{pat_svg_inline}</div>', "pat-classical" in interactive_charts)
    ) if pat_svg_inline else ""
    pat_tripeak_html = (
        _wrap_interactive_chart("pat-tripeak", f'<div class="chart-box">{tp_svg}</div>', "pat-tripeak" in interactive_charts)
    ) if tp_svg else ""

    title_initial = esc(company_name[:1])
    title_rest = esc(company_name[1:])

    html_doc = f"""<!DOCTYPE html>
<html lang="en" data-theme="mensura">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(company_name)} ({esc(tk_u)}) — Mensura Stock Dossier ({esc(month_pretty)})</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,500;0,600;0,700;1,400&family=IM+FELL+English+SC&family=UnifrakturMaguntia&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../../../brief_charts.css?v=20261206b">
<style>
:root{{
  --paper:#F7F0DE; --surface:#FDFAF2; --ink:#22190F; --soft:#5A4E3E; --grey:#9C9077;
  --hair:#D9CBAE; --red:#A11A1E; --red-hover:#7F1418; --tint:#F1E3CF; --azure:#1E4E8C;
  --gold:#A97C36; --up:#1B6E41; --down:#A11A1E;
  --bm-root-px:21px; --bm-line-height:1.54; --bm-max-width:100%;
  --bm-body-pad-y:8px; --bm-body-pad-x:10px;
  --bm-main-pad-y:24px; --bm-main-pad-x:28px;
  --bm-chart-pad:8px;
}}
:root[data-centered="1"]{{ --bm-max-width:min(94vw, 1080px); }}
:root[data-theme="nocturne"]{{
  --paper:#0B1528; --surface:#12213D; --ink:#EEF4FC; --soft:#A8C0DC; --grey:#7F9BBF;
  --hair:#274470; --red:#DFB668; --red-hover:#C89C4B; --tint:#12213D; --azure:#56A8DC;
  --gold:#DFB668; --up:#5FD394; --down:#F08277; color-scheme:dark;
}}
@page{{size:Letter;margin:.45in}}
*{{box-sizing:border-box}}
html{{font-size:var(--bm-root-px);-webkit-text-size-adjust:100%;text-size-adjust:100%}}
html,body{{margin:0;padding:0;background:var(--paper);color:var(--ink);overflow-x:clip;min-height:100dvh}}
:root[data-theme="nocturne"] body{{background:radial-gradient(ellipse 82% 42% at 50% 0%,#182D52 0%,#0B1528 68%) fixed;background-color:#0B1528}}
body{{font:1rem/var(--bm-line-height) "EB Garamond",Garamond,Georgia,serif;font-variant-numeric:oldstyle-nums;-webkit-print-color-adjust:exact;print-color-adjust:exact;padding:max(var(--bm-body-pad-y), env(safe-area-inset-top, 0px)) max(var(--bm-body-pad-x), env(safe-area-inset-right, 0px)) max(var(--bm-body-pad-y), env(safe-area-inset-bottom, 0px)) max(var(--bm-body-pad-x), env(safe-area-inset-left, 0px))}}
.folio{{position:relative;width:100%;max-width:var(--bm-max-width);min-height:calc(100dvh - 2 * var(--bm-body-pad-y));margin:0 auto;background:var(--paper);border:2.2px solid var(--red);box-shadow:0 2px 24px rgba(34,25,15,.08)}}
.folio::before{{content:"";position:absolute;inset:5px;border:.85px solid var(--red);pointer-events:none;z-index:0}}
.folio>i{{position:absolute;width:8px;height:8px;background:var(--red);transform:rotate(45deg);pointer-events:none;z-index:2}}
.folio>i:nth-child(1){{top:-5px;left:-5px}}.folio>i:nth-child(2){{top:-5px;right:-5px}}.folio>i:nth-child(3){{bottom:-5px;left:-5px}}.folio>i:nth-child(4){{bottom:-5px;right:-5px}}
:root[data-theme="nocturne"] .folio{{background:rgba(11,21,40,.92);box-shadow:0 6px 32px rgba(0,0,0,.42)}}
:root[data-theme="nocturne"] .folio::before{{border-color:var(--azure)}}
main{{position:relative;z-index:1;width:100%;max-width:100%;margin:0 auto;padding:var(--bm-main-pad-y) var(--bm-main-pad-x) calc(var(--bm-main-pad-y) + 10px)}}
.rh{{display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:12px;font:.82rem/1.25 "IM FELL English SC",serif;letter-spacing:.06em;text-transform:lowercase;color:var(--soft);margin-bottom:1.1rem}}
.toolbar{{display:flex;justify-content:flex-end;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:.75rem}}
.zoom-grp{{display:inline-flex;align-items:center;flex-wrap:wrap;gap:4px;margin-right:auto}}
.zoom-lbl{{font:400 .76rem/1.2 "IM FELL English SC",serif;color:var(--soft);padding:3px 7px;border:1px dashed var(--hair);border-radius:2px;cursor:pointer;white-space:nowrap}}
.zoom-lbl:hover{{border-color:var(--red);color:var(--red)}}
a.cite{{font-size:.76em;vertical-align:super;line-height:0;color:var(--red);font-weight:600;text-decoration:none;padding:0 1.5px}}
a.cite:hover{{text-decoration:underline}}
tr:target td{{background:var(--tint);transition:background .4s}}
.btn{{font:400 .8rem/1.2 "IM FELL English SC",serif;letter-spacing:.05em;padding:5px 11px;border:1px solid var(--red);background:transparent;color:var(--red);cursor:pointer;border-radius:2px;text-decoration:none}}
.btn:hover{{background:var(--red);color:var(--paper)}}
.mast{{text-align:center;margin-bottom:1.25rem}}
.mast h1{{font:400 clamp(1.85rem, 3.2vw, 2.85rem)/1.08 "UnifrakturMaguntia",serif;color:var(--ink);margin:.35rem 0 .25rem}}
.mast h1 .ini{{color:var(--red)}}
.mast .sub{{font:400 .98rem/1.32 "IM FELL English SC",serif;color:var(--soft);letter-spacing:.05em}}
.mast .date{{color:var(--red);font-size:.88rem;margin-top:.25rem}}
.epi{{font-style:italic;text-align:center;font-size:.94rem;line-height:1.4;margin:.55rem auto 0;max-width:44ch}}
.epi span{{display:block;font:normal .8rem/1.3 "IM FELL English SC",serif;color:var(--red);margin-top:3px}}
.tape{{text-align:center;font-size:.86rem;color:var(--soft);border-top:.7px solid var(--hair);border-bottom:.7px solid var(--hair);padding:6px 0;margin:.75rem 0}}
h2{{font:500 1.38rem/1.24 "EB Garamond",serif;color:var(--red);margin:1.7rem 0 .4rem;border-bottom:.8px solid var(--hair);padding-bottom:4px;break-after:avoid}}
h2 em{{display:block;font:italic .94rem/1.32 "EB Garamond",serif;color:var(--soft);margin-top:2px}}
h3{{font:400 1.02rem/1.28 "IM FELL English SC",serif;color:var(--red);letter-spacing:.04em;margin:1.1rem 0 .35rem;break-after:avoid}}
.lead{{text-align:justify;hyphens:auto}}
.lead::first-letter{{float:left;font:400 3.1rem/.82 "UnifrakturMaguntia",serif;color:var(--red);padding:.22rem .38rem 0 0}}
p{{margin:.48rem 0;text-align:justify;hyphens:auto}}
a{{color:inherit;text-decoration:underline;text-decoration-color:var(--hair);text-underline-offset:2px}}
a:hover{{text-decoration-color:var(--red)}}
.kpi-grid{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:.85rem 0}}
.kpi{{background:var(--surface);border:1px solid var(--hair);padding:9px 11px}}
.kpi .kl{{display:block;font:400 .76rem/1.22 "IM FELL English SC",serif;color:var(--soft);letter-spacing:.04em}}
.kpi .kv{{display:block;font:600 1.14rem/1.25 "EB Garamond",serif;color:var(--ink);font-variant-numeric:tabular-nums lining-nums;margin-top:2px}}
.kpi .ks{{display:block;font-size:.8rem;color:var(--grey);margin-top:2px}}
.optio{{border:3.2px double var(--red);padding:.8rem 1rem;margin:.9rem 0;break-inside:avoid;background:var(--surface)}}
:root[data-theme="nocturne"] .optio{{border-color:var(--gold)}}
.optio h3{{margin:0 0 .35rem;font-size:.98rem}}
.exemplum{{background:var(--tint);padding:.72rem .95rem;margin:.8rem 0;border-left:3px solid var(--red);font-size:.96rem;line-height:1.52}}
.sa-essay{{background:var(--surface);border-top:2.2px solid var(--red);border-bottom:2.2px solid var(--red);padding:1rem 1.15rem .9rem;margin:1rem 0}}
.sa-essay.sa-part{{background:none;border:0;border-left:2px solid var(--red);padding:.15rem 0 .15rem 1rem;margin:.6rem 0 1.1rem}}
.readout{{margin:.8rem 0}}
.readout-k{{display:block;font:400 .74rem/1.2 "IM FELL English SC",serif;letter-spacing:.08em;color:var(--muted,var(--ink));text-transform:lowercase;margin-bottom:.15rem}}
.sa-kicker{{font:400 .78rem/1.24 "IM FELL English SC",serif;letter-spacing:.08em;color:var(--red);text-transform:lowercase;margin-bottom:.4rem}}
.sa-headline{{font:600 1.52rem/1.2 "EB Garamond",serif;color:var(--ink);margin:.15rem 0 .4rem}}
.sa-deck{{font:italic 1.04rem/1.38 "EB Garamond",serif;color:var(--soft);margin:0 0 .75rem;text-align:left}}
.profile-sources{{font-size:.82rem;line-height:1.4;color:var(--soft);margin:-.35rem 0 .75rem;text-align:left}}
.sa-essay h3{{font:500 1.06rem/1.26 "IM FELL English SC",serif;color:var(--red);margin:1rem 0 .35rem;border-bottom:.5px solid var(--hair);padding-bottom:3px}}
.sa-essay h4{{font:600 .98rem/1.28 "EB Garamond",serif;color:var(--ink);margin:.65rem 0 .25rem}}
.sa-figure{{margin:.85rem 0}}
.raw-drawer{{margin:.7rem 0 .9rem;padding:.45rem .8rem;background:var(--surface);border:1px solid var(--hair)}}
.raw-drawer summary{{cursor:pointer;font:400 .84rem/1.3 "IM FELL English SC",serif;letter-spacing:.04em;color:var(--red)}}
.raw-drawer[open] summary{{margin-bottom:.55rem}}
.pattern-card{{margin:.7rem 0 .9rem;padding:.65rem .85rem;background:var(--surface);border:1px solid var(--hair);border-left:3px solid var(--azure)}}
.pattern-card-head{{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;font:500 .88rem/1.25 "IM FELL English SC",serif;color:var(--red);margin-bottom:.38rem}}
.bm-table-wrap{{width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch;margin:.55rem 0 .45rem}}
table{{width:100%;border-collapse:collapse;margin:0;font-size:.86rem;line-height:1.42;font-variant-numeric:tabular-nums lining-nums;table-layout:auto}}
thead th{{font:500 .76rem/1.26 "IM FELL English SC",serif;text-align:left;vertical-align:bottom;border-top:1.4px solid var(--ink);border-bottom:.8px solid var(--ink);padding:8px 10px;letter-spacing:.035em;background:var(--surface);white-space:normal}}
td{{padding:7.5px 10px;vertical-align:top;border-bottom:.5px solid var(--hair);text-align:left;hyphens:none;overflow-wrap:break-word}}
tbody tr:nth-child(even) td{{background:rgba(156,144,119,.06)}}
td:first-child{{color:var(--red);font-weight:500}}
th.num,td.num{{text-align:right;white-space:nowrap}}
tbody tr:last-child td{{border-bottom:1.4px solid var(--ink)}}
tr.subject-row td{{background:var(--tint) !important;font-weight:600}}
tr.median-row td{{border-top:1px solid var(--ink);color:var(--soft);background:rgba(156,144,119,.10) !important}}

/* Balanced Semantic Table Column Proportions — eliminates scrunched & stretched columns */
table.tbl-audit{{table-layout:fixed}}
table.tbl-audit th:nth-child(1),table.tbl-audit td:nth-child(1){{width:22%}}
table.tbl-audit th:nth-child(2),table.tbl-audit td:nth-child(2){{width:15%;white-space:nowrap}}
table.tbl-audit th:nth-child(3),table.tbl-audit td:nth-child(3){{width:63%}}

table.tbl-kv{{table-layout:fixed}}
table.tbl-kv th:nth-child(1),table.tbl-kv td:nth-child(1){{width:20%}}
table.tbl-kv th:nth-child(2),table.tbl-kv td:nth-child(2){{width:30%}}
table.tbl-kv th:nth-child(3),table.tbl-kv td:nth-child(3){{width:24%}}
table.tbl-kv th:nth-child(4),table.tbl-kv td:nth-child(4){{width:26%}}

table.tbl-patterns{{table-layout:fixed;min-width:680px}}
table.tbl-patterns th:nth-child(1),table.tbl-patterns td:nth-child(1){{width:19%}}
table.tbl-patterns th:nth-child(2),table.tbl-patterns td:nth-child(2){{width:33%}}
table.tbl-patterns th:nth-child(3),table.tbl-patterns td:nth-child(3){{width:15%;white-space:normal}}
table.tbl-patterns th:nth-child(4),table.tbl-patterns td:nth-child(4){{width:20%;white-space:normal}}
table.tbl-patterns th:nth-child(5),table.tbl-patterns td:nth-child(5){{width:13%;white-space:normal}}

table.tbl-marks{{table-layout:fixed;min-width:620px}}
table.tbl-marks th:nth-child(1),table.tbl-marks td:nth-child(1){{width:23%}}
table.tbl-marks th:nth-child(2),table.tbl-marks td:nth-child(2){{width:22%;white-space:normal}}
table.tbl-marks th:nth-child(3),table.tbl-marks td:nth-child(3){{width:13%}}
table.tbl-marks th:nth-child(4),table.tbl-marks td:nth-child(4){{width:42%}}

table.tbl-piotroski{{table-layout:fixed}}
table.tbl-piotroski th:nth-child(1),table.tbl-piotroski td:nth-child(1){{width:39%}}
table.tbl-piotroski th:nth-child(2),table.tbl-piotroski td:nth-child(2){{width:11%}}
table.tbl-piotroski th:nth-child(3),table.tbl-piotroski td:nth-child(3){{width:39%}}
table.tbl-piotroski th:nth-child(4),table.tbl-piotroski td:nth-child(4){{width:11%}}

table.tbl-qs{{table-layout:fixed;min-width:660px}}
table.tbl-qs th:nth-child(1),table.tbl-qs td:nth-child(1){{width:22%}}
table.tbl-qs th:nth-child(2),table.tbl-qs td:nth-child(2){{width:14%;white-space:normal}}
table.tbl-qs th:nth-child(3),table.tbl-qs td:nth-child(3){{width:19%}}
table.tbl-qs th:nth-child(4),table.tbl-qs td:nth-child(4){{width:13%}}
table.tbl-qs th:nth-child(5),table.tbl-qs td:nth-child(5){{width:19%}}
table.tbl-qs th:nth-child(6),table.tbl-qs td:nth-child(6){{width:13%}}

table.tbl-refs{{table-layout:fixed;min-width:560px}}
table.tbl-refs th:nth-child(1),table.tbl-refs td:nth-child(1){{width:7%}}
table.tbl-refs th:nth-child(2),table.tbl-refs td:nth-child(2){{width:13%;white-space:nowrap}}
table.tbl-refs th:nth-child(3),table.tbl-refs td:nth-child(3){{width:62%}}
table.tbl-refs th:nth-child(4),table.tbl-refs td:nth-child(4){{width:18%}}

table.tbl-chron{{table-layout:fixed;min-width:600px}}
table.tbl-chron th:nth-child(1),table.tbl-chron td:nth-child(1){{width:13%;white-space:nowrap}}
table.tbl-chron th:nth-child(2),table.tbl-chron td:nth-child(2){{width:16%}}
table.tbl-chron th:nth-child(3),table.tbl-chron td:nth-child(3){{width:53%}}
table.tbl-chron th:nth-child(4),table.tbl-chron td:nth-child(4){{width:18%}}

table.tbl-ratios{{table-layout:fixed}}
table.tbl-ratios th:nth-child(1),table.tbl-ratios td:nth-child(1){{width:28%}}
table.tbl-ratios th:nth-child(2),table.tbl-ratios td:nth-child(2){{width:72%}}

table.tbl-matrix{{min-width:560px}}
table.tbl-matrix td:first-child,table.tbl-fin td:first-child{{min-width:170px}}
table.tbl-fin{{min-width:640px}}
table.tbl-ret{{table-layout:fixed;min-width:620px}}
table.tbl-ret th,table.tbl-ret td{{text-align:right;white-space:nowrap;padding:7px 8px}}
table.tbl-ret th:last-child,table.tbl-ret td:last-child{{width:19%}}
table.tbl-wide{{min-width:920px;font-size:.82rem}}
table.tbl-wide th,table.tbl-wide td{{padding:6.5px 8px}}
.pos{{color:var(--up);font-weight:600}}.neg{{color:var(--down);font-weight:600}}
.muted{{color:var(--soft);font-size:.82rem}}
.tk{{display:inline-block;font:400 .76rem/1.2 "IM FELL English SC",serif;color:var(--red);letter-spacing:.04em;margin-left:3px}}
.badge-ok,.badge-warn,.badge-info{{display:inline-block;font:600 .72rem/1.15 "IM FELL English SC",serif;padding:2px 6px;border-radius:2px;letter-spacing:.04em}}
.badge-ok{{background:rgba(27,110,65,.14);color:var(--up);border:.6px solid var(--up)}}
.badge-warn{{background:rgba(161,26,30,.14);color:var(--down);border:.6px solid var(--down)}}
.badge-info{{background:rgba(30,78,140,.13);color:var(--azure);border:.6px solid var(--azure)}}
.cap{{font-size:.86rem;line-height:1.4;margin:.3rem 0 .7rem;color:var(--soft);text-align:left}}.cap b{{font:400 .86rem "IM FELL English SC",serif;color:var(--red)}}
.chart-box{{position:relative;margin:.85rem 0;padding:var(--bm-chart-pad) var(--bm-chart-pad) 4px;background:var(--surface);border:1px solid var(--hair);break-inside:avoid;cursor:zoom-in;transition:border-color .15s}}
.chart-box:hover{{border-color:var(--red)}}
.chart-box::after{{content:"Click to zoom ⊕";position:absolute;right:8px;bottom:6px;font:400 .72rem/1 "IM FELL English SC",serif;color:var(--soft);background:var(--paper);border:.6px solid var(--hair);padding:3px 7px;border-radius:2px;opacity:.0;pointer-events:none;transition:opacity .15s}}
.chart-box:hover::after{{opacity:.92}}
.chart-box svg{{display:block;width:100%;height:auto}}
.cz-modal{{position:fixed;inset:0;z-index:999;background:rgba(12,18,30,.88);display:none;flex-direction:column;padding:16px}}
.cz-modal.open{{display:flex}}
.cz-bar{{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;margin-bottom:10px;color:#EEF4FC;font:400 .88rem/1.2 "IM FELL English SC",serif}}
.cz-bar .cz-btns{{display:flex;gap:6px;align-items:center}}
.cz-bar button{{font:400 .82rem/1.2 "IM FELL English SC",serif;padding:5px 11px;border:1px solid #DFB668;background:rgba(18,33,61,.9);color:#EEF4FC;cursor:pointer;border-radius:2px}}
.cz-bar button:hover{{background:#DFB668;color:#0B1528}}
.cz-stage{{flex:1;overflow:hidden;position:relative;background:var(--surface);border:1.5px solid var(--red);cursor:grab;display:flex;align-items:center;justify-content:center}}
.cz-stage.drag{{cursor:grabbing}}
.cz-inner{{transform-origin:center center;transition:transform .06s linear;width:min(94vw,1440px);padding:14px}}
.cz-inner svg{{display:block;width:100%;height:auto}}
ul.clean{{margin:.4rem 0;padding-left:1.35rem}} ul.clean li{{margin:.35rem 0;text-align:justify}}
ol.items{{list-style:none;padding:0;margin:.35rem 0;counter-reset:n}}
ol.items li{{counter-increment:n;position:relative;padding-left:1.9rem;margin:.45rem 0;break-inside:avoid;text-align:justify}}
ol.items li::before{{content:counter(n,lower-roman)".";position:absolute;left:0;top:.06em;width:1.45rem;text-align:right;color:var(--grey);font-size:.86rem}}
code{{font-size:.84rem}}
.fin{{text-align:center;margin-top:1.8rem;font-size:1.45rem;color:var(--red)}}
@media (max-width:720px){{.folio{{border-width:1.6px}}.folio::before{{inset:3px}}.folio>i{{width:6px;height:6px}}.folio>i:nth-child(1){{top:-4px;left:-4px}}.folio>i:nth-child(2){{top:-4px;right:-4px}}.folio>i:nth-child(3){{bottom:-4px;left:-4px}}.folio>i:nth-child(4){{bottom:-4px;right:-4px}}.kpi-grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
@media print{{html{{font-size:11pt !important}}body{{padding:0}}.toolbar,.cz-modal,.chart-box::after{{display:none !important}}.folio{{max-width:none !important;box-shadow:none;border-width:1.8px}}main{{padding:.34in .38in .42in}}}}
</style>
</head>
<body>
<div class="folio"><i></i><i></i><i></i><i></i>
<main data-ticker="{esc(tk_u)}" data-date="{esc(today_str)}" data-subsector="{esc(sub['key'])}">
  <div class="toolbar">
    <div class="zoom-grp">
      <button type="button" class="btn" id="zm-out" title="Decrease text zoom">A−</button>
      <span class="zoom-lbl" id="zm-lbl" title="Click to reset to Auto resolution calibration">Auto</span>
      <button type="button" class="btn" id="zm-in" title="Increase text zoom">A+</button>
      <button type="button" class="btn" id="wide-btn" title="Toggle between full Safari window fit and centered reading column">Centered</button>
    </div>
    <a class="btn" href="{esc(wb_rel_href)}" download>PPI Workbook (.xlsx)</a>
    <button type="button" class="btn" id="theme-btn">Nocturne</button>
    <button type="button" class="btn" onclick="window.print()">Print / PDF</button>
    <a class="btn" href="../../">Energy Desk</a>
  </div>
  <div class="rh">
    <span>dmic7995 · energy desk — mensura equity dossier</span>
    <span>{esc(tk_u)} · {esc(sub['label'])} · {esc(today_pretty)}</span>
  </div>
  <header class="mast">
    <svg width="88" height="14" viewBox="0 0 88 14"><line x1="0" y1="7" x2="36" y2="7" stroke="var(--red)" stroke-width=".8"/><circle cx="44" cy="7" r="2.8" fill="var(--red)"/><line x1="52" y1="7" x2="88" y2="7" stroke="var(--red)" stroke-width=".8"/></svg>
    <h1><span class="ini">{title_initial}</span>{title_rest}</h1>
    <div class="sub">{esc(tk_u)}{f" · {esc(exchange)}" if exchange else ""} · {esc(sub['label'])} ({esc(industry or sector)})</div>
    <div class="date">Compiled {esc(today_pretty)} · Spot as of {esc(px_date)} · Fincept Terminal · SEC EDGAR XBRL · FRED/BLS ({esc(macro_vintage)}) · Tabula Mercatuum</div>
    <p class="epi" id="epi-q">Sed omnia in mensura, et numero, et pondere disposuisti.<span id="epi-r">Sap. xi. 21</span></p>
  </header>

  {f'<div class="tape">{" · ".join(comm_chips)}</div>' if comm_chips else ''}

  <section class="kpi-grid">
    <div class="kpi"><span class="kl">Share Price</span><span class="kv">{fmt_money(px)}</span><span class="ks">{fmt_pct(chg_1d)} 1D · {esc(px_date)}</span></div>
    <div class="kpi"><span class="kl">Market Cap · Risk</span><span class="kv">{fmt_big_usd(mcap)}</span><span class="ks">β {fmt_num(beta, 2)} · Div {fmt_pct_plain(div_yld, signed=False)} · FCF Yld {fmt_pct_plain(fcf_yield, signed=False)}</span></div>
    <div class="kpi"><span class="kl">Multiples</span><span class="kv">{fmt_x(pe_ttm)} P/E · {fmt_x(ev_ebitda)} EV</span><span class="ks">Fwd {fmt_x(pe_fwd)} · P/B {fmt_x(pb, 2)} · EV/Rev {fmt_x(ev_rev, 2)}</span></div>
    <div class="kpi"><span class="kl">Hard-Asset Anchor</span><span class="kv">{f"{px_div_gold:.4f} oz Au" if px_div_gold else "—"}</span><span class="ks">{f"{px_div_silver:.2f} oz Ag" if px_div_silver else "—"} · {f"{px_div_wti:.2f} bbl WTI" if px_div_wti else "—"}</span></div>
  </section>

  <h2>0. Verification &amp; Data-Integrity Audit<em>Primary SEC XBRL cross-checks, CAPM beta sanity check, and methodology guards before reading any headline number.</em></h2>
  {audit_html}
  <p class="cap"><b>Provenance Tags:</b> <code>[V]</code> SEC EDGAR primary filing / XBRL · <code>[IR]</code> official corporate website / IR · <code>[F]</code> Fincept Terminal scripts · <code>[T]</code> Tabula Mercatuum / TA engine · <code>[N]</code> Nuntii energy wire · <code>[M]</code> Memoria letter · <code>[S]</code> secondary wire.</p>

  <h2>I. Executive Summary &amp; Analytical Thesis<em>Synthesized posture across operations, real (deflated) cash flows, unified technicals, valuation, recent news developments, and invalidation triggers.</em></h2>
  {exec_scorecard_html}
  {news_synth["exec_intel_html"]}
  {opus_review_html}

  <h2>II. Corporate Overview — Profile, Revenue Footprint &amp; 2024–2026 Operational Projects<em>The company, its record since 2024, operating assets and reporting structure, SEC project execution, and corporate website disclosures, in one place.</em></h2>
  {essay_part("corporate")}
  {readout(f'<p>{esc(profile_intro["paragraph"])}</p>') if essay_parts else f'<p class="lead">{esc(profile_intro["paragraph"])}</p>'}
  <p class="profile-sources"><strong>Profile Sources Synthesized:</strong> {esc(", ".join(profile_intro["sources"]))}.</p>
  <div class="bm-table-wrap"><table class="tbl-kv">
    <thead><tr><th>Attribute</th><th>Detail</th><th>Market Structure</th><th>Detail</th></tr></thead>
    <tbody>
      <tr><td>Headquarters</td><td>{esc(_prof_hq)}</td><td>Shares Outstanding / Float</td><td>{fmt_shares(info.get('shares_outstanding'))} / {fmt_shares(info.get('float_shares'))}</td></tr>
      <tr><td>Subsector / Industry</td><td>{esc(sub['label'])} · {esc(industry or sector)}</td><td>Institutional / Insider Held</td><td>{fmt_pct_plain(info.get('held_percent_institutions'), is_ratio=True, signed=False)} / {fmt_pct_plain(info.get('held_percent_insiders'), is_ratio=True, signed=False)}</td></tr>
      <tr><td>Chief Executive / Founded</td><td>{esc(_prof_ceo)} / {esc(_prof_founded)}</td><td>Short % Float / Days to Cover</td><td>{fmt_pct_plain(info.get('short_percent_of_float'), is_ratio=True, signed=False)} / {fmt_num(info.get('short_ratio'), 1)}</td></tr>
      <tr><td>Employees / SEC CIK</td><td>{f"{int(_prof_emp):,}" if num(_prof_emp) else '—'} / {esc(sec_xbrl.get('cik') or '—')}</td><td>Next Earnings (Unconfirmed)</td><td><strong>{esc(fmt_date(next_earn))}</strong></td></tr>
      <tr><td>Website</td><td colspan="3">{f'<a href="{esc(_prof_web)}" target="_blank" rel="noopener">{esc(_prof_web)}</a>' if _prof_web else '—'}</td></tr>
    </tbody>
  </table></div>
  {projects_timeline_html}
  {corp_site_html}

  <h2>III. Financials — Revenue, Cash Flow &amp; the Q1 2018+ Deflated Record<em>Where revenue and cash come from and where they go, then the same record in constant dollars with an industry-matched deflator.</em></h2>
  {essay_part("financials")}
  <h3>A. Revenue &amp; Cash-Flow Analytics ({esc(sankey_lbl or 'Quarterly')})</h3>
  {sankey_svg}
  {cf_sankey_svg}
  {readout(cashflow_narrative_html)}
  {f'<div class="exemplum">{news_synth["financial_intel_html"]}</div>' if news_synth["financial_intel_html"] else ''}
  {cap_alloc_svg}
  {f'<details class="raw-drawer"><summary>Inspect Raw Quarterly Income Statement &amp; Cash-Flow Schedules (full Q1 2018+ workbook in {esc(safe_tk)}_PPI_Reconciliation.xlsx)</summary>{fin_table_html}{cap_alloc_html}</details>' if (fin_table_html or cap_alloc_html) else '<p>No quarterly financial statements available.</p>'}

  <h3>B. Q1 2018+ Dual-Deflator Audit — {esc(ppi_sid)}</h3>
  {defl_html or '<p>Insufficient quarterly/deflator data for dual-deflator audit.</p>'}
  {render_anomaly_notes_html(safe_tk)}
  {news_synth["macro_defl_intel_html"]}

  <h2>IV. Technical Analysis — Nominal Candlesticks, Patterns &amp; Hard-Asset / Sector / Peer Ratios<em>The reading of the tape, then the candlestick frame, Ichimoku/RSI/MACD, classical &amp; Tri-Peak patterns and log-scaled ratio candlesticks behind it.</em></h2>
  {essay_part("technicals")}
  <div class="bm-table-wrap"><table class="tbl-ret">
    <thead><tr><th>1D</th><th class="num">1W</th><th class="num">1M</th><th class="num">3M</th><th class="num">YTD</th><th class="num">1Y Nom.</th><th class="num">1Y Real (CPI)</th><th class="num">5Y Nom.</th><th class="num">52W Range</th></tr></thead>
    <tbody><tr>
      <td>{fmt_pct(rets.get("1d") if rets.get("1d") is not None else chg_1d)}</td>
      <td class="num">{fmt_pct(rets.get("1w"))}</td>
      <td class="num">{fmt_pct(rets.get("1m"))}</td>
      <td class="num">{fmt_pct(rets.get("3m"))}</td>
      <td class="num">{fmt_pct(rets.get("ytd"))}</td>
      <td class="num">{fmt_pct(rets.get("1y"))}</td>
      <td class="num">{fmt_pct(rets.get("1y_real_cpi"))}</td>
      <td class="num">{fmt_pct(rets.get("5y"))}</td>
      <td class="num">{fmt_money(rets.get("lo52"))} – {fmt_money(rets.get("hi52"))}</td>
    </tr></tbody>
  </table></div>
  {readout(ta_narrative_html)}
  {f'<div class="exemplum">{news_synth["ta_catalyst_intel_html"]}</div>' if news_synth["ta_catalyst_intel_html"] else ''}
  <h3>A. Nominal Daily Candlestick Frame, Ichimoku Cloud &amp; Structural Levels</h3>
  {ichi_svg}
  {nom_pat_card}
  {marks_html}
  {pat_classical_html}
  {pat_tripeak_html}
  <h3>C. Hard-Asset, Sector ETF &amp; Primary Peer Ratio Candlesticks &amp; Scenario Matrices</h3>
  {divergence_svg}
  {gold_ratio_svg}
  {gold_pat_card}
  {gold_matrix_html}
  {"".join(secondary_ratio_svgs)}
  {bench_stats_html}

  <h2>V. Valuation, Forensic Quality, Street Consensus &amp; Peer Comparison<em>Fincept FCFE DCF (with normalized-beta check), Altman Z/Z″, Piotroski F, Beneish M, 3Y QuantStats risk, Street consensus, earnings surprises, and 6-peer matrix.</em></h2>
  {valuation_narrative_html}
  {f'<div class="exemplum">{news_synth["val_catalyst_intel_html"]}</div>' if news_synth["val_catalyst_intel_html"] else ''}
  {dcf_html}
  {forensic_html}
  {qs_html}
  {consensus_html}
  {peer_html or '<p>No peer comparison table on file.</p>'}
  {peer_ev_svg}
  {earn_rows_html}

  <h2>VI. Sources, Citations &amp; Primary Filings Register<em>Numbered public news, Energy Desk development posts, Nuntii wire &amp; corporate website sources linked to in-text citations, plus full SEC EDGAR chronology.</em></h2>
  {nuntii_news_html}
  <details class="raw-drawer"><summary>Inspect Full Reverse-Chronological SEC EDGAR Filings, Form 4 Insiders &amp; Wire Log ({len(chron)} events)</summary>{chron_html}</details>

  <h2>VII. Conclusions &amp; Outlook — Falsification Triggers &amp; Source Provenance<em>The integrated outlook, checkable invalidation triggers, highest-ROI follow-up ratios, and full data provenance.</em></h2>
  {essay_part("outlook")}
  {readout(outlook_narrative_html)}
  {news_synth["outlook_intel_html"]}
  <div class="optio">
    <h3>Checkable Falsification Criteria — {esc(tk_u)}</h3>
    <ul class="clean">{"".join(f'<li>{x}</li>' for x in break_items)}</ul>
  </div>
  <h3>Ratios Worth Running Next (Ordered by Analytical ROI)</h3>
  <div class="bm-table-wrap"><table class="tbl-ratios">
    <thead><tr><th>Ratio</th><th>What It Isolates</th></tr></thead>
    <tbody>{next_ratios_rows}</tbody>
  </table></div>
  <p class="cap"><b>Charting &amp; Provenance Standard:</b> Nominal and multi-year ratio series are rendered as OHLC candlesticks (log-scaled on ratios); indexed comparisons rebase to 100 on a single y-axis; quarterly deflators use simple monthly averages of BLS/FRED prints (<code>CPIAUCSL</code>, <code>{esc(ppi_sid)}</code>, vintage {esc(macro_vintage)}). Fincept Terminal modules: <code>yfinance_data.py</code>, <code>equity_research_data.py</code>, <code>sec_data.py</code>, <code>sec_xbrl_data.py</code>, <code>financial_analysis_cli.py</code>, <code>quantstats_analysis.py</code>, plus C++ parity valuation/forensics. Analytical dossier only — not investment advice.</p>

  <div class="fin">✠</div>
</main>
</div>
<div class="cz-modal" id="cz-modal" role="dialog" aria-modal="true" aria-label="Chart zoom viewer">
  <div class="cz-bar">
    <span id="cz-title">Chart Zoom · Scroll wheel to zoom · Drag to pan</span>
    <div class="cz-btns">
      <button type="button" id="cz-out">−</button>
      <button type="button" id="cz-100">100%</button>
      <button type="button" id="cz-in">+</button>
      <button type="button" id="cz-200">200%</button>
      <button type="button" id="cz-close">Close (Esc)</button>
    </div>
  </div>
  <div class="cz-stage" id="cz-stage"><div class="cz-inner" id="cz-inner"></div></div>
</div>
<script>
(function(){{
  var root = document.documentElement;
  var btn = document.getElementById('theme-btn');
  var saved = null;
  try {{ saved = localStorage.getItem('mensura-theme'); }} catch(e) {{}}
  function apply(t){{
    root.setAttribute('data-theme', t);
    if(btn) btn.textContent = (t === 'nocturne') ? 'Mensura' : 'Nocturne';
    try {{ localStorage.setItem('mensura-theme', t); }} catch(e) {{}}
  }}
  apply(saved || 'mensura');
  if(btn) btn.addEventListener('click', function(){{
    apply(root.getAttribute('data-theme') === 'nocturne' ? 'mensura' : 'nocturne');
  }});

  // Automatic Resolution, Safari Window Area, Device & Browser Calibration + User Zoom Override
  // Explicitly tuned for: 2020 MacBook Pro 13" Retina (2560x1600), 2021 iPad Pro (11"/12.9"), iPhone 12 Pro Max (428x926@3x)
  var zmPct = 100, centered = false;
  try {{
    var sz = parseInt(localStorage.getItem('mensura-zoom-v3'), 10);
    if(sz >= 80 && sz <= 160) zmPct = sz;
    centered = localStorage.getItem('mensura-centered') === '1';
  }} catch(e) {{}}
  var zmLbl = document.getElementById('zm-lbl');
  var wideBtn = document.getElementById('wide-btn');

  function detectEnvironment(){{
    var ua = navigator.userAgent || '';
    var vv = window.visualViewport;
    var vw = Math.round((vv && vv.width) || window.innerWidth || document.documentElement.clientWidth || 1440);
    var vh = Math.round((vv && vv.height) || window.innerHeight || document.documentElement.clientHeight || 900);
    var sw = (window.screen && window.screen.width) || vw;
    var sh = (window.screen && window.screen.height) || vh;
    var dpr = Math.max(1, Math.min(4, window.devicePixelRatio || 1));
    var sMax = Math.max(sw, sh), sMin = Math.min(sw, sh);
    var physMax = Math.round(sMax * dpr), physMin = Math.round(sMin * dpr);
    var isLandscape = vw > vh;
    var isTouch = (navigator.maxTouchPoints || 0) > 0 || (window.matchMedia && window.matchMedia('(pointer: coarse)').matches);

    // Detect Browser Engine (Safari/WebKit renders EB Garamond thinner/smaller than Blink/Gecko)
    var browser = 'Chrome', browserFactor = 1.00;
    if(/Edg\\//i.test(ua)){{ browser = 'Edge'; browserFactor = 1.01; }}
    else if(/Firefox|FxiOS/i.test(ua)){{ browser = 'Firefox'; browserFactor = 1.03; }}
    else if(/Safari/i.test(ua) && !/Chrome|Chromium|CriOS|Edg|OPR/i.test(ua)){{
      browser = /iPhone|iPad|iPod/i.test(ua) || (isTouch && /Mac/i.test(ua)) ? 'iOS Safari' : 'Safari';
      browserFactor = (browser === 'iOS Safari') ? 1.05 : 1.07;
    }}

    // Detect exact Apple hardware & generic device profiles, matching areal extent to the live Safari window!
    var isIPhone = /iPhone|iPod/i.test(ua);
    var isIPad = /iPad/i.test(ua) || (/Macintosh/i.test(ua) && isTouch);
    var isMac = /Macintosh|Mac OS X/i.test(ua) && !isIPhone && !isIPad;
    var isPhone = isIPhone || (/Android.*Mobile|Mobile/i.test(ua) && !isIPad) || (vw < 600 && isTouch);

    var device = 'Desktop', basePx = 21.5;
    var autoWidth = '100%';
    var bodyPadY = 8, bodyPadX = 10, mainPadY = 24, mainPadX = 28, chartPad = 8;

    // 1. iPhone 12 Pro Max (428x926 @ 3x, physical 2778x1284) & other iPhones/Phones
    if(isPhone){{
      var is12ProMax = isIPhone && ((sMin >= 420 && sMin <= 440 && sMax >= 920) || (physMax >= 2700 && physMax <= 2850));
      device = is12ProMax ? 'iPhone 12 Pro Max' : (isIPhone ? 'iPhone' : 'Mobile');
      basePx = is12ProMax ? (isLandscape ? 18.8 : 18.2) : (vw < 390 ? 16.8 : 17.8);
      autoWidth = '100%';
      bodyPadY = 4; bodyPadX = 4;
      mainPadY = 14; mainPadX = isLandscape ? 18 : 12;
      chartPad = 4;
    }}
    // 2. 2021 iPad Pro (11": 834x1194@2x -> 2388x1668; 12.9": 1024x1366@2x -> 2732x2048; portrait, landscape & Split View)
    else if(isIPad || (isTouch && vw < 1200) || (vw >= 600 && vw < 1024 && isTouch)){{
      var isIPadPro129 = isIPad && (sMax >= 1360 || physMax >= 2700);
      var isIPadPro11 = isIPad && (sMax >= 1180 && sMax < 1360);
      device = isIPadPro129 ? 'iPad Pro 12.9"' : (isIPadPro11 ? 'iPad Pro 11"' : 'iPad / Tablet');
      var splitView = vw < sMin * 0.85;
      basePx = splitView ? 19.0 : (isLandscape ? 21.6 : 20.6);
      autoWidth = '100%';
      bodyPadY = 6; bodyPadX = 8;
      mainPadY = 20; mainPadX = splitView ? 16 : (isLandscape ? 26 : 20);
      chartPad = 7;
    }}
    // 3. 2020 13" MacBook Pro Retina (2560x1600 native -> 1280x800 / 1440x900 / 1680x1050 @ 2x)
    else if(isMac && dpr >= 1.8 && Math.abs((sMax / Math.max(1, sMin)) - 1.6) < 0.06 && sMax <= 1800){{
      device = 'MacBook Pro Retina (2560×1600)';
      basePx = vw >= 1400 ? 22.4 : (vw >= 1200 ? 21.4 : 20.0);
      autoWidth = '100%';
      bodyPadY = 8; bodyPadX = 10;
      mainPadY = 24; mainPadX = vw >= 1200 ? 30 : 20;
      chartPad = 8;
    }}
    // 4. 4K / Ultrawide Monitors
    else if(vw >= 2200 || physMax >= 3600){{
      device = '4K/Ultrawide';
      basePx = 24.5;
      autoWidth = 'min(96vw, 1840px)';
      bodyPadY = 12; bodyPadX = 14;
      mainPadY = 30; mainPadX = 38;
      chartPad = 10;
    }}
    // 5. Standard Desktop / External QHD / Laptop
    else {{
      device = vw >= 1600 ? 'Desktop QHD' : (vw >= 1360 ? 'Desktop' : 'Laptop');
      basePx = vw >= 1600 ? 22.8 : (vw >= 1360 ? 21.5 : 20.2);
      autoWidth = '100%';
      bodyPadY = 8; bodyPadX = 10;
      mainPadY = 24; mainPadX = vw >= 1200 ? 28 : 18;
      chartPad = 8;
    }}

    var dprFactor = (!isPhone && dpr >= 2.0) ? 1.03 : 1.00;
    var narrowDesktopFactor = (!isPhone && !isIPad && vw < 1050) ? 0.94 : 1.00;
    var autoPx = Math.max(16.5, Math.min(28.0, basePx * browserFactor * dprFactor * narrowDesktopFactor));

    return {{
      vw: vw, vh: vh, sw: sw, sh: sh, dpr: dpr, physMax: physMax, physMin: physMin,
      isLandscape: isLandscape, device: device, browser: browser,
      autoPx: autoPx, autoWidth: autoWidth,
      bodyPadY: bodyPadY, bodyPadX: bodyPadX,
      mainPadY: mainPadY, mainPadX: mainPadX, chartPad: chartPad
    }};
  }}

  function applyZoom(){{
    var env = detectEnvironment();
    var finalPx = Math.max(14.0, Math.min(38.0, env.autoPx * (zmPct / 100)));
    root.style.setProperty('--bm-root-px', finalPx.toFixed(2) + 'px');
    root.style.setProperty('--bm-max-width', centered ? 'min(94vw, 1080px)' : env.autoWidth);
    root.style.setProperty('--bm-body-pad-y', env.bodyPadY + 'px');
    root.style.setProperty('--bm-body-pad-x', env.bodyPadX + 'px');
    root.style.setProperty('--bm-main-pad-y', env.mainPadY + 'px');
    root.style.setProperty('--bm-main-pad-x', env.mainPadX + 'px');
    root.style.setProperty('--bm-chart-pad', env.chartPad + 'px');
    root.setAttribute('data-device', env.device.toLowerCase());
    root.setAttribute('data-browser', env.browser.toLowerCase());
    root.setAttribute('data-centered', centered ? '1' : '0');
    if(zmLbl){{
      var tag = (zmPct === 100) ? ('Auto ' + Math.round(finalPx) + 'px') : (zmPct + '% · ' + Math.round(finalPx) + 'px');
      zmLbl.textContent = tag + ' · ' + env.device + ' (' + env.vw + '×' + env.vh + ') · ' + env.browser;
      zmLbl.title = 'Safari/Browser Window ' + env.vw + '×' + env.vh + ' · Screen ' + env.sw + '×' + env.sh + ' @' + env.dpr.toFixed(1) + 'x (' + env.physMax + '×' + env.physMin + 'px) — click to reset to Auto 100%';
    }}
    if(wideBtn) wideBtn.textContent = centered ? 'Fit Window' : 'Centered';
    try {{
      localStorage.setItem('mensura-zoom-v3', String(zmPct));
      localStorage.setItem('mensura-centered', centered ? '1' : '0');
    }} catch(e) {{}}
  }}
  applyZoom();
  var resizeTimer = null;
  function schedZoom(){{
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(applyZoom, 100);
  }}
  window.addEventListener('resize', schedZoom);
  window.addEventListener('orientationchange', function(){{ setTimeout(applyZoom, 160); }});
  if(window.visualViewport) window.visualViewport.addEventListener('resize', schedZoom);
  if(zmLbl) zmLbl.addEventListener('click', function(){{ zmPct = 100; applyZoom(); }});
  var zOut = document.getElementById('zm-out'), zIn = document.getElementById('zm-in');
  if(zOut) zOut.addEventListener('click', function(){{ zmPct = Math.max(80, zmPct - 10); applyZoom(); }});
  if(zIn) zIn.addEventListener('click', function(){{ zmPct = Math.min(160, zmPct + 10); applyZoom(); }});
  if(wideBtn) wideBtn.addEventListener('click', function(){{ centered = !centered; applyZoom(); }});

  // Interactive Chart Lightbox (click any chart to zoom 60%–400% + wheel zoom + drag pan)
  var modal = document.getElementById('cz-modal');
  var stage = document.getElementById('cz-stage');
  var inner = document.getElementById('cz-inner');
  var cTitle = document.getElementById('cz-title');
  var scale = 1, tx = 0, ty = 0, dragging = false, sx = 0, sy = 0;
  function updTf(){{ inner.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + scale.toFixed(3) + ')'; }}
  function openChart(box){{
    var svg = box.querySelector('svg');
    if(!svg) return;
    inner.innerHTML = svg.outerHTML;
    var lbl = svg.getAttribute('aria-label') || 'Chart Zoom';
    cTitle.textContent = lbl + ' · Scroll to zoom · Drag to pan';
    scale = 1.15; tx = 0; ty = 0; updTf();
    modal.classList.add('open');
  }}
  function closeChart(){{ modal.classList.remove('open'); inner.innerHTML = ''; }}
  document.querySelectorAll('.chart-box').forEach(function(b){{
    if(b.closest('.bm-ic-static')) return;
    b.addEventListener('click', function(){{ openChart(b); }});
  }});
  document.getElementById('cz-in').addEventListener('click', function(){{ scale = Math.min(4, scale * 1.25); updTf(); }});
  document.getElementById('cz-out').addEventListener('click', function(){{ scale = Math.max(0.6, scale / 1.25); updTf(); }});
  document.getElementById('cz-100').addEventListener('click', function(){{ scale = 1.0; tx = 0; ty = 0; updTf(); }});
  document.getElementById('cz-200').addEventListener('click', function(){{ scale = 2.0; tx = 0; ty = 0; updTf(); }});
  document.getElementById('cz-close').addEventListener('click', closeChart);
  modal.addEventListener('click', function(e){{ if(e.target === modal) closeChart(); }});
  document.addEventListener('keydown', function(e){{ if(e.key === 'Escape' && modal.classList.contains('open')) closeChart(); }});
  stage.addEventListener('wheel', function(e){{
    e.preventDefault();
    var f = e.deltaY < 0 ? 1.14 : 0.88;
    scale = Math.max(0.6, Math.min(4.0, scale * f));
    updTf();
  }}, {{ passive: false }});
  stage.addEventListener('pointerdown', function(e){{
    dragging = true; sx = e.clientX - tx; sy = e.clientY - ty;
    stage.classList.add('drag');
    try {{ stage.setPointerCapture(e.pointerId); }} catch(err) {{}}
  }});
  stage.addEventListener('pointermove', function(e){{
    if(!dragging) return;
    tx = e.clientX - sx; ty = e.clientY - sy; updTf();
  }});
  stage.addEventListener('pointerup', function(){{ dragging = false; stage.classList.remove('drag'); }});
}})();
</script>
<script type="application/json" id="bm-interactive-charts-data">{interactive_charts_json}</script>
<script defer src="../../../brief_charts.js?v=20261206b"></script>
</body>
</html>
"""

    meta = {
        "ticker": tk_u,
        "name": company_name,
        "subsector": sub["label"],
        "date": today_str,
        "price": px,
        "price_date": px_date,
        "market_cap": mcap,
        "pe": pe_ttm,
        "ev_ebitda": ev_ebitda,
        "altman_z": altman.get("z"),
        "piotroski_f": piotroski.get("score") if piotroski.get("ok") else None,
        "beneish_m": beneish.get("m") if beneish.get("ok") else None,
        "ppi_series": ppi_sid,
        "html_rel": f"data/briefs/html/{safe_tk}.html",
        "data_rel": f"data/briefs/data/{safe_tk}.json",
        "style": "mensura-seeking-alpha",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    return html_doc, meta


def rebuild_briefs_index(html_dir: Path) -> Dict[str, Any]:
    entries: List[Dict[str, Any]] = []
    idx_path = REPO_ROOT / "data" / "briefs" / "index.json"
    prev = load_json_safe(idx_path, {})
    prev_map = {str(x.get("ticker", "")).upper(): x for x in (prev.get("briefs") or []) if isinstance(x, dict)}
    for hp in sorted(html_dir.glob("*.html")):
        tk = hp.stem.replace("_", ":").upper()
        info = prev_map.get(tk, {})
        entries.append({
            "ticker": tk,
            "name": info.get("name") or tk,
            "subsector": info.get("subsector") or "",
            "date": info.get("date") or datetime.fromtimestamp(hp.stat().st_mtime).strftime("%Y-%m-%d"),
            "price": info.get("price"),
            "pe": info.get("pe"),
            "ev_ebitda": info.get("ev_ebitda"),
            "piotroski_f": info.get("piotroski_f"),
            "html": f"data/briefs/html/{hp.name}",
            "style": info.get("style") or "mensura-seeking-alpha",
        })
    doc = {"updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "count": len(entries), "briefs": entries}
    idx_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return doc


def main() -> int:
    p = argparse.ArgumentParser(description="Render Mensura × Seeking Alpha HTML stock dossiers from Fincept + Tabula + SEC + FRED.")
    p.add_argument("--tickers", nargs="+", help="One or more tickers")
    p.add_argument("--all", action="store_true", help="Render all Energy tickers that have data/briefs/data/<TK>.json")
    p.add_argument("--allow-mining", action="store_true", help="Include mining/precious-metals tickers (deferred by default)")
    args = p.parse_args()

    data_dir = REPO_ROOT / "data" / "briefs" / "data"
    html_dir = REPO_ROOT / "data" / "briefs" / "html"
    html_dir.mkdir(parents=True, exist_ok=True)

    tickers: List[str] = []
    if args.tickers:
        for chunk in args.tickers:
            for tk in chunk.split(","):
                if tk.strip():
                    tickers.append(tk.strip().upper())
    elif args.all:
        tickers = sorted(fp.stem.replace("_", ":").upper() for fp in data_dir.glob("*.json"))
    else:
        p.error("Provide --tickers <TK ...> or --all")

    if not args.allow_mining:
        filtered: List[str] = []
        for tk in tickers:
            dp = data_dir / f"{tk.replace(':', '_')}.json"
            prof = ((load_json_safe(dp, {}).get("fincept") or {}).get("profile") or {}) if dp.exists() else {}
            if is_mining_or_non_energy(tk, prof.get("sector", ""), prof.get("industry", "")):
                print(f"  [energy-only] Skipping mining ticker {tk} (deferred in data/mining_expansion_plan.json)", flush=True)
                continue
            filtered.append(tk)
        tickers = filtered

    macro_doc = load_json_safe(REPO_ROOT / "data" / "fincept" / "macro_deflators.json", {})
    if not macro_doc:
        macro_doc = get_macro_deflators(force_refresh=False)

    idx_path = REPO_ROOT / "data" / "briefs" / "index.json"
    idx_doc = load_json_safe(idx_path, {"briefs": []})
    by_tk = {
        str(x.get("ticker", "")).upper(): x
        for x in (idx_doc.get("briefs") or [])
        if isinstance(x, dict) and (args.allow_mining or not is_mining_or_non_energy(str(x.get("ticker", ""))))
    }

    total = len(tickers)
    for i, tk in enumerate(tickers, 1):
        filled = int(20 * i / max(1, total))
        bar = "█" * filled + "░" * (20 - filled)
        print(f"[{bar}] {i}/{total} Rendering Mensura × SA dossier for {tk} ...", flush=True)
        html_text, meta = render_brief_html(tk, macro_doc=macro_doc)
        safe_tk = tk.replace(":", "_")
        out_html = html_dir / f"{safe_tk}.html"
        out_html.write_text(html_text, encoding="utf-8")
        by_tk[tk] = {
            "ticker": tk,
            "name": meta["name"],
            "subsector": meta["subsector"],
            "date": meta["date"],
            "price": meta["price"],
            "pe": meta["pe"],
            "ev_ebitda": meta["ev_ebitda"],
            "piotroski_f": meta["piotroski_f"],
            "html": meta["html_rel"],
            "style": meta["style"],
        }
        print(f"  -> {out_html.relative_to(REPO_ROOT)} ({len(html_text):,} bytes, subsector={meta['subsector']}, PPI={meta['ppi_series']})")

    idx_out = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "count": len(by_tk),
        "briefs": sorted(by_tk.values(), key=lambda x: x["ticker"]),
    }
    idx_path.write_text(json.dumps(idx_out, indent=2) + "\n", encoding="utf-8")
    rebuild_briefs_index(html_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
