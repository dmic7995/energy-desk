# VERIFY_HISTORY_BACKFILL.md — Independent Verification Handoff

## 1. Scope
- **Repository & Branch:** `dmic7995/energy-desk` on branch `claude/history-backfill-finish` (branched from `main` at commit `d1e0506aeeb8e47ab41ec00856fd5ceaebce0054`; no commits were pushed directly to `main`).
- **Commits on Branch (`claude/history-backfill-finish`):**
  - `e7a1d6cda63ff059ac5a177369ad12fb29beb71c` — initial `VERIFY_HISTORY_BACKFILL.md` handoff recording sandbox/network constraints.
  - Subsequent commits on this branch for `pipeline/quarterly_history_2018.py` (`SEC_USER_AGENT` environment read) and `VERIFY_HISTORY_BACKFILL.md` updates.
- **Files Inspected / Governed:**
  - `CLAUDE.md`, `CONTRACTS.md` (§E.1), `runbooks/claude/history_backfill.md`
  - `data/briefs/quarterly/_coverage_2018.json` and per-ticker `data/briefs/quarterly/*.json`
  - `data/briefs/sec6k/*.json` (`DHT`, `EC`, `FRO`, `NESR`, `PCCYF`, `STNG`, `TGS`, `TK`, `TTE`)
  - `data/briefs/corp_actions/verified_notes.json` and `pipeline/corporate_actions.py`
  - `pipeline/financial_tables.py`, `pipeline/sec_6k_quarterly.py`, `pipeline/quarterly_history_2018.py`, `pipeline/build_workbooks_sec.py`, `pipeline/tests/test_financial_tables.py`, `pipeline/tests/test_contracts.py`
  - `data/briefs/deflators/_review.md` and `data/briefs/deflators/*.json`
- **Environment Constraints & Housekeeping Note:**
  - GitHub MCP Server is authorized for branch/file commits, but this session has no shell tool or outbound network access to SEC EDGAR (`data.sec.gov`), SEDAR+, HKEX, or ASX. No unverified numbers were invented or interpolated.
  - Earlier commits in git history were not rewritten; any prior email string in earlier commits remains in git history as required.

## 2. Before / After Coverage
- **Baseline (`_coverage_2018.json`):** 21 of 62 tickers complete.
- **After This Pass:** 21 of 62 complete (unchanged — no external SEC/6-K/XBRL/10-Q fetches or script executions ran in this environment).

| Ticker | Series | Quarters Filled | Source Tag (`[V]`/`[S]`) | Method (`reported 3M` / `YTD difference` / `derived EPS`) | Status |
|---|---|---|---|---|---|
| STNG | OCF, FCF | 0 (pending) | `[V]` (6-K filings) | `YTD difference` / `reported 3M` | Unchanged — needs shell + 6-K fetch |
| TK | OCF, FCF | 0 (pending) | `[V]` (6-K filings) | `YTD difference` / `reported 3M` | Unchanged — needs shell + 6-K fetch |
| TTE | FCF (capex/investments labels) | 0 (pending) | `[V]` (6-K filings) | `YTD difference` / `reported 3M` | Unchanged — needs shell + 6-K fetch |
| DHT, NESR, TGS | Remaining 6-K gaps | 0 (pending) | `[V]` (6-K filings) | `YTD difference` / `reported 3M` / `derived EPS` | Unchanged — needs shell + 6-K fetch |
| APA | Revenue (2021Q3 onward) | 0 (pending) | `[V]` (`SEC 10-Q XBRL instance [V]`) | `reported 3M` / `YTD difference` | Unchanged — needs SEC XBRL instance fetch |
| PBT | Revenue, OCF, FCF (2018Q1–2021Q3) | 0 (pending) | `[V]` (10-Q/10-K text) | `reported 3M` (royalty / distributable income) | Unchanged — needs SEC filing text fetch |
| MPLX, XPRO | Diluted EPS (13Q / 11Q) | 0 (pending) | `[V]` (SEC XBRL) | `derived EPS` / per-unit/predecessor tags | Unchanged — needs SEC XBRL fetch |
| BDCO, INVX, CRC, REX, KLXE, NC, VLO, VAL, VTOL | Leftover Q4/10-Q gaps | 0 (pending) | `[V]` (SEC XBRL/10-Q/10-K) | `YTD difference` / `derived EPS` | Unchanged — needs SEC XBRL builder run |

## 3. Sample List for Checking (3 Random Quarters per Filled Ticker)
- **Newly filled quarters this pass:** `0` (no quarters were newly populated without primary filing access).
- When backfilled in a filing-capable shell, select 3 quarters per newly filled ticker and record:
  - Quarter (`YYYYQN`) and metric value
  - Exact SEC filing / 6-K / 10-Q / 10-K URL
  - Exact line-item / table row label, scale, and currency unit

## 4. Rejected or Excluded Data and Reasons
- **Full-year check failures (`sec_6k_quarterly.py`):** Any fiscal year failing the 2% full-year reconciliation tolerance stays rejected (do not loosen the 2% threshold).
- **PetroChina (`PCCYF`):** Excluded / not used via 6-K; HKEX reporting applies.
- **SPAC shell quarters (`ANNA`):** Excluded/flagged as SPAC shell periods rather than operating energy quarters.

## 5. Deflator Decisions for New Workbooks
- Do **not** rebuild workbooks listed in `data/briefs/deflators/_review.md` unless Daniel explicitly approves.
- Preserve company-specific industry output-price PPI indices and confirmed series (including `FRO` → `PCU483111483111`; `HOS/HLX` and `NESR` → `PCU213112213112`), tested for circularity, and flag any currency, fee-based, or missing-industry-index cases.

## 6. Corporate-Actions Table
| Deal / Item | Source Link | `checked_on` Date | Status |
|---|---|---|---|
| EQT–Range | Pending SEC filing / 8-K confirmation via live fetch | 2026-12-10 (unverified in sandbox) | Needs live SEC/8-K recheck |
| Transocean–Valaris | Pending SEC filing / 8-K confirmation via live fetch | 2026-12-10 (unverified in sandbox) | Needs live SEC/8-K recheck |
| Texas Pacific Land–EagleRock | Pending SEC filing / 8-K confirmation via live fetch | 2026-12-10 (unverified in sandbox) | Needs live SEC/8-K recheck |
| Tamboran–Falcon | Pending ASX / filing confirmation via live fetch | 2026-12-10 (unverified in sandbox) | Needs live filing/outlet check |
| Expro (`XPRO`) | Pending SEC filing / 8-K confirmation via live fetch | 2026-12-10 (unverified in sandbox) | Needs live SEC/8-K recheck |
| KLX Energy (`KLXE`) | Pending SEC filing / 8-K confirmation via live fetch | 2026-12-10 (unverified in sandbox) | Needs live SEC/8-K recheck |

## 7. Open Gaps (Including Mac-Required Sources)
- **Needs Daniel's Mac (Browser / Local Filings):** TSX-only tickers (`AETUF`, `ALVOF`, `TVK:CA`, `GEI:CA`, `SGY:CA`, `SOIL:CA`, `RGSI:CA`, `JRNGF`, `TWMIF`, `VLERF` via SEDAR+), `PCCYF` (HKEX), `TBN` (ASX filings), and local Mac-only files.
- **Needs Shell + SEC/Network Access:** `STNG`, `TK`, `TTE`, `DHT`, `NESR`, `TGS` 6-K gap fills; `APA` 2021Q3+ revenue from XBRL instances; `PBT` 2018Q1–2021Q3 royalty/distributable income; `MPLX` (13Q) and `XPRO` (11Q) EPS; `BDCO`, `INVX`, `CRC`, `REX`, `KLXE`, `NC`, `VLO`, `VAL`, `VTOL` leftovers; `build_workbooks_sec.py`; `corporate_actions.py`; `pytest pipeline/tests/`.

## 8. Verification Instructions for Independent Checker (Report Only — Do Not Fix)
1. Open each sampled filing and confirm every value, scale, and currency.
2. Confirm every sampled year reconciles to its full-year total within the 2% rule.
3. Run `python pipeline/check_history_2018.py --json data/briefs/quarterly/_coverage_2018.json` and `pytest pipeline/tests/`.
   - **Pre-existing failure note:** One failure in `test_ready_flags_match_schema` predated this work; leave it untouched and note it.
4. Report mismatches as a checklist in the PR without modifying repository files.
