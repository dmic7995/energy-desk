#!/usr/bin/env python3
"""Fincept-parity valuation, forensic quality scoring, and dual-deflator engine.

Mirrors Fincept Terminal's C++ EquityValuationModels.cpp formulas (FCFE/FCFF DCF,
DDM, market-implied growth bisection, Altman Z & Z'', Piotroski F 9-test grid,
Beneish M 8-index model, Graham Number) and layers Daniel's Seeking Alpha
epistemic checks:
  - Automatic low-beta CAPM distortion audit (e.g., beta < 0.35 vs. normalized 0.75)
  - Subsector classifier (Refining / Integrated / Gas E&P / Oil E&P / Midstream & LNG /
    Oilfield Services / Tankers) -> NAICS PPI series, primary peer pair, commodity benchmarks
  - Dual-deflator real financial audit:
      * Industry NAICS PPI for Revenue (real activity / volume proxy)
      * General CPI (CPIAUCSL) for EPS, Net Income, FCF (purchasing power)
      * Quarterly averages of monthly observations, dual-base + ordinal rankings + CV ratio
      * Refining Real Crack-Margin Proxy (PCU324110324110 / PCU21112111)
"""
from __future__ import annotations

import math
import statistics
from typing import Any, Dict, List, Optional, Tuple


def _num(v: Any) -> Optional[float]:
    try:
        if v is None or isinstance(v, bool):
            return None
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _pick(row: Dict[str, Any], keys: List[str]) -> Optional[float]:
    if not isinstance(row, dict):
        return None
    for k in keys:
        if k in row:
            v = _num(row[k])
            if v is not None:
                return v
    return None


def _match_period(stmt: Dict[str, Dict[str, Any]], target_date: str) -> Dict[str, Any]:
    """Find statement column matching YYYY-MM-DD within 10 days (mirrors match_period in C++)."""
    if not isinstance(stmt, dict) or not target_date:
        return {}
    t10 = target_date[:10]
    if t10 in stmt:
        return stmt[t10] or {}
    for k, v in stmt.items():
        if str(k)[:10] == t10:
            return v or {}
    # fallback within same year-month
    ym = t10[:7]
    for k, v in stmt.items():
        if str(k)[:7] == ym:
            return v or {}
    return {}


# ── Subsector Classification & NAICS PPI / Commodity / Peer Map ──────────────

SUBSECTOR_SPECS: Dict[str, Dict[str, Any]] = {
    "refining": {
        "label": "Refining & Marketing",
        "ppi_series": "PCU324110324110",
        "ppi_name": "PPI: Petroleum Refineries (NAICS 324110)",
        "ppi_caveat": "Refining PPI tracks gross refined-product output prices, not the crude-to-product crack spread itself; read alongside the Refining/Extraction PPI crack-margin proxy.",
        "primary_commodity": "WTI",
        "secondary_commodity": "BRENT",
        "sector_etf": "XLE",
        "default_peers": ["PSX", "VLO", "MPC", "DINO", "PARR", "CVI"],
        "peer_pair_map": {"PSX": "VLO", "VLO": "MPC", "MPC": "VLO", "PARR": "VLO", "DINO": "PSX"},
        "dominant_cost_hint": "crude oil feedstock & purchased refined products",
        "key_ratios_next": [
            ("Stock ÷ Silver (oz)", "Isolates real refining equity repricing from monetary noise; test for Tri-Peak Fractal rhythm."),
            ("Stock ÷ Gold (oz)", "Hard-asset anchor across inflationary and crack-spread regimes."),
            ("Stock ÷ Primary Refiner Peer", "Strips out common crack-spread moves to isolate operational/midstream alpha."),
            ("Refining PPI ÷ Extraction PPI", "Macro real crack-margin proxy (PCU324110324110 ÷ PCU21112111)."),
            ("Stock ÷ WTI Crude (bbl)", "Measures downstream equity leverage to crude input cost swings."),
        ],
    },
    "integrated": {
        "label": "Integrated Oil & Gas",
        "ppi_series": "PCU21112111",
        "ppi_name": "PPI: Crude Petroleum Extraction (NAICS 211120)",
        "ppi_caveat": "Integrated majors span upstream, refining, and chemicals; Crude Extraction PPI deflates upstream output prices while refining/chemicals follow separate margin cycles.",
        "primary_commodity": "BRENT",
        "secondary_commodity": "WTI",
        "sector_etf": "XLE",
        "default_peers": ["XOM", "CVX", "SHEL", "TTE", "BP", "COP"],
        "peer_pair_map": {"XOM": "CVX", "CVX": "XOM", "TTE": "SHEL", "SHEL": "TTE", "BP": "SHEL", "EC": "PBR"},
        "dominant_cost_hint": "crude & product purchases plus upstream production/operating costs",
        "key_ratios_next": [
            ("Stock ÷ Gold (oz)", "Tests whether integrated multiple expansion is real or fiat-denominated."),
            ("Stock ÷ Brent / WTI (bbl)", "Measures equity capture vs. the underlying barrel."),
            ("Stock ÷ Closest Supermajor Peer", "Isolates capital discipline, Permian/Guyana volume growth, and valuation spread."),
            ("Stock ÷ XLE", "Relative leadership inside the broad US energy benchmark."),
            ("Stock ÷ M2SL (indexed)", "Long-run real capital preservation against money-supply expansion."),
        ],
    },
    "gas_ep": {
        "label": "Natural Gas E&P",
        "ppi_series": "PCU211211",
        "ppi_name": "PPI: Oil & Gas Extraction — Natural Gas / Total (NAICS 211)",
        "ppi_caveat": "Extraction PPI blends crude oil and natural gas; Appalachian gas producers with NGL exposure should also be read against Henry Hub, basis differentials, and NGL realizations.",
        "primary_commodity": "NG",
        "secondary_commodity": "WTI",
        "sector_etf": "XOP",
        "default_peers": ["RRC", "AR", "EQT", "EXE", "CTRA", "CNX"],
        "peer_pair_map": {"RRC": "EQT", "AR": "RRC", "EQT": "RRC", "EXE": "EQT"},
        "dominant_cost_hint": "gathering, processing & transportation (GP&T) plus DD&A",
        "key_ratios_next": [
            ("Stock ÷ Gold (oz)", "Hard-asset valuation anchor across gas cycles."),
            ("Stock ÷ Henry Hub / Natural Gas", "Measures equity multiple vs. spot gas realization."),
            ("Stock ÷ Primary Gas Peer (e.g., RRC/EQT)", "Isolates Appalachian/Haynesville inventory depth & NGL uplift."),
            ("Stock ÷ XOP", "Gas-weighted vs. oil-weighted E&P rotation signal."),
            ("Stock ÷ Silver (oz)", "Tests for Tri-Peak Fractal accumulation structure."),
        ],
    },
    "oil_ep": {
        "label": "Oil-Weighted E&P",
        "ppi_series": "PCU21112111",
        "ppi_name": "PPI: Crude Petroleum Extraction (NAICS 211120)",
        "ppi_caveat": "Crude Petroleum Extraction PPI closely tracks domestic wellhead prices; quarterly averages can lag spot WTI spikes or collapse artifacts (2020 Q2).",
        "primary_commodity": "WTI",
        "secondary_commodity": "BRENT",
        "sector_etf": "XOP",
        "default_peers": ["COP", "EOG", "FANG", "OXY", "DVN", "APA"],
        "peer_pair_map": {"APA": "DVN", "DVN": "EOG", "OXY": "COP", "AMPY": "APA", "COP": "EOG"},
        "dominant_cost_hint": "lease operating expense (LOE), gathering, and DD&A",
        "key_ratios_next": [
            ("Stock ÷ Gold (oz)", "Measures real equity repricing in hard-asset terms."),
            ("Stock ÷ WTI Crude (bbl)", "Core upstream operating-leverage and reserve-multiple gauge."),
            ("Stock ÷ XOP", "Tracks basin quality and capital-return execution vs. peers."),
            ("Stock ÷ Primary E&P Peer", "Strips out crude beta to isolate FCF yield and inventory life."),
            ("WTI ÷ Gold (Macro Regime)", "Contextualizes upstream equities inside the Oil-to-Gold cycle."),
        ],
    },
    "midstream_lng": {
        "label": "Midstream & LNG Infrastructure",
        "ppi_series": "PCU486210486210",
        "ppi_name": "PPI: Pipeline Transportation of Natural Gas (NAICS 486210)",
        "ppi_caveat": "Fee-based midstream/LNG tollbooths earn contracted margins rather than spot commodity revenue; deflating pass-through gas revenue by commodity PPI can overstate or understate real throughput.",
        "primary_commodity": "NG",
        "secondary_commodity": "WTI",
        "sector_etf": "XOP",
        "default_peers": ["LNG", "WMB", "KMI", "MPLX", "EPD", "ET"],
        "peer_pair_map": {"LNG": "WMB", "WMB": "KMI", "MPLX": "EPD", "KMI": "WMB", "EPD": "MPLX"},
        "dominant_cost_hint": "pass-through natural gas/feedstock purchases & compression/operating costs",
        "key_ratios_next": [
            ("Stock ÷ XOP", "Tests tollbooth defensiveness — falls when spot hydrocarbons surge, rises when E&Ps roll over."),
            ("Stock ÷ Gold (oz)", "Monitors real handle floor vs. breakout trigger across Gold scenarios."),
            ("Stock ÷ Primary Infrastructure Peer", "Isolates contract duration, backlog, and distribution growth."),
            ("Stock ÷ Henry Hub / Global Gas", "Checks whether price moves reflect tollbooth fees or spot-gas beta."),
            ("Stock ÷ 10Y Treasury Yield", "Rates sensitivity for yield-oriented midstream equities."),
        ],
    },
    "oilfield_services": {
        "label": "Oilfield & Offshore Services",
        "ppi_series": "PCU213112213112",
        "ppi_name": "PPI: Support Activities for Oil & Gas Operations (NAICS 213112)",
        "ppi_caveat": "NAICS 213112 tracks onshore/offshore service pricing; offshore subsea or international day-rate specialists can diverge from US onshore rig-count pricing.",
        "primary_commodity": "WTI",
        "secondary_commodity": "BRENT",
        "sector_etf": "OIH",
        "default_peers": ["SLB", "HAL", "BKR", "HP", "LBRT", "HLX"],
        "peer_pair_map": {"SLB": "HAL", "HAL": "BKR", "HP": "PTEN", "HLX": "TDW", "LBRT": "HAL", "NESR": "SLB", "KLXE": "LBRT"},
        "dominant_cost_hint": "field labor, equipment maintenance, materials, and vessel/rig operating costs",
        "key_ratios_next": [
            ("Stock ÷ OIH", "Isolates company-specific backlog and margin capture inside oilfield services."),
            ("Stock ÷ Gold (oz)", "Hard-asset cycle valuation across rig/vessel recovery phases."),
            ("Stock ÷ WTI / Brent", "Measures service pricing power relative to customer commodity cash flow."),
            ("Stock ÷ Primary OFS Peer", "Compares fleet utilization, day-rate traction, and balance-sheet repair."),
            ("Services PPI ÷ Extraction PPI", "Tracks whether service companies are capturing or ceding pricing power vs. E&Ps."),
        ],
    },
    "tankers": {
        "label": "Marine Tankers & Energy Shipping",
        "ppi_series": "PCU483111483111",
        "ppi_name": "PPI: Deep Sea Freight Transportation (NAICS 483111)",
        "ppi_caveat": "NAICS 483111 is heavily weighted toward container shipping and can over-deflate tanker earnings during container-rate spikes (e.g. 2021–2022) — cross-check with realized TCE rates.",
        "primary_commodity": "BRENT",
        "secondary_commodity": "WTI",
        "sector_etf": "XLE",
        "default_peers": ["FRO", "STNG", "INSW", "TNK", "DHT", "NAT"],
        "peer_pair_map": {"FRO": "STNG", "STNG": "INSW", "INSW": "FRO", "TNK": "FRO", "DHT": "FRO"},
        "dominant_cost_hint": "voyage expenses (bunker fuel & port charges) and vessel depreciation",
        "key_ratios_next": [
            ("Stock ÷ Gold (oz)", "Hard-asset fleet replacement repricing; translate ratio breakouts across Gold scenarios."),
            ("Stock ÷ Primary Tanker Peer (e.g., FRO/STNG)", "Separates VLCC crude vs. product tanker rate cycles."),
            ("Stock ÷ Brent Crude", "Checks bunker-cost squeeze vs. ton-mile crude trade expansion."),
            ("Stock ÷ Silver (oz)", "Tests for cyclical Tri-Peak Fractal accumulation."),
            ("Stock ÷ XLE", "Shipping beta vs. broad hydrocarbon complex."),
        ],
    },
}

_TICKER_SUBSECTOR_OVERRIDES: Dict[str, str] = {
    "PSX": "refining", "VLO": "refining", "MPC": "refining", "PARR": "refining", "DINO": "refining", "CVI": "refining", "PBF": "refining",
    "XOM": "integrated", "CVX": "integrated", "SHEL": "integrated", "TTE": "integrated", "BP": "integrated", "EC": "integrated", "PBR": "integrated", "EQNR": "integrated", "SU": "integrated", "CNQ": "integrated",
    "RRC": "gas_ep", "AR": "gas_ep", "EQT": "gas_ep", "EXE": "gas_ep", "CNX": "gas_ep", "CTRA": "gas_ep", "CRK": "gas_ep", "AETUF": "gas_ep", "ARX:CA": "gas_ep",
    "APA": "oil_ep", "COP": "oil_ep", "EOG": "oil_ep", "FANG": "oil_ep", "OXY": "oil_ep", "DVN": "oil_ep", "AMPY": "oil_ep", "OVV": "oil_ep", "MTDR": "oil_ep", "PR": "oil_ep", "ALVOF": "oil_ep",
    "LNG": "midstream_lng", "WMB": "midstream_lng", "KMI": "midstream_lng", "MPLX": "midstream_lng", "EPD": "midstream_lng", "ET": "midstream_lng", "OKE": "midstream_lng", "TRGP": "midstream_lng", "ENB": "midstream_lng", "CPK": "midstream_lng",
    "SLB": "oilfield_services", "HAL": "oilfield_services", "BKR": "oilfield_services", "HP": "oilfield_services", "HLX": "oilfield_services", "HOS": "oilfield_services", "LBRT": "oilfield_services", "NESR": "oilfield_services", "KLXE": "oilfield_services", "PTEN": "oilfield_services", "TDW": "oilfield_services", "FTI": "oilfield_services",
    "FRO": "tankers", "STNG": "tankers", "INSW": "tankers", "TNK": "tankers", "DHT": "tankers", "NAT": "tankers", "TRMD": "tankers",
}


def classify_subsector(ticker: str, industry: str = "", description: str = "") -> Dict[str, Any]:
    tk = str(ticker or "").strip().upper()
    if tk in _TICKER_SUBSECTOR_OVERRIDES:
        key = _TICKER_SUBSECTOR_OVERRIDES[tk]
    else:
        ind = f"{industry} {description[:300]}".lower()
        if "refin" in ind or "downstream" in ind:
            key = "refining"
        elif "integrated" in ind:
            key = "integrated"
        elif "marine" in ind or "tanker" in ind or "shipping" in ind or "vlcc" in ind:
            key = "tankers"
        elif "midstream" in ind or "pipeline" in ind or "liquefied natural gas" in ind or "lng" in ind:
            key = "midstream_lng"
        elif "equipment" in ind or "service" in ind or "drilling" in ind or "oilfield" in ind:
            key = "oilfield_services"
        elif "natural gas" in ind and "crude" not in ind[:120]:
            key = "gas_ep"
        else:
            key = "oil_ep"
    spec = dict(SUBSECTOR_SPECS[key])
    spec["key"] = key
    spec["primary_peer"] = spec["peer_pair_map"].get(tk) or next(
        (p for p in spec["default_peers"] if p != tk), None
    )
    return spec


# ── Fiscal Year Extraction (mirrors EquityValuationModels::fiscal_years) ─────

def extract_fiscal_years(financials: Dict[str, Any]) -> List[Dict[str, Any]]:
    inc_map = financials.get("income_statement") if isinstance(financials, dict) else {}
    bs_map = financials.get("balance_sheet") if isinstance(financials, dict) else {}
    cf_map = financials.get("cash_flow") if isinstance(financials, dict) else {}
    if not isinstance(inc_map, dict):
        return []

    out: List[Dict[str, Any]] = []
    for pkey in sorted(inc_map.keys(), reverse=True):
        inc = inc_map.get(pkey) or {}
        if not isinstance(inc, dict) or not inc:
            continue
        pdate = str(pkey)[:10]
        bal = _match_period(bs_map, pdate)
        cf = _match_period(cf_map, pdate)
        rev = _pick(inc, ["Total Revenue", "Operating Revenue", "Revenue"])
        gp = _pick(inc, ["Gross Profit"])
        cor = _pick(inc, ["Cost Of Revenue", "Reconciled Cost Of Revenue"])
        if gp is None and rev is not None and cor is not None:
            gp = rev - cor
        ebit = _pick(inc, ["EBIT", "Operating Income"])
        op_inc = _pick(inc, ["Operating Income", "EBIT"])
        ni = _pick(inc, ["Net Income", "Net Income Common Stockholders", "Net Income From Continuing Operation Net Minority Interest"])
        sga = _pick(inc, ["Selling General And Administration"])
        dep = _pick(cf, ["Depreciation And Amortization", "Depreciation Amortization Depletion"])
        if dep is None:
            dep = _pick(inc, ["Reconciled Depreciation"])
        ocf = _pick(cf, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
        capex = _pick(cf, ["Capital Expenditure", "Purchase Of PPE"])
        fcf = _pick(cf, ["Free Cash Flow"])
        if fcf is None and ocf is not None and capex is not None:
            fcf = ocf - abs(capex)
        div_paid = _pick(cf, ["Cash Dividends Paid", "Common Stock Dividend Paid"])
        buybacks = _pick(cf, ["Repurchase Of Capital Stock", "Common Stock Payments"])
        debt_repaid = _pick(cf, ["Repayment Of Debt", "Long Term Debt Payments"])
        debt_issued = _pick(cf, ["Issuance Of Debt", "Long Term Debt Issuance"])
        ta = _pick(bal, ["Total Assets"])
        tl = _pick(bal, ["Total Liabilities Net Minority Interest", "Total Liabilities"])
        ca = _pick(bal, ["Current Assets"])
        cl = _pick(bal, ["Current Liabilities"])
        re_earn = _pick(bal, ["Retained Earnings"])
        ltd = _pick(bal, ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"])
        tot_debt = _pick(bal, ["Total Debt"])
        cash = _pick(bal, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"])
        net_debt = _pick(bal, ["Net Debt"])
        if net_debt is None and tot_debt is not None and cash is not None:
            net_debt = tot_debt - cash
        recv = _pick(bal, ["Accounts Receivable", "Receivables"])
        nppe = _pick(bal, ["Net PPE"])
        shares = _pick(bal, ["Ordinary Shares Number", "Share Issued"]) or _pick(inc, ["Diluted Average Shares", "Basic Average Shares"])
        equity = _pick(bal, ["Stockholders Equity", "Common Stock Equity"])
        ebitda = _pick(inc, ["EBITDA", "Normalized EBITDA"])
        interest_exp = _pick(inc, ["Interest Expense", "Interest Expense Non Operating"])
        tax_prov = _pick(inc, ["Tax Provision"])
        pretax = _pick(inc, ["Pretax Income"])
        eps_dil = _pick(inc, ["Diluted EPS", "Basic EPS"])
        other_opex = _pick(inc, ["Other Operating Expenses"])
        other_taxes = _pick(inc, ["Other Taxes"])
        opex = _pick(inc, ["Operating Expense"])
        rd = _pick(inc, ["Research And Development"])
        eq_inc = _pick(inc, ["Earnings From Equity Interest"])
        other_non_op = _pick(inc, ["Other Income Expense", "Other Non Operating Income Expenses"])
        minority = _pick(inc, ["Minority Interests"])

        out.append({
            "period": pdate,
            "year": pdate[:4],
            "revenue": rev,
            "cost_of_revenue": cor,
            "gross_profit": gp,
            "ebit": ebit,
            "operating_income": op_inc,
            "ebitda": ebitda,
            "net_income": ni,
            "sga": sga,
            "rd": rd,
            "other_opex": other_opex,
            "other_taxes": other_taxes,
            "operating_expense": opex,
            "depreciation": dep,
            "interest_expense": interest_exp,
            "tax_provision": tax_prov,
            "pretax_income": pretax,
            "equity_income": eq_inc,
            "other_non_op": other_non_op,
            "minority_interests": minority,
            "eps_diluted": eps_dil,
            "operating_cash_flow": ocf,
            "capex": abs(capex) if capex is not None else None,
            "fcf": fcf,
            "dividends_paid": abs(div_paid) if div_paid is not None else None,
            "buybacks": abs(buybacks) if buybacks is not None else None,
            "debt_repaid": abs(debt_repaid) if debt_repaid is not None else None,
            "debt_issued": abs(debt_issued) if debt_issued is not None else None,
            "total_assets": ta,
            "total_liabilities": tl,
            "current_assets": ca,
            "current_liabilities": cl,
            "retained_earnings": re_earn,
            "long_term_debt": ltd,
            "total_debt": tot_debt,
            "cash": cash,
            "net_debt": net_debt,
            "receivables": recv,
            "net_ppe": nppe,
            "shares": shares,
            "equity": equity,
        })
    return out


# ── Fincept C++ Parity: DCF, Implied Growth, DDM, Graham ─────────────────────

def compute_dcf(
    fcf: float,
    shares: float,
    discount: float,
    growth: float,
    terminal_growth: float = 0.025,
    years: int = 10,
    fade: bool = True,
    unlevered: bool = False,
    net_debt: float = 0.0,
) -> Dict[str, Any]:
    if not (discount > terminal_growth) or shares <= 0 or fcf <= 0:
        return {"ok": False, "error": "Invalid DCF inputs (requires positive FCF, shares > 0, discount > terminal growth)."}
    fcf_t = fcf
    pv = 0.0
    for t in range(1, years + 1):
        g = growth + (terminal_growth - growth) * (t - 1) / (years - 1) if (fade and years > 1) else growth
        fcf_t *= (1.0 + g)
        df = 1.0 / ((1.0 + discount) ** t)
        pv += fcf_t * df
    terminal = fcf_t * (1.0 + terminal_growth) / (discount - terminal_growth)
    pv_terminal = terminal / ((1.0 + discount) ** years)
    total = pv + pv_terminal
    eq_val = (total - net_debt) if unlevered else total
    per_share = eq_val / shares
    return {
        "ok": math.isfinite(per_share),
        "per_share": per_share,
        "enterprise_value": total,
        "equity_value": eq_val,
        "pv_fcf": pv,
        "pv_terminal": pv_terminal,
        "terminal_fraction": (pv_terminal / total) if total else 0.0,
        "discount": discount,
        "growth": growth,
        "terminal_growth": terminal_growth,
    }


def compute_implied_growth(
    fcf: float,
    shares: float,
    price: float,
    discount: float,
    terminal_growth: float = 0.025,
    years: int = 10,
    fade: bool = True,
    unlevered: bool = False,
    net_debt: float = 0.0,
) -> Optional[float]:
    if not (price > 0 and fcf > 0 and shares > 0 and discount > terminal_growth):
        return None
    def val_at(g: float) -> Optional[float]:
        r = compute_dcf(fcf, shares, discount, g, terminal_growth, years, fade, unlevered, net_debt)
        return r["per_share"] if r.get("ok") else None
    lo, hi = -0.50, 1.00
    v_lo, v_hi = val_at(lo), val_at(hi)
    if v_lo is None or v_hi is None or price < v_lo or price > v_hi:
        return None
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        vm = val_at(mid)
        if vm is None:
            return None
        if vm < price:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-6:
            break
    return 0.5 * (lo + hi)


def compute_ddm(dps: float, cost_of_equity: float, growth: float = 0.04, terminal_growth: float = 0.025, years: int = 10) -> Dict[str, Any]:
    if not (dps > 0 and cost_of_equity > terminal_growth):
        return {"ok": False}
    d = dps
    pv = 0.0
    for t in range(1, years + 1):
        d *= (1.0 + growth)
        pv += d / ((1.0 + cost_of_equity) ** t)
    tv = d * (1.0 + terminal_growth) / (cost_of_equity - terminal_growth)
    pv_tv = tv / ((1.0 + cost_of_equity) ** years)
    per_share = pv + pv_tv
    return {"ok": math.isfinite(per_share), "per_share": per_share, "terminal_fraction": pv_tv / per_share if per_share else 0.0}


# ── Fincept C++ Parity: Altman Z / Z'', Piotroski F, Beneish M ───────────────

def compute_altman_z(fy: Dict[str, Any], market_cap: Optional[float]) -> Dict[str, Any]:
    ta, tl = fy.get("total_assets"), fy.get("total_liabilities")
    ca, cl = fy.get("current_assets"), fy.get("current_liabilities")
    re_earn, ebit, rev = fy.get("retained_earnings"), fy.get("ebit"), fy.get("revenue")
    if not all(v is not None for v in (ta, tl, ca, cl, re_earn, ebit)) or ta <= 0 or tl <= 0:
        return {"ok": False, "z2_ok": False, "missing": "balance-sheet/EBIT lines"}
    x1 = (ca - cl) / ta
    x2 = re_earn / ta
    x3 = ebit / ta
    x4_book = (ta - tl) / tl
    z2 = 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4_book
    z2_zone = "Safe" if z2 >= 2.60 else ("Grey" if z2 >= 1.10 else "Distress")
    out: Dict[str, Any] = {
        "ok": False, "z2_ok": True, "z2": z2, "z2_zone": z2_zone,
        "x1": x1, "x2": x2, "x3": x3, "x4_book": x4_book, "period": fy.get("period"),
    }
    if rev is not None and market_cap and market_cap > 0:
        x4 = market_cap / tl
        x5 = rev / ta
        z = 1.2 * x1 + 1.4 * x2 + 3.3 * x3 + 0.6 * x4 + 1.0 * x5
        z_zone = "Safe" if z >= 2.99 else ("Grey" if z >= 1.81 else "Distress")
        out.update({"ok": True, "z": z, "z_zone": z_zone, "x4": x4, "x5": x5})
    return out


def compute_piotroski_f(c: Dict[str, Any], p: Dict[str, Any]) -> Dict[str, Any]:
    def ratio(a: Optional[float], b: Optional[float]) -> Optional[float]:
        return (a / b) if (a is not None and b is not None and b != 0) else None
    tests: List[Tuple[str, Optional[bool]]] = []
    roa_c, roa_p = ratio(c.get("net_income"), c.get("total_assets")), ratio(p.get("net_income"), p.get("total_assets"))
    tests.append(("Net income positive", (c["net_income"] > 0) if c.get("net_income") is not None else None))
    tests.append(("Operating cash flow positive", (c["operating_cash_flow"] > 0) if c.get("operating_cash_flow") is not None else None))
    tests.append(("Return on assets improved", (roa_c > roa_p) if (roa_c is not None and roa_p is not None) else None))
    tests.append(("Cash flow exceeds net income", (c["operating_cash_flow"] > c["net_income"]) if (c.get("operating_cash_flow") is not None and c.get("net_income") is not None) else None))
    ltd_any = c.get("long_term_debt") is not None or p.get("long_term_debt") is not None
    lev_c = ratio(c.get("long_term_debt") or 0.0, c.get("total_assets"))
    lev_p = ratio(p.get("long_term_debt") or 0.0, p.get("total_assets"))
    tests.append(("Leverage (LT debt / assets) fell", (lev_c < lev_p or (lev_c == 0 and lev_p == 0)) if (ltd_any and lev_c is not None and lev_p is not None) else None))
    cr_c, cr_p = ratio(c.get("current_assets"), c.get("current_liabilities")), ratio(p.get("current_assets"), p.get("current_liabilities"))
    tests.append(("Current ratio improved", (cr_c > cr_p) if (cr_c is not None and cr_p is not None) else None))
    tests.append(("No new shares issued", (c["shares"] <= p["shares"]) if (c.get("shares") is not None and p.get("shares") is not None) else None))
    gm_c, gm_p = ratio(c.get("gross_profit"), c.get("revenue")), ratio(p.get("gross_profit"), p.get("revenue"))
    tests.append(("Gross margin improved", (gm_c > gm_p) if (gm_c is not None and gm_p is not None) else None))
    at_c, at_p = ratio(c.get("revenue"), c.get("total_assets")), ratio(p.get("revenue"), p.get("total_assets"))
    tests.append(("Asset turnover improved", (at_c > at_p) if (at_c is not None and at_p is not None) else None))

    avail = sum(1 for _, v in tests if v is not None)
    score = sum(1 for _, v in tests if v is True)
    zone = "Strong" if score >= 7 else ("Average" if score >= 4 else "Weak")
    return {
        "ok": avail >= 7,
        "score": score,
        "available": avail,
        "zone": zone,
        "period": c.get("period"),
        "prior_period": p.get("period"),
        "tests": [{"name": n, "pass": v} for n, v in tests],
    }


def compute_beneish_m(c: Dict[str, Any], p: Dict[str, Any]) -> Dict[str, Any]:
    def ratio(a: Optional[float], b: Optional[float]) -> Optional[float]:
        return (a / b) if (a is not None and b is not None and b != 0) else None
    if not (c.get("revenue") and p.get("revenue") and c.get("total_assets") and p.get("total_assets")
            and c.get("net_income") is not None and c.get("operating_cash_flow") is not None):
        return {"ok": False, "missing": "revenue/assets/cash-flow"}
    imputed = 0
    def neutral(v: Optional[float]) -> float:
        nonlocal imputed
        if v is not None and math.isfinite(v) and v > 0:
            return v
        imputed += 1
        return 1.0
    dsri = neutral(ratio(ratio(c.get("receivables"), c["revenue"]), ratio(p.get("receivables"), p["revenue"])))
    gmi = neutral(ratio(ratio(p.get("gross_profit"), p["revenue"]), ratio(c.get("gross_profit"), c["revenue"])))
    aq_c = 1.0 - ratio((c.get("current_assets") or 0) + (c.get("net_ppe") or 0), c["total_assets"]) if (c.get("current_assets") is not None and c.get("net_ppe") is not None) else None
    aq_p = 1.0 - ratio((p.get("current_assets") or 0) + (p.get("net_ppe") or 0), p["total_assets"]) if (p.get("current_assets") is not None and p.get("net_ppe") is not None) else None
    aqi = neutral(ratio(aq_c, aq_p))
    sgi = c["revenue"] / p["revenue"]
    dep_c = ratio(c.get("depreciation"), (c.get("depreciation") or 0) + (c.get("net_ppe") or 0)) if (c.get("depreciation") is not None and c.get("net_ppe") is not None) else None
    dep_p = ratio(p.get("depreciation"), (p.get("depreciation") or 0) + (p.get("net_ppe") or 0)) if (p.get("depreciation") is not None and p.get("net_ppe") is not None) else None
    depi = neutral(ratio(dep_p, dep_c))
    sgai = neutral(ratio(ratio(c.get("sga"), c["revenue"]), ratio(p.get("sga"), p["revenue"])))
    lvgi = neutral(ratio(
        ratio((c.get("current_liabilities") or 0) + (c.get("long_term_debt") or 0), c["total_assets"]),
        ratio((p.get("current_liabilities") or 0) + (p.get("long_term_debt") or 0), p["total_assets"]),
    ))
    tata = (c["net_income"] - c["operating_cash_flow"]) / c["total_assets"]
    m = -4.84 + 0.920 * dsri + 0.528 * gmi + 0.404 * aqi + 0.892 * sgi + 0.115 * depi - 0.172 * sgai + 4.679 * tata - 0.327 * lvgi
    zone = "Unlikely Manipulator" if m < -2.22 else ("Borderline" if m < -1.78 else "Elevated Manipulation Risk")
    return {
        "ok": math.isfinite(m) and imputed <= 2,
        "m": m,
        "zone": zone,
        "imputed": imputed,
        "period": c.get("period"),
        "components": {
            "DSRI": dsri, "GMI": gmi, "AQI": aqi, "SGI": sgi,
            "DEPI": depi, "SGAI": sgai, "TATA": tata, "LVGI": lvgi,
        },
    }


def build_valuation_bundle(
    profile: Dict[str, Any],
    info: Dict[str, Any],
    ratios: Dict[str, Any],
    financials: Dict[str, Any],
    events: Dict[str, Any],
    risk_free_pct: Optional[float],
    price: Optional[float],
) -> Dict[str, Any]:
    """Build complete Fincept-parity valuation + forensic score + beta-audit bundle."""
    fys = extract_fiscal_years(financials)
    mcap = _num(profile.get("marketCap")) or _num(info.get("market_cap"))
    shares = _num(info.get("shares_outstanding")) or (fys[0].get("shares") if fys else None)
    if not shares and mcap and price and price > 0:
        shares = mcap / price

    # Trailing FCF: prefer TTM cash flow statement, fallback to info.free_cashflow, fallback to latest FY
    ttm_cf = ((financials.get("ttm") or {}).get("cash_flow") or {}) if isinstance(financials, dict) else {}
    ttm_cf_row = next(iter(ttm_cf.values()), {}) if isinstance(ttm_cf, dict) and ttm_cf else {}
    fcf_ttm = _pick(ttm_cf_row, ["Free Cash Flow"])
    if fcf_ttm is None:
        ocf_ttm = _pick(ttm_cf_row, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
        capex_ttm = _pick(ttm_cf_row, ["Capital Expenditure", "Purchase Of PPE"])
        if ocf_ttm is not None and capex_ttm is not None:
            fcf_ttm = ocf_ttm - abs(capex_ttm)
    if fcf_ttm is None:
        fcf_ttm = _num(info.get("free_cashflow"))
    if fcf_ttm is None and fys:
        fcf_ttm = fys[0].get("fcf")
    # Normalized 3Y avg FCF if TTM negative or for cross-check
    pos_fcfs = [y["fcf"] for y in fys[:4] if y.get("fcf") is not None]
    fcf_avg = statistics.mean(pos_fcfs) if pos_fcfs else None
    fcf_base = fcf_ttm if (fcf_ttm and fcf_ttm > 0) else (fcf_avg if (fcf_avg and fcf_avg > 0) else None)
    fcf_source = "TTM FCF" if (fcf_ttm and fcf_ttm > 0) else ("Multi-Year Average FCF" if fcf_base else "Unavailable")

    rf = (risk_free_pct / 100.0) if (risk_free_pct and risk_free_pct > 0) else 0.043
    erp = 0.05
    beta_raw = _num(profile.get("beta")) or _num(info.get("beta"))
    beta_used = beta_raw if (beta_raw is not None and beta_raw > 0) else 0.80
    ke_default = rf + beta_used * erp
    # Beta distortion check (Daniel's XOM finding!)
    beta_flag = beta_raw is not None and beta_raw < 0.35
    beta_norm = 0.75
    ke_norm = rf + beta_norm * erp

    # Base growth rate: use modest energy-sector default anchored to historical revenue CAGR clamped [-5%, +8%]
    rev_cagr = None
    if len(fys) >= 3 and fys[0].get("revenue") and fys[min(3, len(fys)-1)].get("revenue") and fys[min(3, len(fys)-1)]["revenue"] > 0:
        n_yrs = min(3, len(fys) - 1)
        rev_cagr = (fys[0]["revenue"] / fys[n_yrs]["revenue"]) ** (1.0 / n_yrs) - 1.0
    g_base = max(-0.05, min(0.08, rev_cagr)) if rev_cagr is not None else 0.025
    g_term = 0.025

    net_debt = (fys[0].get("net_debt") if fys else None)
    if net_debt is None:
        td = _num(info.get("total_debt"))
        tc = _num(info.get("total_cash"))
        if td is not None and tc is not None:
            net_debt = td - tc

    # Compute DCF (Default CAPM + Bear/Base/Bull + 3x3 sensitivity + Normalized Beta Cross-Check)
    dcf_block: Dict[str, Any] = {
        "rf": rf, "erp": erp, "beta_raw": beta_raw, "ke_default": ke_default,
        "beta_flag": beta_flag, "beta_norm": beta_norm, "ke_norm": ke_norm,
        "fcf_base": fcf_base, "fcf_source": fcf_source, "fcf_avg": fcf_avg,
        "g_base": g_base, "g_term": g_term, "shares": shares,
    }
    if fcf_base and shares and shares > 0:
        base_r = compute_dcf(fcf_base, shares, ke_default, g_base, g_term)
        bear_r = compute_dcf(fcf_base, shares, ke_default + 0.015, g_base - 0.04, 0.015)
        bull_r = compute_dcf(fcf_base, shares, max(g_term + 0.015, ke_default - 0.010), g_base + 0.04, 0.030)
        norm_r = compute_dcf(fcf_base, shares, ke_norm, g_base, g_term)
        imp_g = compute_implied_growth(fcf_base, shares, price, ke_default, g_term) if price else None
        imp_g_norm = compute_implied_growth(fcf_base, shares, price, ke_norm, g_term) if price else None

        # 3x3 WACC/Ke x Terminal Growth sensitivity grid centered on ke_default (or ke_norm if beta_flag)
        center_r = ke_norm if beta_flag else ke_default
        disc_grid = [round(center_r - 0.01, 4), round(center_r, 4), round(center_r + 0.01, 4)]
        tg_grid = [0.015, 0.025, 0.035]
        sens_rows = []
        for dr in disc_grid:
            row_vals = []
            for tg in tg_grid:
                sr = compute_dcf(fcf_base, shares, dr, g_base, tg)
                row_vals.append(sr.get("per_share") if sr.get("ok") else None)
            sens_rows.append({"discount": dr, "values": row_vals})

        dcf_block.update({
            "ok": base_r.get("ok", False),
            "base": base_r,
            "bear": bear_r,
            "bull": bull_r,
            "normalized_beta_dcf": norm_r,
            "implied_growth_default": imp_g,
            "implied_growth_norm": imp_g_norm,
            "sensitivity": {"tg_grid": tg_grid, "rows": sens_rows, "centered_on": "normalized_beta" if beta_flag else "default_capm"},
        })

    # DDM cross-check
    dps = _num(events.get("dividend_rate"))
    ddm_r = compute_ddm(dps, ke_norm if beta_flag else ke_default) if dps else {"ok": False}

    # Graham Number: sqrt(22.5 * EPS * BVPS)
    eps_ttm = _num(events.get("trailing_eps")) or (fys[0].get("eps_diluted") if fys else None)
    bvps = _num(ratios.get("bookValuePerShare")) or _num(info.get("book_value"))
    graham = math.sqrt(22.5 * eps_ttm * bvps) if (eps_ttm and bvps and eps_ttm > 0 and bvps > 0) else None

    # Forensic scores (Altman Z / Z'', Piotroski F, Beneish M)
    altman = compute_altman_z(fys[0], mcap) if fys else {"ok": False, "z2_ok": False}
    piotroski = compute_piotroski_f(fys[0], fys[1]) if len(fys) >= 2 else {"ok": False}
    beneish = compute_beneish_m(fys[0], fys[1]) if len(fys) >= 2 else {"ok": False}

    # Multi-year ROA trajectory (like Daniel's note on XOM's 3-year ROA decline)
    roa_hist = []
    for fy in fys[:4]:
        if fy.get("net_income") is not None and fy.get("total_assets") and fy["total_assets"] > 0:
            roa_hist.append({"year": fy["year"], "roa": fy["net_income"] / fy["total_assets"]})

    # Historical implied multiple bands from fiscal years + year-end prices (if passed later)
    return {
        "fiscal_years": fys,
        "dcf": dcf_block,
        "ddm": ddm_r,
        "graham_number": graham,
        "graham_vs_price_pct": ((graham / price - 1.0) * 100.0) if (graham and price and price > 0) else None,
        "altman": altman,
        "piotroski": piotroski,
        "beneish": beneish,
        "roa_history": roa_hist,
    }


# ── Dual-Deflator Real Financial Audit (Daniel's Signature Methodology) ──────

def monthly_to_quarterly_avg(monthly_map: Dict[str, float]) -> Dict[str, float]:
    """Convert {'YYYY-MM': val} into {'YYYYQ1': avg, ...} using simple quarterly averages."""
    buckets: Dict[str, List[float]] = {}
    for ym, val in (monthly_map or {}).items():
        v = _num(val)
        if v is None or len(str(ym)) < 7:
            continue
        try:
            yr = int(str(ym)[:4])
            mo = int(str(ym)[5:7])
        except ValueError:
            continue
        q = (mo - 1) // 3 + 1
        qkey = f"{yr}Q{q}"
        buckets.setdefault(qkey, []).append(v)
    return {qk: sum(vs) / len(vs) for qk, vs in buckets.items() if vs}


def date_to_qkey(dstr: str) -> Optional[str]:
    if not dstr or len(dstr) < 7:
        return None
    try:
        yr = int(dstr[:4])
        mo = int(dstr[5:7])
    except ValueError:
        return None
    return f"{yr}Q{(mo - 1) // 3 + 1}"


def compute_dual_deflator_audit(
    financials: Dict[str, Any],
    sec_quarterly: List[Dict[str, Any]],
    ppi_monthly: Dict[str, float],
    cpi_monthly: Dict[str, float],
    extraction_ppi_monthly: Optional[Dict[str, float]] = None,
    subsector_key: str = "oil_ep",
) -> Dict[str, Any]:
    """Build quarterly + annual dual-deflator audit:
      - Revenue deflated by NAICS Industry PPI (real activity / volume proxy)
      - Diluted EPS & Net Income deflated by CPIAUCSL (purchasing power)
      - Nominal vs. Real ordinal ranks
      - Volatility compression ratio: CV(Nominal Rev) / CV(Real Rev)
      - Refining Real Crack-Margin Proxy (Refining PPI / Extraction PPI) when refining
      - Primary SEC XBRL vs. Vendor variance audit
    """
    ppi_q = monthly_to_quarterly_avg(ppi_monthly)
    cpi_q = monthly_to_quarterly_avg(cpi_monthly)
    ext_q = monthly_to_quarterly_avg(extraction_ppi_monthly or {})

    # Build quarterly revenue & EPS series from Fincept quarterly statements + SEC XBRL cross-check
    q_inc = ((financials.get("quarterly") or {}).get("income_statement") or {}) if isinstance(financials, dict) else {}
    q_rows: Dict[str, Dict[str, Any]] = {}
    for pkey, row in (q_inc.items() if isinstance(q_inc, dict) else []):
        if not isinstance(row, dict):
            continue
        qk = date_to_qkey(str(pkey)[:10])
        if not qk:
            continue
        q_rows[qk] = {
            "qkey": qk,
            "period_end": str(pkey)[:10],
            "rev_vendor": _pick(row, ["Total Revenue", "Operating Revenue", "Revenue"]),
            "eps_vendor": _pick(row, ["Diluted EPS", "Basic EPS"]),
            "ni_vendor": _pick(row, ["Net Income", "Net Income Common Stockholders"]),
            "rev_sec": None,
            "eps_sec": None,
        }

    # Merge SEC XBRL quarterly facts (can give 12-20+ quarters!)
    for sr in (sec_quarterly or []):
        qk = sr.get("qkey")
        if not qk:
            continue
        entry = q_rows.setdefault(qk, {
            "qkey": qk,
            "period_end": sr.get("end") or "",
            "rev_vendor": None,
            "eps_vendor": None,
            "ni_vendor": None,
            "rev_sec": None,
            "eps_sec": None,
        })
        if sr.get("revenue") is not None:
            entry["rev_sec"] = _num(sr["revenue"])
        if sr.get("eps_diluted") is not None:
            entry["eps_sec"] = _num(sr["eps_diluted"])
        if not entry["period_end"] and sr.get("end"):
            entry["period_end"] = sr["end"]

    # Sort chronologically, keep up to 16 most recent quarters
    ordered = [q_rows[k] for k in sorted(q_rows.keys())][-16:]
    if not ordered:
        return {"ok": False, "quarterly": [], "annual": [], "stats": {}}

    # Determine Base B (latest quarter with available PPI & CPI)
    latest_ppi_q = next((r["qkey"] for r in reversed(ordered) if r["qkey"] in ppi_q), None)
    if not latest_ppi_q and ppi_q:
        latest_ppi_q = sorted(ppi_q.keys())[-1]
    latest_cpi_q = next((r["qkey"] for r in reversed(ordered) if r["qkey"] in cpi_q), None)
    if not latest_cpi_q and cpi_q:
        latest_cpi_q = sorted(cpi_q.keys())[-1]

    base_ppi = ppi_q.get(latest_ppi_q) if latest_ppi_q else None
    base_cpi = cpi_q.get(latest_cpi_q) if latest_cpi_q else None

    for r in ordered:
        # Prefer SEC primary filing where available, else Fincept vendor
        rev = r["rev_sec"] if r["rev_sec"] is not None else r["rev_vendor"]
        eps = r["eps_sec"] if r["eps_sec"] is not None else r["eps_vendor"]
        r["rev_best"] = rev
        r["eps_best"] = eps
        r["rev_source"] = "SEC [V]" if r["rev_sec"] is not None else ("Fincept [F]" if r["rev_vendor"] is not None else "—")
        r["eps_source"] = "SEC [V]" if r["eps_sec"] is not None else ("Fincept [F]" if r["eps_vendor"] is not None else "—")

        # Variance check (SEC vs Vendor)
        if r["rev_sec"] is not None and r["rev_vendor"] is not None and abs(r["rev_sec"]) > 0:
            r["rev_var_pct"] = ((r["rev_vendor"] - r["rev_sec"]) / abs(r["rev_sec"])) * 100.0
        else:
            r["rev_var_pct"] = None
        if r["eps_sec"] is not None and r["eps_vendor"] is not None:
            r["eps_var"] = r["eps_vendor"] - r["eps_sec"]
        else:
            r["eps_var"] = None

        pv = ppi_q.get(r["qkey"])
        cv = cpi_q.get(r["qkey"])
        r["ppi_level"] = pv
        r["ppi_idx"] = (pv / base_ppi * 100.0) if (pv and base_ppi) else None
        r["cpi_idx"] = (cv / base_cpi * 100.0) if (cv and base_cpi) else None
        r["real_rev"] = (rev * (base_ppi / pv)) if (rev is not None and pv and base_ppi) else None
        r["real_eps_cpi"] = (eps * (base_cpi / cv)) if (eps is not None and cv and base_cpi) else None
        if subsector_key == "refining" and pv and ext_q.get(r["qkey"]):
            r["crack_proxy"] = pv / ext_q[r["qkey"]]
        else:
            r["crack_proxy"] = None
        r["is_2020_artifact"] = r["qkey"].startswith("2020")

    # Ordinal rankings across quarters with both nominal and real values
    rev_valid = [r for r in ordered if r["rev_best"] is not None and r["real_rev"] is not None]
    for rank, r in enumerate(sorted(rev_valid, key=lambda x: x["rev_best"], reverse=True), 1):
        r["nom_rev_rank"] = rank
    for rank, r in enumerate(sorted(rev_valid, key=lambda x: x["real_rev"], reverse=True), 1):
        r["real_rev_rank"] = rank
    n_ranked = len(rev_valid)

    # Volatility compression (CV nominal / CV real) — Daniel's PSX WINDOW_STATS metric!
    stats: Dict[str, Any] = {
        "n_quarters": len(ordered),
        "n_ranked": n_ranked,
        "base_ppi_q": latest_ppi_q,
        "base_cpi_q": latest_cpi_q,
    }
    if len(rev_valid) >= 4:
        nom_vs = [r["rev_best"] for r in rev_valid]
        real_vs = [r["real_rev"] for r in rev_valid]
        nom_mean, real_mean = statistics.mean(nom_vs), statistics.mean(real_vs)
        nom_sd = statistics.stdev(nom_vs)
        real_sd = statistics.stdev(real_vs)
        cv_nom = (nom_sd / nom_mean) if nom_mean else None
        cv_real = (real_sd / real_mean) if real_mean else None
        stats.update({
            "cv_nominal": cv_nom,
            "cv_real": cv_real,
            "cv_ratio": (cv_nom / cv_real) if (cv_nom and cv_real and cv_real > 0) else None,
            "nom_max_min": (max(nom_vs) / min(nom_vs)) if min(nom_vs) > 0 else None,
            "real_max_min": (max(real_vs) / min(real_vs)) if min(real_vs) > 0 else None,
        })

    # Annual Dual-Deflator rollup from Fincept fiscal years
    fys = extract_fiscal_years(financials)
    ann_ppi: Dict[str, float] = {}
    ann_cpi: Dict[str, float] = {}
    ann_ext: Dict[str, float] = {}
    for yr in {fy["year"] for fy in fys}:
        p_vals = [v for ym, v in (ppi_monthly or {}).items() if str(ym).startswith(yr) and _num(v) is not None]
        c_vals = [v for ym, v in (cpi_monthly or {}).items() if str(ym).startswith(yr) and _num(v) is not None]
        e_vals = [v for ym, v in (extraction_ppi_monthly or {}).items() if str(ym).startswith(yr) and _num(v) is not None]
        if p_vals: ann_ppi[yr] = sum(p_vals) / len(p_vals)
        if c_vals: ann_cpi[yr] = sum(c_vals) / len(c_vals)
        if e_vals: ann_ext[yr] = sum(e_vals) / len(e_vals)

    ann_rows = []
    latest_ann_yr = next((fy["year"] for fy in fys if fy["year"] in ann_ppi), None)
    base_ann_ppi = ann_ppi.get(latest_ann_yr) if latest_ann_yr else None
    base_ann_cpi = ann_cpi.get(latest_ann_yr) if latest_ann_yr else None
    for fy in fys[:6]:
        yr = fy["year"]
        pv, cv, ev = ann_ppi.get(yr), ann_cpi.get(yr), ann_ext.get(yr)
        ann_rows.append({
            "year": yr,
            "revenue": fy.get("revenue"),
            "eps_diluted": fy.get("eps_diluted"),
            "net_income": fy.get("net_income"),
            "ppi_avg": pv,
            "cpi_avg": cv,
            "real_rev": (fy["revenue"] * (base_ann_ppi / pv)) if (fy.get("revenue") is not None and pv and base_ann_ppi) else None,
            "real_eps_cpi": (fy["eps_diluted"] * (base_ann_cpi / cv)) if (fy.get("eps_diluted") is not None and cv and base_ann_cpi) else None,
            "crack_proxy": (pv / ev) if (subsector_key == "refining" and pv and ev) else None,
        })

    return {
        "ok": True,
        "quarterly": ordered,
        "annual": ann_rows,
        "base_ann_year": latest_ann_yr,
        "stats": stats,
    }
