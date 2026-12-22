# Energy Desk Revamp Design (`docs/REVAMP_DESIGN.md`)

**Status:** Approved baseline for Phases 0–7 (2026-12-21)  
**Decisions:** `D1=CODIFY_MENSURA`, `D2=FOUR_WORKSPACES`, `D3=PLAIN_JS_IN_PLACE`, `D4=PRIVATE_FIRST`, `D5=PRESET_C`, `D6=PHASES_0_AND_1`

---

## 1. Outcome & Architecture

Energy Desk transitions from a 7-tab, 5,397 KB initial-load reference board into a **decision-first desk** answering three questions on one screen:
1. **What moved** (sized against each instrument's Average Daily Range),
2. **Where the levels are** (active setups and live order-flow confluences),
3. **What the record says** about the desk's own signals (out-of-sample, private-first).

### Four Workspaces (Phase 2)
| Workspace | Route / Default | Contents | Legacy Hashes Preserved |
|---|---|---|---|
| **Desk** (home) | `#desk` | What moved (vs ADR), today's setups, live order-flow confluences, week calendar (API Tue, EIA Wed, gas Thu, earnings), one data-health line | `#overview` |
| **Markets** | `#markets` | Tabula chart (`site/src/tabula/`), crypto trade tape & order-flow zones, inventories & report-day reaction | `#markets`, `#inventories`, `#eia` |
| **Research** | `#research` | Coverage & briefs, Chart Workbench, Signal Record (Phase 5, private until approved), Explainers & Stories (Phase 6) | `#coverage`, `#briefs`, `#workbench`, `#workbench?wb=...` |
| **Operations** | `#ops` | Job runs, ready flags (`data/_ready/`), data freshness per source, pipeline flow diagram, logs | `#ops` |

---

## 2. Hard Constraints & Invariants

- **Plain JS in place (`D3`):** No React/framework rewrite, no runtime CDN dependencies (fonts are self-hosted or `font-display: swap` with size-adjusted fallbacks; chart libraries stay vendored under `site/src/tracker/vendor/`).
- **Tabula SHA pin:** `site/src/tabula/index.html` is pinned by SHA-256 in `site/src/tabula/MANIFEST.json`. All customizations go through `site/build.py` (`inject_tabula_adapter` → `standalone_adapter.js`).
- **Private & licensed data:** `data/news/inbox_facts/`, `data/lists/tradify247.json`, `data/api/` (when publish switches are off), and Phase 5 signal records (until Daniel approves) never enter `site/dist/`.
- **Voice:** Plain English labels; Latin only as ornament; **never** buy or sell language.
- **CL & GC order flow:** Out of scope (remains on Sierra Chart).

---

## 3. Quality Gates & Measurement Harness (Phase 1+)

`tools/site_quality.py` (Python + Playwright + axe-core) builds `site/dist/` into a temp directory, serves it locally, and tests every workspace/view + `/tabula/index.html` at desktop (`1280×800`) and mobile (`390×844`):

| Metric | Baseline (main `053da2b`) | Gate Threshold |
|---|---|---|
| axe-core violations | 54 elements (28 critical, 8 serious) + 8 in Tabula | **0 critical, 0 serious** on every view |
| Cumulative Layout Shift | 0.304 (home) | **< 0.1** on every view |
| First-view transfer (Desk/home) | 5,397 KB, 31 requests | **≤ 1,500 KB** |
| Long tasks (> 50 ms) | 3 (max 85 ms) | **None > 50 ms** on load or view switch |
| Mobile `390×844` | Header + 7 tabs fill screen | Market data visible above fold; `scrollWidth ≤ 390` |
| `break-ui` fixtures | Untested | No crash, no layout break |
| Pipeline tests | — | `pytest -q pipeline/tests/` 100% pass |

---

## 4. Phase Plan (0–7)

- **Phase 0:** `docs/REVAMP_DESIGN.md`, `.claude/napkin.md`, `DESIGN.md`, `site/src/tokens.css`, `desk-dashboard` chain in `ai-skills-library`.
- **Phase 1:** `tools/site_quality.py`, `.github/workflows/site-quality.yml`, `reports/baseline.json`, a11y fixes (incl. Tabula adapter), CLS < 0.1, lazy-loaded view scripts (≤ 1,500 KB), `break-ui` fixtures.
- **Phase 2:** 4-workspace IA, legacy hash router + tests, decision-first Desk home, `390×844` mobile layout & manifest.
- **Phase 3:** Chart standard in `DESIGN.md`, applied to Chart.js, D3, Tabula, `seecode`; `roast-my-chart` reports under `reports/charts/`.
- **Phase 4:** `site/src/tracker/live_feeds.js` (1 WS/exchange), `flow_engine.js` zones on Tabula (`test_flow_parity.py` green), rebase `feat/live-tape`, Perspective eval (`docs/PERSPECTIVE_EVAL.md`), unified alert centre.
- **Phase 5:** Point-in-time setup rebuild (`pipeline/mercatus.py`), survivorship/lookahead/triple-barrier/cost/DSR checks, private Research Signal Record page, Binance archive zone test.
- **Phase 6:** `seecode` data figures (US crude Sankey, inventory heatmap, pipeline flow), illustrative `factory`/`teardown`/`anatomy` explainers on dedicated routes, `scrollytelling-data` stories.
- **Phase 7:** Preset-C motion (`T1`, `D3`, `D1`, `D2`, `D4`, `L1–L3`, `M6/M7/M9`, `U1`, `T2`), `prefers-reduced-motion`, `animation-performance`, `page-polish`, `egm-drift-report`.

---

## 5. Review Findings & Resolution (`egm-review` / `egm-resolve`)

| ID | Finding | Resolution |
|---|---|---|
| R1 | Data direction colors (`--bad`) previously shared `#A11A1E` with brand rubric red | Separated `--data-up` / `--data-down` tokens in `DESIGN.md` & `tokens.css`; always pair with `+`/`−` or `▲`/`▼`. |
| R2 | `site/src/tabula/index.html` has 8 axe issues but is SHA-pinned | Fix via `standalone_adapter.js` injected at build time by `site/build.py` (`inject_tabula_adapter`). |
| R3 | First-view transfer is 5.4 MB due to eager loading of Chart.js, workbench, and large JSONs | Lazy-load view scripts (`chart_workbench.js`, `vendor/*`, etc.) on first workspace activation; defer non-critical JSON. |
| R4 | Old URL hashes (`#overview`, `#inventories`, `#workbench?wb=...`, etc.) could break in 4-workspace IA | Explicit hash alias table + automated Playwright routing tests in Phase 2. |

---

## 6. Drift Tracking (`egm-drift-report`)

At the close of each phase, compare implemented files against Sections 1–4 of this document and record any intentional deviations below:

| Phase | Date | Drift Check | Notes |
|---|---|---|---|
| P0 | 2026-12-21 | Clean | Baseline spec, `DESIGN.md`, and `tokens.css` aligned. |
