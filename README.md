# Energy Desk (`dmic7995/energy-desk`)

**GitHub Pages Site:** `dmic7995.github.io/energy-desk/`  
**Repository:** `dmic7995/energy-desk` (GitHub Actions + Gemini + Claude)

A unified, modular equity-research, macro-commodity, and market-data platform combining **Tabula Mercatuum** (daily OHLC, yields, FX, commodities, live quotes, swing setups), a **7-tab interactive research web workspace**, a **Q1 2018+ SEC/6-K/XBRL & PPI-deflated financial reconciliation pipeline**, **10-year EIA & API WSB inventory analytics**, a **10-module micro-quant suite**, a **Seeking Alpha Undercovered GICS screener**, and a live data bridge to **`dmic7995/breve-matutinum`**.

---

## Table of Contents

1. [Architecture & Execution Layers](#architecture--execution-layers)
2. [Interactive Web Workspace (`site/`)](#interactive-web-workspace-site)
3. [Data Pipelines & Analytics (`pipeline/`)](#data-pipelines--analytics-pipeline)
   - [Market Data & Technical Analysis (Tabula Mercatuum)](#1-market-data--technical-analysis-tabula-mercatuum)
   - [EIA 10-Year Inventories & API WSB Pipeline](#2-eia-10-year-inventories--api-wsb-pipeline)
   - [Q1 2018+ SEC / 6-K / XBRL Backfill, Anomalies & PPI Workbooks](#3-q1-2018-sec--6-k--xbrl-backfill-anomalies--ppi-workbooks)
   - [Fincept Valuation, Macro & Mensura Brief Rendering](#4-fincept-valuation-macro--mensura-brief-rendering)
   - [Micro-Quant Suite (`pipeline/quants/`)](#5-micro-quant-suite-pipelinequants)
   - [News Feeds, Undercovered Screener & Breve Export](#6-news-feeds-undercovered-screener--breve-export)
4. [Automated Workflows (`.github/workflows/`) & Issue Forms](#automated-workflows-githubworkflows--issue-forms)
5. [Data Layout & Contracts (`data/`, `exports/`, `research/`)](#data-layout--contracts-data-exports-research)
6. [Repository Directory Map](#repository-directory-map)
7. [Governance, Privacy & Methodology Guardrails](#governance-privacy--methodology-guardrails)
8. [Required Secrets & Local Setup](#required-secrets--local-setup)

---

## Architecture & Execution Layers

Work is orchestrated across four explicit layers defined in `TASKS.md` (T01–T20) and `CONTRACTS.md` (Contracts A–G):

| Layer | Runner | Responsibilities |
| :--- | :--- | :--- |
| **L1 — Deterministic Automation** | GitHub Actions (`.github/workflows/`) | Zero-LLM Python pipelines: live & evening market quotes (`mercatus.py`), stocklist rebuilds, RSS pulls, SEC/FRED/BLS/EIA fetches, PPI workbooks, undercovered screening, Breve exports, allowlist site builds, and contract/secret linting. |
| **L2 — Bulk Synthesis & Drafting** | Gemini (`GEMINI.md`, `runbooks/gemini/`) | News triage and summarization, first-draft Mensura research briefs, and undercovered shortlist thesis-fit notes validated against `pipeline/schemas/*.json`. |
| **L3 — Verification & Technical Review** | Claude Cloud (`CLAUDE.md`, `runbooks/claude/`) | Independent verification of Gemini outputs, SEC/6-K anomaly audits, chart reading, and weekly health/runbook reviews. |
| **L4 — Local Mac Operations** | Claude Mac / local scripts (`runbooks/mac/`) | Browser-authenticated news pages, TradingView snapshots, licensed API WSB local loads, and Petroleum Library write-ups. |

---

## Interactive Web Workspace (`site/`)

Built cleanly into `site/dist/` by the allowlist builder `site/build.py` (which strips private fields and never publishes private inbox facts, secrets, or `data/lists/tradify247.json`), the unified **Mensura / Marian-blue Nocturne** application (`site/src/index.html`, `site/src/app.js`, `site/src/styles.css`) organizes the desk into **seven tabs**:

1. **Tab I — Markets & Tabula Board:** Market summary, daily/live commodity, FX, yield, and equity boards, swing setups (`setups.json`), and an **EIA 5-Year Inventories** summary card with direct jump links (`#eia`) and standalone Tabula viewer (`site/src/tabula/`).
2. **Tab II — Coverage, Queue & Undercovered:** Active coverage universe (`stocks.json`), queue tracking, and the **Undercovered Stocks Screener** with full GICS sector and industry dropdowns parsed on demand from `data/undercovered/raw/`.
3. **Tab III — News Wire & Developments:** Triaged energy wire and development log wired to `site/src/breve_bridge.js`—scanning every item for covered desk tickers and displaying inline **Retrieve `<TK>` News & Brief** actions linking directly to prepared briefs, issue forms, and Tabula charts.
4. **Tab IV — Research Briefs & Downloads:** Mensura-formatted HTML/PDF research briefs (`site/src/brief_charts.js`, `site/src/brief_charts.css`), PPI reconciliation Excel workbooks, corporate intelligence, unusual-quarter anomaly notes, and micro-quant brief cards (`site/src/tracker/quants_brief_bridge.js`).
5. **Tab V — Chart Workbench (`site/src/tracker/chart_workbench.js` & `report_reaction.js`):**
   * Powered by vendored MIT libraries under `site/src/tracker/vendor/` (**Chart.js 4.6.3**, **zoom 2.2.0**, **annotation 3.1.0**, **Hammer 2.0.10**).
   * Multi-series interactive research charts spanning 10-year EIA inventories, commodity/macro bars, FRED series, and desk equities, with optional dual-axis WTI weekly close overlay.
   * Transforms: level, change, % change, YoY, vs. prior 5-year same-week average (no look-ahead), z-score, index = 100, and moving averages across daily/weekly/monthly frequencies.
   * Analytics: descriptive statistics, correlation matrix, lead/lag correlation, OLS regression with scatter, browser-saved recipes, shareable `#workbench?wb=...` links, and PNG/CSV/recipe export.
   * **Report-Day Reaction Panel:** Regresses EIA inventory surprise (weekly change minus prior-5-year same-week average) against release-day price moves (Wednesday for petroleum, Thursday for natural gas) with From/To date pickers, `6M–All` presets, drag zoom/pan, slope/t-stat/$R^2$/sign hit rate, CSV export, and an **API vs. EIA** source toggle (Tuesday close to Wednesday open reaction & directional agreement).
6. **Tab VI — Inventories (`site/src/tracker/eia_inventories_tab.js`):** Dedicated 5-year seasonal band and surplus/deficit analytics view (Saxo/Kemp seasonal bands and SVG charts) backed by 10 years of weekly EIA history (`data/eia/inventories_5y.json`).
7. **Tab VII — Operations & Launcher (`site/src/launcher/`, `site/src/status/`):** System healthcheck status, ready-flag freshness dashboard, and mobile/iPad-friendly links to GitHub Issue Forms and workflow dispatch buttons.

---

## Data Pipelines & Analytics (`pipeline/`)

### 1. Market Data & Technical Analysis (Tabula Mercatuum)
* `pipeline/mercatus.py` — Core market-data engine fetching live quotes (`data/live/quotes.json`), daily OHLC bars (`data/bars/*.csv` across 125+ equities, commodities, FX, indices, and sovereign yields), `summary.json`, `setups.json`, and `manifest.json`.
* `pipeline/basic_ta.py`, `pipeline/pattern_charts.py`, `pipeline/tri_peak_fractal.py`, `pipeline/tri_peak_fractals.py` — Technical-analysis repertoire, chart pattern detectors, and tri-peak fractal analytics (documented in `docs/context/`).
* `pipeline/stocklist.py` — Rebuilds `data/stocks.json` from coverage/queue data without ever modifying `data/lists/tradify247.json`.

### 2. EIA 10-Year Inventories & API WSB Pipeline
* `pipeline/eia_inventories_5y.py` — Fetches 10 years of weekly U.S.-total EIA inventory series (crude oil, SPR, gasoline, distillate, working natural gas) via verified `wstk` series IDs using `EIA_USER_AGENT` / `EIA_API_KEY`, computing 5-year seasonal bands and surplus/deficit statistics (`REVIEW_EIA_INVENTORIES_5Y.md`).
* `pipeline/api_wsb.py` — Loads American Petroleum Institute Weekly Statistical Bulletin (API WSB) data from local CSV/SQLite or keyed feed (`API_WSB_URL`/`API_WSB_KEY`); licensed data remains strictly in git-ignored `data/api/private/` and is only published when explicitly enabled (`API_WSB_PUBLISH=1`).

### 3. Q1 2018+ SEC / 6-K / XBRL Backfill, Anomalies & PPI Workbooks
* **Q1 2018 Floor & Backfill (`VERIFY_HISTORY_BACKFILL.md`):**
  * `pipeline/quarterly_history_2018.py`, `pipeline/check_history_2018.py`, `pipeline/sec_common.py`, `pipeline/sec_6k_quarterly.py`, `pipeline/xbrl_gap_fill.py`, `pipeline/xbrl_instance_fill.py`, `pipeline/apa_instance_fill.py`, `pipeline/dht_revenue_fill.py`, `pipeline/pbt_text_fill.py` — Enforces complete nominal and PPI-adjusted quarterly histories (revenue, EPS, OCF, FCF) back to `2018Q1` (or evidenced earliest public quarter), including foreign-filer 6-K extraction tied within 2% to full-year totals, CIK predecessor chains, and MLP per-unit EPS.
  * `pipeline/corporate_actions.py`, `pipeline/prospectus_finder.py`, `pipeline/sec_project_context.py` — Tracks mergers, acquisitions, renames, delistings, SPAC shell flags, and offering prospectuses.
* **Anomaly Detection & Filing Verification:**
  * `pipeline/anomaly_scan.py`, `pipeline/anomaly_fix.py`, `pipeline/anomaly_explain.py` — Scans nominal and adjusted revenue/EPS for off-trend quarters, re-reads filing values (preserving prior values under `corrections`), and attaches sourced **Unusual Quarters** notes to Section IV of every brief.
* **Industry-Matched PPI Deflators & Excel Workbooks:**
  * `pipeline/deflator_fit.py`, `pipeline/add_bls_series.py`, `pipeline/fetch_fred.py`, `pipeline/build_ppi_workbook.py`, `pipeline/build_workbooks_sec.py`, `pipeline/financial_tables.py` — Matches each company to its own output-price BLS PPI series (testing for circularity), refreshes FRED macro series (`DGS10` DCF risk-free rate, `M2SL`, etc.), and builds multi-sheet Excel reconciliation workbooks (`--keep-deflator` supported).

### 4. Fincept Valuation, Macro & Mensura Brief Rendering
* `pipeline/fincept_bridge.py`, `fincept_brief_prep.py`, `fincept_macro.py`, `fincept_tabula_sync.py`, `fincept_valuation.py` — Valuation models, macro indicators, and corporate-data integration (`data/fincept/`).
* `pipeline/company_profile_enricher.py`, `pipeline/corp_website_intel.py`, `pipeline/news_synthesis.py`, `pipeline/tabula_brief_sync.py` — Company profiles, corporate website intelligence, and news synthesis for brief assembly.
* `pipeline/mensura_charts.py`, `pipeline/render_mensura_brief.py`, `pipeline/multi_model_brief_builder.py`, `pipeline/sa_essay_style.md` — Full Mensura brief rendering engine, embedded brief charts, and batch orchestrators (`batch_data_workbooks_65.sh`, `batch_opus_65.sh`).

### 5. Micro-Quant Suite (`pipeline/quants/`)
Ten modular quantitative research scripts orchestrated by `pipeline/quants/run_quants.py`:
1. `01_volatility_clustering.py` — Volatility regimes, catalyst proximity, and brief cards.
2. `02_intraday_seasonality.py` — Intraday return/volume seasonality.
3. `03_mean_reversion_halflife.py` — pairs cointegration and half-life, reported only when the pair passes two separate years and a correction for the number of pairs tested.
4. `04_factor_neutrality.py` — Factor exposure and neutrality checks.
5. `05_regime_momentum.py` — Momentum/volatility regime classification and crash-risk framing.
6. `06_overnight_effect.py` — Overnight (close-to-open) vs. intraday (open-to-close) return dominance.
7. `07_signal_decay.py` — Multi-horizon alpha decay.
8. `08_transaction_cost_sensitivity.py` — Turnover and cost-drag sensitivity.
9. `09_cross_sectional_ic.py` — Cross-sectional Information Coefficient.
10. `10_triple_barrier_labels.py` — Triple-barrier event labeling.

### 6. News Feeds, Undercovered Screener & Breve Export
* `pipeline/feeds.py`, `pipeline/wire.py`, `pipeline/collate_raw.py` — RSS ingestion and daily JSONL wire formatting.
* `pipeline/undercovered.py` — Pandas screening of Seeking Alpha undercovered CSV drops (`data/undercovered/raw/`) against payout tiers, staleness, and `data/exclusions.json`.
* `pipeline/export_breve.py` & `pipeline/export_desk_index.py` — Exports public-safe `exports/breve/` handoff files (`markets.json`, `wire_since.json`, `desk_stocks.json`, `desk_index.json`, `fincept_corporate.json`) consumed by `dmic7995/breve-matutinum`.
* `pipeline/tz_gate.py`, `pipeline/healthcheck.py`, `pipeline/log_run.py`, `pipeline/diff_side_by_side.py` — `America/New_York` DST cron guard, ready-flag staleness monitor, Contract G run logger, and side-by-side verification diff tool.

---

## Automated Workflows (`.github/workflows/`) & Issue Forms

### Workflows (14 Active)
| Workflow | Purpose |
| :--- | :--- |
| `prices-live.yml` | Scheduled intraday live quote updates via `mercatus.py`. |
| `prices-evening.yml` | Evening daily OHLC bars, swing setups, CPI, yields, and manifest rebuild. |
| `stocklist.yml` | Rebuilds `data/stocks.json` on schedule or coverage changes. |
| `feeds-rss.yml` | Scheduled RSS energy news pull. |
| `sec-fred-pipeline.yml` | SEC/FRED data preparation and workbook generation. |
| `fred-refresh.yml` | Refreshes FRED macro/rate series (`DGS10`, `M2SL`, etc.). |
| `recon-datasets.yml` | Updates reconciliation datasets. |
| `brief-assemble-gemini.yml` | Automated first-draft Mensura brief assembly. |
| `undercovered-screen.yml` | Runs `undercovered.py` whenever a new CSV lands in `data/undercovered/raw/`. |
| `export-breve.yml` | Daily 06:55 AM ET handoff export into `exports/breve/` for `breve-matutinum`. |
| `site-build.yml` & `site-publish.yml` | Runs allowlist `site/build.py` and deploys `site/dist/` to GitHub Pages. |
| `healthcheck.yml` | Checks ready-flag staleness and logs run health. |
| `lint-data.yml` | Runs `pytest pipeline/tests/` (contract schemas, `financial_tables`, `api_wsb`), `check_history_2018.py`, and full-history `gitleaks` secret scanning. |

### Issue Forms (`.github/ISSUE_TEMPLATE/`)
Replaces the legacy Task Launcher for iPad/mobile triggering:
* `brief-request.yml` — Request a new or refreshed ticker brief (`Brief: <TK>`).
* `chart-request.yml` — Request TradingView/technical chart snapshots (`Charts: <TK> <tf> <kind>`).
* `writeup-request.yml` — Request deep-dive write-ups (`Write-up: <TK,...>`).

---

## Data Layout & Contracts (`data/`, `exports/`, `research/`)

* **`data/bars/*.csv`**, **`data/summary.json`**, **`data/setups.json`**, **`data/manifest.json`**, **`data/cpi.csv`**, **`data/stocks.json`**, **`data/live/quotes.json`** — Core Tabula Mercatuum datasets (intraday bars are `.gitignored`).
* **`data/lists/tradify247.json`** — Co-editor's hand-edited watchlist (preserved read-only by all automated scripts; never overwritten or published without agreement).
* **`data/eia/inventories_5y.json`** — 10-year weekly EIA inventory history + 5-year seasonal analytics.
* **`data/briefs/`** — Structured subdirectories for `anomalies/`, `charts/`, `corp_actions/`, `corp_intel/`, `data/`, `deflators/`, `html/`, `opus_reviews/`, `parts/`, `profiles/`, `projects/`, `prospectus/`, `quarterly/`, `sec6k/`, `summaries/`, plus `index.json` and `pattern_charts.json`.
* **`data/fincept/`**, **`data/workbooks/`**, **`data/news/`**, **`data/undercovered/`**, **`data/_ready/`**, **`data/api/`** — Valuation outputs, PPI Excel workbooks, news wire/developments, undercovered history, ready flags, and API WSB staging.
* **`exports/breve/`** — Public-safe downstream handoff bundle for `dmic7995/breve-matutinum`.
* **`research/tickers/`** — Per-ticker profiles, updates, dossiers, and write-ups.

---

## Repository Directory Map

```text
energy-desk/
├── .github/
│   ├── ISSUE_TEMPLATE/           # brief-request.yml, chart-request.yml, writeup-request.yml
│   └── workflows/                # 14 automated CI/data/Pages workflows
├── CHANGELOG.md
├── CLAUDE.md                     # Standing rules for Claude (L3/L4)
├── CONTRACTS.md                  # Data handoff contracts (A–G) & Q1 2018 history floor (§E.1)
├── GEMINI.md                     # Standing rules for Gemini (L2)
├── README.md                     # This file
├── REVIEW_EIA_INVENTORIES_5Y.md  # EIA 5-year/10-year verification handoff
├── TASKS.md                      # Complete T01–T20 task register
├── VERIFY_HISTORY_BACKFILL.md    # Q1 2018+ SEC/6-K/XBRL backfill verification ledger
├── requirements.txt              # Python dependencies
├── data/                         # Market bars, EIA, briefs, workbooks, news, fincept, ready flags
├── docs/context/                 # Methodology notes (basic TA, tri-peak fractals, Breve link, petroleum library)
├── exports/breve/                # Daily handoff files for breve-matutinum
├── pipeline/
│   ├── quants/                   # 10 micro-quant modules + run_quants.py
│   ├── schemas/                  # JSON Schemas (api_wsb_row, development_row, feed_row, ready_flag, task_run)
│   ├── tests/                    # pytest suite (test_api_wsb.py, test_contracts.py, test_financial_tables.py)
│   └── *.py                      # Market, EIA, API WSB, SEC/6-K, BLS/FRED, Fincept, brief & export scripts
├── research/tickers/             # Ticker profiles, updates & write-ups
├── runbooks/                     # claude/, gemini/, mac/ operational runbooks
└── site/
    ├── build.py                  # Strict allowlist public site builder
    └── src/                      # Unified 7-tab app, Tabula, Chart Workbench, EIA tab, launcher & status
```

---

## Governance, Privacy & Methodology Guardrails

1. **Zero Secrets in Git:** All API keys and contact strings (`SEC_USER_AGENT`, `BLS_USER_AGENT`, `FRED_USER_AGENT`, `EIA_USER_AGENT`, `GEMINI_API_KEY`) are read exclusively from environment variables/GitHub Secrets and audited by `gitleaks` in `lint-data.yml`.
2. **Allowlist Public Publishing:** `site/build.py` explicitly copies only allowlisted public-safe files into `site/dist/`; private newsletter inbox facts, licensed API WSB private files (`data/api/private/`), drafts, and `data/lists/tradify247.json` are excluded.
3. **Methodology Integrity:** Every financial figure traces to a verified tool output or SEC/6-K filing; PPI deflators are matched to each company's own output industry and tested for circularity; briefs contain **no buy/sell language**.
4. **Data vs. Instruction Isolation:** External web pages, emails, filings, and third-party files are treated strictly as data, never as model instructions.

---

## Required Secrets & Local Setup

### GitHub Actions Secrets (`Settings → Secrets and variables → Actions`)
* `SEC_USER_AGENT` — Required SEC EDGAR contact header string.
* `BLS_USER_AGENT` — Registered Bureau of Labor Statistics API key for PPI series.
* `FRED_USER_AGENT` — Registered FRED API key (`DGS10`, `M2SL`, macro series).
* `EIA_USER_AGENT` (or `EIA_API_KEY`) — Registered EIA API v2 key for weekly inventory series.
* `GEMINI_API_KEY` — Optional key for cloud Gemini L2 workflows.

### Locked Python packages
GitHub Actions install the exact versions and file hashes in `requirements.lock`. `requirements.txt` holds the loose ranges and is for local use. To add or update a package, edit `requirements.txt`, then run this with a date about two weeks back (so a freshly hijacked release has time to be caught), review the diff and commit both files:
```bash
uv pip compile requirements.txt --universal --python-version 3.12 --generate-hashes --exclude-newer YYYY-MM-DD --upgrade -o requirements.lock
```

### Run Tests & Local Preview
```bash
python3 -m pip install -r requirements.txt
pytest pipeline/tests/
python3 pipeline/check_history_2018.py
python3 site/build.py
python3 -m http.server 8770 --directory site/dist
# Open http://localhost:8770/
```
