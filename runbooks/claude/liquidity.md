# Runbook — Liquidity desk (W19)

Skill: `liquidity-desk`. Method: `research/liquidity/METHOD.md`. Contract: CONTRACTS.md §L.

1. **Morning (weekdays, due 7:20 AM CT).** A Claude scheduled task dispatches `W19` with `mode=morning`. GitHub crons at 7:22 CST and 7:22 CDT are the backup. The email goes once per day (`brief/sent.json`), so a backup run after a dispatched one sends nothing. To run it by hand: `gh workflow run liquidity.yml -R dmic7995/energy-desk -f mode=morning -f send_mail=true`.
2. **Evening build.** Fetch everything, rebuild the SEC buyback windows, rerun the study and every brief: `-f mode=build`, about 25 minutes the first time and less with the SEC cache.
3. **Contract briefs through the chains:** `python3 pipeline/brief_pipeline.py --kind contract --tickers ES NQ CL GC ZN 6J`. Stages: liqdata, buybacks, study, contract. A failed gate stops the run.
4. **Equity briefs** now have a `liquidity` stage between dossier and draft: `python3 pipeline/brief_pipeline.py --tickers XOM`. The draft may cite figures in `data/briefs/liquidity/<TK>.json`.
5. **Priority.** `python -m pipeline.liquidity.briefs priority` writes `data/lists/priority.json` and reorders `data/stocks.json` (no entry added or removed). Brief queues and the Briefs tab follow that order.
6. **After each quarterly refunding** (early Feb, May, Aug, Nov), add Treasury's new end-of-quarter cash assumptions to `research/liquidity/treasury_targets.json`, with the press-release URL.
7. **Never** edit `research/liquidity/prereg.yml` without Daniel's approval and a new lock. Never print or commit an email address.
