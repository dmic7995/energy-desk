---
name: brief-reconciliation
description: "Choose and test PPI/CPI deflators (industry match, circularity) and build the PPI reconciliation workbook before a brief cites real figures. Not for prose drafting or market-data fetches."
---

# Brief reconciliation (nominal vs inflation-adjusted)

Turns `quarterly_history` and `deflators` into the reconciliation a brief may cite: the deflator choice, the Q1 2018+ workbook, and the checks that make the "real" figures honest. Output: `reconciliation` (the workbook plus `data/briefs/runs/<run>/recon_gate.json`).

## Steps
1. **Pick the deflator:** `pipeline/deflator_fit.py <TK>` writes `data/briefs/deflators/<TK>.json`.
2. **Build the workbook:** `pipeline/build_workbooks_sec.py <TK> --keep-deflator` writes `data/workbooks/xlsx/<TK>_PPI_Reconciliation.xlsx`. The adjusted series are live formulas on `RAW_Financials` and `PPI_Quarterly`.
3. **Gate:** `pipeline/brief_gates.py recon --tickers <TK>`. It must pass before drafting.

## Rules (from the methodology notes)
- **Industry match:** the deflator is the company's own industry output price. It is never its customers' commodity and never an input cost: an oilfield-services firm is never deflated by crude. Candidates come only from the output-price pool for the company's SIC code and segments (`deflator_fit.SEG`/`SIC_POOL`).
- **Confirmed choices are fixed:** FRO → `PCU483111483111`; HLX, HOS and NESR → `PCU213112213112`.
- **EPS is deflated by CPI (`CPIAUCSL`) only.** An industry PPI deflates revenue and cash flow, never EPS.
- **Composite weights** are non-negative and sum to 1. A fitted composite is used only with at least 12 quarters and a clear gain over the generic index (`deflator_fit.py` rules).
- **Circularity:** a deflator chosen by fit to the company's own revenue can absorb the company's own prices.
  - R² ≥ 0.95 means deflated revenue is almost pure volume. The draft must say so; the gate carries this to the draft stage as a must-disclose item.
  - A fitted composite is checked out of sample. Weights fitted on the earlier two thirds of the quarters must still explain the last third, or the generic index is used.
  - A pass-through beta far above 1 is operating leverage, not real growth; say so.
- **Currency:** USD indices on non-USD reporting mix in FX moves; flag and say so.
- **History floor:** every quarter from Q1 2018 (or the earliest public quarter) is present, nominal and adjusted.

## Cite in the brief
Name the series and why it matches what the company sells; give the pre-application cash-flow check; point to the workbook for the full schedules.
