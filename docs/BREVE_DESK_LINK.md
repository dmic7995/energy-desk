# Cross-Repo Link: `energy-desk` → `breve-matutinum`

`pipeline/export_desk_index.py` generates `exports/breve/desk_index.json`, a public-safe index of every stock on the Energy Desk (`Coverage` and `Queue` groups from `data/stocks.json`), its latest close from `data/summary.json`, whether a prepared brief PDF (`data/briefs/pdf/`) or workbook (`data/workbooks/xlsx/`) exists, and its pre-filled `brief-request.yml` Issue Form URL.

## Refresh Command (L1)
```bash
python3 pipeline/export_desk_index.py
```

Add `python3 pipeline/export_desk_index.py` to `.github/workflows/export-breve.yml` alongside `pipeline/export_breve.py` so `exports/breve/desk_index.json` refreshes every morning at 6:55 AM ET before Breve Matutinum gathers.
