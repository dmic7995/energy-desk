# Cross-Repository Orchestration Engine (`repos.yml` + `engine.py`)

Lightweight hub-and-spoke layer connecting `dmic7995/energy-desk`, `dmic7995/breve-matutinum`, `dmic7995/Tempus-et-Relativitas`, `dmic7995/Cursus`, and `dmic7995/Token-Analytics` without merging them into a monolith or requiring an always-on cloud server.

## Components
1. `repos.yml` — Central topology & contract registry declaring visibility, upstream/downstream edges, ready-flag locations, disjoint Claude/Gemini staging lanes, and staleness SLA windows.
2. `engine.py` — Zero-dependency Python CLI (`check-ready`, `emit-chunk`, `pending`, `gate`, `export-breve-sync`, `healthcheck`) that handles deterministic routing, mutual Claude/Gemini sign-off gates, `Breve` export syncs, and staleness checks with zero LLM tokens.
3. `CLAUDE_SOP.md` — Standardized 6-step execution procedure for every Claude Cloud (`L3`) and Claude Mac (`L4`) run across all linked repos.

## Quick Usage
```bash
# Check overall health and ready flags across local clones
python3 tools/engine/engine.py healthcheck --base-dir ~

# Check if a specific upstream stage is ready and fresh
python3 tools/engine/engine.py check-ready --repo-dir ~/energy-desk --stage breve-export --max-age-hours 26

# Emit a raw collection chunk (Claude collect lane)
python3 tools/engine/engine.py emit-chunk --repo-dir ~/energy-desk --batch 2026-12-02 --source wire --input /tmp/wire.json

# Record mutual cross-check sign-off (Claude verifying Gemini or Gemini verifying Claude)
python3 tools/engine/engine.py gate --repo-dir ~/Tempus-et-Relativitas --batch 2026-12-02 --reviewer claude --subject gemini --status approved --notes "Verified against pre-1955 sources"

# Sync Energy Desk exports into Breve Matutinum locally
python3 tools/engine/engine.py export-breve-sync --energy-dir ~/energy-desk --breve-dir ~/breve-matutinum
```
