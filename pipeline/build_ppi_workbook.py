#!/usr/bin/env python3
"""Build an institutional Dual-Base PPI & CPI Reconciliation Excel Workbook (.xlsx)
for any Energy Desk ticker, modeled directly on Daniel Michael's PSX/APA/FRO
PPI Reconciliation spreadsheets.

Outputs:
    data/workbooks/xlsx/<SAFE_TK>_PPI_Reconciliation.xlsx

Sheets (all derived tabs use live Excel formulas):
  1. README             — Purpose, deflator metadata, dual-base proof, subsector caveat
  2. VERIFICATION_Log   — SEC XBRL vs. Fincept Vendor quarterly provenance & variance
  3. RAW_Financials     — As-reported quarterly & 5Y annual financials + capital allocation
  4. RAW_PPI_Monthly    — Monthly BLS/FRED NAICS PPI & CPIAUCSL (& Extraction PPI for refiners)
  5. PPI_Quarterly      — Live AVERAGEIFS quarterly averages, YoY %, crack proxy & Base A/B factors
  6. DEFLATED_DualBase  — Live Nominal vs. Real Revenue (PPI) & Real EPS (CPI) + ordinal ranks
  7. ANNUAL_DualBase    — Fiscal-year Nominal vs. Real rollup + Base-Invariance Check
  8. WINDOW_STATS       — Live Min/Max/Mean/Stdev/CV compression + Gold/ETF Ratio Scenario Matrices
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "pipeline") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "pipeline"))

from pipeline.fincept_macro import get_macro_deflators
from pipeline.fincept_valuation import classify_subsector, compute_dual_deflator_audit

# ── Mensura / M&T Styling Palette ────────────────────────────────────────────
NAVY_FILL = PatternFill("solid", fgColor="1E3A5F")
CRIMSON_FILL = PatternFill("solid", fgColor="8B1E24")
SUBHDR_FILL = PatternFill("solid", fgColor="EFE7D6")
ZEBRA_FILL = PatternFill("solid", fgColor="FAF7F0")
WARN_FILL = PatternFill("solid", fgColor="FCE8E6")
OK_FILL = PatternFill("solid", fgColor="E6F4EA")
HIGHLIGHT_FILL = PatternFill("solid", fgColor="F5EBD6")

FONT_TITLE = Font(name="Calibri", size=13, bold=True, color="8B1E24")
FONT_SUB = Font(name="Calibri", size=10, italic=True, color="555555")
FONT_HDR = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_SEC = Font(name="Calibri", size=10, bold=True, color="1E3A5F")
FONT_DATA = Font(name="Calibri", size=10, color="1A1A1A")
FONT_BOLD = Font(name="Calibri", size=10, bold=True, color="1A1A1A")
FONT_INPUT = Font(name="Calibri", size=10, color="0B4F9C")

THIN_SIDE = Side(border_style="thin", color="D4C8B0")
MED_DARK = Side(border_style="medium", color="1E3A5F")
BORDER_CELL = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
BORDER_HDR = Border(top=MED_DARK, bottom=MED_DARK, left=THIN_SIDE, right=THIN_SIDE)


def _num(v: Any) -> Optional[float]:
    try:
        if v is None or isinstance(v, bool):
            return None
        f = float(v)
        return f if (f == f and abs(f) != float("inf")) else None
    except (TypeError, ValueError):
        return None


def _style_header_row(ws, row_idx: int, col_count: int, fill=NAVY_FILL) -> None:
    ws.row_dimensions[row_idx].height = 28
    for c in range(1, col_count + 1):
        cell = ws.cell(row_idx, c)
        cell.fill = fill
        cell.font = FONT_HDR
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER_HDR


def _autofit(ws, min_w: int = 11, max_w: int = 34) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        best = min_w
        for cell in col[:80]:
            v = cell.value
            if v is None:
                continue
            s = str(v)
            if s.startswith("="):
                best = max(best, 13)
            else:
                lines = s.split("\n")
                best = max(best, min(max_w, max(len(x) for x in lines) + 3))
        ws.column_dimensions[col_letter].width = best


def _qkey_from_ym(ym: str) -> str:
    yr, mo = ym[:4], int(ym[5:7])
    q = (mo - 1) // 3 + 1
    return f"{yr}Q{q}"


def _qend_date(qkey: str) -> str:
    yr, q = qkey[:4], int(qkey[-1])
    return {1: f"{yr}-03-31", 2: f"{yr}-06-30", 3: f"{yr}-09-30", 4: f"{yr}-12-31"}[q]


def build_ppi_workbook(
    ticker: str,
    fincept_doc: Optional[Dict[str, Any]] = None,
    macro_doc: Optional[Dict[str, Any]] = None,
    summary_doc: Optional[Dict[str, Any]] = None,
    out_dir: Optional[Path] = None,
    deflator_override: Optional[Dict[str, Any]] = None,
) -> Optional[Path]:
    tk_u = ticker.strip().upper()
    safe_tk = tk_u.replace(":", "_")

    if fincept_doc is None:
        dp = REPO_ROOT / "data" / "briefs" / "data" / f"{safe_tk}.json"
        if not dp.exists():
            return None
        fincept_doc = json.loads(dp.read_text(encoding="utf-8"))

    if macro_doc is None:
        mp = REPO_ROOT / "data" / "fincept" / "macro_deflators.json"
        macro_doc = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else get_macro_deflators(force_refresh=False)

    if summary_doc is None:
        sp = REPO_ROOT / "data" / "briefs" / "summaries" / f"{safe_tk}.json"
        summary_doc = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}

    fin = fincept_doc.get("fincept") if isinstance(fincept_doc.get("fincept"), dict) else {}
    profile = fin.get("profile") or {}
    info = fin.get("info") or {}
    sec_xbrl = fin.get("sec_xbrl") or {}
    company_name = str(summary_doc.get("name") or profile.get("companyName") or info.get("company_name") or tk_u)
    industry = str(profile.get("industry") or info.get("industry") or "")
    description = str(profile.get("description") or info.get("description") or "")
    sub = classify_subsector(tk_u, industry, description)
    if deflator_override:  # fitted or confirmed choice from pipeline/deflator_fit.py
        sub = {**sub, **{k: v for k, v in deflator_override.items() if v is not None}}
    ppi_sid = sub.get("ppi_series") or "WPU0561"
    is_refining = sub.get("key") == "refining"

    macro_series = (macro_doc.get("series") or {}) if isinstance(macro_doc, dict) else {}
    macro_vintage = macro_doc.get("vintage_date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    ppi_meta = macro_series.get(ppi_sid) or {}
    ppi_monthly = ppi_meta.get("monthly") or {}
    cpi_monthly = (macro_series.get("CPIAUCSL") or {}).get("monthly") or {}
    ext_monthly = (macro_series.get("WPU0561") or macro_series.get("PCU21112111") or {}).get("monthly") or {}

    q_hist_path = REPO_ROOT / "data" / "briefs" / "quarterly" / f"{safe_tk}.json"
    q_hist_doc = json.loads(q_hist_path.read_text(encoding="utf-8")) if q_hist_path.exists() else {}
    q_hist_rows = q_hist_doc.get("quarterly") if isinstance(q_hist_doc, dict) else []

    # Backfill missing quarterly EPS from net_income / shares_outstanding (e.g. Canadian TSX tickers)
    sh_fb = _num(info.get("shares_outstanding"))
    q_hist_enriched = []
    for qr in (q_hist_rows or []):
        rc = dict(qr)
        if rc.get("eps_diluted") is None and rc.get("net_income") is not None:
            sh_q = _num(rc.get("shares")) or sh_fb
            if sh_q and sh_q > 0:
                rc["eps_diluted"] = round(float(rc["net_income"]) / float(sh_q), 4)
        q_hist_enriched.append(rc)

    financials = fin.get("financials") or {}
    defl_audit = compute_dual_deflator_audit(
        financials,
        sec_xbrl.get("quarterly") or [],
        ppi_monthly,
        cpi_monthly,
        ext_monthly,
        sub.get("key", "oil_ep"),
        quarterly_history=q_hist_enriched,
    )
    q_rows = defl_audit.get("quarterly") or []
    ann_rows = defl_audit.get("annual") or []
    fy_cap = summary_doc.get("income_and_capital_fy") or []
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    wb = openpyxl.Workbook()

    # ── 1. README ────────────────────────────────────────────────────────────
    ws_rm = wb.active
    ws_rm.title = "README"
    ws_rm.views.sheetView[0].showGridLines = True
    ws_rm["B2"] = f"{company_name} ({tk_u}) — Dual-Base PPI & CPI Reconciliation Workbook"
    ws_rm["B2"].font = FONT_TITLE
    q_span = f"{q_rows[0]['qkey']} – {q_rows[-1]['qkey']} ({len(q_rows)} quarters)" if q_rows else "Annual / Partial Window"
    ws_rm["B3"] = f"Compiled {today_str} · Macro Vintage {macro_vintage} · {sub.get('label', 'Energy')} · {q_span}"
    ws_rm["B3"].font = FONT_SUB

    comp_list = ppi_meta.get("components") or []
    comp_desc = "; ".join(
        f"{int(round(c['weight']*100))}% {c['series']} ({c['label']})" if c.get("window") is None else f"{c['series']} [{c['window']}] ({c['label']})"
        for c in comp_list
    ) if comp_list else f"100% {ppi_sid} ({ppi_meta.get('bls_id') or ppi_sid})"
    cov_note = q_hist_doc.get("coverage_note") or q_span

    readme_rows = [
        ("1. BUSINESS-MODEL DEFLATOR AUDIT & CASH-FLOW BASIS CHECK", None),
        ("Business Subsector", f"{sub.get('label', 'Energy')} ({industry or 'Energy'})"),
        ("Selected Deflator", f"{ppi_sid} — {sub.get('ppi_name')} [{sub.get('deflator_type', 'BLS PPI')}]"),
        ("Deflator Components", comp_desc),
        ("Why Selected (Business Model)", str(sub.get("deflator_rationale") or "")),
        ("Cash-Flow Basis Check (OCF/FCF)", str(sub.get("cash_flow_basis_check") or "")),
        ("Quarterly History Coverage", cov_note),
        ("2. WHAT THIS WORKBOOK DOES", None),
        ("Purpose", f"Reconciles {company_name}'s quarterly (from Q1 2018 where reported) and annual Revenue, Operating Cash Flow (OCF), Free Cash Flow (FCF), and EPS against its business-model deflator ({ppi_sid}) and consumer purchasing power (CPIAUCSL) so nominal vs. inflation-adjusted figures can be lifted straight into Seeking Alpha articles."),
        ("Dual-Deflator Rule", f"Revenue is deflated by {ppi_sid} to isolate real physical volume/activity. Quarterly OCF & FCF are deflated under BOTH {ppi_sid} (real per-unit operating cash capture) AND CPIAUCSL (real shareholder purchasing power). EPS is deflated strictly by CPIAUCSL."),
        ("Dual-Base Design", "Base A anchors constant dollars strictly to 1Q18 (2018Q1); Base B anchors constant dollars to the latest quarter release (e.g., 2026Q3 or 2026Q4). Every data point across the sheets reports all three sets: Nominal, 1Q18-Adjusted, and Latest-Q-Adjusted. Ordinal rankings, YoY growth rates, and CV compression ratios are mathematically identical under both bases (proved on ANNUAL_DualBase and WINDOW_STATS)."),
        ("3. DATA SOURCES & AUDIT RULES", None),
        ("Primary Financials", f"SEC EDGAR XBRL CompanyFacts (CIKs {', '.join(q_hist_doc.get('ciks') or [str(sec_xbrl.get('cik') or 'N/A')])}; YTD cash flows cleanly un-accumulated & Q4 derived from 10-K minus 9M) cross-checked against StockAnalysis / Fincept statements. Sources: {', '.join(q_hist_doc.get('sources') or ['SEC/Fincept'])}. Variances are logged on VERIFICATION_Log."),
        ("Deflator Series", f"{ppi_sid} ({sub.get('ppi_name')}) + CPIAUCSL (CPI-U All Urban Consumers), BLS Public API vintage {macro_vintage}."),
        ("Subsector PPI Caveat", str(sub.get("ppi_caveat") or "Verify industry PPI composition against company commodity/product mix.")),
        ("2020 Artifact Rule", "Any 2020 pandemic quarters (Q1–Q4 2020) where commodity/industry PPI collapsed are flagged explicitly, never smoothed."),
        ("Capital Allocation Rule", "Dividends and share buybacks (equity returns) are tallied strictly separately from debt repayments (creditor returns) on RAW_Financials."),
        ("4. TAB DIRECTORY", None),
        ("VERIFICATION_Log", "Quarter-by-quarter SEC XBRL vs. Vendor comparison with live variance formulas."),
        ("RAW_Financials", "Raw as-reported Q1 2018+ quarterly Revenue, EPS, OCF, CapEx, FCF & 5-year annual capital allocation ($mm)."),
        ("RAW_PPI_Monthly", f"Monthly 2017–2026 observations for {ppi_sid}, CPIAUCSL" + (" & WPU0561 (Crude Petroleum PPI)." if is_refining else ".")),
        ("PPI_Quarterly", "Live AVERAGEIFS quarterly averages (2018Q1+), YoY changes, crack-margin proxy (if refining), and Base A / Base B deflator factors."),
        ("DEFLATED_DualBase", f"Main article-ready Q1 2018+ quarterly table: three sets (Nominal, 1Q18-Adj, Latest-Q-Adj) for Revenue ({ppi_sid}), Diluted EPS (CPI), OCF ({ppi_sid} & CPI), and FCF ({ppi_sid} & CPI), plus ordinal ranks."),
        ("ANNUAL_DualBase", "Fiscal-year three-basis rollup (Nominal, 1Q18-Adj, Latest-Q-Adj) for Revenue, EPS, OCF, and FCF with Base-Invariance proof (=0.0000)."),
        ("CAPITAL_ALLOC_3Basis", "Quarterly & annual three-basis reconciliation (Nominal, 1Q18-Adj, Latest-Q-Adj) for Gross Profit, EBITDA, EBIT, Net Income, CapEx, Dividends, Buybacks, and Debt Repaid."),
        ("WINDOW_STATS", "Live Min, Max, Max/Min, Mean, Stdev, CV Compression across all 16 three-basis series (Revenue, EPS, OCF, FCF), Dual-Base Invariance proof, plus Gold / ETF Ratio Scenario Matrices."),
    ]
    r_idx = 5
    for k, v in readme_rows:
        if v is None:
            r_idx += 1
            ws_rm.cell(r_idx, 2, k).font = FONT_SEC
            ws_rm.cell(r_idx, 2).fill = SUBHDR_FILL
            ws_rm.cell(r_idx, 3).fill = SUBHDR_FILL
        else:
            ws_rm.cell(r_idx, 2, k).font = FONT_BOLD
            c_val = ws_rm.cell(r_idx, 3, v)
            c_val.font = FONT_DATA
            c_val.alignment = Alignment(wrap_text=True, vertical="top")
            ws_rm.row_dimensions[r_idx].height = 28 if len(v) > 95 else 20
        r_idx += 1
    ws_rm.column_dimensions["A"].width = 3
    ws_rm.column_dimensions["B"].width = 24
    ws_rm.column_dimensions["C"].width = 96

    # ── 2. RAW_PPI_Monthly ───────────────────────────────────────────────────
    ws_pm = wb.create_sheet("RAW_PPI_Monthly")
    ws_pm["A1"] = f"RAW MONTHLY BLS/FRED SERIES — {ppi_sid} & CPIAUCSL (Vintage {macro_vintage})"
    ws_pm["A1"].font = FONT_TITLE
    pm_hdrs = ["Month", "Year", "Quarter", f"{ppi_sid}\n(Primary PPI)", "CPIAUCSL\n(CPI-U)"]
    if is_refining:
        pm_hdrs.append("PCU21112111\n(Extraction PPI)")
    for c, h in enumerate(pm_hdrs, 1):
        ws_pm.cell(3, c, h)
    _style_header_row(ws_pm, 3, len(pm_hdrs))

    all_months = sorted(set(ppi_monthly.keys()) | set(cpi_monthly.keys()))
    # Keep from 2016-01 onward so file stays crisp & covers all recent quarters cleanly
    all_months = [m for m in all_months if m >= "2016-01"]
    pm_start = 4
    for i, ym in enumerate(all_months):
        rr = pm_start + i
        ws_pm.cell(rr, 1, ym).font = FONT_DATA
        ws_pm.cell(rr, 2, int(ym[:4])).font = FONT_DATA
        ws_pm.cell(rr, 3, _qkey_from_ym(ym)).font = FONT_DATA
        pv = _num(ppi_monthly.get(ym))
        cv = _num(cpi_monthly.get(ym))
        c4 = ws_pm.cell(rr, 4, pv)
        c4.font = FONT_INPUT
        c4.number_format = "0.000"
        c5 = ws_pm.cell(rr, 5, cv)
        c5.font = FONT_INPUT
        c5.number_format = "0.000"
        if is_refining:
            ev = _num(ext_monthly.get(ym))
            c6 = ws_pm.cell(rr, 6, ev)
            c6.font = FONT_INPUT
            c6.number_format = "0.000"
        for cc in range(1, len(pm_hdrs) + 1):
            ws_pm.cell(rr, cc).border = BORDER_CELL
    pm_end = max(pm_start, pm_start + len(all_months) - 1)
    ws_pm.freeze_panes = "A4"
    _autofit(ws_pm)

    # ── 3. PPI_Quarterly (Live AVERAGEIFS) ───────────────────────────────────
    ws_pq = wb.create_sheet("PPI_Quarterly")
    ws_pq["A1"] = f"DERIVED QUARTERLY AVERAGES, DEFLATOR FACTORS (BASE A & BASE B) — {ppi_sid} & CPIAUCSL"
    ws_pq["A1"].font = FONT_TITLE

    # All quarters covered by monthly data (and every quarter in q_rows)
    all_qkeys = sorted(set(_qkey_from_ym(m) for m in all_months) | set(q["qkey"] for q in q_rows))
    pq_hdrs = [
        "Period",
        f"{ppi_sid}\n(Qtr Avg)",
        "CPIAUCSL\n(Qtr Avg)",
        "PPI YoY",
        "CPI YoY",
        "PPI Factor\nBase A (Earliest)",
        "PPI Factor\nBase B (Latest)",
        "CPI Factor\nBase A (Earliest)",
        "CPI Factor\nBase B (Latest)",
    ]
    if is_refining:
        pq_hdrs.extend(["Extraction PPI\n(Qtr Avg)", "Crack Proxy\n(Ref/Ext)"])
    for c, h in enumerate(pq_hdrs, 1):
        ws_pq.cell(3, c, h)
    _style_header_row(ws_pq, 3, len(pq_hdrs))

    pq_start = 4
    pq_row_map: Dict[str, int] = {}
    for i, qk in enumerate(all_qkeys):
        pq_row_map[qk] = pq_start + i

    # Anchor Base A strictly to 2018Q1 (1Q18 constant dollars) and Base B to the latest released quarter with BLS data!
    dstats_wb = defl_audit.get("stats") or {}
    base_a_qk = "2018Q1" if "2018Q1" in pq_row_map else (dstats_wb.get("base_a_ppi_q") or (all_qkeys[0] if all_qkeys else ""))
    base_b_qk = dstats_wb.get("base_ppi_q") or (q_rows[-1]["qkey"] if q_rows else (all_qkeys[-1] if all_qkeys else ""))
    if base_b_qk not in pq_row_map and all_qkeys:
        base_b_qk = all_qkeys[-1]
    base_a_row = pq_row_map.get(base_a_qk, pq_start)
    base_b_row = pq_row_map.get(base_b_qk, pq_start + max(0, len(all_qkeys) - 1))

    # Update header labels with exact base quarters (1Q18 & Latest Quarter Release)
    ws_pq.cell(3, 6, f"PPI Factor\nBase A ({base_a_qk})")
    ws_pq.cell(3, 7, f"PPI Factor\nBase B ({base_b_qk})")
    ws_pq.cell(3, 8, f"CPI Factor\nBase A ({base_a_qk})")
    ws_pq.cell(3, 9, f"CPI Factor\nBase B ({base_b_qk})")

    for i, qk in enumerate(all_qkeys):
        rr = pq_start + i
        ws_pq.cell(rr, 1, qk).font = FONT_BOLD
        ws_pq.cell(rr, 2, f'=IFERROR(AVERAGEIFS(RAW_PPI_Monthly!$D${pm_start}:$D${pm_end},RAW_PPI_Monthly!$C${pm_start}:$C${pm_end},A{rr}),"")').number_format = "0.00"
        ws_pq.cell(rr, 3, f'=IFERROR(AVERAGEIFS(RAW_PPI_Monthly!$E${pm_start}:$E${pm_end},RAW_PPI_Monthly!$C${pm_start}:$C${pm_end},A{rr}),"")').number_format = "0.00"
        if i >= 4:
            ws_pq.cell(rr, 4, f'=IFERROR(B{rr}/B{rr-4}-1,"")').number_format = "+0.0%;-0.0%;0.0%"
            ws_pq.cell(rr, 5, f'=IFERROR(C{rr}/C{rr-4}-1,"")').number_format = "+0.0%;-0.0%;0.0%"
        ws_pq.cell(rr, 6, f'=IFERROR($B${base_a_row}/B{rr},"")').number_format = "0.0000"
        ws_pq.cell(rr, 7, f'=IFERROR($B${base_b_row}/B{rr},"")').number_format = "0.0000"
        ws_pq.cell(rr, 8, f'=IFERROR($C${base_a_row}/C{rr},"")').number_format = "0.0000"
        ws_pq.cell(rr, 9, f'=IFERROR($C${base_b_row}/C{rr},"")').number_format = "0.0000"
        if is_refining:
            ws_pq.cell(rr, 10, f'=IFERROR(AVERAGEIFS(RAW_PPI_Monthly!$F${pm_start}:$F${pm_end},RAW_PPI_Monthly!$C${pm_start}:$C${pm_end},A{rr}),"")').number_format = "0.00"
            ws_pq.cell(rr, 11, f'=IFERROR(B{rr}/J{rr},"")').number_format = "0.000"
        for cc in range(1, len(pq_hdrs) + 1):
            ws_pq.cell(rr, cc).border = BORDER_CELL
            if cc > 1:
                ws_pq.cell(rr, cc).font = FONT_DATA
    pq_end = max(pq_start, pq_start + len(all_qkeys) - 1)
    ws_pq.freeze_panes = "A4"
    _autofit(ws_pq)

    # ── 4. RAW_Financials ────────────────────────────────────────────────────
    ws_rf = wb.create_sheet("RAW_Financials")
    ws_rf["A1"] = f"RAW AS-REPORTED Q1 2018+ FINANCIALS & CASH FLOWS — {company_name} ({tk_u}) [$ in millions, except EPS & Shares]"
    ws_rf["A1"].font = FONT_TITLE
    rf_hdrs = [
        "Period",
        "Quarter End",
        "Vendor Rev\n($mm)",
        "SEC XBRL Rev\n($mm)",
        "BEST Revenue\n($mm, downstream)",
        "Vendor EPS\n($)",
        "SEC XBRL EPS\n($)",
        "BEST EPS\n($, downstream)",
        "BEST OCF\n($mm, downstream)",
        "BEST CapEx\n($mm)",
        "BEST FCF\n($mm, downstream)",
        "Source Flag",
    ]
    for c, h in enumerate(rf_hdrs, 1):
        ws_rf.cell(3, c, h)
    _style_header_row(ws_rf, 3, len(rf_hdrs))

    rf_start = 4
    for i, q in enumerate(q_rows):
        rr = rf_start + i
        ws_rf.cell(rr, 1, q["qkey"]).font = FONT_BOLD
        ws_rf.cell(rr, 2, q.get("period_end") or _qend_date(q["qkey"])).font = FONT_DATA
        v_rev = _num(q.get("rev_vendor"))
        s_rev = _num(q.get("rev_sec"))
        if v_rev is None and s_rev is None and _num(q.get("rev_best")) is not None:
            v_rev = _num(q.get("rev_best"))
        ws_rf.cell(rr, 3, round(v_rev / 1e6, 3) if v_rev is not None else None).number_format = "#,##0.0"
        ws_rf.cell(rr, 4, round(s_rev / 1e6, 3) if s_rev is not None else None).number_format = "#,##0.0"
        ws_rf.cell(rr, 5, f'=IF(ISNUMBER(D{rr}),D{rr},IF(ISNUMBER(C{rr}),C{rr},""))').number_format = "#,##0.0"

        v_eps = _num(q.get("eps_vendor"))
        s_eps = _num(q.get("eps_sec"))
        if v_eps is None and s_eps is None and _num(q.get("eps_best")) is not None:
            v_eps = _num(q.get("eps_best"))
        ws_rf.cell(rr, 6, round(v_eps, 4) if v_eps is not None else None).number_format = "$#,##0.00;($#,##0.00)"
        ws_rf.cell(rr, 7, round(s_eps, 4) if s_eps is not None else None).number_format = "$#,##0.00;($#,##0.00)"
        ws_rf.cell(rr, 8, f'=IF(ISNUMBER(G{rr}),G{rr},IF(ISNUMBER(F{rr}),F{rr},""))').number_format = "$#,##0.00;($#,##0.00)"

        ocf_b = _num(q.get("ocf_best"))
        cap_b = _num(q.get("capex_best"))
        fcf_b = _num(q.get("fcf_best"))
        ws_rf.cell(rr, 9, round(ocf_b / 1e6, 3) if ocf_b is not None else None).number_format = "#,##0.0;(#,##0.0)"
        ws_rf.cell(rr, 10, round(abs(cap_b) / 1e6, 3) if cap_b is not None else None).number_format = "#,##0.0;(#,##0.0)"
        if ocf_b is not None and cap_b is not None:
            ws_rf.cell(rr, 11, f"=I{rr}-J{rr}").number_format = "#,##0.0;(#,##0.0)"
        else:
            ws_rf.cell(rr, 11, round(fcf_b / 1e6, 3) if fcf_b is not None else None).number_format = "#,##0.0;(#,##0.0)"
        ws_rf.cell(rr, 12, str(q.get("ocf_source") or q.get("rev_source") or "Fincept")).font = FONT_DATA
        for cc in range(1, len(rf_hdrs) + 1):
            ws_rf.cell(rr, cc).border = BORDER_CELL
            if cc in (3, 4, 6, 7, 9, 10):
                ws_rf.cell(rr, cc).font = FONT_INPUT
            elif cc in (5, 8, 11):
                ws_rf.cell(rr, cc).font = FONT_BOLD
    rf_end = max(rf_start, rf_start + len(q_rows) - 1)

    # Append Quarterly Income, Cash Flow & Capital Allocation raw table (primary quarterly view!)
    q_cap = summary_doc.get("quarterly_financials") or []
    cur_raw_r = rf_end + 3
    if q_cap:
        ws_rf.cell(cur_raw_r, 1, "QUARTERLY INCOME, CASH FLOW & CAPITAL ALLOCATION ($ in millions, except EPS & Shares)").font = FONT_SEC
        q_hdrs = [
            "Quarter", "Period End", "Revenue ($mm)", "Cost of Rev ($mm)", "Gross Profit ($mm)", "EBITDA ($mm)",
            "EBIT ($mm)", "D&A ($mm)", "Interest ($mm)", "Tax ($mm)", "Net Income ($mm)",
            "Diluted EPS ($)", "OCF ($mm)", "CapEx ($mm)", "FCF ($mm)",
            "Dividends [Eq]", "Buybacks [Eq]", "Total Eq Return", "Debt Repaid [Cred]",
            "Cash ($mm)", "Total Debt ($mm)", "Net Debt ($mm)", "Equity ($mm)", "Shares (M)",
        ]
        for c, h in enumerate(q_hdrs, 1):
            ws_rf.cell(cur_raw_r + 1, c, h)
        _style_header_row(ws_rf, cur_raw_r + 1, len(q_hdrs), fill=NAVY_FILL)
        for j, qy in enumerate(reversed(q_cap)):
            rr = cur_raw_r + 2 + j
            def _qm(k):
                v = _num(qy.get(k))
                return round(v / 1e6, 2) if v is not None else None
            vals = [
                qy.get("qkey"), qy.get("period_end"), _qm("revenue"), _qm("cost_of_revenue"), _qm("gross_profit"), _qm("ebitda"),
                _qm("ebit"), _qm("depreciation"), _qm("interest_expense"), _qm("tax_provision"), _qm("net_income"),
                _num(qy.get("eps_diluted")), _qm("ocf"), _qm("capex"), f"=M{rr}-N{rr}",
                _qm("dividends_paid"), _qm("buybacks"), f'=IF(COUNT(P{rr}:Q{rr})>0,SUM(P{rr}:Q{rr}),"")', _qm("debt_repaid"),
                _qm("cash"), _qm("total_debt"), _qm("net_debt"), _qm("equity"), _qm("shares"),
            ]
            for cc, val in enumerate(vals, 1):
                cell = ws_rf.cell(rr, cc, val)
                cell.border = BORDER_CELL
                cell.font = FONT_BOLD if cc in (1, 15, 18) else (FONT_INPUT if not str(val or "").startswith("=") else FONT_DATA)
                if cc == 12:
                    cell.number_format = "$#,##0.00;($#,##0.00)"
                elif cc == 24:
                    cell.number_format = "#,##0.00"
                elif cc > 2:
                    cell.number_format = "#,##0.0;(#,##0.0)"
        cur_raw_r = cur_raw_r + 2 + len(q_cap) + 2

    # Append 5Y Annual Income, Cash Flow & Capital Allocation raw table underneath
    ann_raw_start = cur_raw_r
    ws_rf.cell(ann_raw_start, 1, "5-YEAR ANNUAL INCOME, CASH FLOW & CAPITAL ALLOCATION ($ in millions, except EPS & Shares)").font = FONT_SEC
    fy_hdrs = [
        "Fiscal Year", "Revenue ($mm)", "Cost of Rev ($mm)", "Gross Profit ($mm)", "EBITDA ($mm)",
        "EBIT ($mm)", "D&A ($mm)", "Interest ($mm)", "Tax ($mm)", "Net Income ($mm)",
        "Diluted EPS ($)", "OCF ($mm)", "CapEx ($mm)", "FCF ($mm)",
        "Dividends [Eq]", "Buybacks [Eq]", "Total Eq Return", "Debt Repaid [Cred]",
        "Cash ($mm)", "Total Debt ($mm)", "Net Debt ($mm)", "Equity ($mm)", "Shares (M)",
    ]
    for c, h in enumerate(fy_hdrs, 1):
        ws_rf.cell(ann_raw_start + 1, c, h)
    _style_header_row(ws_rf, ann_raw_start + 1, len(fy_hdrs), fill=CRIMSON_FILL)
    for j, y in enumerate(reversed(fy_cap)):
        rr = ann_raw_start + 2 + j
        def _m(k):
            v = _num(y.get(k))
            return round(v / 1e6, 2) if v is not None else None
        vals = [
            f"FY{y.get('year')}", _m("revenue"), _m("cost_of_revenue"), _m("gross_profit"), _m("ebitda"),
            _m("ebit"), _m("depreciation"), _m("interest_expense"), _m("tax_provision"), _m("net_income"),
            _num(y.get("eps_diluted")), _m("ocf"), _m("capex"), f"=L{rr}-M{rr}",
            _m("dividends_paid"), _m("buybacks"), f"=IF(COUNT(O{rr}:P{rr})>0,SUM(O{rr}:P{rr}),\"\")", _m("debt_repaid"),
            _m("cash"), _m("total_debt"), _m("net_debt"), _m("equity"), _m("shares"),
        ]
        for cc, val in enumerate(vals, 1):
            cell = ws_rf.cell(rr, cc, val)
            cell.border = BORDER_CELL
            cell.font = FONT_BOLD if cc in (1, 14, 17) else (FONT_INPUT if not str(val or "").startswith("=") else FONT_DATA)
            if cc == 11:
                cell.number_format = "$#,##0.00;($#,##0.00)"
            elif cc == 23:
                cell.number_format = "#,##0.00"
            elif cc > 1:
                cell.number_format = "#,##0.0;(#,##0.0)"
    ws_rf.freeze_panes = "A4"
    _autofit(ws_rf)

    # ── 5. VERIFICATION_Log ──────────────────────────────────────────────────
    ws_vl = wb.create_sheet("VERIFICATION_Log")
    ws_vl["A1"] = f"VERIFICATION LOG — SEC EDGAR XBRL vs. FINCEPT VENDOR PROVENANCE ({tk_u})"
    ws_vl["A1"].font = FONT_TITLE
    vl_hdrs = [
        "Period", "Vendor Rev ($mm)", "SEC XBRL Rev ($mm)", "Rev Variance ($mm)", "Rev Variance (%)",
        "Vendor EPS ($)", "SEC XBRL EPS ($)", "EPS Variance ($)", "Status", "Notes",
    ]
    for c, h in enumerate(vl_hdrs, 1):
        ws_vl.cell(3, c, h)
    _style_header_row(ws_vl, 3, len(vl_hdrs))

    for i, q in enumerate(q_rows):
        rr = 4 + i
        rf_r = rf_start + i
        ws_vl.cell(rr, 1, f"=RAW_Financials!A{rf_r}").font = FONT_BOLD
        ws_vl.cell(rr, 2, f"=RAW_Financials!C{rf_r}").number_format = "#,##0.0"
        ws_vl.cell(rr, 3, f"=RAW_Financials!D{rf_r}").number_format = "#,##0.0"
        ws_vl.cell(rr, 4, f'=IF(AND(ISNUMBER(B{rr}),ISNUMBER(C{rr})),C{rr}-B{rr},"")').number_format = "+#,##0.0;-#,##0.0;0.0"
        ws_vl.cell(rr, 5, f'=IF(AND(ISNUMBER(B{rr}),ISNUMBER(C{rr}),B{rr}<>0),(C{rr}-B{rr})/ABS(B{rr}),"")').number_format = "+0.0%;-0.0%;0.0%"
        ws_vl.cell(rr, 6, f"=RAW_Financials!F{rf_r}").number_format = "$#,##0.00;($#,##0.00)"
        ws_vl.cell(rr, 7, f"=RAW_Financials!G{rf_r}").number_format = "$#,##0.00;($#,##0.00)"
        ws_vl.cell(rr, 8, f'=IF(AND(ISNUMBER(F{rr}),ISNUMBER(G{rr})),G{rr}-F{rr},"")').number_format = "+$#,##0.00;-$#,##0.00;$0.00"
        ws_vl.cell(rr, 9, f'=IF(AND(ISNUMBER(C{rr}),ISNUMBER(B{rr})),IF(ABS(E{rr})>0.02,"VARIANCE","VERIFIED"),IF(ISNUMBER(C{rr}),"SEC ONLY","VENDOR ONLY"))')
        note = "2020 pandemic PPI artifact zone (flagged, not smoothed)" if q.get("is_2020_artifact") else f"Primary source: {q.get('rev_source', 'Fincept')}"
        ws_vl.cell(rr, 10, note)
        for cc in range(1, len(vl_hdrs) + 1):
            ws_vl.cell(rr, cc).border = BORDER_CELL
            if cc > 1:
                ws_vl.cell(rr, cc).font = FONT_DATA
    ws_vl.freeze_panes = "A4"
    _autofit(ws_vl)

    # ── 6. DEFLATED_DualBase (Flagship Article Table — 3 Sets for EVERY Data Point) ──
    ws_dd = wb.create_sheet("DEFLATED_DualBase")
    ws_dd["A1"] = f"DERIVED — THREE-BASIS RECONCILIATION: NOMINAL vs. {base_a_qk}-ADJUSTED vs. {base_b_qk}-ADJUSTED ({company_name} · {tk_u})"
    ws_dd["A1"].font = FONT_TITLE
    ws_dd["A2"] = f"Base A ({base_a_qk}) {ppi_sid}:"
    ws_dd["A2"].font = FONT_BOLD
    ws_dd["B2"] = f"=PPI_Quarterly!B{base_a_row}"
    ws_dd["B2"].number_format = "0.00"
    ws_dd["D2"] = f"Base B ({base_b_qk}) {ppi_sid}:"
    ws_dd["D2"].font = FONT_BOLD
    ws_dd["E2"] = f"=PPI_Quarterly!B{base_b_row}"
    ws_dd["E2"].number_format = "0.00"
    ws_dd["G2"] = f"Base A ({base_a_qk}) CPI:"
    ws_dd["G2"].font = FONT_BOLD
    ws_dd["H2"] = f"=PPI_Quarterly!C{base_a_row}"
    ws_dd["H2"].number_format = "0.00"
    ws_dd["J2"] = f"Base B ({base_b_qk}) CPI:"
    ws_dd["J2"].font = FONT_BOLD
    ws_dd["K2"] = f"=PPI_Quarterly!C{base_b_row}"
    ws_dd["K2"].number_format = "0.00"
    ws_dd["M2"] = f"Every metric reports 3 sets: Nominal | {base_a_qk}-Adj | {base_b_qk}-Adj"
    ws_dd["M2"].font = FONT_SUB

    dd_hdrs = [
        "Period",
        "Nominal Rev\n($mm)",
        f"REAL Rev ({ppi_sid})\n1Q18-Adj ({base_a_qk} $mm)",
        f"REAL Rev ({ppi_sid})\nLatest-Adj ({base_b_qk} $mm)",
        "Nom Rev\nRank",
        "Real Rev\nRank",
        "Nominal EPS\n($)",
        f"REAL EPS (CPI)\n1Q18-Adj ({base_a_qk} $)",
        f"REAL EPS (CPI)\nLatest-Adj ({base_b_qk} $)",
        "Nominal OCF\n($mm)",
        f"REAL OCF ({ppi_sid})\n1Q18-Adj ({base_a_qk} $mm)",
        f"REAL OCF ({ppi_sid})\nLatest-Adj ({base_b_qk} $mm)",
        f"REAL OCF (CPI)\n1Q18-Adj ({base_a_qk} $mm)",
        f"REAL OCF (CPI)\nLatest-Adj ({base_b_qk} $mm)",
        "Nominal FCF\n($mm)",
        f"REAL FCF ({ppi_sid})\n1Q18-Adj ({base_a_qk} $mm)",
        f"REAL FCF ({ppi_sid})\nLatest-Adj ({base_b_qk} $mm)",
        f"REAL FCF (CPI)\n1Q18-Adj ({base_a_qk} $mm)",
        f"REAL FCF (CPI)\nLatest-Adj ({base_b_qk} $mm)",
        "2020 Flag",
        "Source",
    ]
    for c, h in enumerate(dd_hdrs, 1):
        ws_dd.cell(4, c, h)
    _style_header_row(ws_dd, 4, len(dd_hdrs))

    dd_start = 5
    dd_end = max(dd_start, dd_start + len(q_rows) - 1)
    for i, q in enumerate(q_rows):
        rr = dd_start + i
        rf_r = rf_start + i
        ppi_fa = f"INDEX(PPI_Quarterly!$F${pq_start}:$F${pq_end},MATCH(A{rr},PPI_Quarterly!$A${pq_start}:$A${pq_end},0))"
        ppi_fb = f"INDEX(PPI_Quarterly!$G${pq_start}:$G${pq_end},MATCH(A{rr},PPI_Quarterly!$A${pq_start}:$A${pq_end},0))"
        cpi_fa = f"INDEX(PPI_Quarterly!$H${pq_start}:$H${pq_end},MATCH(A{rr},PPI_Quarterly!$A${pq_start}:$A${pq_end},0))"
        cpi_fb = f"INDEX(PPI_Quarterly!$I${pq_start}:$I${pq_end},MATCH(A{rr},PPI_Quarterly!$A${pq_start}:$A${pq_end},0))"

        ws_dd.cell(rr, 1, f"=RAW_Financials!A{rf_r}").font = FONT_BOLD
        # Revenue: Nominal (B), 1Q18-Adj (C), Latest-Adj (D), Nom Rank (E), Real Rank (F)
        ws_dd.cell(rr, 2, f"=RAW_Financials!E{rf_r}").number_format = "#,##0.0"
        ws_dd.cell(rr, 3, f'=IFERROR(B{rr}*{ppi_fa},"")').number_format = "#,##0.0"
        ws_dd.cell(rr, 4, f'=IFERROR(B{rr}*{ppi_fb},"")').number_format = "#,##0.0"
        ws_dd.cell(rr, 5, f'=IF(ISNUMBER(B{rr}),RANK(B{rr},$B${dd_start}:$B${dd_end}),"")').number_format = "0"
        ws_dd.cell(rr, 6, f'=IF(ISNUMBER(D{rr}),RANK(D{rr},$D${dd_start}:$D${dd_end}),"")').number_format = "0"
        # Diluted EPS: Nominal (G), 1Q18-Adj CPI (H), Latest-Adj CPI (I)
        ws_dd.cell(rr, 7, f"=RAW_Financials!H{rf_r}").number_format = "$#,##0.00;($#,##0.00)"
        ws_dd.cell(rr, 8, f'=IFERROR(G{rr}*{cpi_fa},"")').number_format = "$#,##0.00;($#,##0.00)"
        ws_dd.cell(rr, 9, f'=IFERROR(G{rr}*{cpi_fb},"")').number_format = "$#,##0.00;($#,##0.00)"
        # Operating Cash Flow: Nominal (J), 1Q18-Adj PPI (K), Latest-Adj PPI (L), 1Q18-Adj CPI (M), Latest-Adj CPI (N)
        ws_dd.cell(rr, 10, f"=RAW_Financials!I{rf_r}").number_format = "#,##0.0;(#,##0.0)"
        ws_dd.cell(rr, 11, f'=IFERROR(J{rr}*{ppi_fa},"")').number_format = "#,##0.0;(#,##0.0)"
        ws_dd.cell(rr, 12, f'=IFERROR(J{rr}*{ppi_fb},"")').number_format = "#,##0.0;(#,##0.0)"
        ws_dd.cell(rr, 13, f'=IFERROR(J{rr}*{cpi_fa},"")').number_format = "#,##0.0;(#,##0.0)"
        ws_dd.cell(rr, 14, f'=IFERROR(J{rr}*{cpi_fb},"")').number_format = "#,##0.0;(#,##0.0)"
        # Free Cash Flow: Nominal (O), 1Q18-Adj PPI (P), Latest-Adj PPI (Q), 1Q18-Adj CPI (R), Latest-Adj CPI (S)
        ws_dd.cell(rr, 15, f"=RAW_Financials!K{rf_r}").number_format = "#,##0.0;(#,##0.0)"
        ws_dd.cell(rr, 16, f'=IFERROR(O{rr}*{ppi_fa},"")').number_format = "#,##0.0;(#,##0.0)"
        ws_dd.cell(rr, 17, f'=IFERROR(O{rr}*{ppi_fb},"")').number_format = "#,##0.0;(#,##0.0)"
        ws_dd.cell(rr, 18, f'=IFERROR(O{rr}*{cpi_fa},"")').number_format = "#,##0.0;(#,##0.0)"
        ws_dd.cell(rr, 19, f'=IFERROR(O{rr}*{cpi_fb},"")').number_format = "#,##0.0;(#,##0.0)"
        ws_dd.cell(rr, 20, "2020 ARTIFACT" if q.get("is_2020_artifact") else "")
        ws_dd.cell(rr, 21, f"=RAW_Financials!L{rf_r}")
        for cc in range(1, len(dd_hdrs) + 1):
            cell = ws_dd.cell(rr, cc)
            cell.border = BORDER_CELL
            if cc > 1:
                cell.font = FONT_BOLD if cc in (3, 4, 8, 9, 11, 12, 16, 17) else FONT_DATA
            if q.get("is_2020_artifact"):
                cell.fill = WARN_FILL
            elif i % 2 == 1:
                cell.fill = ZEBRA_FILL
    ws_dd.freeze_panes = "A5"
    _autofit(ws_dd)

    # ── 7. ANNUAL_DualBase (3 Sets for EVERY Annual Data Point + Base-Invariance Proof) ──
    ws_ad = wb.create_sheet("ANNUAL_DualBase")
    ws_ad["A1"] = f"DERIVED — ANNUAL THREE-BASIS ROLLUP (NOMINAL · {base_a_qk}-ADJ · {base_b_qk}-ADJ) & BASE-INVARIANCE PROOF ({company_name} · {tk_u})"
    ws_ad["A1"].font = FONT_TITLE
    ad_hdrs = [
        "Fiscal Year",
        "Nominal Rev\n($mm)",
        f"{ppi_sid}\n(Annual Avg)",
        f"REAL Rev\n1Q18-Adj ({base_a_qk} $mm)",
        f"REAL Rev\nLatest-Adj ({base_b_qk} $mm)",
        "Real Rev Index\n1Q18 (Latest=100)",
        "Real Rev Index\nLatest (Latest=100)",
        "Base Invariance\n(A - B = 0)",
        "Nominal EPS\n($)",
        "CPIAUCSL\n(Annual Avg)",
        f"REAL EPS (CPI)\n1Q18-Adj ({base_a_qk} $)",
        f"REAL EPS (CPI)\nLatest-Adj ({base_b_qk} $)",
        "Nominal OCF\n($mm)",
        f"REAL OCF ({ppi_sid})\n1Q18-Adj ({base_a_qk} $mm)",
        f"REAL OCF ({ppi_sid})\nLatest-Adj ({base_b_qk} $mm)",
        "Nominal FCF\n($mm)",
        f"REAL FCF ({ppi_sid})\n1Q18-Adj ({base_a_qk} $mm)",
        f"REAL FCF ({ppi_sid})\nLatest-Adj ({base_b_qk} $mm)",
    ]
    for c, h in enumerate(ad_hdrs, 1):
        ws_ad.cell(3, c, h)
    _style_header_row(ws_ad, 3, len(ad_hdrs))

    ann_chron = list(reversed(ann_rows))  # oldest -> newest
    ad_start = 4
    ad_end = max(ad_start, ad_start + len(ann_chron) - 1)
    for i, a in enumerate(ann_chron):
        rr = ad_start + i
        ws_ad.cell(rr, 1, f"FY{a.get('year')}").font = FONT_BOLD
        ws_ad.cell(rr, 2, round(a["revenue"] / 1e6, 2) if _num(a.get("revenue")) is not None else None).number_format = "#,##0.0"
        ws_ad.cell(rr, 3, round(a["ppi_avg"], 2) if _num(a.get("ppi_avg")) is not None else None).number_format = "0.00"
        ws_ad.cell(rr, 4, f'=IFERROR(B{rr}*(PPI_Quarterly!$B${base_a_row}/C{rr}),"")').number_format = "#,##0.0"
        ws_ad.cell(rr, 5, f'=IFERROR(B{rr}*(PPI_Quarterly!$B${base_b_row}/C{rr}),"")').number_format = "#,##0.0"
        ws_ad.cell(rr, 6, f'=IFERROR(D{rr}/$D${ad_end}*100,"")').number_format = "0.00"
        ws_ad.cell(rr, 7, f'=IFERROR(E{rr}/$E${ad_end}*100,"")').number_format = "0.00"
        ws_ad.cell(rr, 8, f'=IFERROR(F{rr}-G{rr},"")').number_format = "0.0000"
        ws_ad.cell(rr, 9, _num(a.get("eps_diluted"))).number_format = "$#,##0.00;($#,##0.00)"
        ws_ad.cell(rr, 10, round(a["cpi_avg"], 2) if _num(a.get("cpi_avg")) is not None else None).number_format = "0.00"
        ws_ad.cell(rr, 11, f'=IFERROR(I{rr}*(PPI_Quarterly!$C${base_a_row}/J{rr}),"")').number_format = "$#,##0.00;($#,##0.00)"
        ws_ad.cell(rr, 12, f'=IFERROR(I{rr}*(PPI_Quarterly!$C${base_b_row}/J{rr}),"")').number_format = "$#,##0.00;($#,##0.00)"
        ws_ad.cell(rr, 13, round(a["ocf"] / 1e6, 2) if _num(a.get("ocf")) is not None else None).number_format = "#,##0.0;(#,##0.0)"
        ws_ad.cell(rr, 14, f'=IFERROR(M{rr}*(PPI_Quarterly!$B${base_a_row}/C{rr}),"")').number_format = "#,##0.0;(#,##0.0)"
        ws_ad.cell(rr, 15, f'=IFERROR(M{rr}*(PPI_Quarterly!$B${base_b_row}/C{rr}),"")').number_format = "#,##0.0;(#,##0.0)"
        ws_ad.cell(rr, 16, round(a["fcf"] / 1e6, 2) if _num(a.get("fcf")) is not None else None).number_format = "#,##0.0;(#,##0.0)"
        ws_ad.cell(rr, 17, f'=IFERROR(P{rr}*(PPI_Quarterly!$B${base_a_row}/C{rr}),"")').number_format = "#,##0.0;(#,##0.0)"
        ws_ad.cell(rr, 18, f'=IFERROR(P{rr}*(PPI_Quarterly!$B${base_b_row}/C{rr}),"")').number_format = "#,##0.0;(#,##0.0)"
        for cc in range(1, len(ad_hdrs) + 1):
            ws_ad.cell(rr, cc).border = BORDER_CELL
            if cc in (2, 3, 9, 10, 13, 16):
                ws_ad.cell(rr, cc).font = FONT_INPUT
            elif cc in (4, 5, 11, 12, 14, 15, 17, 18):
                ws_ad.cell(rr, cc).font = FONT_BOLD
            elif cc > 1:
                ws_ad.cell(rr, cc).font = FONT_DATA
    ws_ad.freeze_panes = "A4"
    _autofit(ws_ad)

    # ── 7B. CAPITAL_ALLOC_3Basis (Every Income & Capital Allocation Line in 3 Sets!) ──
    ws_ca = wb.create_sheet("CAPITAL_ALLOC_3Basis")
    ws_ca["A1"] = f"DERIVED — THREE-BASIS INCOME & CAPITAL ALLOCATION (NOMINAL · {base_a_qk}-ADJ · {base_b_qk}-ADJ) — {company_name} ({tk_u}) [$mm]"
    ws_ca["A1"].font = FONT_TITLE
    ws_ca["A2"] = f"Operating lines (Gross Profit, EBITDA, EBIT, CapEx) deflated by {ppi_sid}; Shareholder/Creditor lines (Net Income, Dividends, Buybacks, Debt Repaid) deflated by CPIAUCSL."
    ws_ca["A2"].font = FONT_SUB

    ca_metrics = [
        ("Gross Profit", "gross_profit", "ppi"),
        ("EBITDA", "ebitda", "ppi"),
        ("EBIT", "ebit", "ppi"),
        ("Net Income", "net_income", "cpi"),
        ("CapEx", "capex", "ppi"),
        ("Dividends [Eq]", "dividends_paid", "cpi"),
        ("Buybacks [Eq]", "buybacks", "cpi"),
        ("Debt Repaid [Cred]", "debt_repaid", "cpi"),
    ]
    ca_hdrs = ["Period", "Basis"]
    for m_lbl, _, _ in ca_metrics:
        ca_hdrs.extend([
            f"{m_lbl}\nNominal ($mm)",
            f"{m_lbl}\n1Q18-Adj ({base_a_qk})",
            f"{m_lbl}\nLatest-Adj ({base_b_qk})",
        ])
    for c, h in enumerate(ca_hdrs, 1):
        ws_ca.cell(4, c, h)
    _style_header_row(ws_ca, 4, len(ca_hdrs))

    ca_r = 5
    # Recent standalone quarters (chronological)
    for qy in reversed(q_cap):
        qk = str(qy.get("qkey") or "")
        if not qk:
            continue
        ppi_fa = f"INDEX(PPI_Quarterly!$F${pq_start}:$F${pq_end},MATCH(A{ca_r},PPI_Quarterly!$A${pq_start}:$A${pq_end},0))"
        ppi_fb = f"INDEX(PPI_Quarterly!$G${pq_start}:$G${pq_end},MATCH(A{ca_r},PPI_Quarterly!$A${pq_start}:$A${pq_end},0))"
        cpi_fa = f"INDEX(PPI_Quarterly!$H${pq_start}:$H${pq_end},MATCH(A{ca_r},PPI_Quarterly!$A${pq_start}:$A${pq_end},0))"
        cpi_fb = f"INDEX(PPI_Quarterly!$I${pq_start}:$I${pq_end},MATCH(A{ca_r},PPI_Quarterly!$A${pq_start}:$A${pq_end},0))"
        ws_ca.cell(ca_r, 1, qk).font = FONT_BOLD
        ws_ca.cell(ca_r, 2, "Quarterly").font = FONT_DATA
        col_i = 3
        for _, m_key, kind in ca_metrics:
            v_raw = _num(qy.get(m_key))
            v_mm = round(v_raw / 1e6, 2) if v_raw is not None else None
            nom_col = get_column_letter(col_i)
            fa = ppi_fa if kind == "ppi" else cpi_fa
            fb = ppi_fb if kind == "ppi" else cpi_fb
            ws_ca.cell(ca_r, col_i, v_mm).number_format = "#,##0.0;(#,##0.0)"
            ws_ca.cell(ca_r, col_i + 1, f'=IFERROR({nom_col}{ca_r}*{fa},"")').number_format = "#,##0.0;(#,##0.0)"
            ws_ca.cell(ca_r, col_i + 2, f'=IFERROR({nom_col}{ca_r}*{fb},"")').number_format = "#,##0.0;(#,##0.0)"
            ws_ca.cell(ca_r, col_i).font = FONT_INPUT
            ws_ca.cell(ca_r, col_i + 1).font = FONT_BOLD
            ws_ca.cell(ca_r, col_i + 2).font = FONT_BOLD
            col_i += 3
        for cc in range(1, len(ca_hdrs) + 1):
            ws_ca.cell(ca_r, cc).border = BORDER_CELL
            if ca_r % 2 == 0:
                ws_ca.cell(ca_r, cc).fill = ZEBRA_FILL
        ca_r += 1

    # Annual Fiscal Years (referencing ANNUAL_DualBase annual avg PPI & CPI!)
    ann_row_by_fy = {f"FY{a.get('year')}": ad_start + idx_a for idx_a, a in enumerate(ann_chron)}
    for y in reversed(fy_cap):
        fy_lbl = f"FY{y.get('year')}"
        ad_r_ref = ann_row_by_fy.get(fy_lbl)
        ws_ca.cell(ca_r, 1, fy_lbl).font = FONT_BOLD
        ws_ca.cell(ca_r, 2, "Annual").font = FONT_DATA
        col_i = 3
        for _, m_key, kind in ca_metrics:
            v_raw = _num(y.get(m_key))
            v_mm = round(v_raw / 1e6, 2) if v_raw is not None else None
            nom_col = get_column_letter(col_i)
            ws_ca.cell(ca_r, col_i, v_mm).number_format = "#,##0.0;(#,##0.0)"
            if ad_r_ref:
                if kind == "ppi":
                    ws_ca.cell(ca_r, col_i + 1, f'=IFERROR({nom_col}{ca_r}*(PPI_Quarterly!$B${base_a_row}/ANNUAL_DualBase!$C${ad_r_ref}),"")').number_format = "#,##0.0;(#,##0.0)"
                    ws_ca.cell(ca_r, col_i + 2, f'=IFERROR({nom_col}{ca_r}*(PPI_Quarterly!$B${base_b_row}/ANNUAL_DualBase!$C${ad_r_ref}),"")').number_format = "#,##0.0;(#,##0.0)"
                else:
                    ws_ca.cell(ca_r, col_i + 1, f'=IFERROR({nom_col}{ca_r}*(PPI_Quarterly!$C${base_a_row}/ANNUAL_DualBase!$J${ad_r_ref}),"")').number_format = "#,##0.0;(#,##0.0)"
                    ws_ca.cell(ca_r, col_i + 2, f'=IFERROR({nom_col}{ca_r}*(PPI_Quarterly!$C${base_b_row}/ANNUAL_DualBase!$J${ad_r_ref}),"")').number_format = "#,##0.0;(#,##0.0)"
            ws_ca.cell(ca_r, col_i).font = FONT_INPUT
            ws_ca.cell(ca_r, col_i + 1).font = FONT_BOLD
            ws_ca.cell(ca_r, col_i + 2).font = FONT_BOLD
            col_i += 3
        for cc in range(1, len(ca_hdrs) + 1):
            ws_ca.cell(ca_r, cc).border = BORDER_CELL
            ws_ca.cell(ca_r, cc).fill = SUBHDR_FILL
        ca_r += 1

    ws_ca.freeze_panes = "C5"
    _autofit(ws_ca)

    # ── 8. WINDOW_STATS (+ Dynamic Gold & ETF Ratio Scenario Matrices) ───────
    ws_ws = wb.create_sheet("WINDOW_STATS")
    ws_ws["A1"] = f"WINDOW STATISTICS (NOMINAL · {base_a_qk}-ADJ · {base_b_qk}-ADJ) & RATIO SCENARIO MATRICES — {company_name} ({tk_u})"
    ws_ws["A1"].font = FONT_TITLE
    ws_ws["A2"] = f"Live formulas over DEFLATED_DualBase rows {dd_start}:{dd_end} ({len(q_rows)} quarters) covering all 3 bases for every series."
    ws_ws["A2"].font = FONT_SUB

    ws_hdrs = ["Series", "Col", "n", "Min", "Max", "Max / Min", "Mean", "Std Dev (Sample)", "Coeff. of Variation"]
    for c, h in enumerate(ws_hdrs, 1):
        ws_ws.cell(4, c, h)
    _style_header_row(ws_ws, 4, len(ws_hdrs))

    stat_defs = [
        ("Nominal Revenue ($mm)", "B", "#,##0.0;(#,##0.0)"),
        (f"REAL Revenue ({ppi_sid}) — 1Q18-Adj ({base_a_qk} $mm)", "C", "#,##0.0;(#,##0.0)"),
        (f"REAL Revenue ({ppi_sid}) — Latest-Adj ({base_b_qk} $mm)", "D", "#,##0.0;(#,##0.0)"),
        ("Nominal Diluted EPS ($)", "G", "$#,##0.00;($#,##0.00)"),
        (f"REAL Diluted EPS (CPI) — 1Q18-Adj ({base_a_qk} $)", "H", "$#,##0.00;($#,##0.00)"),
        (f"REAL Diluted EPS (CPI) — Latest-Adj ({base_b_qk} $)", "I", "$#,##0.00;($#,##0.00)"),
        ("Nominal Operating Cash Flow ($mm)", "J", "#,##0.0;(#,##0.0)"),
        (f"REAL OCF ({ppi_sid}) — 1Q18-Adj ({base_a_qk} $mm)", "K", "#,##0.0;(#,##0.0)"),
        (f"REAL OCF ({ppi_sid}) — Latest-Adj ({base_b_qk} $mm)", "L", "#,##0.0;(#,##0.0)"),
        (f"REAL OCF (CPIAUCSL) — 1Q18-Adj ({base_a_qk} $mm)", "M", "#,##0.0;(#,##0.0)"),
        (f"REAL OCF (CPIAUCSL) — Latest-Adj ({base_b_qk} $mm)", "N", "#,##0.0;(#,##0.0)"),
        ("Nominal Free Cash Flow ($mm)", "O", "#,##0.0;(#,##0.0)"),
        (f"REAL FCF ({ppi_sid}) — 1Q18-Adj ({base_a_qk} $mm)", "P", "#,##0.0;(#,##0.0)"),
        (f"REAL FCF ({ppi_sid}) — Latest-Adj ({base_b_qk} $mm)", "Q", "#,##0.0;(#,##0.0)"),
        (f"REAL FCF (CPIAUCSL) — 1Q18-Adj ({base_a_qk} $mm)", "R", "#,##0.0;(#,##0.0)"),
        (f"REAL FCF (CPIAUCSL) — Latest-Adj ({base_b_qk} $mm)", "S", "#,##0.0;(#,##0.0)"),
    ]
    for idx, (lbl, col_l, nfmt) in enumerate(stat_defs):
        rr = 5 + idx
        rng = f"DEFLATED_DualBase!{col_l}{dd_start}:{col_l}{dd_end}"
        ws_ws.cell(rr, 1, lbl).font = FONT_BOLD
        ws_ws.cell(rr, 2, col_l).alignment = Alignment(horizontal="center")
        ws_ws.cell(rr, 3, f"=COUNT({rng})").number_format = "0"
        ws_ws.cell(rr, 4, f'=IFERROR(MIN({rng}),"")').number_format = nfmt
        ws_ws.cell(rr, 5, f'=IFERROR(MAX({rng}),"")').number_format = nfmt
        ws_ws.cell(rr, 6, f'=IFERROR(IF(D{rr}>0,E{rr}/D{rr},""),"")').number_format = '0.00"x"'
        ws_ws.cell(rr, 7, f'=IFERROR(AVERAGE({rng}),"")').number_format = nfmt
        ws_ws.cell(rr, 8, f'=IFERROR(STDEV.S({rng}),"")').number_format = nfmt
        ws_ws.cell(rr, 9, f'=IFERROR(H{rr}/ABS(G{rr}),"")').number_format = "0.000"
        for cc in range(1, 10):
            ws_ws.cell(rr, cc).border = BORDER_CELL
            if cc > 1:
                ws_ws.cell(rr, cc).font = FONT_DATA

    ws_ws.cell(22, 1, f"Revenue CV Volatility Compression — {base_a_qk} Base (Nominal CV / 1Q18 Real CV)").font = FONT_BOLD
    ws_ws.cell(22, 2, '=IFERROR(I5/I6,"")').number_format = '0.00"x"'
    ws_ws.cell(22, 2).font = FONT_BOLD
    ws_ws.cell(22, 2).fill = HIGHLIGHT_FILL
    ws_ws.cell(22, 1).fill = HIGHLIGHT_FILL

    ws_ws.cell(23, 1, f"Revenue CV Volatility Compression — {base_b_qk} Base (Nominal CV / Latest Real CV)").font = FONT_BOLD
    ws_ws.cell(23, 2, '=IFERROR(I5/I7,"")').number_format = '0.00"x"'
    ws_ws.cell(23, 2).font = FONT_BOLD
    ws_ws.cell(23, 2).fill = HIGHLIGHT_FILL
    ws_ws.cell(23, 1).fill = HIGHLIGHT_FILL

    ws_ws.cell(24, 1, f"Dual-Base Invariance Proof (1Q18 Real CV minus {base_b_qk} Real CV = 0.0000)").font = FONT_BOLD
    ws_ws.cell(24, 2, '=IFERROR(I6-I7,"")').number_format = "0.0000"
    ws_ws.cell(24, 2).font = FONT_BOLD
    ws_ws.cell(24, 2).fill = OK_FILL
    ws_ws.cell(24, 1).fill = OK_FILL

    ws_ws.cell(25, 1, "OCF CV Volatility Compression Ratio (Nominal OCF CV / Real PPI OCF CV)").font = FONT_BOLD
    ws_ws.cell(25, 2, '=IFERROR(I11/I13,"")').number_format = '0.00"x"'
    ws_ws.cell(25, 2).font = FONT_BOLD
    ws_ws.cell(25, 2).fill = HIGHLIGHT_FILL
    ws_ws.cell(25, 1).fill = HIGHLIGHT_FILL

    # Append live Gold & ETF Ratio Scenario Matrices (from summary_doc)
    cur_r = 28
    har = summary_doc.get("hard_asset_and_ratios") or {}
    for m_key, m_title in [
        ("gold_scenario_matrix", f"{tk_u} / GOLD RATIO SCENARIO MATRIX (Below-500 · Nearest-100 · Spot · Above-500)"),
        ("etf_scenario_matrix", f"{tk_u} / {har.get('etf_tk') or 'ETF'} BENCHMARK RATIO SCENARIO MATRIX"),
    ]:
        mat = har.get(m_key)
        if not isinstance(mat, dict) or not mat.get("columns") or not mat.get("rows"):
            continue
        ws_ws.cell(cur_r, 1, m_title).font = FONT_SEC
        cols_m = sorted(mat["columns"], key=lambda x: x["bench_price"])
        # Deduplicate exact price columns
        uniq_cols = []
        seen_bp = set()
        for c_item in cols_m:
            bp = c_item["bench_price"]
            if bp not in seen_bp:
                seen_bp.add(bp)
                uniq_cols.append(c_item)
        ws_ws.cell(cur_r + 1, 1, "Ratio Boundary")
        ws_ws.cell(cur_r + 1, 2, "Ratio")
        for j, c_item in enumerate(uniq_cols):
            ws_ws.cell(cur_r + 1, 3 + j, c_item["label"])
        _style_header_row(ws_ws, cur_r + 1, 2 + len(uniq_cols), fill=CRIMSON_FILL)
        # Benchmark price driver row (editable inputs!)
        px_row = cur_r + 2
        ws_ws.cell(px_row, 1, f"{mat.get('benchmark', 'Benchmark')} Price ($)").font = FONT_BOLD
        ws_ws.cell(px_row, 2, "—").alignment = Alignment(horizontal="center")
        for j, c_item in enumerate(uniq_cols):
            c_cell = ws_ws.cell(px_row, 3 + j, c_item["bench_price"])
            c_cell.font = FONT_INPUT
            c_cell.number_format = "$#,##0.00"
            c_cell.fill = SUBHDR_FILL
            c_cell.border = BORDER_CELL
        ws_ws.cell(px_row, 1).fill = SUBHDR_FILL
        ws_ws.cell(px_row, 1).border = BORDER_CELL
        ws_ws.cell(px_row, 2).fill = SUBHDR_FILL
        ws_ws.cell(px_row, 2).border = BORDER_CELL

        for k_idx, r_item in enumerate(mat["rows"]):
            rr = px_row + 1 + k_idx
            is_cur = "Current" in r_item["boundary"]
            ws_ws.cell(rr, 1, r_item["boundary"]).font = FONT_BOLD if is_cur else FONT_DATA
            c_rat = ws_ws.cell(rr, 2, r_item["ratio"])
            c_rat.font = FONT_INPUT
            c_rat.number_format = "0.00000" if r_item["ratio"] < 0.05 else "0.0000"
            for j in range(len(uniq_cols)):
                col_l = get_column_letter(3 + j)
                cell = ws_ws.cell(rr, 3 + j, f"=$B{rr}*{col_l}${px_row}")
                cell.number_format = "$#,##0.00"
                cell.font = FONT_BOLD if is_cur else FONT_DATA
                cell.border = BORDER_CELL
                if is_cur:
                    cell.fill = HIGHLIGHT_FILL
            ws_ws.cell(rr, 1).border = BORDER_CELL
            ws_ws.cell(rr, 2).border = BORDER_CELL
            if is_cur:
                ws_ws.cell(rr, 1).fill = HIGHLIGHT_FILL
                ws_ws.cell(rr, 2).fill = HIGHLIGHT_FILL
        cur_r = px_row + len(mat["rows"]) + 3

    _autofit(ws_ws)

    target_dir = out_dir or (REPO_ROOT / "data" / "workbooks" / "xlsx")
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / f"{safe_tk}_PPI_Reconciliation.xlsx"
    wb.save(out_path)
    return out_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Build Dual-Base PPI & CPI Reconciliation Excel Workbooks (.xlsx).")
    ap.add_argument("--tickers", nargs="+", help="One or more tickers")
    ap.add_argument("--all", action="store_true", help="Build workbooks for all tickers with data/briefs/data/<TK>.json")
    args = ap.parse_args()

    data_dir = REPO_ROOT / "data" / "briefs" / "data"
    tickers: List[str] = []
    if args.tickers:
        for chunk in args.tickers:
            for tk in chunk.split(","):
                if tk.strip():
                    tickers.append(tk.strip().upper())
    elif args.all:
        tickers = sorted(fp.stem.replace("_", ":").upper() for fp in data_dir.glob("*.json"))
    else:
        ap.error("Provide --tickers <TK ...> or --all")

    mp = REPO_ROOT / "data" / "fincept" / "macro_deflators.json"
    macro_doc = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else get_macro_deflators(force_refresh=False)

    for tk in tickers:
        out = build_ppi_workbook(tk, macro_doc=macro_doc)
        if out:
            print(f"  -> {out.relative_to(REPO_ROOT)} ({out.stat().st_size:,} bytes)")
        else:
            print(f"  [skip] {tk}: missing data/briefs/data/{tk.replace(':', '_')}.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
