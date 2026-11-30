# Energy Desk (`dmic7995/energy-desk`)

Unified private repository for finance, energy coverage, Seeking Alpha research, and market data (`Tabula Mercatuum`), run by **GitHub Actions (L1)**, **Gemini (L2)**, and **Claude (L3/L4)**.

## Quick Start (One-Time Activation on Mac)
Because GitHub MCP tokens cannot write directly to `.github/workflows/`, the 15 workflow files are staged in `workflows/`. Activate them once on your Mac:
```bash
cd ~
git clone https://github.com/dmic7995/energy-desk.git
cd energy-desk
git lfs install
mkdir -p .github/workflows && mv workflows/*.yml .github/workflows/ && rmdir workflows
git add -A && git commit -m "ci: activate W1-W15 GitHub Actions workflows" && git push
```

Then add repository secrets in **Settings -> Secrets and variables -> Actions**:
- `SEC_USER_AGENT` (your SEC EDGAR contact string; never commit to git)
- `GEMINI_API_KEY` (for L2 Gemini triage, brief drafts, undercovered notes)
- `ANTHROPIC_API_KEY` (optional, if using Claude Code GitHub Action)
- `SITE_DEPLOY_KEY` (optional, if publishing public subset to `dmic7995/energy-desk-site`)

## Key Files
- `TASKS.md` — Full T01–T20 task register (owners, triggers, inputs, outputs, ready flags).
- `CONTRACTS.md` — JSON schemas for every data handoff.
- `GEMINI.md` — Standing rules for Gemini L2 workflows.
- `CLAUDE.md` — Standing rules for Claude L3/L4 workflows.
