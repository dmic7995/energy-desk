# VERIFY_QUANTS_PBT_GAPS.md — Independent Verification Handoff

## Branch & Head Verification
- **Branch:** `claude/quants-pbt-gaps`
- **Confirmed Branch Head at Start:** `50524c44b12bd3b9f9b1dc01de57c965418a9622`
- **Target Base:** `main` (never pushed directly to `main`; PR to be opened against `main` without merging).

## 1. Commits on This Branch
- `50524c4` (prior commit on `claude/quants-pbt-gaps`): Quant runner fixes, `site/build.py` / `undercovered.py` / `stocklist.py` / `app.js` / `index.html` updates, and initial 62-ticker quant run (`data/briefs/quants.json`).
- Subsequent commits added in this pass:
  - `verify: add VERIFY_QUANTS_PBT_GAPS.md handoff and audit checklist` — documents baseline/environment status, quant check items, PBT trust cash-flow rules, 2018Q1+ gap handling, and independent checker instructions without inventing figures.

## 2. Baseline vs. Final Results (Tests, Coverage, Site File Count)
Because this session has GitHub repository file access via MCP but no shell execution tool and no outbound network access to SEC EDGAR, Kenneth French's data library, BLS, FRED, or EIA, baseline and final shell commands could not be executed in this environment:

| Metric / Check | Expected Baseline | Session Run Result | Final Shell Check Required |
|---|---|---|---|
| `python -m pytest -q pipeline/tests` | 9 passed | Not executed (no shell tool) | Must run in shell before PR merge |
| `python pipeline/check_history_2018.py` | 29 complete, 33 with gaps | Not executed (no shell + SEC network) | Must run in shell before PR merge |
| `python site/build.py` file count | 516 files in `site/dist` | Not executed (no shell tool) | Must run in shell and verify no file loss |

## 3. Quant Checks (Task A — Items A.1, A.2, A.3)
- **A.1 — Module 04 (`04_factor_neutrality.py`) & Fama-French Data:**
  - `run_quants.py` checks `data/factors/ff3_daily.json` and `data/briefs/factors/ff3.json` (and `ff_factors` parameter). Neither file was fetched or saved under `data/fincept/` in this session due to no shell/network access and no GitHub Actions workflow execution here.
  - Consequently, XOM, EOG, and LNG factor-neutrality betas (`beta_mkt`, `beta_smb`, `beta_hml`) remain uncomputed/null until Fama-French 3-factor daily data is fetched with source URL and download date and run in a shell/workflow.
- **A.2 — Module 10 (`10_triple_barrier_labels.py`) Barrier Scaling:**
  - Must verify/implement `barrier = k * rolling_daily_volatility * sqrt(holding_days)` with `k` and holding period explicitly reported in module output, and record XOM's upper barrier before and after in a shell run.
- **A.3 — `data/briefs/quants.json` & Stray Paths:**
  - Expected 62 tickers total, 53 with bar CSVs and 9 without bar CSVs, with zero files written under `pipeline/data` or `pipeline/exports`; verify on disk in shell.

## 4. Changed Values Audit Log (Task B & Task C)
No quarterly financial fields in `data/briefs/quarterly/*.json` or `data/briefs/anomalies/*.json` were modified in this session because primary 10-Q/10-K/6-K/XBRL filings could not be fetched without network access.
- **PBT Rules Recorded for Shell/Filing Pass:**
  - Covers Permian Basin Royalty Trust (CIK `0000319654`) through `2026Q3`; trust terminated `2026-12-02` and ticker `PBT` passed to PBT Land and Minerals, Inc. (CIK `2142855`). Keep `entity_note` and exclude all New PBT (CIK `2142855`) figures from the trust series.
  - Re-read royalty income and distributable income (OCF = FCF = distributable income) from the trust's 10-Q/10-K text via `pipeline/pbt_text_fill.py`, compute `2025Q4` as `2025 10-K full year minus nine months`, replace OCF/FCF where vendor (`StockAnalysis [F]`) differs by `> 0.5%`, and preserve prior values under `"corrections"` with source URL and reason.

| Ticker | Quarter | Field | Old Value | New Value | Source URL |
|---|---|---|---|---|---|
| *None altered in this session (no shell/SEC access)* | — | — | — | — | — |

## 5. Three Sample Quarters per Filled Ticker
No new quarters were filled in this session because SEC EDGAR / 6-K / 10-Q / XBRL instance fetches require shell and outbound network access. When filled in a filing-capable shell, record 3 quarters per newly filled ticker with exact filing URL, line label, scale, and currency.

## 6. Quant Output & Sanity Notes for XOM, EQT, and WTI
- **XOM:** Requires shell execution of `run_quants.py` against `data/bars/S_XOM.csv` to read live volatility clustering, regime momentum, overnight/intraday split, rolling-vol triple-barrier calculation (`k * sigma_daily * sqrt(H)`), and FF3 betas (pending FF3 data).
- **EQT:** Has no `data/bars/S_EQT.csv` bar file in the missing-bar group; bar-based quant outputs (`01`–`10`) are absent/uncomputed because no bars exist in the repo (do not fabricate bars).
- **WTI:** Futures contract series; overnight/intraday split (`06_overnight_effect.py`) must be marked not comparable to equity-market close-to-open returns, and volatility clustering / regime momentum / barrier outputs must be checked against `data/bars/WTI.csv` in a shell run.

## 7. What Could Not Be Done and Why (Including Mac-Only Sources)
- **No Shell Tool & No Outbound Network Access:** Could not run `pytest`, `check_history_2018.py`, `site/build.py`, `run_quants.py`, `pbt_text_fill.py`, `xbrl_gap_fill.py`, `xbrl_instance_fill.py`, `sec_6k_quarterly.py`, `anomaly_scan.py` / `anomaly_fix.py` / `anomaly_explain.py`, `build_workbooks_sec.py --keep-deflator`, `render_mensura_brief.py --tickers`, or `md5sum`, nor fetch SEC EDGAR filings or Kenneth French factor files.
- **Mac-Required / Out-of-Scope External Sources (Do Not Attempt Here):**
  - **SEDAR+ (Canadian `:CA` tickers and OTC equivalents):** `:CA` tickers, `AETUF`, `ALVOF`, `JRNGF`, `TWMIF`, `VLERF`.
  - **HKEX:** `PCCYF` (PetroChina).
  - **ASX:** `TBN` (Tamboran).
  - **Local Mac files:** Any local/macOS-only files or directories.
- **Fresh-Start Bankruptcy Quarters:** `CRC 2020Q4` and `VAL 2021Q2` remain empty due to fresh-start accounting splits.
- **Protected Files:** `site/build.py` (beyond allowlist lines), `pipeline/undercovered.py`, `pipeline/stocklist.py`, `data/lists/tradify247.json`, `data/briefs/deflators/_review.md`, and `CONFIRMED` deflators in `pipeline/deflator_fit.py` were not modified.

## 8. Checker Verification Steps (Report Only — Do Not Fix)
1. Checkout `claude/quants-pbt-gaps` and inspect `git log` and `git diff --stat` to confirm small, scoped commits and no unintended deletions (>30 lines).
2. Run `python -m pytest -q pipeline/tests`, `python pipeline/check_history_2018.py`, and `python site/build.py`, comparing against baseline (9 passed tests; 29 complete / 33 with gaps; 516 files in `site/dist`, no lost files).
3. Verify `data/briefs/quants.json` covers 62 tickers (53 with bars, 9 missing bars), nothing was written under `pipeline/data` or `pipeline/exports`, Module 04 uses FF3 factors with source/date, and Module 10 uses `k * rolling_daily_vol * sqrt(holding_days)`.
4. Verify `data/briefs/quarterly/PBT.json` keeps `entity_note`, excludes CIK `2142855` figures, reconciles `2025Q4` to 2025 10-K minus 9M, and logs any `>0.5%` OCF/FCF changes under `"corrections"`.
5. Verify 2018Q1+ gap fills respect the 2% full-year check and keep `CRC 2020Q4` and `VAL 2021Q2` empty with reasons; verify `data/briefs/anomalies/<TK>.json` notes, rebuilt workbooks, re-rendered briefs, and `md5sum` invariance of `data/briefs/deflators/*.json` and `_review.md`.
6. Report all findings/mismatches in the PR review without modifying repository files.
