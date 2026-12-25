# Brief build through the skill chains (`pipeline/brief_pipeline.py`)

One command builds a brief stage by stage. Each stage is a chain in `.agents/hierarchy.yml`, resolved through `dmic7995/ai-skills-library`, and each ends with a gate that must pass before the next stage.

## Before the first run
1. **Library:** `python3 pipeline/skills_lib.py path` finds `~/ai-skills-library`, or clones it to `.cache/ai-skills-library`. It fetches only the vendor sets listed in `.agents/skills-library.yml` (`vendor/ml4t-skills`).
2. **Check the chains:** `python3 pipeline/skills_lib.py verify` must print `OK`.

## Run
```bash
python3 pipeline/brief_pipeline.py --tickers XOM PSX --plan            # stages, skills, commands; runs nothing
python3 pipeline/brief_pipeline.py --tickers XOM PSX                   # all stages
python3 pipeline/brief_pipeline.py --tickers XOM --from recon          # restart at a stage
python3 pipeline/brief_pipeline.py --tickers XOM --gates-only --keep-going   # gate existing output only
```

| Stage | Chain | Skills (frames of at most 4) | Runs | Gate |
|---|---|---|---|---|
| prep | `brief-prep` | energy-data-pipeline, energy-equity-research, ml4t-validate-data | `fincept_brief_prep.py` | Q1 2018 history floor |
| quant | `brief-quant` | ml4t-transaction-costs, -horizon-design, -triple-barrier, -information-coefficient, -point-in-time, -lookahead-bias | `quants/run_quants.py` | stale or lookahead results fail; writes what each result may be cited as |
| recon | `brief-reconciliation` | energy-equity-research, energy-data-pipeline, brief-reconciliation | `deflator_fit.py`, `build_workbooks_sec.py --keep-deflator` | industry pool, confirmed choices, weights, EPS by CPI only, circularity flags, out-of-sample check of fitted composites, workbook floor |
| dossier | `brief-dossier` | energy-equity-research | `render_mensura_brief.py`, `brief_figures.py` | summary uses the checked deflator |
| draft | `brief-draft` | energy-equity-research, newsletter-review | `multi_model_brief_builder.py` (each part's model gets its stage packets and cite rules) | every number traced to the ticker's files or chart labels; no buy/sell wording; required caveats present; no uncitable quant result |

## What a run leaves
- `data/briefs/runs/<run_id>/`: the packet for each stage, gate reports (`*_gate.json`), logs and `run.json` (library commit, skills, commands, results). This folder is not committed.
- `data/briefs/figures/<TK>.json`: derived figures (shares of revenue, margins, changes, distances from moving averages) that drafts quote instead of computing.
  Its `universe` block places the ticker among listed energy companies (CONTRACTS.md §J): returns, volatility, drawdowns and betas to oil, gas, XLE and the S&P 500, its sector's medians, the gap to each (percentage points; betas as plain differences) and its rank in the sector. A draft citing them gives the date (`as_of`) and sector size (`sector_n`), e.g. "as of 24 December, 12-month return 6.8 points below the median of 22 refiners". Leave the block out of the draft when `stale` or `erratic` is true. Run `universe_metrics.py` first if `as_of` is more than a session old.
- Ready flags `recon` and `briefs-draft` (CONTRACTS.md §A), and one line in `data/runs/task-runs.jsonl` (§G).

## Layout of the rendered brief
One section per topic. §I holds the essay's headline, standfirst and thesis (or the executive scorecard when there's no essay). The essay's company, Financials, Technical Analysis and Conclusions sections open §II Corporate Overview, §III Financials (A. revenue and cash flow, B. the deflated record), §IV Technical Analysis and §VII Conclusions & Outlook, ahead of the charts and tables for the same topic; §V is Valuation and §VI Sources. With an essay present, the generated narrative in each section is labelled "Data-feed readout". `split_sa_essay()` in `render_mensura_brief.py` matches the essay's `## Financials`, `## Technical Analysis` and `## Conclusions and Outlook` headings; the first other `##` section is the company section, and a closing paragraph starting "The thesis" goes to §I. Pages rendered before 25 December 2026 were moved to this layout with `tools/restructure_briefs.py` (safe to run again; joined pages are left alone).

## When a gate fails
Read its report in the run folder, fix the input, then rerun from that stage with `--from`. Don't loosen a gate threshold (`MIN_OBS`, `STALE_DAYS`, the holdout rule) without Daniel's approval.
