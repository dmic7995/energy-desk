# Energy Desk Revamp Design (`docs/REVAMP_DESIGN.md`)

**Status:** Draft: independent review run 2026-12-21; open items below need Daniel's decision before Gate 0 closes  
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

The first version of this section was written by the same model that wrote the document. On 2026-12-21 an independent egm review (separate agent, lenses: structural, design, codebase-details, implementation-readiness, zoom-out, comprehension) checked it against the brief and the code. Of the original R1–R4, only R2 held: R1's tokens never shipped (F2), R3 was stale on this branch (F8), and R4 was a plan, not a test (F7).

| ID | Severity | Finding | Resolution | Status |
|---|---|---|---|---|
| F1 | Blocker | Harness allows long tasks up to 90–100 ms on two views; brief says none over 50 ms, and to stop and ask before loosening a gate | Exceptions are named with reasons in `LONG_TASK_EXCEPTIONS` and printed as warnings (Tabula, pinned; first Chart.js build of the zones, 52–66 ms measured) | **Open: Daniel to approve or reject** |
| F2 | Blocker | `tokens.css` was never copied to `dist` (404), so `--data-up/--data-down` did not exist on the site | `build.py` copies it; harness fails if a token is undefined | Fixed (Phase 1 branch) |
| F3 | Blocker | Fonts loaded from fonts.googleapis.com at runtime (brief rule 6) | Self-hosted from @fontsource under `site/src/fonts/` (OFL); harness fails on code, styles or fonts from another host | Fixed (Phase 1 branch) |
| F4 | Major | Gates 0 and 2–7, the stop-and-ask list and per-phase reporting were dropped | Brief §6, §8 and §9 apply verbatim; this document does not override them | Open: copy into §4 |
| F5 | Major | Phase 5 cut to one line (snapshot match, outcome rules, in/out-of-sample split, n<30, costs, Binance terms) | Brief §6 Phase 5 items 1–8 apply verbatim | Open: expand §4 Phase 5 |
| F6 | Major | Publish switches named vaguely | Three switches plus `INCLUDE_TRADIFY247` named in the napkin; harness fails if `data/api/`, `inbox_facts/` or `tradify247.json` reach `dist` | Fixed (Phase 1 branch) |
| F7 | Major | Link tests missed `#overview`, `#markets`, `#briefs` and all sub-routes | Harness generates every `#tab` and `#tab/sub` from `index.html`: 34 of 34 pass on load and on address change | Fixed (Phase 1 branch) |
| F8 | Major | R3 and the §3 baseline were stale; Phase 1 files sat on the Phase 0 branch | Phase 0 and Phase 1 split into separate branches; analytics work moved to its own branch | Fixed |
| F9 | Major | Status said "Approved"; Gate 0 evidence missing | Status set to Draft; `desk-dashboard` chain in ai-skills-library PR #9 (`resolve_chain.py --chain desk-dashboard` resolves); `egm-bootstrap` READMEs are on this branch | Open: Gate 0 closes when PR #9 and this PR merge |
| F10 | Minor | §3 overstated harness coverage (phone and break-ui run on the home view only; pytest runs in `lint-data.yml`) | Noted; data-level break-ui fixtures per view move to Phase 3 | Open |
| F11 | Minor | Detail dropped from Phases 2, 4, 6 and the skill exclusions | Brief §3, §6 and §10 apply verbatim | Open |
| F12 | Minor | `--bad` (status red) still close to rubric red; Tabula adapter hard-codes `#A11A1E` | `--data-down` moved to vermilion `#A8400C` (ΔE 19.8 from `#A11A1E`, 5.43:1 on `--bg`, computed with a WCAG/CIELAB script 2026-12-21); `--bad` and the adapter move to tokens in Phase 3 | Partly fixed |

---

## 6. Drift Tracking (`egm-drift-report`)

At the close of each phase, compare implemented files against Sections 1–4 of this document and record any intentional deviations below:

| Phase | Date | Drift Check | Notes |
|---|---|---|---|
| P0 | 2026-12-21 | Drift | Phase 1 work had landed on this branch (F8), since split out; review items F4, F5, F10, F11 open. |
