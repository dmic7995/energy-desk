# VERIFY_HISTORY_BACKFILL.md: handoff for an independent check

Branch `claude/history-backfill-finish`, based on `main` at `d1e0506`. Nothing was pushed to `main`.
Written 2026-12-10 from a cloud shell with SEC EDGAR access (data.sec.gov answered; FRED, SEDAR+, HKEX and ASX were not tried).
This replaces the earlier version of this file, which was written without a shell. That version said the `SEC_USER_AGENT`
change was done before it was; it is done now, in `923171f`.

## 1. Commits

| Commit | What |
|---|---|
| `923171f` | `SEC_HEADERS` read `SEC_USER_AGENT` from the environment in `quarterly_history_2018.py`, `sec_project_context.py` and `company_profile_enricher.py`. No contact string is left in `pipeline/` or `.github/`. |
| `e817146` | New scripts: `xbrl_gap_fill.py` (alternative us-gaap tags), `apa_instance_fill.py`, `pbt_text_fill.py` |
| `39eb1f9` | Data: XPRO, VAL, REX, KLXE, VTOL, APA, PBT |
| `4025283` | `xbrl_instance_fill.py` (dimensioned and company-extension facts read from each filing's own instance); MPLX EPS, PSX capex |
| `830ea2d` | VLO capex 2020–2021 (summed VIE members), NC capex 2021; `_review_VLO_capex.json` |
| `899fc0f` | 6-K label patterns plus 1 new test; a 12M figure printed without its unit line is rescaled by an exact 1,000x before the full-year check. The 2% tolerance is unchanged. |
| `b37e561` | Data: STNG, TK, TTE, DHT from 6-K exhibits |
| `3c7ecc0` | `build_workbooks_sec.py --keep-deflator` |
| `7d60696` | Data: PBT 2021Q4 onward OCF/FCF |
| `93cef1d` | 15 workbooks rebuilt |
| `f1da210` | Deal notes rechecked |

## 2. Coverage, before and after

`python pipeline/check_history_2018.py`: **21 of 62 complete before, 29 of 62 after** (APA, PSX and VLO remain complete after the corrections).
The newly complete tickers are APA, KLXE, MPLX, NC, PSX, TTE, VLO and VTOL.

| Ticker | Filled this pass | Method and source tag |
|---|---|---|
| APA | revenue 2021Q1–2026Q3 (23 quarters; 2021Q1–Q2 replaced company-facts zeros, logged under `corrections`) | `apa:RevenuesAndOther`, undimensioned, from APA Corp (CIK 1841666) filing instances; `SEC 10-Q XBRL instance [V]`/`[S]`; Q4 = 10-K year minus Q1–Q3 |
| PBT | 2018Q1–2021Q3 revenue/OCF/FCF; 2021Q4–2026Q3 OCF/FCF | 10-Q "Statements of Distributable Income": royalty income = revenue, distributable income = OCF = FCF; Q4 = 10-K year minus nine months |
| MPLX | EPS 2018Q1–2021Q1 (13 quarters) | diluted net income per common unit, `LimitedPartnersCommonUnitsMember`, from instances |
| XPRO | EPS 2018Q1–2020Q4 (11 quarters) | `EarningsPerShareBasicAndDiluted` 3M (company-facts) |
| VAL | EPS 2018Q1–2020Q3 plus capex 2021Q3 (13 cells) | alternative tags; 2021Q3 capex is a 5M minus 2M figure (successor period) |
| REX | EPS 2018Q1–2021Q4, capex 2018Q1 (18 cells) | `EarningsPerShareBasicAndDiluted` |
| KLXE | OCF and capex 2018Q1 | 12M minus 9M (January fiscal year) |
| VTOL | EPS 2020Q1 | `EarningsPerShareBasicAndDiluted` |
| PSX | capex/FCF 2018Q1–2021Q3 (15 quarters) | `psx:CapitalExpendituresAndInvestments`. This is the company's single line, and it **includes investments in affiliates**, so it is broader than PP&E-only capex. |
| VLO | capex/FCF 2020Q1–Q2, 2021Q1–Q3 | sum of the `ConsolidatedEntitiesAxis` members of PaymentsToAcquirePPE (excluding VIEs + DGD + other VIEs) |
| NC | capex/FCF 2021Q1–Q3 | `nacco:PaymentsToAcquirePropertyPlantAndEquipmentAndMineralRights` |
| STNG | OCF 12 quarters, FCF 4 | 6-K "Net cash inflow from operating activities" |
| TK | OCF/capex/FCF 14 quarters | 6-K |
| TTE | capex/FCF 15 quarters | 6-K "Intangible assets and property, plant and equipment additions" |
| DHT | revenue 2018Q1–2019Q1 (5 quarters) | 6-K "Shipping revenues"; FY2018 ties within 2% |

## 3. Samples to check (3 per ticker, spread across the filled range)

| Ticker | Quarter | Field | Value | Element / rows | How | Filing |
|---|---|---|---|---|---|---|
| APA | 2021Q1 | revenue | 2,092,000,000.00 | apa:RevenuesAndOther | reported 3M | https://www.sec.gov/Archives/edgar/data/1841666/000178403122000015/apa-20220331.htm |
| APA | 2022Q4 | revenue | 2,380,000,000.00 | apa:RevenuesAndOther | Q4-derived (10-K FY minus 10-Q Q1-Q3) | https://www.sec.gov/Archives/edgar/data/1841666/000204026625000007/apa-20241231.htm |
| APA | 2024Q3 | revenue | 2,540,000,000.00 | apa:RevenuesAndOther | reported 3M | https://www.sec.gov/Archives/edgar/data/1841666/000184166625000031/apa-20250930.htm |
| PBT | 2018Q1 | revenue | 9,719,305.00 | Royalty income; Distributable income (Statements of Distributable Income) | 10-Q three months | https://www.sec.gov/Archives/edgar/data/319654/000119312519140877/d732158d10q.htm |
| PBT | 2020Q3 | revenue | 1,358,890.00 | Royalty income; Distributable income (Statements of Distributable Income) | 10-Q three months | https://www.sec.gov/Archives/edgar/data/319654/000119312521329744/d238047d10q.htm |
| PBT | 2023Q1 | revenue | 5,220,709.00 | Royalty income; Distributable income (Statements of Distributable Income) | 10-Q three months | https://www.sec.gov/Archives/edgar/data/319654/000095017024056652/pbt_10-q_2024-03-31.htm |
| MPLX | 2018Q1 | eps_diluted | 0.61 | us-gaap:NetIncomeLossNetOfTaxPerOutstandingLimitedPartnershipUnitDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/1552000/000155200020000007/mplx-20191231x10k.htm |
| MPLX | 2019Q1 | eps_diluted | 0.61 | us-gaap:NetIncomeLossNetOfTaxPerOutstandingLimitedPartnershipUnitDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/1552000/000155200021000017/mplx-20201231.htm |
| MPLX | 2020Q1 | eps_diluted | -2.60 | us-gaap:NetIncomeLossNetOfTaxPerOutstandingLimitedPartnershipUnitDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/1552000/000155200021000026/mplx-20210331.htm |
| XPRO | 2018Q1 | eps_diluted | -0.19 | EarningsPerShareBasicAndDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/1575828/000157582820000007/ (accession 0001575828-20-000007, 10-K) |
| XPRO | 2019Q1 | eps_diluted | -0.13 | EarningsPerShareBasicAndDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/1575828/000157582821000009/ (accession 0001575828-21-000009, 10-K) |
| XPRO | 2019Q4 | eps_diluted | -0.75 | EarningsPerShareBasicAndDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/1575828/000157582821000009/ (accession 0001575828-21-000009, 10-K) |
| VAL | 2018Q1 | eps_diluted | -1.29 | EarningsPerShareBasicAndDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/314808/000031480820000015/ (accession 0000314808-20-000015, 10-K) |
| VAL | 2018Q4 | eps_diluted | -1.88 | EarningsPerShareBasicAndDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/314808/000031480820000015/ (accession 0000314808-20-000015, 10-K) |
| VAL | 2019Q3 | eps_diluted | -1.00 | EarningsPerShareBasicAndDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/314808/000031480820000015/ (accession 0000314808-20-000015, 10-K) |
| REX | 2018Q1 | eps_diluted | 2,890.00 | EarningsPerShareBasicAndDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/930413/000093041319001085/ (accession 0000930413-19-001085, 10-K) |
| REX | 2019Q2 | eps_diluted | 0.45 | EarningsPerShareBasicAndDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/930413/000093041321000765/ (accession 0000930413-21-000765, 10-K) |
| REX | 2020Q3 | eps_diluted | -0.28 | EarningsPerShareBasicAndDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/930413/000093041321001588/ (accession 0000930413-21-001588, 10-Q) |
| PSX | 2018Q1 | capex | 328,000,000.00 | psx:CapitalExpendituresAndInvestments | reported 3M | https://www.sec.gov/Archives/edgar/data/1534701/000153470119000072/psx-2019331_10q.htm |
| PSX | 2019Q2 | capex | 631,000,000.00 | psx:CapitalExpendituresAndInvestments | 6M minus 3M | https://www.sec.gov/Archives/edgar/data/1534701/000153470120000120/psx-20200630.htm |
| PSX | 2020Q3 | capex | 552,000,000.00 | psx:CapitalExpendituresAndInvestments | 9M minus 6M | https://www.sec.gov/Archives/edgar/data/1534701/000153470121000209/psx-20210930.htm |
| VLO | 2020Q1 | capex | 435,000,000.00 | us-gaap:PaymentsToAcquirePropertyPlantAndEquipment | reported 3M | https://www.sec.gov/Archives/edgar/data/1035002/000103500221000068/vlo-20210331.htm |
| VLO | 2020Q2 | capex | 440,000,000.00 | us-gaap:PaymentsToAcquirePropertyPlantAndEquipment | 6M minus 3M | https://www.sec.gov/Archives/edgar/data/1035002/000103500221000102/vlo-20210630.htm |
| VLO | 2021Q1 | capex | 339,000,000.00 | us-gaap:PaymentsToAcquirePropertyPlantAndEquipment | reported 3M | https://www.sec.gov/Archives/edgar/data/1035002/000103500222000024/vlo-20220331.htm |
| NC | 2021Q1 | capex | 4,876,000.00 | nacco:PaymentsToAcquirePropertyPlantAndEquipmentAndMineralRights | reported 3M | https://www.sec.gov/Archives/edgar/data/789933/000078993322000035/nacco-20220331.htm |
| NC | 2021Q2 | capex | 11,251,000.00 | nacco:PaymentsToAcquirePropertyPlantAndEquipmentAndMineralRights | reported 3M | https://www.sec.gov/Archives/edgar/data/789933/000078993322000050/nacco-20220630.htm |
| NC | 2021Q3 | capex | 19,407,000.00 | nacco:PaymentsToAcquirePropertyPlantAndEquipmentAndMineralRights | reported 3M | https://www.sec.gov/Archives/edgar/data/789933/000078993322000063/nacco-20220930.htm |
| KLXE | 2018Q1 | operating_cash_flow | 3,800,000.00 | NetCashProvidedByUsedInOperatingActivities | 12M minus 9M | https://www.sec.gov/Archives/edgar/data/1558370/000155837020003078/ (accession 0001558370-20-003078, 10-K) |
| VTOL | 2020Q1 | eps_diluted | -0.35 | EarningsPerShareBasicAndDiluted | reported 3M | https://www.sec.gov/Archives/edgar/data/1525221/000152522120000051/ (accession 0001525221-20-000051, 10-Q) |
| STNG | 2018Q1 | operating_cash_flow | 34,849,000.00 | 6-K EX-99 table (SEC 6-K [V]) | reported 3M | https://www.sec.gov/Archives/edgar/data/1483934/000148393419000024/q12019earnings-exhibit991.htm |
| STNG | 2019Q1 | operating_cash_flow | 74,567,000.00 | 6-K EX-99 table (SEC 6-K [V]) | reported 3M | https://www.sec.gov/Archives/edgar/data/1483934/000148393420000027/stng2020-03x31xexhibit991r.htm |
| STNG | 2020Q1 | operating_cash_flow | 44,102,000.00 | 6-K EX-99 table (SEC 6-K [V]) | reported 3M | https://www.sec.gov/Archives/edgar/data/1483934/000148393420000027/stng2020-03x31xexhibit991r.htm |
| TK | 2018Q1 | operating_cash_flow | 33,110,000.00 | 6-K EX-99 table (SEC 6-K [V]) | reported 3M | https://www.sec.gov/Archives/edgar/data/911971/000162828019007448/tkc6-kq1x19doc.htm |
| TK | 2020Q1 | operating_cash_flow | 438,959,000.00 | 6-K EX-99 table (SEC 6-K [V]) | reported 3M | https://www.sec.gov/Archives/edgar/data/911971/000162828021010856/tk6-kq1x21doc.htm |
| TK | 2022Q1 | operating_cash_flow | -15,266,000.00 | 6-K EX-99 table (SEC 6-K [V]) | reported 3M | https://www.sec.gov/Archives/edgar/data/911971/000162828023017809/tk6-kq1x23doc.htm |
| TTE | 2018Q1 | capex | 5,665,000,000.00 | 6-K EX-99 table (SEC 6-K [V]) | reported 3M | https://www.sec.gov/Archives/edgar/data/879764/000163462119000031/ex991.htm |
| TTE | 2019Q2 | capex | 2,881,000,000.00 | 6-K EX-99 table (SEC 6-K [V]) | reported 3M | https://www.sec.gov/Archives/edgar/data/879764/000119312520203832/d905957dex991.htm |
| TTE | 2020Q3 | capex | 2,157,000,000.00 | 6-K EX-99 table (SEC 6-K [V]) | reported 3M | https://www.sec.gov/Archives/edgar/data/879764/000110465921130830/tm2130848d1_ex99-1.htm |
| DHT | 2018Q1 | revenue | 79,911,000.00 | 6-K EX-99 table (SEC 6-K [V]) | reported 3M | https://www.sec.gov/Archives/edgar/data/1331284/000095015719000583/ex99-1.htm |
| DHT | 2020Q1 | revenue | 21,162,000.00 | 6-K EX-99 table (SEC 6-K [S]) | reported 3M | https://www.sec.gov/Archives/edgar/data/1331284/000095015721000491/ex99-1.htm |
| DHT | 2023Q1 | revenue | 132,568.00 | 6-K EX-99 table (SEC 6-K [V]) | reported 3M | https://www.sec.gov/Archives/edgar/data/1331284/000095015724000760/ex99-1.htm |

## 4. Review items: resolved 2026-12-10 at Daniel's request

Every replaced value is kept with its old figure under `corrections` in the ticker's JSON.

- **DHT revenue.** All quarters were re-read by `pipeline/dht_revenue_fill.py` from the "USD in thousands" reconciliation table of each 6-K release (row: Shipping revenues).
  - 24 quarters were corrected. The old series mixed that table with the "USD mill." highlights table (for example, 2022Q1 76,400 is now $76.4M).
  - Most quarters appear in up to five releases; the figure most of them print is used.
  - Every year ties to the release's full-year column within 2%.
- **VLO capex.** The 8 values were replaced from the filing instances: the sum of the `ConsolidatedEntitiesAxis` members (excluding VIEs + DGD + other VIEs). For example, 2019Q1 went from $1M to $463M. FCF was recomputed. Each year 2018–2022 now ties to the 10-K.
- **PSX capex.** No change was possible or needed.
  - PSX reports one line, *Capital expenditures and investments*, in every filing, and gives no PP&E-only figure.
  - All 35 stored quarters equal that line, and 2018–2022 tie to the 10-K.
  - The basis is recorded in `capex_basis_note` in `PSX.json`.
- **APA revenue.** One definition throughout: the REVENUES AND OTHER total of the income statement.
  - 2018Q1–2020Q4 now come from Apache Corporation's own 10-Qs (Q4 = 10-K year minus Q1–Q3): `apa_instance_fill.py --apache-era`.
  - 2021Q1 on come from APA Corporation (`apa:RevenuesAndOther`).
  - For example, 2018Q1 changed from 1,700M (contract revenue) to 1,742M.
- **NC deflator. Done 2026-12-11.** NC is confirmed on coal: `PCU21212121` (BLS `PCU2121--2121--`, coal mining).
  - Both coal series (`PCU2121--2121--` and commodity `WPU051`) were fetched with the registered BLS key in GitHub Actions, 2017-01 to 2026-10, 118 months each.
  - `pipeline/add_bls_series.py` added only those two entries to `macro_deflators.json`. No other series was refetched.
  - The NC workbook was rebuilt (bot commit `59d2f1c`). The other deflator files and `_review.md` were md5-checked as unchanged.
  - The fitter flags weak price pass-through, which fits NACCO's fee-based mining contracts: read NC's real series alongside the CPI basis.
  - The one-shot workflow was removed after it ran.
- **Still open.** EC has 2 values smaller than 1/200 of its median in `data/briefs/sec6k/_review_scale.json`. TK's rejected years are listed in `rejected_by_fy_check`.

## 5. Deflators

- `build_workbooks_sec.py --keep-deflator` reused the recorded choice in `data/briefs/deflators/<TK>.json` without refitting. Where no file exists (PBT, REX, VTOL, XPRO, PSX, VLO), it used the classic subsector path that built the existing workbook.
- `md5sum` of every `data/briefs/deflators/*.json` and of `_review.md` is identical before and after the run. The confirmed choices (FRO → PCU483111483111; HOS/NESR → PCU213112213112) were not touched.
- **To check:** NC (a coal miner) carries the recorded generic `WPU0561` (crude petroleum). Under the own-output-price rule, a coal series looks like the right one. It was left for Daniel to decide.

## 6. Corporate actions (`verified_notes.json`; every deal now has `checked_on: 2026-12-10`)

| Ticker | Role | Counterparty | Status on 2026-12-10 |
|---|---|---|---|
| RRC / EQT | target / acquirer | EQT / Range | Announced 2026-10-26, all-stock 0.987; close expected Q1 2027. EQT Rule 425 filings continue (latest 2026-12-07). |
| VAL | target | Transocean | Completed 2026-12-01; 25-NSE filed 2026-12-01 |
| EROK | target | Texas Pacific Land | Announced 2026-11-23, 0.0831 New TPL shares; close expected 1H 2027 |
| TBN | acquirer | Falcon Oil & Gas | Completed 2026-05-28 |
| XPRO | acquirer | Enhanced Drilling | **Completed 2026-07-23** (about NOK 2B cash). Releases name the issuer Expro Ltd, so the Cayman redomicile appears complete; its date was not checked. |
| KLXE | acquirer (Wolfpack assets, 2026-06-02) | — | $125M backstopped rights offering closed 2026-09-30; rights plan adopted 2026-09-23. The 25-NSE of 2026-09-24 most likely removes the KLXER rights, not the common stock. |

A partial run of `corporate_actions.py` rewrites `data/briefs/corp_actions/README.md` with only the tickers given. That rewrite was reverted; run the script with no arguments to refresh the README.

## 7. Open gaps (33 tickers; full list from `check_history_2018.py`)

- **Not fixable from SEC text in this pass:**
  - BDCO FCF 2023Q1–Q2 and 2024Q1–Q2: no capex element found.
  - INVX FCF in 4 quarters; its workbook also lacks OCF for 2026Q1–Q3.
  - CRC 2020Q4 and VAL 2021Q2: fresh-start quarters split into predecessor and successor periods.
  - REX EPS 2022Q1–2023Q1: no 3-month EPS fact.
  - VAL EPS 2020Q4.
  - XPRO workbook OCF/FCF 2026Q1.
  - DHT and TK: the rejected years above.
  - PBT: EPS (a trust has distributable income per unit, not EPS) and 2025Q4. The classic workbook computes FCF as OCF minus capex and the trust has no capex line, so the PBT workbook still shows FCF gaps.
- **NESR:** 2022Q1–2023Q1. NESR's 2022 quarterly results were delayed and restated; no usable 6-K tables were found.
- **TGS (Transportadora de Gas del Sur):** its 6-K exhibits are images (198 .jpg files in 12 recent 6-Ks), so the text parser cannot read them. Needs OCR or the company's PDFs.
- **Mac-required (L4):**
  - TSX/SEDAR+ tickers: GEI:CA, RGSI:CA, SGY:CA, SOIL:CA, TVK:CA, AETUF, ALVOF, JRNGF, TWMIF and VLERF.
  - PCCYF: HKEX.
  - TBN: earlier numbers on the ASX.
  - Any local Mac files.
- **Pre-existing:** `test_contracts.py::test_ready_flags_match_schema` fails with "[2, 3, 4] is too long". It failed before this branch. All other tests pass (6 passed).

## 8. For the checker (report only; do not fix)

1. `export SEC_USER_AGENT="<name> <contact>"` (never commit it), then `pip install -r requirements.txt`.
2. `python -m pytest -q pipeline/tests/` should give 6 passed and 1 known failure.
3. `python pipeline/check_history_2018.py` should give "29 complete, 33 with gaps".
4. For every row in section 3, open the URL and confirm the value, the period length and the row or element. Check scale and currency too.
5. Confirm that the `md5sum` of `data/briefs/deflators/_review.md` matches `main`.
6. Look at the review files in section 4 and record a decision for each. Nothing in them has been applied.

## 9. Unusual quarters: scan, corrections and brief notes (2026-12-11, at Daniel's request)

- **Scan.** `pipeline/anomaly_scan.py` checks revenue and diluted EPS, nominal and deflated, against each quarter's
  neighbours (median of up to 4 before and 4 after).
  - Revenue is flagged when it is at or below zero, or more than 3x / less than 1/3 of that median.
  - EPS is flagged when it is more than 6 robust deviations from the median and more than $1, or above $100 a share.
  - Output: `data/briefs/anomalies/_scan.json`.
- **Corrections.** `pipeline/anomaly_fix.py` re-reads every corrected value from the filing; old values are kept under `corrections`.
  - VAL revenue: 13 quarters.
  - MPLX 2021Q4, DINO 2024Q4 (the 10-K tags the full year with a Q4 context), and TTI 2018Q1–Q2 and 2019Q4.
  - NESR 2018Q3–Q4 and TTE 2026Q2–Q3: 6-K tables were scaled twice.
  - EC 2025Q4 and 2026Q1.
  - TK 2019Q4, 2020Q4 and 2021Q4 (from the Q4 6-K releases).
  - REX EPS 2018Q1–2019Q1: the XBRL values were 1,000x too large.
  - EROK 2025Q4: predecessor year from the 424B4 minus nine months from the 10-Q.
  - WHK 2025Q1 set to null: no standalone Q1 is filed, and the filer's 6M figure is below its Q2.
  - PBT EPS set to null. The ticker passed to PBT Land and Minerals (CIK 2142855) on 2026-12-02, and the trust reports no EPS.
  - TGS currency label: USD changed to ARS.
- **Explanations.** `pipeline/anomaly_explain.py` writes `data/briefs/anomalies/<TK>.json` for 31 tickers: 137 notes.
  - 70 corrected, 58 explained, and 9 that match the filing (COVID-era revenue drops with WTI context, and a few borderline flags on the adjusted series only).
  - EPS drivers are taken from same-quarter XBRL impairment, gain and reorganization items.
  - The hand notes (PBT, VTOL, TK, HMH, TGS, EC, CNX, VLO, AMPY, NC, ANNA) each cite the filing they come from.
- **Briefs.** `render_mensura_brief.py` adds "Unusual Quarters — Why Revenue or EPS Breaks Its Trend" to Section IV and
  `anomaly_notes` to each summary JSON. The partB prompt tells the writing model to use them.
  - 20 briefs were re-rendered: AMPY, ANNA, BDCO, CLB, CNX, CRC, EOG, EROK, HMH, PBT, REX, RRC, TGS, TK, TTI, VLO, VTOL, WHK, XOM and XPRO.
  - 11 tickers with notes have no brief yet (APA, DHT, DINO, EC, KLXE, LBRT, MPLX, NC, NESR, TTE and VAL); their notes appear when their briefs are first rendered.
- **Not corrected, explained instead.**
  - VTOL 2019Q4–2020Q1 are Era-only, against Old Bristow for 2019Q2–Q3. No single filing gives Old Bristow quarters on one basis, because of its fresh-start split.
  - HMH 2025Q1 and 2026Q1 EPS are on 200 pre-IPO shares.
- **Checks.**
  - 12 workbooks were rebuilt with `--keep-deflator`; the deflator files and `_review.md` are unchanged.
  - Tests: 7 passed.
  - Coverage: 29 of 62 complete.
