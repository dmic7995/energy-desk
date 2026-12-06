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


# ── Subsector Classification & Business-Model Deflator / Commodity / Peer Map ─

MINING_EXCLUDED_TICKERS = {"LODE"}


def is_mining_or_non_energy(ticker: str, sector: str = "", industry: str = "") -> bool:
    """Guardrail: Energy Desk covers Energy stocks only; Mining/Precious Metals stocks
    are deferred cleanly to data/mining_expansion_plan.json for future expansion."""
    tk = str(ticker or "").strip().upper()
    if tk in MINING_EXCLUDED_TICKERS:
        return True
    ind = str(industry or "").lower()
    if any(k in ind for k in ("precious metals", "gold", "silver", "copper", "uranium", "metals & mining", "other industrial metals")):
        return True
    return False


SUBSECTOR_SPECS: Dict[str, Dict[str, Any]] = {
    "refining": {
        "label": "Refining & Marketing",
        "ppi_series": "PCU324110324110",
        "ppi_name": "PPI: Petroleum Refineries (NAICS 324110)",
        "deflator_type": "Native BLS NAICS PPI",
        "deflator_rationale": "Petroleum Refineries PPI (NAICS 324110) directly tracks wholesale selling prices of gasoline, diesel, jet fuel, and refined distillates sold by independent and integrated refiners.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Because refiners earn the crude-to-product crack spread rather than gross product price, deflating Revenue by NAICS 324110 isolates physical throughput volume, while Operating Cash Flow (OCF) and FCF must be evaluated jointly under BOTH NAICS 324110 (real operating capture per refined barrel) and CPIAUCSL (shareholder purchasing power), alongside the Refining/Crude PPI crack-margin proxy (PCU324110324110 ÷ WPU0561).",
        "ppi_caveat": "Refining PPI tracks gross refined-product output prices, not the crude-to-product crack spread itself; read alongside the Refining/Crude PPI crack-margin proxy.",
        "primary_commodity": "WTI",
        "secondary_commodity": "BRENT",
        "sector_etf": "XLE",
        "default_peers": ["PSX", "VLO", "MPC", "DINO", "PARR", "CVI"],
        "peer_pair_map": {"PSX": "VLO", "VLO": "MPC", "MPC": "VLO", "PARR": "VLO", "DINO": "PSX", "BDCO": "PARR"},
        "dominant_cost_hint": "crude oil feedstock & purchased refined products",
        "key_ratios_next": [
            ("Stock ÷ Silver (oz)", "Isolates real refining equity repricing from monetary noise; test for Tri-Peak Fractal rhythm."),
            ("Stock ÷ Gold (oz)", "Hard-asset anchor across inflationary and crack-spread regimes."),
            ("Stock ÷ Primary Refiner Peer", "Strips out common crack-spread moves to isolate operational/midstream alpha."),
            ("Refining PPI ÷ Crude PPI", "Macro real crack-margin proxy (PCU324110324110 ÷ WPU0561)."),
            ("Stock ÷ WTI Crude (bbl)", "Measures downstream equity leverage to crude input cost swings."),
        ],
    },
    "integrated": {
        "label": "Integrated Oil & Gas",
        "ppi_series": "CUSTOM_INTEGRATED_OG",
        "ppi_name": "Custom Integrated Oil & Refining PPI (65% WPU0561 Crude + 35% PCU324110324110 Refining)",
        "deflator_type": "Custom Weighted Composite PPI",
        "deflator_rationale": "Integrated majors generate cash flows across both upstream crude/gas production and downstream refining/marketing. A 65% Crude Petroleum (WPU0561) + 35% Petroleum Refineries (NAICS 324110) composite (rebased 2018-01=100) avoids the single-segment distortion of using pure extraction or pure refining PPI alone.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Upstream crude realizations drive ~60-70% of consolidated OCF while downstream refining/chemicals act as a counter-cyclical cushion when crude falls. Deflating quarterly OCF/FCF by the 65/35 Integrated Composite isolates real cross-cycle cash generation, cross-checked against CPIAUCSL for real dividend/buyback purchasing power.",
        "ppi_caveat": "Integrated majors also carry petrochemicals and LNG marketing exposure; FX/RMB reporting (e.g., PetroChina) introduces currency translation variance vs. US BLS series.",
        "primary_commodity": "BRENT",
        "secondary_commodity": "WTI",
        "sector_etf": "XLE",
        "default_peers": ["XOM", "CVX", "SHEL", "TTE", "BP", "COP"],
        "peer_pair_map": {"XOM": "CVX", "CVX": "XOM", "TTE": "SHEL", "SHEL": "TTE", "BP": "SHEL", "PCCYF": "XOM"},
        "dominant_cost_hint": "crude & product purchases plus upstream production/operating costs",
        "key_ratios_next": [
            ("Stock ÷ Gold (oz)", "Tests whether integrated multiple expansion is real or fiat-denominated."),
            ("Stock ÷ Brent / WTI (bbl)", "Measures equity capture vs. the underlying barrel."),
            ("Stock ÷ Closest Supermajor Peer", "Isolates capital discipline, Permian/Guyana volume growth, and valuation spread."),
            ("Stock ÷ XLE", "Relative leadership inside the broad US energy benchmark."),
            ("Stock ÷ M2SL (indexed)", "Long-run real capital preservation against money-supply expansion."),
        ],
    },
    "oil_ep": {
        "label": "Oil-Weighted E&P",
        "ppi_series": "WPU0561",
        "ppi_name": "PPI: Crude Petroleum Domestic Production (BLS WPU0561)",
        "deflator_type": "Native BLS Commodity PPI",
        "deflator_rationale": "Pure Crude Petroleum Domestic Production PPI (BLS WPU0561) strips out natural-gas weighting inside blended extraction indexes, matching oil-weighted producers whose revenue and netbacks are governed directly by realized crude oil prices.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Oil E&P OCF is high-beta to wellhead crude realizations minus relatively sticky LOE and taxes; deflating quarterly OCF by WPU0561 tests whether operational volume/cost execution expanded real cash per barrel, while CPIAUCSL tests real purchasing power of FCF after CapEx. Flag 2020Q2 negative/collapsed crude PPI artifacts and Canadian/international WCS/Brent basis diffs.",
        "ppi_caveat": "WPU0561 tracks US domestic wellhead crude; Canadian light/heavy producers (SGY:CA, SOIL:CA, JRNGF) and Brent-linked operators (CRC, VLERF) face WCS/MSW or Brent differentials and FX translation.",
        "primary_commodity": "WTI",
        "secondary_commodity": "BRENT",
        "sector_etf": "XOP",
        "default_peers": ["COP", "EOG", "FANG", "OXY", "DVN", "APA"],
        "peer_pair_map": {"APA": "DVN", "DVN": "EOG", "OXY": "COP", "AMPY": "APA", "COP": "EOG", "CRC": "EOG", "PNRG": "AMPY", "SGY:CA": "SOIL:CA", "SOIL:CA": "SGY:CA", "VLERF": "AMPY", "JRNGF": "SGY:CA"},
        "dominant_cost_hint": "lease operating expense (LOE), gathering, and DD&A",
        "key_ratios_next": [
            ("Stock ÷ Gold (oz)", "Measures real equity repricing in hard-asset terms."),
            ("Stock ÷ WTI Crude (bbl)", "Core upstream operating-leverage and reserve-multiple gauge."),
            ("Stock ÷ XOP", "Tracks basin quality and capital-return execution vs. peers."),
            ("Stock ÷ Primary E&P Peer", "Strips out crude beta to isolate FCF yield and inventory life."),
            ("WTI ÷ Gold (Macro Regime)", "Contextualizes upstream equities inside the Oil-to-Gold cycle."),
        ],
    },
    "gas_ep": {
        "label": "Natural Gas E&P",
        "ppi_series": "PCU211211",
        "ppi_name": "PPI: Natural Gas Wellhead Commodity (BLS WPU0531)",
        "deflator_type": "Native BLS Commodity PPI",
        "deflator_rationale": "Natural Gas Wellhead PPI (BLS WPU0531) isolates pure dry natural gas price swings without crude-oil contamination, fitting dry-gas-focused E&Ps and development-stage gas operators.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Dry-gas E&P cash flows are heavily influenced by hedging books, Appalachian/Barnett basis differentials, and GP&T fixed fees. Because WPU0531 tracks unhedged spot/wellhead gas, deflating quarterly OCF by WPU0531 reveals real unhedged volume/hedge-alpha trends; always cross-check against CPIAUCSL real FCF and watch derivative mark-to-market noise.",
        "ppi_caveat": "US Natural Gas PPI (WPU0531) reflects Henry Hub/US wellhead gas; European/Italian (ANNA) and Australian Beetaloo (TBN) developers face TTF/East-Coast Australia gas benchmarks and pre-production cash-flow profiles.",
        "primary_commodity": "NG",
        "secondary_commodity": "WTI",
        "sector_etf": "XOP",
        "default_peers": ["RRC", "AR", "EQT", "EXE", "CTRA", "CNX"],
        "peer_pair_map": {"RRC": "EQT", "AR": "RRC", "EQT": "RRC", "CNX": "EQT", "BKV": "CNX", "ANNA": "TBN", "TBN": "BKV"},
        "dominant_cost_hint": "gathering, processing & transportation (GP&T) plus DD&A",
        "key_ratios_next": [
            ("Stock ÷ Gold (oz)", "Hard-asset valuation anchor across gas cycles."),
            ("Stock ÷ Henry Hub / Natural Gas", "Measures equity multiple vs. spot gas realization."),
            ("Stock ÷ Primary Gas Peer (e.g., RRC/EQT)", "Isolates Appalachian/Barnett inventory depth & hedge discipline."),
            ("Stock ÷ XOP", "Gas-weighted vs. oil-weighted E&P rotation signal."),
            ("Stock ÷ Silver (oz)", "Tests for cyclical Tri-Peak Fractal accumulation structure."),
        ],
    },
    "gas_ngl_ep": {
        "label": "Natural Gas & NGL E&P",
        "ppi_series": "CUSTOM_GAS_NGL",
        "ppi_name": "Custom Gas + NGL Producer PPI (65% WPU0531 Natural Gas + 35% WPU0532 NGLs)",
        "deflator_type": "Custom Weighted Composite PPI",
        "deflator_rationale": "Liquids-rich Appalachian producers like Range Resources generate ~65-70% of volume/revenue from dry natural gas and ~30-35% from NGLs (ethane, propane, butane, condensate) that price off Mont Belvieu/LPG rather than Henry Hub alone. Blending 65% WPU0531 + 35% WPU0532 (2018-01=100) matches the true liquids-rich realization basket.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: NGL uplift provides substantial margin cushion when dry gas slumps; deflating quarterly Revenue and OCF by the 65/35 Gas+NGL composite prevents overstating real cash flows during NGL spikes (when dry-gas-only PPI is depressed) and pairs directly with CPIAUCSL real FCF.",
        "ppi_caveat": "Realized NGL mix varies by quarter with ethane rejection and Mariner East export premiums; derivative hedge settlements also shift GAAP quarterly revenue vs. spot PPI.",
        "primary_commodity": "NG",
        "secondary_commodity": "WTI",
        "sector_etf": "XOP",
        "default_peers": ["RRC", "AR", "EQT", "CNX", "CTRA", "EXE"],
        "peer_pair_map": {"RRC": "AR", "AR": "RRC"},
        "dominant_cost_hint": "gathering, processing, NGL fractionation & transportation (GP&T)",
        "key_ratios_next": [
            ("Stock ÷ Gold (oz)", "Hard-asset valuation anchor across gas/NGL cycles."),
            ("Stock ÷ Primary Liquids-Rich Gas Peer (AR/EQT)", "Isolates NGL export uplift and Marcellus inventory depth."),
            ("Stock ÷ XOP", "Gas/NGL vs. oil-weighted E&P rotation signal."),
            ("Stock ÷ Silver (oz)", "Tests for Tri-Peak Fractal accumulation structure."),
        ],
    },
    "royalty_oil_gas": {
        "label": "Oil & Gas Royalty Trust",
        "ppi_series": "CUSTOM_OIL_GAS_ROYALTY",
        "ppi_name": "Custom Oil & Gas Royalty Basket PPI (70% WPU0561 Crude + 30% WPU0531 Natural Gas)",
        "deflator_type": "Custom Weighted Composite PPI",
        "deflator_rationale": "Oil & gas net-profits royalty trusts (e.g., Permian Basin Royalty Trust) own non-operating mineral/royalty interests receiving oil (~70%) and natural gas (~30%) net proceeds directly from wellhead production without drilling capex on their own balance sheet (except operator-deducted Waddell Ranch capital costs).",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Because royalty trusts distribute nearly 100% of distributable net profits with minimal corporate overhead, quarterly cash flow maps almost 1:1 to realized commodity price × net royalty volume minus operator cost deductions. Deflating by the 70/30 Crude+Gas composite cleanly isolates underlying reserve-depletion / production volume trends; CPIAUCSL measures real unitholder distribution purchasing power.",
        "ppi_caveat": "Operator capital-cost deductions (e.g., Blackbeard at Waddell Ranch) can temporarily zero out net-profits distributions even when commodity PPI is high.",
        "primary_commodity": "WTI",
        "secondary_commodity": "NG",
        "sector_etf": "XOP",
        "default_peers": ["PBT", "BSM", "STR", "VNOM", "KRP", "SBR"],
        "peer_pair_map": {"PBT": "VNOM"},
        "dominant_cost_hint": "operator-deducted lease operating & development costs (net profits interest)",
        "key_ratios_next": [
            ("Stock ÷ Gold (oz)", "Hard-asset anchor for depleting mineral royalty cash flows."),
            ("Stock ÷ WTI Crude (bbl)", "Direct royalty realization and reserve-life check."),
            ("Stock ÷ XOP", "Royalty-model resilience vs. capex-heavy operators."),
        ],
    },
    "royalty_gas": {
        "label": "Natural Gas Mineral & Royalty",
        "ppi_series": "PCU211211",
        "ppi_name": "PPI: Natural Gas Wellhead Commodity (BLS WPU0531)",
        "deflator_type": "Native BLS Commodity PPI",
        "deflator_rationale": "Pure natural gas mineral/royalty owners (e.g., WhiteHawk Minerals in the Marcellus & Haynesville) collect gross wellhead gas royalties with zero direct drilling CapEx or LOE, making Natural Gas Wellhead PPI (WPU0531) the exact revenue and cash-flow realization basis.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Near-zero CapEx means quarterly OCF ≈ FCF and tracks gross royalty volumes × gas prices minus G&A. Deflating quarterly OCF/FCF by WPU0531 directly tests whether royalty-acreage production volumes are growing or declining; CPIAUCSL gauges real shareholder yield.",
        "ppi_caveat": "Post-IPO reporting history is short; basin basis (Appalachia vs. Haynesville/Henry Hub) creates modest spread vs. national WPU0531.",
        "primary_commodity": "NG",
        "secondary_commodity": "WTI",
        "sector_etf": "XOP",
        "default_peers": ["WHK", "BSM", "KRP", "VNOM", "RRC", "EQT"],
        "peer_pair_map": {"WHK": "KRP"},
        "dominant_cost_hint": "corporate G&A and depletion (zero direct drilling/LOE)",
        "key_ratios_next": [
            ("Stock ÷ Gold (oz)", "Hard-asset anchor for gas mineral royalties."),
            ("Stock ÷ XOP", "Asset-light royalty model vs. operating E&Ps."),
        ],
    },
    "contract_drilling": {
        "label": "Contract Drilling & Rig Equipment",
        "ppi_series": "PCU213111213111",
        "ppi_name": "PPI: Drilling Oil & Gas Wells (NAICS 213111)",
        "deflator_type": "Native BLS NAICS PPI",
        "deflator_rationale": "Drilling Oil & Gas Wells PPI (NAICS 213111) specifically tracks contract rig day-rates and drilling pricing rather than broader well-completion services, fitting onshore/offshore contract drillers (Nabors) and drilling rig equipment package makers (HMH).",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Contract drillers carry heavy fixed rig depreciation, mobilization costs, and periodic maintenance/upgrade CapEx cycles. Deflating Revenue and OCF by NAICS 213111 strips out rig day-rate inflation to isolate fleet utilization and real cash margin per active rig, while CPIAUCSL tests real FCF available for debt reduction.",
        "ppi_caveat": "NAICS 213111 weights US land rig day-rates heavily; international JV rigs (e.g., SANAD in Saudi Arabia) and offshore subsea drilling equipment aftermarket cycles can lag US land cycles.",
        "primary_commodity": "WTI",
        "secondary_commodity": "BRENT",
        "sector_etf": "OIH",
        "default_peers": ["NBR", "HP", "PTEN", "RIG", "VAL", "NE"],
        "peer_pair_map": {"NBR": "HP", "HMH": "NOV"},
        "dominant_cost_hint": "rig crew labor, maintenance, mobilization & steel/equipment fabrication",
        "key_ratios_next": [
            ("Stock ÷ OIH", "Isolates contract-driller backlog and day-rate alpha inside OFS."),
            ("Stock ÷ Gold (oz)", "Hard-asset rig replacement valuation across cycles."),
            ("Stock ÷ WTI Crude", "Tests rig pricing power vs. operator cash flow."),
        ],
    },
    "oilfield_services": {
        "label": "Oilfield & Offshore Services",
        "ppi_series": "PCU213112213112",
        "ppi_name": "PPI: Support Activities for Oil & Gas Operations (NAICS 213112)",
        "deflator_type": "Native BLS NAICS PPI",
        "deflator_rationale": "Support Activities for Oil & Gas Operations PPI (NAICS 213112) directly tracks pricing for reservoir analysis, well construction, downhole engineered products, cementing, and production enhancement services.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: OFS quarterly OCF is sensitive to working-capital swings (receivables/inventory) and international mobilization timing. Deflating quarterly Revenue and OCF by NAICS 213112 separates true service-activity volume growth from service-price inflation, cross-checked with CPIAUCSL real FCF.",
        "ppi_caveat": "NAICS 213112 weights US onshore support heavily; offshore/international specialists (CLB, XPRO, INVX) can outperform US land pricing when deepwater FIDs accelerate.",
        "primary_commodity": "WTI",
        "secondary_commodity": "BRENT",
        "sector_etf": "OIH",
        "default_peers": ["SLB", "HAL", "BKR", "CLB", "XPRO", "INVX"],
        "peer_pair_map": {"SLB": "HAL", "HAL": "BKR", "CLB": "SLB", "XPRO": "HLX", "INVX": "CLB"},
        "dominant_cost_hint": "field labor, engineered tools/materials, and equipment maintenance",
        "key_ratios_next": [
            ("Stock ÷ OIH", "Isolates company-specific backlog and margin capture inside OFS."),
            ("Stock ÷ Gold (oz)", "Hard-asset cycle valuation across rig/vessel recovery phases."),
            ("Services PPI ÷ Crude PPI", "Tracks whether service companies are capturing pricing power vs. E&Ps."),
        ],
    },
    "chem_ofs": {
        "label": "Completion Fluids & Energy Services",
        "ppi_series": "CUSTOM_CHEM_OFS",
        "ppi_name": "Custom Completion Fluids & OFS PPI (50% PCU325180325180 Inorganic Chemicals + 50% PCU213112213112 OFS)",
        "deflator_type": "Custom Weighted Composite PPI",
        "deflator_rationale": "TETRA Technologies operates two distinct revenue engines: Completion Fluids & Products (calcium/zinc/cesium bromide clear brine chemicals) and Water & Flowback Services. Blending 50% Basic Inorganic Chemicals (NAICS 325180) + 50% Oil & Gas Support Activities (NAICS 213112) matches both chemical-product pricing and oilfield-service billing.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Bromine/brine chemical margins follow specialty-chemical input/pricing cycles while water/flowback follows US completion activity. Applying the 50/50 Chemical+OFS composite to quarterly Revenue & OCF avoids distorting high-margin offshore completion-fluid quarters with land-only OFS swings, paired with CPIAUCSL for real FCF.",
        "ppi_caveat": "Deepwater high-density bromide fluid deliveries are lumpy quarter-to-quarter; emerging Arkansas lithium/bromine projects carry upfront development CapEx.",
        "primary_commodity": "WTI",
        "secondary_commodity": "BRENT",
        "sector_etf": "OIH",
        "default_peers": ["TTI", "SLB", "HAL", "CLB", "WTTR", "LBRT"],
        "peer_pair_map": {"TTI": "WTTR"},
        "dominant_cost_hint": "bromine/chemical feedstock, brine manufacturing, and field water/flowback labor",
        "key_ratios_next": [
            ("Stock ÷ OIH", "Isolates specialty completion-fluid alpha vs. commoditized land OFS."),
            ("Stock ÷ Gold (oz)", "Hard-asset valuation anchor across chemical/OFS cycles."),
        ],
    },
    "offshore_aviation": {
        "label": "Offshore Energy Aviation Services",
        "ppi_series": "CUSTOM_OFFSHORE_AVIATION",
        "ppi_name": "Custom Offshore Energy Aviation PPI (60% PCU481211481211 Nonscheduled Air Charter + 40% PCU213112213112 OFS)",
        "deflator_type": "Custom Weighted Composite PPI",
        "deflator_rationale": "Bristow Group (~68% Offshore Energy helicopter transport + ~32% Government Search-and-Rescue aviation) sells contracted flight-hour & monthly standing-charge aviation services, NOT hydrocarbons. A 60% Nonscheduled Chartered Air Transportation (NAICS 481211) + 40% Oil & Gas Operations Support (NAICS 213112) composite matches helicopter charter pricing and offshore energy demand.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Monthly standing-charge aviation contracts + gov't SAR contracts stabilize OCF relative to crude oil, while helicopter fleet deliveries/leases create lumpy CapEx. Deflating quarterly Revenue and OCF by the 60/40 Air-Charter/OFS composite measures real flight-hour/standing-charge expansion, cross-checked against CPIAUCSL real FCF.",
        "ppi_caveat": "Fixed-wing/jet charter pricing inside NAICS 481211 can diverge slightly from heavy offshore helicopter lease rates (S-92/AW189) and UK/Norwegian FX.",
        "primary_commodity": "BRENT",
        "secondary_commodity": "WTI",
        "sector_etf": "OIH",
        "default_peers": ["VTOL", "TDW", "HLX", "FTI", "XPRO", "OII"],
        "peer_pair_map": {"VTOL": "TDW"},
        "dominant_cost_hint": "aircraft leases, rotorcraft maintenance/power-by-the-hour, pilot labor & aviation fuel",
        "key_ratios_next": [
            ("Stock ÷ OIH", "Offshore aviation scarcity vs. broader oilfield services."),
            ("Stock ÷ Gold (oz)", "Hard-asset rotorcraft fleet replacement value."),
        ],
    },
    "crude_midstream": {
        "label": "Crude Oil Terminals & Midstream",
        "ppi_series": "PCU486110486110",
        "ppi_name": "PPI: Pipeline Transportation of Crude Oil (NAICS 486110)",
        "deflator_type": "Native BLS NAICS PPI",
        "deflator_rationale": "Crude Oil Pipeline Transportation PPI (NAICS 486110) directly tracks FERC/tariff-indexed crude oil pipeline and terminal fee structures, matching Gibson Energy's Hardisty/Edmonton/Gateway crude storage & terminal infrastructure far better than Refining PPI.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Gibson's Marketing segment books high-volume pass-through crude purchases/sales at thin spreads, inflating nominal Revenue when crude spikes while Infrastructure OCF remains steady take-or-pay. Deflating quarterly OCF/FCF by NAICS 486110 isolates real infrastructure cash generation without marketing-volume distortion, cross-checked with CPIAUCSL.",
        "ppi_caveat": "Gross consolidated revenue includes pass-through crude marketing barrels; focus deflated cash-flow evaluation on OCF & FCF alongside CAD/USD FX.",
        "primary_commodity": "WTI",
        "secondary_commodity": "BRENT",
        "sector_etf": "AMLP",
        "default_peers": ["GEI:CA", "ENB", "PBA", "PAA", "ET", "EPD"],
        "peer_pair_map": {"GEI:CA": "ENB"},
        "dominant_cost_hint": "pass-through crude marketing purchases & terminal operating/power expenses",
        "key_ratios_next": [
            ("Stock ÷ AMLP", "Relative infrastructure valuation vs. US midstream peers."),
            ("Stock ÷ Gold (oz)", "Real terminal replacement anchor."),
        ],
    },
    "gas_storage_pipe": {
        "label": "Natural Gas Storage & Pipelines",
        "ppi_series": "CUSTOM_GAS_PIPE_SPLICED",
        "ppi_name": "Spliced Gas Pipeline & Storage PPI (PCU486210486210 2022-05+ spliced onto PCU221210221210 2017-01..2022-04)",
        "deflator_type": "Spliced BLS NAICS PPI",
        "deflator_rationale": "BLS Pipeline Transportation of Natural Gas (NAICS 486210) only began in May 2022; splicing it at the exact 2022-05 overlap ratio onto Natural Gas Distribution (NAICS 221210) produces a continuous 2017–2026 tariff/infrastructure deflator for gas storage and pipeline operators (e.g., Rockpoint Gas Storage).",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Gas storage operators monetize seasonal injection/withdrawal spreads and contracted firm storage fees rather than wellhead gas production. Applying the spliced Gas Pipeline/Storage PPI to quarterly Revenue & OCF separates real storage-capacity/spread monetization from utility inflation; CPIAUCSL verifies real distributable FCF.",
        "ppi_caveat": "Seasonal winter/summer gas spread volatility drives quarterly storage optimization revenue beyond regulated pipeline tariff escalators.",
        "primary_commodity": "NG",
        "secondary_commodity": "WTI",
        "sector_etf": "AMLP",
        "default_peers": ["RGSI:CA", "WMB", "KMI", "TRP", "ENB", "EPD"],
        "peer_pair_map": {"RGSI:CA": "WMB"},
        "dominant_cost_hint": "cushion gas, compression power & cavern storage maintenance",
        "key_ratios_next": [
            ("Stock ÷ AMLP", "Gas storage tariff resilience vs. broad midstream."),
            ("Stock ÷ Gold (oz)", "Hard-asset infrastructure floor."),
        ],
    },
    "gas_pipe_ngl": {
        "label": "Natural Gas Pipeline & NGL Midstream",
        "ppi_series": "CUSTOM_GAS_PIPE_NGL",
        "ppi_name": "Custom Gas Pipeline + NGL Processing PPI (55% Spliced Gas Pipeline + 45% WPU0532 NGLs)",
        "deflator_type": "Custom Weighted Composite PPI",
        "deflator_rationale": "Transportadora de Gas del Sur (TGS) earns cash flow from two primary engines: regulated natural gas pipeline transportation (Vaca Muerta / southern Argentina) and Liquids Production & Commercialization (ethane, propane, butane, natural gasoline at Cerri). A 55% Spliced Gas Pipeline + 45% NGLs (WPU0532) composite reflects both regulated tariffs and export-linked NGL realizations.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: TGS's Cerri NGL segment historically drives a major share of USD-linked EBITDA/OCF when Argentine domestic gas tariffs lag local inflation. Deflating USD-translated quarterly OCF/FCF by the 55/45 Pipeline+NGL composite measures true real throughput & processing economics, cross-checked with CPIAUCSL.",
        "ppi_caveat": "Argentine hyperinflation accounting (IAS 29) and ARS/USD official-exchange-rate resets create sharp quarter-to-quarter translation shifts in reported USD statements.",
        "primary_commodity": "NG",
        "secondary_commodity": "WTI",
        "sector_etf": "AMLP",
        "default_peers": ["TGS", "WMB", "KMI", "TRGP", "OKE", "YPF"],
        "peer_pair_map": {"TGS": "TRGP"},
        "dominant_cost_hint": "feedstock natural gas for Cerri liquids extraction & pipeline compression/maintenance",
        "key_ratios_next": [
            ("Stock ÷ AMLP", "Argentine Vaca Muerta midstream alpha vs. US pipelines."),
            ("Stock ÷ Gold (oz)", "Hard-asset USD preservation check for Argentine equities."),
        ],
    },
    "midstream_refining": {
        "label": "Midstream Processing & Refining",
        "ppi_series": "CUSTOM_MIDSTREAM_REFINING",
        "ppi_name": "Custom Midstream + Refining PPI (50% PCU324110324110 Refining + 50% Spliced Gas Pipeline)",
        "deflator_type": "Custom Weighted Composite PPI",
        "deflator_rationale": "Tidewater Midstream combines Western Canadian gas processing/midstream infrastructure with downstream refining (Prince George Refinery) and renewable diesel exposure. A 50% Petroleum Refineries (NAICS 324110) + 50% Spliced Gas Pipeline composite avoids misrepresenting a hybrid midstream-refiner with a single-segment deflator.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Refining crack swings dominate revenue and quarterly OCF volatility while midstream processing provides baseline fees. Deflating quarterly OCF/FCF by the 50/50 Refining+Midstream composite tests underlying operational turnaround progress, paired with CPIAUCSL real FCF and CAD/USD awareness.",
        "ppi_caveat": "Canadian refined-product cracks in British Columbia and asset divestitures/turnarounds shift segment mix over time.",
        "primary_commodity": "WTI",
        "secondary_commodity": "NG",
        "sector_etf": "AMLP",
        "default_peers": ["TWMIF", "GEI:CA", "PBA", "KEY:CA", "PARR", "PSX"],
        "peer_pair_map": {"TWMIF": "GEI:CA"},
        "dominant_cost_hint": "crude/condensate feedstock for Prince George Refinery & gas plant operating costs",
        "key_ratios_next": [
            ("Stock ÷ AMLP", "Hybrid midstream/refiner performance vs. pure-play pipelines."),
            ("Stock ÷ Gold (oz)", "Hard-asset turnaround anchor."),
        ],
    },
    "water_midstream": {
        "label": "Produced-Water Midstream Infrastructure",
        "ppi_series": "CUSTOM_WATER_MIDSTREAM",
        "ppi_name": "Custom Produced-Water Midstream PPI (60% PCU213112213112 Oilfield Ops Support + 40% CUSR0000SEHG Water Services)",
        "deflator_type": "Custom Weighted Composite PPI",
        "deflator_rationale": "WaterBridge Infrastructure operates fee-based Permian produced-water gathering, recycling, and disposal pipeline networks under long-term acreage dedications — NOT hydrocarbon sales. Blending 60% Oil & Gas Operations Support (NAICS 213112) + 40% Water & Sewer Infrastructure Services (CUSR0000SEHG) captures both oilfield water-handling pricing and CPI-indexed utility/water escalators.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Water midstream generates high-margin, fee-per-barrel recurring OCF tied to Permian oil production (typically 3–5 bbls produced water per bbl of oil) rather than spot crude price. Deflating quarterly Revenue and OCF by the 60/40 Oilfield/Water composite cleanly isolates handled-barrel volume growth; CPIAUCSL measures real FCF after network expansion CapEx.",
        "ppi_caveat": "Recent IPO history (2024–2026) limits pre-2024 SEC quarterly depth; electricity/disposal-well pressure costs drive operating leverage.",
        "primary_commodity": "WTI",
        "secondary_commodity": "NG",
        "sector_etf": "AMLP",
        "default_peers": ["WBI", "ARIS", "WTTR", "TPL", "LB", "EROK"],
        "peer_pair_map": {"WBI": "WTTR"},
        "dominant_cost_hint": "pumping electricity, SWD disposal-well maintenance & pipeline depreciation",
        "key_ratios_next": [
            ("Stock ÷ AMLP", "Water infrastructure fee-stability vs. hydrocarbon midstream."),
            ("Stock ÷ Gold (oz)", "Hard-asset valuation anchor."),
        ],
    },
    "surface_land_water": {
        "label": "Permian Surface Land & Water Management",
        "ppi_series": "CUSTOM_SURFACE_LAND_WATER",
        "ppi_name": "Custom Surface & Water Land Management PPI (50% PCU531120531120 Commercial Leasing + 50% CUSR0000SEHG Water Services)",
        "deflator_type": "Custom Weighted Composite PPI",
        "deflator_rationale": "EagleRock Land (~236,000 Permian surface acres + 70,000-acre Midland Basin water dedication) earns surface-use easements, right-of-way fees, caliche/pore-space royalties, and water-handling royalties — NOT drilling or hydrocarbon extraction. A 50% Nonresidential Real Estate Leasing (NAICS 531120) + 50% Water Infrastructure Services (CUSR0000SEHG) composite matches its asset-light surface/water tolling basis.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Ultra-high EBITDA/OCF margins with minimal maintenance CapEx mean quarterly OCF closely mirrors surface/water royalty inflows. Deflating by the 50/50 Surface-Leasing+Water composite tests real per-acre monetization growth vs. CPIAUCSL purchasing power.",
        "ppi_caveat": "Newly public reporting history (2025–2026) provides a shorter quarterly series than legacy operators.",
        "primary_commodity": "WTI",
        "secondary_commodity": "NG",
        "sector_etf": "XOP",
        "default_peers": ["EROK", "TPL", "LB", "WBI", "VNOM", "BSM"],
        "peer_pair_map": {"EROK": "TPL"},
        "dominant_cost_hint": "corporate G&A & land stewardship (minimal direct field CapEx)",
        "key_ratios_next": [
            ("Stock ÷ TPL / LB", "Permian surface-acreage multiple comparison."),
            ("Stock ÷ Gold (oz)", "Real hard-asset land-value benchmark."),
        ],
    },
    "pipe_construction": {
        "label": "Pipeline & Energy Construction",
        "ppi_series": "CUSTOM_PIPE_CONSTRUCTION",
        "ppi_name": "Custom Pipeline & Energy Construction PPI (65% WPUIP2311001 Nonresidential Construction Inputs + 35% PCU213112213112 OFS)",
        "deflator_type": "Custom Weighted Composite PPI",
        "deflator_rationale": "Energy Services of America (ESOA) is an engineering & construction contractor building, replacing, and repairing natural gas and petroleum pipelines and utility distribution systems — NOT a pipeline toll owner. Blending 65% Nonresidential Construction Inputs (WPUIP2311001) + 35% Oil & Gas Operations Support (NAICS 213112) matches steel/trenching/construction cost & bidding dynamics.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Fixed-price & time-and-materials construction contracts exhibit sharp seasonal working-capital swings (Q1/Q2 winter slowdown vs. Q3/Q4 peak billing). Deflating quarterly Revenue and OCF by the 65/35 Construction+OFS composite separates real project-backlog volume from steel/labor inflation, paired with CPIAUCSL real FCF.",
        "ppi_caveat": "September-30 fiscal calendar and multi-quarter project milestone billing create quarterly OCF lumpiness; evaluate 4-quarter trailing real OCF alongside standalone quarters.",
        "primary_commodity": "NG",
        "secondary_commodity": "WTI",
        "sector_etf": "XLE",
        "default_peers": ["ESOA", "MTZ", "PWR", "PRIM", "MYRG", "WMB"],
        "peer_pair_map": {"ESOA": "PRIM"},
        "dominant_cost_hint": "union/field construction labor, pipe/steel materials, equipment rentals & subcontractors",
        "key_ratios_next": [
            ("Stock ÷ XLE", "Energy infrastructure capex cycle vs. commodity producers."),
            ("Stock ÷ Gold (oz)", "Hard-asset contracting valuation check."),
        ],
    },
    "ethanol_biofuels": {
        "label": "Ethanol & Biofuels Refining",
        "ppi_series": "PCU325193325193",
        "ppi_name": "PPI: Ethyl Alcohol / Ethanol Manufacturing (NAICS 325193)",
        "deflator_type": "Native BLS NAICS PPI",
        "deflator_rationale": "REX American Resources manufactures and sells fuel ethanol, dried distillers grains (DDG), and distillers corn oil — NOT natural gas. BLS Ethyl Alcohol Manufacturing PPI (NAICS 325193) directly tracks domestic ethanol producer selling prices.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Like petroleum refiners, ethanol producers earn the ethanol-minus-corn crush spread rather than gross ethanol price alone. Deflating quarterly Revenue by NAICS 325193 isolates physical gallon/co-product output, while deflating quarterly OCF/FCF under BOTH NAICS 325193 (real cash capture per ethanol gallon) and CPIAUCSL (real purchasing power of FCF & cash hoard) exposes true crush-margin cycles without natural-gas deflator distortion.",
        "ppi_caveat": "NAICS 325193 tracks gross ethanol selling prices rather than the ethanol-to-corn crush margin; carbon-capture (45Q/45Z) credits add non-commodity cash-flow upside.",
        "primary_commodity": "WTI",
        "secondary_commodity": "NG",
        "sector_etf": "XLE",
        "default_peers": ["REX", "GPRE", "ALTO", "ADM", "BG", "VLO"],
        "peer_pair_map": {"REX": "GPRE"},
        "dominant_cost_hint": "corn feedstock, natural gas plant energy & rail logistics",
        "key_ratios_next": [
            ("Stock ÷ VLO", "Pure-play ethanol crush economics vs. integrated renewable diesel/refining."),
            ("Stock ÷ Gold (oz)", "Hard-asset anchor across agricultural/fuel cycles."),
        ],
    },
    "midstream_lng": {
        "label": "Midstream & LNG Infrastructure",
        "ppi_series": "CUSTOM_GAS_PIPE_SPLICED",
        "ppi_name": "Spliced Gas Pipeline & Storage PPI (PCU486210486210 2022-05+ spliced onto PCU221210221210 2017-01..2022-04)",
        "deflator_type": "Spliced BLS NAICS PPI",
        "deflator_rationale": "Splicing NAICS 486210 (Pipeline Transportation of Natural Gas, 2022-05+) onto NAICS 221210 (Natural Gas Distribution, 2017-01..2022-04) provides a continuous Q1 2018+ fee-based gas infrastructure deflator.",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: Fee-based midstream/LNG tollbooths earn contracted margins rather than spot commodity revenue; deflating pass-through gas revenue can overstate/understate volume, making deflated quarterly OCF & FCF (vs. both Spliced Gas Pipeline PPI and CPIAUCSL) the cleaner real-cash-flow truth test.",
        "ppi_caveat": "Fee-based midstream/LNG tollbooths earn contracted margins rather than spot commodity revenue; evaluate OCF/FCF deflation ahead of gross pass-through revenue.",
        "primary_commodity": "NG",
        "secondary_commodity": "WTI",
        "sector_etf": "AMLP",
        "default_peers": ["LNG", "WMB", "KMI", "MPLX", "EPD", "ET"],
        "peer_pair_map": {"LNG": "WMB", "WMB": "KMI", "MPLX": "EPD", "KMI": "WMB", "EPD": "MPLX"},
        "dominant_cost_hint": "pass-through natural gas/feedstock purchases & compression/operating costs",
        "key_ratios_next": [
            ("Stock ÷ XOP", "Tests tollbooth defensiveness vs. upstream E&Ps."),
            ("Stock ÷ Gold (oz)", "Monitors real handle floor vs. breakout trigger across Gold scenarios."),
            ("Stock ÷ Primary Infrastructure Peer", "Isolates contract duration, backlog, and distribution growth."),
        ],
    },
    "tankers": {
        "label": "Marine Tankers & Energy Shipping",
        "ppi_series": "PCU483111483111",
        "ppi_name": "PPI: Deep Sea Freight Transportation (NAICS 483111)",
        "deflator_type": "Native BLS NAICS PPI",
        "deflator_rationale": "Deep Sea Freight Transportation PPI (NAICS 483111) is the closest official BLS ocean-shipping output price deflator for crude oil tanker operators like Teekay Corp (Suezmax/Aframax fleet via Teekay Tankers).",
        "cash_flow_basis_check": "PRE-APPLICATION CHECK: NAICS 483111 is heavily weighted toward container shipping and spiked dramatically in 2021–2022 when crude tanker TCE rates were still depressed — meaning NAICS 483111 can over-deflate 2021–2022 tanker OCF/Revenue. Therefore, always read NAICS 483111-deflated quarterly OCF alongside CPIAUCSL-deflated OCF/FCF and realized Suezmax/Aframax spot TCE day-rates.",
        "ppi_caveat": "NAICS 483111 is container-heavy and can over-deflate crude tanker earnings during container-rate spikes (2021–2022) — cross-check with CPIAUCSL real OCF/FCF and realized TCE rates.",
        "primary_commodity": "BRENT",
        "secondary_commodity": "WTI",
        "sector_etf": "BOAT",
        "default_peers": ["FRO", "STNG", "INSW", "TNK", "DHT", "TK"],
        "peer_pair_map": {"FRO": "STNG", "STNG": "INSW", "INSW": "FRO", "TNK": "FRO", "DHT": "FRO", "TK": "TNK"},
        "dominant_cost_hint": "voyage expenses (bunker fuel & port charges) and vessel depreciation",
        "key_ratios_next": [
            ("Stock ÷ Gold (oz)", "Hard-asset fleet replacement repricing; translate ratio breakouts across Gold scenarios."),
            ("Stock ÷ Primary Tanker Peer (e.g., TNK/FRO)", "Separates Suezmax/Aframax crude vs. VLCC/product tanker rate cycles."),
            ("Stock ÷ Brent Crude", "Checks bunker-cost squeeze vs. ton-mile crude trade expansion."),
            ("Stock ÷ BOAT", "Crude tanker alpha vs. broader global shipping ETF."),
        ],
    },
}

_TICKER_SUBSECTOR_OVERRIDES: Dict[str, str] = {
    # Refining & Marketing (PCU324110324110)
    "PSX": "refining", "VLO": "refining", "MPC": "refining", "PARR": "refining", "DINO": "refining", "CVI": "refining", "PBF": "refining", "BDCO": "refining",
    # Integrated Oil & Gas (CUSTOM_INTEGRATED_OG: 65% Crude + 35% Refining)
    "XOM": "integrated", "CVX": "integrated", "SHEL": "integrated", "TTE": "integrated", "BP": "integrated", "EC": "integrated", "PBR": "integrated", "EQNR": "integrated", "SU": "integrated", "CNQ": "integrated", "PCCYF": "integrated",
    # Pure / Oil-Weighted E&P (WPU0561 Crude Petroleum)
    "APA": "oil_ep", "COP": "oil_ep", "EOG": "oil_ep", "FANG": "oil_ep", "OXY": "oil_ep", "DVN": "oil_ep", "AMPY": "oil_ep", "OVV": "oil_ep", "MTDR": "oil_ep", "PR": "oil_ep", "ALVOF": "oil_ep",
    "CRC": "oil_ep", "PNRG": "oil_ep", "SGY:CA": "oil_ep", "SOIL:CA": "oil_ep", "VLERF": "oil_ep", "JRNGF": "oil_ep",
    # Dry Natural Gas E&P (PCU211211 / WPU0531 Natural Gas)
    "EQT": "gas_ep", "EXE": "gas_ep", "CNX": "gas_ep", "CTRA": "gas_ep", "CRK": "gas_ep", "AETUF": "gas_ep", "ARX:CA": "gas_ep",
    "BKV": "gas_ep", "ANNA": "gas_ep", "TBN": "gas_ep",
    # Liquids-Rich Gas + NGL E&P (CUSTOM_GAS_NGL: 65% Gas + 35% NGLs)
    "RRC": "gas_ngl_ep", "AR": "gas_ngl_ep",
    # Oil & Gas Royalty Trusts & Mineral Royalties
    "PBT": "royalty_oil_gas",
    "WHK": "royalty_gas",
    # Contract Drilling & Rig Equipment (PCU213111213111)
    "NBR": "contract_drilling", "HP": "contract_drilling", "PTEN": "contract_drilling", "HMH": "contract_drilling",
    # Oilfield & Offshore Services (PCU213112213112)
    "SLB": "oilfield_services", "HAL": "oilfield_services", "BKR": "oilfield_services", "HLX": "oilfield_services", "HOS": "oilfield_services", "LBRT": "oilfield_services", "NESR": "oilfield_services", "KLXE": "oilfield_services", "TDW": "oilfield_services", "FTI": "oilfield_services",
    "CLB": "oilfield_services", "INVX": "oilfield_services", "XPRO": "oilfield_services",
    # Completion Fluids & Energy Services (CUSTOM_CHEM_OFS: 50% Inorganic Chem + 50% OFS)
    "TTI": "chem_ofs",
    # Offshore Energy Aviation (CUSTOM_OFFSHORE_AVIATION: 60% Nonscheduled Air + 40% OFS)
    "VTOL": "offshore_aviation",
    # Crude Oil Midstream & Terminals (PCU486110486110)
    "GEI:CA": "crude_midstream",
    # Natural Gas Storage & Pipelines (CUSTOM_GAS_PIPE_SPLICED)
    "RGSI:CA": "gas_storage_pipe",
    "LNG": "midstream_lng", "WMB": "midstream_lng", "KMI": "midstream_lng", "MPLX": "midstream_lng", "EPD": "midstream_lng", "ET": "midstream_lng", "OKE": "midstream_lng", "TRGP": "midstream_lng", "ENB": "midstream_lng", "CPK": "midstream_lng",
    # Gas Pipeline + NGL Processing Midstream (CUSTOM_GAS_PIPE_NGL)
    "TGS": "gas_pipe_ngl",
    # Hybrid Midstream + Refining (CUSTOM_MIDSTREAM_REFINING)
    "TWMIF": "midstream_refining",
    # Produced-Water Midstream & Permian Surface Land/Water
    "WBI": "water_midstream",
    "EROK": "surface_land_water",
    # Pipeline & Utility Construction (CUSTOM_PIPE_CONSTRUCTION)
    "ESOA": "pipe_construction",
    # Ethanol & Biofuels Refining (PCU325193325193)
    "REX": "ethanol_biofuels",
    # Marine Tankers & Energy Shipping (PCU483111483111)
    "FRO": "tankers", "STNG": "tankers", "INSW": "tankers", "TNK": "tankers", "DHT": "tankers", "NAT": "tankers", "TRMD": "tankers", "TK": "tankers",
}


def classify_subsector(ticker: str, industry: str = "", description: str = "") -> Dict[str, Any]:
    tk = str(ticker or "").strip().upper()
    if tk in _TICKER_SUBSECTOR_OVERRIDES:
        key = _TICKER_SUBSECTOR_OVERRIDES[tk]
    else:
        ind = f"{industry} {description[:350]}".lower()
        if "ethanol" in ind or "biofuel" in ind:
            key = "ethanol_biofuels"
        elif "helicopter" in ind or "vertical flight" in ind or "aviation" in ind:
            key = "offshore_aviation"
        elif "produced water" in ind or "water management" in ind:
            key = "water_midstream"
        elif "royalty" in ind or "mineral" in ind:
            key = "royalty_gas" if ("natural gas" in ind and "crude" not in ind) else "royalty_oil_gas"
        elif "contractor" in ind or "engineering & construction" in ind:
            key = "pipe_construction"
        elif "marine" in ind or "tanker" in ind or "shipping" in ind or "vlcc" in ind:
            key = "tankers"
        elif "refin" in ind or "downstream" in ind:
            key = "refining"
        elif "integrated" in ind:
            key = "integrated"
        elif "gas storage" in ind:
            key = "gas_storage_pipe"
        elif "midstream" in ind or "pipeline" in ind or "liquefied natural gas" in ind or "lng" in ind:
            key = "midstream_lng"
        elif "drilling" in ind and "equipment" not in ind:
            key = "contract_drilling"
        elif "equipment" in ind or "service" in ind or "oilfield" in ind:
            key = "oilfield_services"
        elif "natural gas" in ind and "crude" not in ind[:140]:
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
    quarterly_history: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Build full Q1 2018+ quarterly + annual dual-deflator audit:
      - Revenue deflated by Business-Model PPI / Custom Composite (real activity / volume proxy)
      - Operating Cash Flow (OCF) & Free Cash Flow (FCF) deflated by BOTH:
          * Business-Model PPI / Custom Composite (real per-unit operating cash generation)
          * CPIAUCSL (real shareholder purchasing power)
      - Diluted EPS & Net Income deflated by CPIAUCSL (purchasing power)
      - Nominal vs. Real ordinal ranks & Volatility Compression (CV nom / CV real) for Revenue AND OCF
      - Refining Real Crack-Margin Proxy (Refining PPI / Crude PPI) when refining
      - Primary SEC XBRL vs. Vendor variance audit
    """
    ppi_q = monthly_to_quarterly_avg(ppi_monthly)
    cpi_q = monthly_to_quarterly_avg(cpi_monthly)
    ext_q = monthly_to_quarterly_avg(extraction_ppi_monthly or {})

    q_inc = ((financials.get("quarterly") or {}).get("income_statement") or {}) if isinstance(financials, dict) else {}
    q_cf = ((financials.get("quarterly") or {}).get("cash_flow") or {}) if isinstance(financials, dict) else {}
    q_rows: Dict[str, Dict[str, Any]] = {}

    def _blank(qk: str, pend: str = "") -> Dict[str, Any]:
        return {
            "qkey": qk,
            "period_end": pend,
            "rev_vendor": None,
            "eps_vendor": None,
            "ni_vendor": None,
            "ocf_vendor": None,
            "capex_vendor": None,
            "fcf_vendor": None,
            "rev_sec": None,
            "eps_sec": None,
            "ni_sec": None,
            "ocf_sec": None,
            "capex_sec": None,
            "fcf_sec": None,
            "hist_source": None,
        }

    # 1. Fincept/Yahoo vendor quarterly statements
    for pkey in set(q_inc.keys() if isinstance(q_inc, dict) else []) | set(q_cf.keys() if isinstance(q_cf, dict) else []):
        qk = date_to_qkey(str(pkey)[:10])
        if not qk or qk < "2018Q1":
            continue
        ir = q_inc.get(pkey) if isinstance(q_inc, dict) else {}
        cr = q_cf.get(pkey) if isinstance(q_cf, dict) else {}
        ir = ir if isinstance(ir, dict) else {}
        cr = cr if isinstance(cr, dict) else {}
        ocf_v = _pick(cr, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
        cap_v = _pick(cr, ["Capital Expenditure", "Purchase Of PPE"])
        fcf_v = _pick(cr, ["Free Cash Flow"])
        if fcf_v is None and ocf_v is not None and cap_v is not None:
            fcf_v = ocf_v - abs(cap_v)
        entry = q_rows.setdefault(qk, _blank(qk, str(pkey)[:10]))
        entry["rev_vendor"] = _pick(ir, ["Total Revenue", "Operating Revenue", "Revenue"])
        entry["eps_vendor"] = _pick(ir, ["Diluted EPS", "Basic EPS"])
        entry["ni_vendor"] = _pick(ir, ["Net Income", "Net Income Common Stockholders"])
        entry["ocf_vendor"] = ocf_v
        entry["capex_vendor"] = abs(cap_v) if cap_v is not None else None
        entry["fcf_vendor"] = fcf_v

    # 2. Legacy SEC XBRL quarterly facts from fincept_brief_prep.py
    for sr in (sec_quarterly or []):
        qk = sr.get("qkey")
        if not qk or qk < "2018Q1":
            continue
        entry = q_rows.setdefault(qk, _blank(qk, sr.get("end") or ""))
        if sr.get("revenue") is not None:
            entry["rev_sec"] = _num(sr["revenue"])
        if sr.get("eps_diluted") is not None:
            entry["eps_sec"] = _num(sr["eps_diluted"])
        if not entry["period_end"] and sr.get("end"):
            entry["period_end"] = sr["end"]

    # 3. Full Q1 2018+ Standalone Quarterly History (SEC EDGAR XBRL YTD-unaccumulated + StockAnalysis)
    for hr in (quarterly_history or []):
        qk = hr.get("qkey")
        if not qk or qk < "2018Q1":
            continue
        entry = q_rows.setdefault(qk, _blank(qk, hr.get("end") or ""))
        if not entry["period_end"] and hr.get("end"):
            entry["period_end"] = hr["end"]
        src_s = str(hr.get("source") or "")
        is_sec = "[V]" in src_s or "SEC" in src_s
        entry["hist_source"] = src_s or entry["hist_source"]
        if hr.get("revenue") is not None:
            if is_sec or "[V]" in str(hr.get("rev_source") or ""):
                entry["rev_sec"] = _num(hr["revenue"])
            elif entry["rev_vendor"] is None:
                entry["rev_vendor"] = _num(hr["revenue"])
        if hr.get("eps_diluted") is not None:
            if is_sec:
                entry["eps_sec"] = _num(hr["eps_diluted"])
            elif entry["eps_vendor"] is None:
                entry["eps_vendor"] = _num(hr["eps_diluted"])
        if hr.get("net_income") is not None:
            if is_sec:
                entry["ni_sec"] = _num(hr["net_income"])
            elif entry["ni_vendor"] is None:
                entry["ni_vendor"] = _num(hr["net_income"])
        if hr.get("operating_cash_flow") is not None:
            if is_sec or "[V]" in str(hr.get("ocf_source") or ""):
                entry["ocf_sec"] = _num(hr["operating_cash_flow"])
            elif entry["ocf_vendor"] is None:
                entry["ocf_vendor"] = _num(hr["operating_cash_flow"])
        if hr.get("capex") is not None:
            if is_sec:
                entry["capex_sec"] = abs(_num(hr["capex"]))
            elif entry["capex_vendor"] is None:
                entry["capex_vendor"] = abs(_num(hr["capex"]))
        if hr.get("fcf") is not None:
            if is_sec and entry["capex_sec"] is not None:
                entry["fcf_sec"] = _num(hr["fcf"])
            elif entry["fcf_vendor"] is None:
                entry["fcf_vendor"] = _num(hr["fcf"])

    # Keep ALL quarters chronologically from 2018Q1 onward (no artificial 16-quarter cap!)
    ordered = [q_rows[k] for k in sorted(q_rows.keys()) if k >= "2018Q1"]
    if not ordered:
        return {"ok": False, "quarterly": [], "annual": [], "stats": {}}

    # Dual-Base Anchoring:
    #   Base A = 2018Q1 (1Q18 constant dollars — fixed historical anchor across all companies!)
    #   Base B = latest released quarter with BLS data (e.g., 2026Q3 or 2026Q4 constant dollars!)
    base_a_ppi_q = "2018Q1" if "2018Q1" in ppi_q else (sorted(ppi_q.keys())[0] if ppi_q else None)
    base_a_cpi_q = "2018Q1" if "2018Q1" in cpi_q else (sorted(cpi_q.keys())[0] if cpi_q else None)

    latest_ppi_q = next((r["qkey"] for r in reversed(ordered) if r["qkey"] in ppi_q), None)
    if not latest_ppi_q and ppi_q:
        latest_ppi_q = sorted(ppi_q.keys())[-1]
    latest_cpi_q = next((r["qkey"] for r in reversed(ordered) if r["qkey"] in cpi_q), None)
    if not latest_cpi_q and cpi_q:
        latest_cpi_q = sorted(cpi_q.keys())[-1]

    base_a_ppi = ppi_q.get(base_a_ppi_q) if base_a_ppi_q else None
    base_a_cpi = cpi_q.get(base_a_cpi_q) if base_a_cpi_q else None
    base_ppi = ppi_q.get(latest_ppi_q) if latest_ppi_q else None
    base_cpi = cpi_q.get(latest_cpi_q) if latest_cpi_q else None

    for r in ordered:
        rev = r["rev_sec"] if r["rev_sec"] is not None else r["rev_vendor"]
        eps = r["eps_sec"] if r["eps_sec"] is not None else r["eps_vendor"]
        ocf = r["ocf_sec"] if r["ocf_sec"] is not None else r["ocf_vendor"]
        capex = r["capex_sec"] if r["capex_sec"] is not None else r["capex_vendor"]
        fcf = r["fcf_sec"] if r["fcf_sec"] is not None else r["fcf_vendor"]
        if fcf is None and ocf is not None and capex is not None:
            fcf = ocf - abs(capex)
        ni = r["ni_sec"] if r["ni_sec"] is not None else r["ni_vendor"]

        r["rev_best"] = rev
        r["eps_best"] = eps
        r["ni_best"] = ni
        r["ocf_best"] = ocf
        r["capex_best"] = capex
        r["fcf_best"] = fcf

        r["rev_source"] = "SEC [V]" if r["rev_sec"] is not None else (r["hist_source"] or ("Fincept [F]" if r["rev_vendor"] is not None else "—"))
        r["eps_source"] = "SEC [V]" if r["eps_sec"] is not None else (r["hist_source"] or ("Fincept [F]" if r["eps_vendor"] is not None else "—"))
        r["ocf_source"] = "SEC [V]" if r["ocf_sec"] is not None else (r["hist_source"] or ("Fincept [F]" if r["ocf_vendor"] is not None else "—"))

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
        r["cpi_level"] = cv
        r["ppi_idx"] = (pv / base_ppi * 100.0) if (pv and base_ppi) else None
        r["cpi_idx"] = (cv / base_cpi * 100.0) if (cv and base_cpi) else None
        r["ppi_idx_2018q1"] = (pv / base_a_ppi * 100.0) if (pv and base_a_ppi) else None
        r["cpi_idx_2018q1"] = (cv / base_a_cpi * 100.0) if (cv and base_a_cpi) else None

        # Base B (Latest Quarter Release, e.g., 2026Q3 / 2026Q4 constant dollars)
        r["real_rev"] = (rev * (base_ppi / pv)) if (rev is not None and pv and base_ppi) else None
        r["real_ocf_ppi"] = (ocf * (base_ppi / pv)) if (ocf is not None and pv and base_ppi) else None
        r["real_ocf_cpi"] = (ocf * (base_cpi / cv)) if (ocf is not None and cv and base_cpi) else None
        r["real_fcf_ppi"] = (fcf * (base_ppi / pv)) if (fcf is not None and pv and base_ppi) else None
        r["real_fcf_cpi"] = (fcf * (base_cpi / cv)) if (fcf is not None and cv and base_cpi) else None
        r["real_eps_cpi"] = (eps * (base_cpi / cv)) if (eps is not None and cv and base_cpi) else None

        # Base A (1Q18 / 2018Q1 constant dollars)
        r["real_rev_2018q1"] = (rev * (base_a_ppi / pv)) if (rev is not None and pv and base_a_ppi) else None
        r["real_ocf_ppi_2018q1"] = (ocf * (base_a_ppi / pv)) if (ocf is not None and pv and base_a_ppi) else None
        r["real_ocf_cpi_2018q1"] = (ocf * (base_a_cpi / cv)) if (ocf is not None and cv and base_a_cpi) else None
        r["real_fcf_ppi_2018q1"] = (fcf * (base_a_ppi / pv)) if (fcf is not None and pv and base_a_ppi) else None
        r["real_fcf_cpi_2018q1"] = (fcf * (base_a_cpi / cv)) if (fcf is not None and cv and base_a_cpi) else None
        r["real_eps_cpi_2018q1"] = (eps * (base_a_cpi / cv)) if (eps is not None and cv and base_a_cpi) else None

        if subsector_key == "refining" and pv and ext_q.get(r["qkey"]):
            r["crack_proxy"] = pv / ext_q[r["qkey"]]
        else:
            r["crack_proxy"] = None
        r["is_2020_artifact"] = r["qkey"].startswith("2020")

    # Ordinal rankings for Revenue
    rev_valid = [r for r in ordered if r["rev_best"] is not None and r["real_rev"] is not None]
    for rank, r in enumerate(sorted(rev_valid, key=lambda x: x["rev_best"], reverse=True), 1):
        r["nom_rev_rank"] = rank
    for rank, r in enumerate(sorted(rev_valid, key=lambda x: x["real_rev"], reverse=True), 1):
        r["real_rev_rank"] = rank

    # Ordinal rankings for Operating Cash Flow (OCF)
    ocf_valid = [r for r in ordered if r["ocf_best"] is not None and r["real_ocf_ppi"] is not None]
    for rank, r in enumerate(sorted(ocf_valid, key=lambda x: x["ocf_best"], reverse=True), 1):
        r["nom_ocf_rank"] = rank
    for rank, r in enumerate(sorted(ocf_valid, key=lambda x: x["real_ocf_ppi"], reverse=True), 1):
        r["real_ocf_rank"] = rank

    n_ranked = len(rev_valid)
    n_ocf_ranked = len(ocf_valid)
    n_fcf_valid = sum(1 for r in ordered if r["fcf_best"] is not None and r["real_fcf_ppi"] is not None)

    stats: Dict[str, Any] = {
        "start_q": ordered[0]["qkey"],
        "end_q": ordered[-1]["qkey"],
        "n_quarters": len(ordered),
        "n_ranked": n_ranked,
        "n_ocf_ranked": n_ocf_ranked,
        "n_fcf_valid": n_fcf_valid,
        "base_a_ppi_q": base_a_ppi_q,
        "base_a_cpi_q": base_a_cpi_q,
        "base_a_ppi": base_a_ppi,
        "base_a_cpi": base_a_cpi,
        "base_ppi_q": latest_ppi_q,
        "base_cpi_q": latest_cpi_q,
        "base_b_ppi": base_ppi,
        "base_b_cpi": base_cpi,
    }
    if len(rev_valid) >= 4:
        nom_vs = [r["rev_best"] for r in rev_valid]
        real_vs = [r["real_rev"] for r in rev_valid]
        nom_mean, real_mean = statistics.mean(nom_vs), statistics.mean(real_vs)
        nom_sd = statistics.stdev(nom_vs)
        real_sd = statistics.stdev(real_vs)
        cv_nom = (nom_sd / abs(nom_mean)) if nom_mean else None
        cv_real = (real_sd / abs(real_mean)) if real_mean else None
        stats.update({
            "cv_nominal": cv_nom,
            "cv_real": cv_real,
            "cv_ratio": (cv_nom / cv_real) if (cv_nom and cv_real and cv_real > 0) else None,
            "nom_max_min": (max(nom_vs) / min(nom_vs)) if min(nom_vs) > 0 else None,
            "real_max_min": (max(real_vs) / min(real_vs)) if min(real_vs) > 0 else None,
        })
    if len(ocf_valid) >= 4:
        nom_ocf = [r["ocf_best"] for r in ocf_valid]
        real_ocf_p = [r["real_ocf_ppi"] for r in ocf_valid]
        real_ocf_c = [r["real_ocf_cpi"] for r in ocf_valid if r.get("real_ocf_cpi") is not None]
        m_no, m_rp = statistics.mean(nom_ocf), statistics.mean(real_ocf_p)
        sd_no, sd_rp = statistics.stdev(nom_ocf), statistics.stdev(real_ocf_p)
        cv_no = (sd_no / abs(m_no)) if m_no else None
        cv_rp = (sd_rp / abs(m_rp)) if m_rp else None
        stats.update({
            "ocf_cv_nominal": cv_no,
            "ocf_cv_real_ppi": cv_rp,
            "ocf_cv_ratio_ppi": (cv_no / cv_rp) if (cv_no and cv_rp and cv_rp > 0) else None,
            "ocf_mean_nominal": m_no,
            "ocf_mean_real_ppi": m_rp,
            "ocf_mean_real_cpi": statistics.mean(real_ocf_c) if real_ocf_c else None,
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
    # Anchor Annual Dual-Base to the EXACT SAME two quarterly adjustment dates: 2018Q1 (Base A) & latest_ppi_q (Base B)!
    b_a_ppi = base_a_ppi or ann_ppi.get("2018")
    b_a_cpi = base_a_cpi or ann_cpi.get("2018")
    b_b_ppi = base_ppi or (ann_ppi.get(latest_ann_yr) if latest_ann_yr else None)
    b_b_cpi = base_cpi or (ann_cpi.get(latest_ann_yr) if latest_ann_yr else None)
    for fy in fys[:6]:
        yr = fy["year"]
        pv, cv, ev = ann_ppi.get(yr), ann_cpi.get(yr), ann_ext.get(yr)
        ocf_y, fcf_y = fy.get("operating_cash_flow"), fy.get("fcf")
        ann_rows.append({
            "year": yr,
            "revenue": fy.get("revenue"),
            "eps_diluted": fy.get("eps_diluted"),
            "net_income": fy.get("net_income"),
            "ocf": ocf_y,
            "fcf": fcf_y,
            "ppi_avg": pv,
            "cpi_avg": cv,
            "real_rev_2018q1": (fy["revenue"] * (b_a_ppi / pv)) if (fy.get("revenue") is not None and pv and b_a_ppi) else None,
            "real_rev": (fy["revenue"] * (b_b_ppi / pv)) if (fy.get("revenue") is not None and pv and b_b_ppi) else None,
            "real_eps_cpi_2018q1": (fy["eps_diluted"] * (b_a_cpi / cv)) if (fy.get("eps_diluted") is not None and cv and b_a_cpi) else None,
            "real_eps_cpi": (fy["eps_diluted"] * (b_b_cpi / cv)) if (fy.get("eps_diluted") is not None and cv and b_b_cpi) else None,
            "real_ocf_ppi_2018q1": (ocf_y * (b_a_ppi / pv)) if (ocf_y is not None and pv and b_a_ppi) else None,
            "real_ocf_ppi": (ocf_y * (b_b_ppi / pv)) if (ocf_y is not None and pv and b_b_ppi) else None,
            "real_fcf_ppi_2018q1": (fcf_y * (b_a_ppi / pv)) if (fcf_y is not None and pv and b_a_ppi) else None,
            "real_fcf_ppi": (fcf_y * (b_b_ppi / pv)) if (fcf_y is not None and pv and b_b_ppi) else None,
            "crack_proxy": (pv / ev) if (subsector_key == "refining" and pv and ev) else None,
        })

    return {
        "ok": True,
        "quarterly": ordered,
        "annual": ann_rows,
        "base_a_q": base_a_ppi_q,
        "base_b_q": latest_ppi_q,
        "base_ann_year": latest_ann_yr,
        "stats": stats,
    }
