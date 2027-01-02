# Changelog

## 2027-01-02 — Phone fixes: tables as lists, data first, easier to read and tap
- On phones eight wide tables (Today and Energy coverage, Markets board, setups, briefs, queue, both inventory tables) are lists: name, figure and change, with every other column one tap away. Long lists start short, with "Show all".
- Filters and settings fold behind one button that says how many are on. Sorting the Board moves into that menu. Setup rules, Brief Readiness and the legacy link come after the data.
- Inventories no longer runs past its card. Buttons, menus and fields are at least 44px; sub-tabs slide on one line.
- All screens: text that was under 12px is now 12px. Chart Workbench's two scrolling tables can be reached by keyboard.

## 2027-01-02 — A gentler Today page; Coverage headings fixed
- Today opens with one sentence counted from the readings ("Two readings are outside their band, and two are near one."), then names them.
- The 12 outlined tiles are three soft lists side by side. Every value, date, bar position and link is unchanged (one note now says "listed below" instead of "listed below the tiles"); the method note is under "How to read this".
- On screens from 1180px the title, tabs and buttons share one row: two strips above the page instead of four. The motto moved to the footer, and "Arrange cards" to the end of Today.
- Energy → Coverage had 9 headings over 11 columns, so month-to-date sat under "÷ Gold". Both missing headings (Move in σ, 5-yr pctl) are there and both columns are filled from `data/markets/stats.json`. The same two columns on Today could stay blank because they were filled before the rows existed; fixed.

## 2026-12-29 — Slim header, bottom bar on phones, Undo for deletes
- The header no longer stays at full height while scrolling: 46px instead of 187px on a laptop. The tabs are one row that scrolls sideways where it doesn't fit.
- On phones the title bar is 58px instead of 345px and the tabs are a bottom bar: Overview, Markets, Coverage, Briefs, and More for the other five. All `#tab` links work as before.
- Deleting a workbench series, line, event or saved chart, or a locally uploaded list, now offers Undo for 7 seconds (also Ctrl/Cmd+Z). The two confirm boxes for local lists are gone; replacing an archived list still asks.

## 2026-12-25 — Briefs: one section per topic
- The analytical essay's Corporate, Financials, Technical Analysis and Conclusions sections no longer sit in §I apart from their charts: each now opens the section for the same topic (§II Corporate Overview, §III Financials, §IV Technical Analysis, §VII Conclusions & Outlook), and §I keeps the headline, standfirst and thesis.
- The old §III (revenue and cash flow) and §IV (deflated record) are one Financials section with parts A and B; later sections are renumbered (§V Valuation, §VI Sources, §VII Conclusions).
- Where an essay is present, each section's generated narrative is labelled "Data-feed readout".
- `pipeline/render_mensura_brief.py` renders the new layout; `tools/restructure_briefs.py` applied it to the 37 existing briefs without re-rendering them, so their figures and dates are unchanged (every paragraph kept; only section references renumbered).

## 2026-12-25 — Universe analytics: breadth, correlation regimes, report reactions, crack spread, SEC fundamentals
- `pipeline/universe_analytics.py` (runs inside `universe_metrics.py`, under half a second in Polars): sector breadth (share above the 200-day average, 52-week highs and lows, spread of 1-month returns), rolling 60-day correlation of each sector with oil, gas and the S&P 500 and the weeks each was oil-led, sector moves on every EIA inventory report day against the surprise, and the Gulf Coast 3-2-1 crack spread against refiners.
- `pipeline/universe_fundamentals.py`: SEC XBRL company facts for 237 filers (185 with usable US-dollar data): revenue, cash flow, capex, FCF and debt since 2018, TTM and FCF yield, sector sums on like-for-like companies, revenue in 2018 prices with industry-matched PPIs and the R² disclosure.
- `fetch_fred.py` adds Gulf Coast gasoline and diesel spot prices; `fred-refresh.yml` now runs each weekday evening.
- Five new sub-tabs under VII. Universe. W21 runs fundamentals on Sundays. CONTRACTS.md §J, runbook, 11 new tests.

## 2026-12-25 — Energy Universe: 309 listed energy names, rolling metrics in Polars
- `pipeline/energy_universe.py`: every SEC filer with a listed ticker in an energy SIC code (E&P, drilling, services, equipment, refining, pipelines, gas transmission, marketing, coal), plus the coverage list: 309 tickers on 25 December.
- `pipeline/universe_metrics.py`: daily prices since 2018 for all of them (557,530 rows), metrics in Polars in about 0.3 s: returns, 12-1 momentum, volatility and its ratio to the year's, drawdowns, betas and correlations to oil (USO), gas (UNG), XLE and the S&P 500, traded value. Stale and erratic series flagged and kept out of medians.
- Site tab VII. Universe (sector medians, risk map, sortable table); Operations is now VIII. Breve summary in `exports/breve/energy_universe.json`. Nightly workflow W21. CONTRACTS.md §J, `runbooks/claude/energy_universe.md`.

## 2026-12-10 — 6-K backfill, corporate actions, recent listings, fitted deflators
- `pipeline/sec_6k_quarterly.py` + `financial_tables.py`: foreign filers' quarterly numbers read from 6-K earnings releases (FRO, STNG, DHT, EC, TTE, TK, NESR); values verified across two filings where possible and tied to full-year totals, failing years rejected; PetroChina's read but not used.
- `pipeline/corporate_actions.py`: mergers/acquisitions/renames/delistings from SEC filings and desk news; confirmed deals in `data/briefs/corp_actions/verified_notes.json` (EQT–RRC, Transocean–VAL, TPL–EROK, TBN–Falcon, XPRO, KLXE).
- `pipeline/prospectus_finder.py`: recent listings' offering documents, evidenced earliest public quarter, thesis excerpts and investor decks (`research/tickers/<TK>/thesis_sources.md`); SPAC shells flagged.
- `pipeline/deflator_fit.py` + `build_workbooks_sec.py`: own-industry output-price deflators, custom-fitted composites where they clearly beat the generic index; 21 new workbooks; review of existing ones in `data/briefs/deflators/_review.md` (not rebuilt).

## 2026-11-29 — Tracker page code export
- Exported the Energy coverage tracker's page code verbatim (`index.html`, `lib.js`, `brief.js`) to `site/src/tracker/legacy/` with `MANIFEST.json` checksums, as the reference source for the §2.11 standalone port.

## 2026-11-29 — Tabula Mercatuum export
- Exported the Tabula Mercatuum artifact byte for byte (134 files, checksums verified): viewer to `site/src/tabula/`, engine to `pipeline/mercatus.py`, price database to `data/`, co-editor list to `data/lists/tradify247.json`. Intraday files excluded (rebuilt nightly).

## 2026-11-29 — Initial Repository Bootstrap
- Created modular `energy-desk` private repository via GitHub MCP.
- Added `TASKS.md`, `CONTRACTS.md`, `GEMINI.md`, `CLAUDE.md`, Git LFS rules, `.gitignore`, and JSON schemas.
- Staged GitHub Actions workflows `W1`–`W15` in `workflows/` and added issue templates (`brief-request`, `chart-request`, `writeup-request`).
- Added Python pipeline scripts (`tz_gate.py`, `stocklist.py`, `feeds.py`, `wire.py`, `undercovered.py`, `export_breve.py`, `healthcheck.py`, `log_run.py`, `diff_side_by_side.py`) and allowlist-based `site/build.py`.
