# Runbook: Q1 2018 history backfill, corporate actions and workbooks

Rule: CONTRACTS.md §E.1 — revenue, EPS, OCF and FCF, nominal and adjusted, from 2018Q1
or the evidenced earliest public quarter. Run from the repo root with `SEC_USER_AGENT` set.

| Step | Command | What it does |
|---|---|---|
| 1 | `python pipeline/quarterly_history_2018.py --tickers ...` | SEC XBRL quarterly history (10-Q/10-K filers), CIK chains for renamed registrants |
| 2 | `python pipeline/sec_6k_quarterly.py --auto` | Foreign filers: reads every 6-K earnings release since 2017, fills only missing fields. `[V]` = two filings agree, `[S]` = one filing |
| 3 | `python pipeline/prospectus_finder.py` | Recent listings: offering document, earliest public quarter with evidence, thesis excerpts and investor decks → `research/tickers/<TK>/thesis_sources.md` |
| 4 | `python pipeline/corporate_actions.py` | Mergers, acquisitions, renames, delistings from SEC filings + desk news → `data/briefs/corp_actions/` |
| 5 | `python pipeline/build_workbooks_sec.py` | Picks the deflator (`deflator_fit.py`) and builds every reconciliation workbook |
| 6 | `python pipeline/check_history_2018.py --json data/briefs/quarterly/_coverage_2018.json` | The gate: lists every remaining gap |

## Parallel runs
SEC allows 10 requests/second. One process runs at ~7.5/s. When running several jobs at
once, set `SEC_MIN_GAP` (seconds between requests per process) so the total stays under 10,
e.g. `SEC_MIN_GAP=0.45` for five jobs. Downloads are cached in `work/sec_cache/` (gitignored).

## Deflator choice (deflator_fit.py)
- Candidates are only the company's own industry **output-price** indices (by SIC code and
  business keywords). Never a customer's commodity or an input-cost index.
- Confirmed choices are fixed: FRO → PCU483111483111; HLX/HOS, NESR → PCU213112213112.
- A custom composite (non-negative weights fitted to the company's revenue changes) is used
  only if it beats the generic industry index by ≥ 0.10 R² with ≥ 12 year-on-year quarters;
  a near-tie usually means collinear indices, not a truer product mix.
- Flags: R² ≥ 0.95 (deflated revenue ≈ pure volume), R² < 0.10 (fee-based; read with CPI),
  |beta| > 2.5 (revenue swings far more than price).
- EPS is deflated by CPI only.

## Not automatable here
- TSX-only issuers (AETUF, ALVOF, TVK:CA, GEI:CA, SGY:CA, SOIL:CA, RGSI:CA, JRNGF, TWMIF,
  VLERF before their SEC history): SEDAR+ needs a browser run on the Mac.
- Royalty trusts (PBT): no standard revenue/OCF tags; read royalty and distributable income from the 10-Q text.
- Companies that tag total revenue only with a custom element (APA after 2021): read each 10-Q's XBRL instance.
- Deal status changes daily: recheck `data/briefs/corp_actions/verified_notes.json` before writing.
