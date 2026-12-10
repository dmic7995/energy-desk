# Changelog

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
