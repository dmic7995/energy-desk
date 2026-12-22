# Napkin Runbook

## Curation Rules
- Re-prioritize on every read.
- Keep recurring, high-value notes only.
- Max 10 items per category.
- Each item includes date + "Do instead".

## Claimed
- Phase 0 (`revamp/p0-plan-foundation`) — claimed 2026-12-21
- Phase 1 (`revamp/p1-quality-floor`) — claimed 2026-12-21

## Execution & Validation (Highest Priority)
1. **[2026-12-21] Tabula `site/src/tabula/index.html` is SHA-256 pinned in `MANIFEST.json`**
   Do instead: Inject Tabula behavior at build time via `site/build.py` (`inject_tabula_adapter`); only edit `index.html` with explicit approval and update `MANIFEST.json` in the same PR.
2. **[2026-12-21] API WSB data is licensed and gated by two publish switches**
   Do instead: Leave both `API_WSB_PUBLISH` switches off and keep `data/api/` out of `site/dist`.
3. **[2026-12-21] Scheduled GitHub Actions runs start hours late**
   Do instead: Gate scheduled jobs with `pipeline/tz_gate.py --between ... --once-per-session ... --soft` rather than relying on cron wall-clock accuracy.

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
