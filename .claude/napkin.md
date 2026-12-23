# Napkin Runbook

## Curation Rules
- Re-prioritize on every read.
- Keep recurring, high-value notes only.
- Max 10 items per category.
- Each item includes date + "Do instead".

## Claimed
- Phase 0 (`revamp/p0-plan-foundation`) — claimed 2026-12-21
- Phase 1 (`revamp/p1-quality-floor`) — claimed 2026-12-21; regressions fixed 2026-12-21 (Claude)

## Execution & Validation (Highest Priority)
1. **[2026-12-21] Tabula `site/src/tabula/index.html` is SHA-256 pinned in `MANIFEST.json`**
   Do instead: Inject Tabula behavior at build time via `site/build.py` (`inject_tabula_adapter`); only edit `index.html` with explicit approval and update `MANIFEST.json` in the same PR.
2. **[2026-12-21] API WSB data is licensed and gated by two publish switches**
   Do instead: Keep all three off: config `publish_to_site` + env `API_WSB_PUBLISH=1` (licensed file), config `publish_news_readings` (news figures), and env `INCLUDE_TRADIFY247=1`. `tools/site_quality.py` fails if `data/api/`, `inbox_facts/` or `tradify247.json` reach `site/dist`.
3. **[2026-12-21] Scheduled GitHub Actions runs start hours late**
   Do instead: Gate scheduled jobs with `pipeline/tz_gate.py --between ... --once-per-session ... --soft` rather than relying on cron wall-clock accuracy.

4. **[2026-12-21] Lazy-loaded trackers return early if `window.Chart` is missing and never retry**
   Do instead: Load `CHART_LIBS` (app.js) before any tracker that draws, and confirm the feature renders (not just "no errors") in `tools/site_quality.py` `FEATURES`.
5. **[2026-12-21] A quality report can pass on empty panels**
   Do instead: Keep `FEATURES`, the sub-tab and scroll steps and `HASH_ROUTES` in `site_quality.py`; add an entry for every new panel or link. Allowed long tasks go in `LONG_TASK_EXCEPTIONS` with a reason, never silently.
6. **[2026-12-21] Keep each phase's branch to that phase**
   Do instead: Put unrelated work (e.g. the PPI reconciliation and peer study) on its own branch and PR so each gets its own checks.

7. **[2026-12-23] EIA's CDN returns "Access Denied" for the user agent `dmic7995-energy-desk/1.0`**
   Do instead: Use `eia_sources.UA` (contact URL in the user agent). FRED does not carry the WPSR stock series (WCESTUS1 etc.) or weekly gas storage; `ir.eia.gov/wpsr/*` is refused from Actions, `ir.eia.gov/ngs/wngsr.json` is not.

## Git & Collaboration
1. **[2026-12-21] Scheduled data jobs push to `main` around the clock**
   Do instead: Merge `main` into your branch and use `git pull --rebase --autostash` before pushing or requesting review; push with `git -c push.negotiate=true push`.
2. **[2026-12-21] `[skip ci]` commits do not trigger push-based workflows**
   Do instead: Never rely on `[skip ci]` commits (e.g. evening data commits) to trigger `site` build/deploy workflows.
3. **[2026-12-21] Gemini also edits this repo and may rewrite whole files**
   Do instead: Claim each phase under `## Claimed` first, check Gemini has not claimed it, and inspect any Gemini PR diff for whole-file rewrites before merging.

## Domain Behavior Guardrails
1. **[2026-12-21] Private data (`data/news/inbox_facts/`, `data/lists/tradify247.json`, secrets)**
   Do instead: Never publish `inbox_facts/` to `site/dist`, never overwrite `tradify247.json`, and never use buy/sell language anywhere on the site or in briefs.
