#!/usr/bin/env python3
"""Extract complete standalone quarterly financials & cash flows starting from Q1 2018
(up to 35+ quarters through latest 2026 release) for every Energy Desk ticker.

Source hierarchy:
  1. Primary [V]: SEC EDGAR XBRL CompanyFacts (us-gaap + ifrs-full) with predecessor
     CIK chaining (e.g., XOM 0000034088 -> 0002115436, CLB 0001000229 -> 0001958086,
     XPRO 0001575828 -> 0002126198). Accurately un-accumulates cumulative YTD cash
     flows (3m/6m/9m/12m) by fiscal-year start date and derives standalone Q4 from
     FY 10-K minus 9M YTD so any fiscal calendar (Dec/Jan/Sep) produces clean standalone
     quarterly Revenue, Operating Income, Net Income, Diluted EPS, OCF, CapEx, and FCF.
  2. Secondary [F]: StockAnalysis quarterly Income & Cash Flow statements (for non-SEC
     Canadian/Hong Kong/FPI energy issuers like GEI:CA, SGY:CA, SOIL:CA, RGSI:CA,
     VLERF, TWMIF, JRNGF, PCCYF, plus PBT/TK/TGS and recent IPO gap-fills).
  3. Tertiary [F]: Local Fincept/yfinance quarterly statements for brand-new quarters.

Outputs: data/briefs/quarterly/<SAFE_TK>.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

ROOT = Path(__file__).resolve().parent.parent
SEC_HEADERS = {
    # SEC asks for a descriptive User-Agent with a contact; it comes from the SEC_USER_AGENT
    # environment variable (a GitHub secret in Actions) and is never written into the repo.
    "User-Agent": os.environ.get("SEC_USER_AGENT", "").strip() or "energy-desk research (set SEC_USER_AGENT)",
    "Accept": "application/json",
}
WEB_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
}

# Verified SEC CIK chains (oldest predecessor -> newest successor)
CIK_CHAINS: Dict[str, List[str]] = {
    "XOM": ["0000034088", "0002115436"],
    "CLB": ["0001000229", "0001958086"],
    "XPRO": ["0001575828", "0002126198"],
    "APA": ["0000006769", "0001841666"],   # Apache Corp -> APA Corp (holding co. reorg, 2021)
    "DINO": ["0000048039", "0001915657"],  # HollyFrontier -> HF Sinclair (2022)
}

# StockAnalysis paths for non-US / FPI / Royalty / thin-XBRL tickers
SA_PATHS: Dict[str, str] = {
    "GEI:CA": "quote/tsx/GEI",
    "SGY:CA": "quote/tsx/SGY",
    "SOIL:CA": "quote/tsx/SOIL",
    "RGSI:CA": "quote/tsx/RGSI",
    "VLERF": "quote/tsx/VLE",
    "TWMIF": "quote/tsx/TWM",
    "JRNGF": "quote/tsx/JOY",
    "PCCYF": "quote/hkg/0857",
    "PBT": "stocks/pbt",
    "TK": "stocks/tk",
    "TGS": "stocks/tgs",
    "ANNA": "stocks/anna",
    "BKV": "stocks/bkv",
    "EROK": "stocks/erok",
    "HMH": "stocks/hmh",
    "TBN": "stocks/tbn",
    "WBI": "stocks/wbi",
    "WHK": "stocks/whk",
}

# Prioritized SEC XBRL tag lists (us-gaap + ifrs-full)
CONCEPT_TAGS: Dict[str, List[Tuple[str, str]]] = {
    "revenue": [
        ("us-gaap", "RevenueFromContractWithCustomerExcludingAssessedTax"),
        ("us-gaap", "Revenues"),
        ("us-gaap", "SalesRevenueNet"),
        ("us-gaap", "RevenueFromContractWithCustomerIncludingAssessedTax"),
        ("us-gaap", "OilAndGasRevenue"),
        ("us-gaap", "RefiningAndMarketingRevenue"),
        ("us-gaap", "RegulatedAndUnregulatedOperatingRevenue"),
        ("ifrs-full", "Revenue"),
        ("ifrs-full", "RevenueFromContractsWithCustomers"),
    ],
    "cost_of_revenue": [
        ("us-gaap", "CostOfGoodsAndServicesSold"),
        ("us-gaap", "CostOfRevenue"),
        ("us-gaap", "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization"),
        ("us-gaap", "CostsAndExpenses"),
        ("ifrs-full", "CostOfSales"),
    ],
    "operating_income": [
        ("us-gaap", "OperatingIncomeLoss"),
        ("ifrs-full", "ProfitLossFromOperatingActivities"),
    ],
    "net_income": [
        ("us-gaap", "NetIncomeLoss"),
        ("us-gaap", "NetIncomeLossAvailableToCommonStockholdersBasic"),
        ("us-gaap", "ProfitLoss"),
        ("ifrs-full", "ProfitLossAttributableToOwnersOfParent"),
        ("ifrs-full", "ProfitLoss"),
    ],
    "eps_diluted": [
        ("us-gaap", "EarningsPerShareDiluted"),
        ("us-gaap", "EarningsPerShareBasic"),
        ("us-gaap", "NetIncomeLossPerOutstandingLimitedPartnershipUnitDilutedNetOfTax"),  # MLPs (e.g. MPLX): per common unit
        ("us-gaap", "NetIncomeLossPerOutstandingLimitedPartnershipUnitBasicNetOfTax"),
        ("us-gaap", "IncomeLossFromContinuingOperationsPerDilutedShare"),
        ("ifrs-full", "DilutedEarningsLossPerShare"),
        ("ifrs-full", "BasicEarningsLossPerShare"),
    ],
    "operating_cash_flow": [
        ("us-gaap", "NetCashProvidedByUsedInOperatingActivities"),
        ("us-gaap", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"),
        ("ifrs-full", "CashFlowsFromUsedInOperatingActivities"),
    ],
    "capex": [
        ("us-gaap", "PaymentsToAcquirePropertyPlantAndEquipment"),
        ("us-gaap", "PaymentsToExploreAndDevelopOilAndGasProperties"),
        ("us-gaap", "PaymentsToAcquireOilAndGasPropertyAndEquipment"),
        ("us-gaap", "PaymentsToAcquireProductiveAssets"),
        ("us-gaap", "PaymentsForCapitalImprovements"),
        ("us-gaap", "PaymentsToAcquireOilAndGasProperty"),
        ("ifrs-full", "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities"),
    ],
    "dividends_paid": [
        ("us-gaap", "PaymentsOfDividendsCommonStock"),
        ("us-gaap", "PaymentsOfDividends"),
        ("us-gaap", "PaymentsOfOrdinaryDividends"),
        ("ifrs-full", "DividendsPaidClassifiedAsFinancingActivities"),
    ],
    "buybacks": [
        ("us-gaap", "PaymentsForRepurchaseOfCommonStock"),
        ("us-gaap", "PaymentsForRepurchaseOfEquity"),
        ("ifrs-full", "PaymentsToAcquireOrRedeemEntitysShares"),
    ],
}

VALID_FORMS = {"10-Q", "10-Q/A", "10-K", "10-K/A", "20-F", "20-F/A", "6-K", "S-1", "S-1/A"}


def _num(v: Any) -> Optional[float]:
    try:
        if v is None or isinstance(v, bool):
            return None
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _date_to_qkey(dstr: str) -> Optional[str]:
    if not dstr or len(dstr) < 7:
        return None
    try:
        yr = int(dstr[:4])
        mo = int(dstr[5:7])
        # Handle fiscal quarters ending in early next month (e.g., Jan 2 -> Q4 prior year)
        day = int(dstr[8:10]) if len(dstr) >= 10 else 28
        if day <= 6:
            d = dt.date(yr, mo, day) - dt.timedelta(days=10)
            yr, mo = d.year, d.month
        return f"{yr}Q{(mo - 1) // 3 + 1}"
    except ValueError:
        return None


def _extract_xbrl_series(
    facts_list: List[dict],
    tag_specs: List[Tuple[str, str]],
    unit_filter: Optional[str] = None,
    prefer_ytd_diff: bool = False,
) -> Dict[str, Tuple[float, str, str]]:
    """Extract standalone quarterly values from one or more CompanyFacts JSONs (chained CIKs).
    Returns {qkey: (value, end_date, note)} covering Q1 2018+."""
    # Collect deduplicated duration spans: (start, end) -> (filed, priority_idx, val, form)
    spans: Dict[Tuple[str, str], Tuple[str, int, float, str]] = {}

    for cf in facts_list:
        facts = cf.get("facts") or {}
        for prio, (tax, tag) in enumerate(tag_specs):
            t_obj = (facts.get(tax) or {}).get(tag)
            if not isinstance(t_obj, dict):
                continue
            units = t_obj.get("units") or {}
            # Choose unit bucket (USD preferred, then USD/shares for EPS, else first matching)
            chosen_obs = []
            if unit_filter == "eps":
                for uk, obs in units.items():
                    if "shares" in uk.lower():
                        chosen_obs.extend(obs)
            else:
                if "USD" in units:
                    chosen_obs = units["USD"]
                else:
                    for uk, obs in units.items():
                        if uk.upper() in ("USD", "CAD", "ARS", "CNY", "EUR", "GBP", "NOK"):
                            chosen_obs.extend(obs)
                            break
            for ob in chosen_obs:
                if not isinstance(ob, dict):
                    continue
                form = str(ob.get("form") or "").upper()
                if form and form not in VALID_FORMS:
                    continue
                s_dt = str(ob.get("start") or "")[:10]
                e_dt = str(ob.get("end") or "")[:10]
                if not s_dt or not e_dt or e_dt < "2017-12-15":
                    continue
                val = _num(ob.get("val"))
                if val is None:
                    continue
                filed = str(ob.get("filed") or "")[:10]
                key = (s_dt, e_dt)
                prev = spans.get(key)
                # Prefer higher tag priority only if same filing vintage, else prefer newer filing revision;
                # actually prefer lower prio (canonical revenue/OCF tag) unless missing, and within same tag latest filed!
                if prev is None or (prio < prev[1]) or (prio == prev[1] and filed >= prev[0]):
                    spans[key] = (filed, prio, val, form)

    if not spans:
        return {}

    # Separate direct standalone quarters (70..108 days) vs cumulative YTD spans (by start date)
    direct_q: Dict[str, Tuple[float, str, str, str]] = {}  # qkey -> (val, end, filed, note)
    by_start: Dict[str, List[Tuple[str, int, float, str]]] = {}  # start -> [(end, days, val, filed)]

    for (s_dt, e_dt), (filed, _prio, val, _form) in spans.items():
        try:
            d0 = dt.date.fromisoformat(s_dt)
            d1 = dt.date.fromisoformat(e_dt)
        except ValueError:
            continue
        days = (d1 - d0).days
        if days < 65 or days > 390:
            continue
        by_start.setdefault(s_dt, []).append((e_dt, days, val, filed))
        if 68 <= days <= 112:
            qk = _date_to_qkey(e_dt)
            if qk and qk >= "2018Q1":
                prev = direct_q.get(qk)
                if prev is None or filed >= prev[2]:
                    direct_q[qk] = (val, e_dt, filed, "SEC XBRL [V]")

    # Un-accumulate YTD chains sharing the exact same fiscal-year start date
    derived_q: Dict[str, Tuple[float, str, str, str]] = {}
    for s_dt, chain in by_start.items():
        # Keep only one observation per end date (already deduplicated in spans)
        chain.sort(key=lambda x: x[0])
        # Group into ~90d, ~180d, ~270d, ~365d buckets
        prev_end: Optional[dt.date] = None
        prev_val: Optional[float] = None
        for e_dt, days, val, filed in chain:
            d1 = dt.date.fromisoformat(e_dt)
            qk = _date_to_qkey(e_dt)
            if not qk:
                continue
            if 68 <= days <= 112:
                if qk >= "2018Q1":
                    p = derived_q.get(qk)
                    if p is None or filed >= p[2]:
                        derived_q[qk] = (val, e_dt, filed, "SEC XBRL [V]")
                prev_end, prev_val = d1, val
            elif prev_end is not None and prev_val is not None:
                gap = (d1 - prev_end).days
                if 68 <= gap <= 116:
                    standalone = val - prev_val
                    if qk >= "2018Q1":
                        note = "SEC XBRL Q4-derived [V]" if days >= 330 else "SEC XBRL YTD-diff [V]"
                        p = derived_q.get(qk)
                        if p is None or filed >= p[2]:
                            derived_q[qk] = (standalone, e_dt, filed, note)
                    prev_end, prev_val = d1, val
                elif gap > 116:
                    # Try matching against an earlier point in chain ~90 days prior (e.g. 9M -> 12M even if 6M existed)
                    best_match = None
                    for pe_dt, _pd, pval, _pf in reversed(chain):
                        if pe_dt >= e_dt:
                            continue
                        g2 = (d1 - dt.date.fromisoformat(pe_dt)).days
                        if 68 <= g2 <= 116:
                            best_match = pval
                            break
                    if best_match is not None and qk >= "2018Q1":
                        note = "SEC XBRL Q4-derived [V]" if days >= 330 else "SEC XBRL YTD-diff [V]"
                        p = derived_q.get(qk)
                        if p is None or filed >= p[2]:
                            derived_q[qk] = (val - best_match, e_dt, filed, note)
                    prev_end, prev_val = d1, val
            else:
                # No Q1 in same chain, check if we have direct Q1/Q2/Q3 for Q4 derivation below
                prev_end, prev_val = d1, val

    # Combine direct standalone quarters + YTD-derived quarters
    out: Dict[str, Tuple[float, str, str]] = {}
    all_qks = set(direct_q.keys()) | set(derived_q.keys())
    for qk in sorted(all_qks):
        if prefer_ytd_diff:
            # For cash flow, direct 3m is great for Q1 (and standalone quarters), derived fills Q2/Q3/Q4
            if qk in direct_q:
                v, e, _f, n = direct_q[qk]
                out[qk] = (v, e, n)
            elif qk in derived_q:
                v, e, _f, n = derived_q[qk]
                out[qk] = (v, e, n)
        else:
            if qk in direct_q:
                v, e, _f, n = direct_q[qk]
                out[qk] = (v, e, n)
            elif qk in derived_q:
                v, e, _f, n = derived_q[qk]
                out[qk] = (v, e, n)

    # Final Q4 derivation fallback: if FY 12m exists AND direct Q1+Q2+Q3 all exist for that FY, derive Q4!
    for s_dt, chain in by_start.items():
        for e_dt, days, fy_val, _filed in chain:
            if days < 335:
                continue
            q4_k = _date_to_qkey(e_dt)
            if not q4_k or q4_k < "2018Q1" or q4_k in out:
                continue
            # Find the 3 preceding quarters strictly inside (s_dt, e_dt)
            inner = [
                v for k, (v, end_d, _) in out.items()
                if s_dt < end_d < e_dt
            ]
            if len(inner) == 3:
                out[q4_k] = (fy_val - sum(inner), e_dt, "SEC XBRL Q4-derived [V]")

    return out


def _parse_stockanalysis_financial_data(html_text: str) -> Dict[str, List[Any]]:
    """Extract the embedded SvelteKit `financialData:{datekey:...}` or `data:{datekey:...}` object."""
    m = re.search(r"(?:financialData|data):\{(?=datekey:\[)", html_text)
    if not m:
        return {}
    start = m.end() - 1
    depth = 0
    end = start
    for i in range(start, min(len(html_text), start + 120_000)):
        ch = html_text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    raw = html_text[start:end]
    if not raw or len(raw) < 20:
        return {}
    # Parse key:[...] pairs robustly via regex (avoiding JS identifier quoting pitfalls)
    out: Dict[str, List[Any]] = {}
    for km in re.finditer(r"([A-Za-z0-9_]+):(\[[^\]]*\])", raw):
        k = km.group(1)
        arr_txt = km.group(2)
        try:
            arr = json.loads(arr_txt)
            if isinstance(arr, list):
                out[k] = arr
        except Exception:
            pass
    return out


def fetch_stockanalysis_quarterly(path: str) -> Dict[str, Dict[str, Any]]:
    """Fetch quarterly Income Statement + Cash Flow Statement from StockAnalysis."""
    sess = requests.Session()
    qmap: Dict[str, Dict[str, Any]] = {}
    urls = [
        ("inc", f"https://stockanalysis.com/{path}/financials/?p=quarterly"),
        ("cf", f"https://stockanalysis.com/{path}/financials/cash-flow-statement/?p=quarterly"),
    ]
    for kind, url in urls:
        try:
            r = sess.get(url, headers=WEB_HEADERS, timeout=14)
            if r.status_code != 200:
                continue
            fd = _parse_stockanalysis_financial_data(r.text)
            dates = fd.get("datekey") or []
            if not dates:
                continue
            for i, dstr in enumerate(dates):
                if not isinstance(dstr, str) or dstr < "2017-12-15":
                    continue
                qk = _date_to_qkey(dstr)
                if not qk or qk < "2018Q1":
                    continue
                row = qmap.setdefault(qk, {"qkey": qk, "end": dstr, "source": "StockAnalysis [F]"})
                def _g(*keys: str) -> Optional[float]:
                    for k in keys:
                        arr = fd.get(k)
                        if isinstance(arr, list) and i < len(arr):
                            v = _num(arr[i])
                            if v is not None:
                                return v
                    return None

                if kind == "inc":
                    v = _g("revenue", "totalRevenue")
                    if v is not None: row["revenue"] = v
                    v = _g("cor", "costOfRevenue")
                    if v is not None: row["cost_of_revenue"] = v
                    v = _g("opinc", "operatingIncome")
                    if v is not None: row["operating_income"] = v
                    v = _g("netinc", "netIncome", "netincCommon")
                    if v is not None: row["net_income"] = v
                    v = _g("epsdil", "epsbas", "eps")
                    if v is not None: row["eps_diluted"] = v
                else:
                    v = _g("ncfo", "operatingCashFlow")
                    if v is not None: row["operating_cash_flow"] = v
                    v = _g("capex", "capitalExpenditure")
                    if v is not None: row["capex"] = abs(v)
                    v = _g("fcf", "freeCashFlow")
                    if v is not None: row["fcf"] = v
                    v = _g("ncfdiv", "dividendsPaid")
                    if v is not None: row["dividends_paid"] = abs(v)
                    v = _g("ncfcommon", "shareRepurchases")
                    if v is not None and v < 0: row["buybacks"] = abs(v)
                    if row.get("fcf") is None and row.get("operating_cash_flow") is not None and row.get("capex") is not None:
                        row["fcf"] = row["operating_cash_flow"] - abs(row["capex"])
        except Exception:
            continue
    return qmap


def _fetch_sec_facts(cik: str) -> Optional[dict]:
    c10 = str(cik).strip().zfill(10)
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c10}.json"
    for attempt in range(3):
        try:
            r = requests.get(url, headers=SEC_HEADERS, timeout=22)
            if r.status_code == 404:
                return None
            if r.status_code == 429:
                time.sleep(1.5 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        except Exception:
            time.sleep(0.8 * (attempt + 1))
    return None


def _extract_fincept_quarterly(bdoc: dict) -> Dict[str, Dict[str, Any]]:
    fin = (bdoc.get("fincept") or {}).get("financials") or {}
    q_inc = ((fin.get("quarterly") or {}).get("income_statement") or {}) if isinstance(fin, dict) else {}
    q_cf = ((fin.get("quarterly") or {}).get("cash_flow") or {}) if isinstance(fin, dict) else {}
    out: Dict[str, Dict[str, Any]] = {}
    all_dates = set(q_inc.keys() if isinstance(q_inc, dict) else []) | set(q_cf.keys() if isinstance(q_cf, dict) else [])
    for dkey in all_dates:
        dstr = str(dkey)[:10]
        qk = _date_to_qkey(dstr)
        if not qk or qk < "2018Q1":
            continue
        ir = q_inc.get(dkey) if isinstance(q_inc, dict) else {}
        cr = q_cf.get(dkey) if isinstance(q_cf, dict) else {}
        ir = ir if isinstance(ir, dict) else {}
        cr = cr if isinstance(cr, dict) else {}
        def _pk(d: dict, ks: List[str]) -> Optional[float]:
            for k in ks:
                if k in d:
                    v = _num(d[k])
                    if v is not None:
                        return v
            return None
        ocf = _pk(cr, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
        capex = _pk(cr, ["Capital Expenditure", "Purchase Of PPE"])
        fcf = _pk(cr, ["Free Cash Flow"])
        if fcf is None and ocf is not None and capex is not None:
            fcf = ocf - abs(capex)
        out[qk] = {
            "qkey": qk,
            "end": dstr,
            "revenue": _pk(ir, ["Total Revenue", "Operating Revenue", "Revenue"]),
            "cost_of_revenue": _pk(ir, ["Cost Of Revenue", "Reconciled Cost Of Revenue"]),
            "operating_income": _pk(ir, ["Operating Income", "EBIT"]),
            "net_income": _pk(ir, ["Net Income", "Net Income Common Stockholders"]),
            "eps_diluted": _pk(ir, ["Diluted EPS", "Basic EPS"]),
            "operating_cash_flow": ocf,
            "capex": abs(capex) if capex is not None else None,
            "fcf": fcf,
            "dividends_paid": abs(_pk(cr, ["Cash Dividends Paid", "Common Stock Dividend Paid"])) if _pk(cr, ["Cash Dividends Paid", "Common Stock Dividend Paid"]) is not None else None,
            "buybacks": abs(_pk(cr, ["Repurchase Of Capital Stock", "Common Stock Payments"])) if _pk(cr, ["Repurchase Of Capital Stock", "Common Stock Payments"]) is not None else None,
            "source": "Fincept [F]",
        }
    return out


def collect_quarterly_for_ticker(tk: str, sec_ticker_map: Dict[str, str]) -> dict:
    tk_u = tk.strip().upper()
    safe_tk = tk_u.replace(":", "_")
    bdoc_path = ROOT / "data" / "briefs" / "data" / f"{safe_tk}.json"
    bdoc = json.loads(bdoc_path.read_text(encoding="utf-8")) if bdoc_path.exists() else {}
    fincept = bdoc.get("fincept") or {}
    prof = fincept.get("profile") or {}
    company_name = str(prof.get("companyName") or prof.get("shortName") or tk_u)
    currency = str(prof.get("currency") or (fincept.get("info") or {}).get("currency") or ("CAD" if tk_u.endswith(":CA") else "USD"))

    # Resolve CIK chain
    ciks: List[str] = list(CIK_CHAINS.get(tk_u, []))
    if not ciks:
        c = sec_ticker_map.get(tk_u) or (fincept.get("sec_xbrl") or {}).get("cik")
        if c:
            ciks = [str(c).zfill(10)]

    # 1. SEC EDGAR XBRL extraction
    facts_list: List[dict] = []
    ciks_loaded: List[str] = []
    for cik in ciks:
        f = _fetch_sec_facts(cik)
        if f:
            facts_list.append(f)
            ciks_loaded.append(cik)

    q_merged: Dict[str, Dict[str, Any]] = {}
    sources_used: List[str] = []

    if facts_list:
        sources_used.append(f"SEC EDGAR XBRL ({'+'.join(ciks_loaded)})")
        for field, tags in CONCEPT_TAGS.items():
            ufilter = "eps" if field == "eps_diluted" else None
            pref_ytd = field in ("operating_cash_flow", "capex", "dividends_paid", "buybacks")
            series = _extract_xbrl_series(facts_list, tags, unit_filter=ufilter, prefer_ytd_diff=pref_ytd)
            for qk, (val, end_d, note) in series.items():
                row = q_merged.setdefault(qk, {"qkey": qk, "end": end_d, "source": note})
                if not row.get("end") or end_d > row["end"]:
                    row["end"] = end_d
                if field in ("capex", "dividends_paid", "buybacks"):
                    row[field] = abs(val)
                else:
                    row[field] = val
                if field == "operating_cash_flow":
                    row["ocf_source"] = note
                if field == "revenue":
                    row["rev_source"] = note

    # Compute FCF for SEC rows
    for row in q_merged.values():
        ocf = row.get("operating_cash_flow")
        cap = row.get("capex")
        if ocf is not None and cap is not None:
            row["fcf"] = ocf - abs(cap)

    # 2. StockAnalysis supplement (for non-US, FPI, Royalty, or any ticker with < 28 quarters / missing OCF or FCF)
    ocf_count = sum(1 for r in q_merged.values() if r.get("operating_cash_flow") is not None)
    fcf_count = sum(1 for r in q_merged.values() if r.get("fcf") is not None)
    sa_path = SA_PATHS.get(tk_u)
    if not sa_path and (len(q_merged) < 28 or ocf_count < 20 or fcf_count < 20) and ":" not in tk_u:
        sa_path = f"stocks/{tk_u.lower()}"
    if sa_path and (len(q_merged) < 28 or ocf_count < 20 or fcf_count < 20):
        sa_map = fetch_stockanalysis_quarterly(sa_path)
        if sa_map:
            sources_used.append(f"StockAnalysis ({sa_path})")
            for qk, sr in sa_map.items():
                row = q_merged.setdefault(qk, {"qkey": qk, "end": sr["end"], "source": sr["source"]})
                for fld in ("revenue", "cost_of_revenue", "operating_income", "net_income", "eps_diluted", "operating_cash_flow", "capex", "fcf", "dividends_paid", "buybacks"):
                    if row.get(fld) is None and sr.get(fld) is not None:
                        row[fld] = sr[fld]
                        if fld == "operating_cash_flow" and not row.get("ocf_source"):
                            row["ocf_source"] = "StockAnalysis [F]"
                        if fld == "revenue" and not row.get("rev_source"):
                            row["rev_source"] = "StockAnalysis [F]"

    # 3. Fincept local quarterly supplement (latest quarter catch-up)
    fin_map = _extract_fincept_quarterly(bdoc)
    if fin_map:
        added_fin = False
        for qk, fr in fin_map.items():
            row = q_merged.setdefault(qk, {"qkey": qk, "end": fr["end"], "source": "Fincept [F]"})
            for fld in ("revenue", "cost_of_revenue", "operating_income", "net_income", "eps_diluted", "operating_cash_flow", "capex", "fcf", "dividends_paid", "buybacks"):
                if row.get(fld) is None and fr.get(fld) is not None:
                    row[fld] = fr[fld]
                    added_fin = True
                    if fld == "operating_cash_flow" and not row.get("ocf_source"):
                        row["ocf_source"] = "Fincept [F]"
                    if fld == "revenue" and not row.get("rev_source"):
                        row["rev_source"] = "Fincept [F]"
        if added_fin:
            sources_used.append("Fincept/Yahoo [F]")

    # Final FCF pass + clean chronological ordering from 2018Q1 onward
    ordered = []
    for qk in sorted(q_merged.keys()):
        if qk < "2018Q1":
            continue
        r = q_merged[qk]
        if r.get("fcf") is None and r.get("operating_cash_flow") is not None and r.get("capex") is not None:
            r["fcf"] = r["operating_cash_flow"] - abs(r["capex"])
        # Keep rows that have at least one core metric
        if any(r.get(f) is not None for f in ("revenue", "operating_cash_flow", "net_income", "eps_diluted")):
            ordered.append(r)

    start_q = ordered[0]["qkey"] if ordered else None
    end_q = ordered[-1]["qkey"] if ordered else None
    n_rev = sum(1 for r in ordered if r.get("revenue") is not None)
    n_ocf = sum(1 for r in ordered if r.get("operating_cash_flow") is not None)
    n_fcf = sum(1 for r in ordered if r.get("fcf") is not None)

    coverage_note = ""
    if start_q and start_q <= "2018Q2":
        coverage_note = f"Full Q1 2018+ standalone quarterly history ({start_q}–{end_q}, {len(ordered)} quarters)."
    elif not ciks_loaded:
        coverage_note = f"Non-SEC foreign/Canadian issuer ({currency}); public quarterly feed spans {start_q}–{end_q} ({len(ordered)} quarters; pre-2022 history requires SEDAR+/HKEX PDF filings)."
    else:
        coverage_note = f"GAP: history before {start_q} not yet collected ({start_q}–{end_q}, {len(ordered)} quarters). Only a verified earliest_public_q + earliest_public_basis exempts quarters before 2018Q1-equivalent; see pipeline/check_history_2018.py."

    payload = {
        "ticker": tk_u,
        "safe_ticker": safe_tk,
        "company_name": company_name,
        "currency": currency,
        "ciks": ciks_loaded,
        "sources": sources_used,
        "collected_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "start_q": start_q,
        "end_q": end_q,
        "n_quarters": len(ordered),
        "n_rev_quarters": n_rev,
        "n_ocf_quarters": n_ocf,
        "n_fcf_quarters": n_fcf,
        "coverage_note": coverage_note,
        "quarterly": ordered,
    }

    out_dir = ROOT / "data" / "briefs" / "quarterly"
    out_dir.mkdir(parents=True, exist_ok=True)
    # never lose what the other fills, the evidenced floor or recorded corrections put in the stored file
    # (2026-12-31: an overwrite here dropped quarters for 16 tickers); see pipeline/history_merge.py
    try:
        from history_merge import merge as _merge_history
    except ImportError:
        from pipeline.history_merge import merge as _merge_history
    out_path = out_dir / f"{safe_tk}.json"
    stored = None
    if out_path.exists():
        try:
            stored = json.loads(out_path.read_text(encoding="utf-8"))
        except ValueError:
            stored = None
    payload = _merge_history(stored, payload)
    ordered = payload["quarterly"]
    start_q, end_q = payload["start_q"], payload["end_q"]
    n_rev, n_ocf, n_fcf = payload["n_rev_quarters"], payload["n_ocf_quarters"], payload["n_fcf_quarters"]
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "ticker": tk_u,
        "start_q": start_q,
        "end_q": end_q,
        "n_q": len(ordered),
        "n_rev": n_rev,
        "n_ocf": n_ocf,
        "n_fcf": n_fcf,
        "sources": ", ".join(sources_used),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract Q1 2018+ standalone quarterly financials & cash flows")
    ap.add_argument("--tickers", nargs="*", help="Specific tickers (default: all active Energy briefs)")
    ap.add_argument("--all", action="store_true", help="Extract for all active Energy briefs")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    # Load SEC ticker -> CIK map once
    sec_map: Dict[str, str] = {}
    try:
        ct = requests.get("https://www.sec.gov/files/company_tickers.json", headers=SEC_HEADERS, timeout=20).json()
        sec_map = {str(v["ticker"]).upper(): str(v["cik_str"]).zfill(10) for v in ct.values()}
    except Exception:
        pass

    if args.tickers:
        tks = [t.strip().upper() for t in args.tickers]
    else:
        tks = sorted({
            p.stem.replace("_", ":").upper()
            for p in (ROOT / "data" / "briefs" / "html").glob("*.html")
        })

    print(f"Extracting Q1 2018+ quarterly financials & cash flows for {len(tks)} Energy ticker(s)...", flush=True)
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for res in ex.map(lambda tk: collect_quarterly_for_ticker(tk, sec_map), tks):
            results.append(res)
            print(
                f"  {res['ticker']:8s} | {str(res['start_q']):6s}..{str(res['end_q']):6s} | "
                f"Q={res['n_q']:2d} rev={res['n_rev']:2d} ocf={res['n_ocf']:2d} fcf={res['n_fcf']:2d} | {res['sources']}",
                flush=True,
            )

    full_2018 = sum(1 for r in results if r["start_q"] and r["start_q"] <= "2018Q2")
    print(json.dumps({
        "tickers": len(results),
        "full_2018_plus": full_2018,
        "total_quarters": sum(r["n_q"] for r in results),
        "total_ocf_quarters": sum(r["n_ocf"] for r in results),
        "total_fcf_quarters": sum(r["n_fcf"] for r in results),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
