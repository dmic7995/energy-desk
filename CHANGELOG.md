# Changelog

## 2026-11-29 — Tracker page code export
- Exported the Energy coverage tracker's page code verbatim (`index.html`, `lib.js`, `brief.js`) to `site/src/tracker/legacy/` with `MANIFEST.json` checksums, as the reference source for the §2.11 standalone port.

## 2026-11-29 — Tabula Mercatuum export
- Exported the Tabula Mercatuum artifact byte for byte (134 files, checksums verified): viewer to `site/src/tabula/`, engine to `pipeline/mercatus.py`, price database to `data/`, co-editor list to `data/lists/tradify247.json`. Intraday files excluded (rebuilt nightly).

## 2026-11-29 — Initial Repository Bootstrap
- Created modular `energy-desk` private repository via GitHub MCP.
- Added `TASKS.md`, `CONTRACTS.md`, `GEMINI.md`, `CLAUDE.md`, Git LFS rules, `.gitignore`, and JSON schemas.
- Staged GitHub Actions workflows `W1`–`W15` in `workflows/` and added issue templates (`brief-request`, `chart-request`, `writeup-request`).
- Added Python pipeline scripts (`tz_gate.py`, `stocklist.py`, `feeds.py`, `wire.py`, `undercovered.py`, `export_breve.py`, `healthcheck.py`, `log_run.py`, `diff_side_by_side.py`) and allowlist-based `site/build.py`.
