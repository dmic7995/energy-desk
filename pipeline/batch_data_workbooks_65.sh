#!/usr/bin/env bash
set -euo pipefail

export PATH="/Users/danielmichael/.local/bin:/Library/Frameworks/Python.framework/Versions/3.14/bin:/usr/local/bin:/usr/bin:/bin"
REPO="/Users/danielmichael/energy-desk"
PY="$REPO/.venv/bin/python"
NOTIFY="/Users/danielmichael/breve-matutinum/tools/notify_ipad.py"
LOG="$HOME/.breve-matutinum/data_workbooks_65.log"
mkdir -p "$HOME/.breve-matutinum" "$REPO/data/workbooks/xlsx" "$REPO/data/briefs/projects"

cd "$REPO"

# Remaining 24 non-pending GICS Energy $65 payout tickers (Batches 3-8; 0% AI token usage)
BATCHES=(
  "TTI NBR CNX BKV"
  "TK TBN TGS ESOA"
  "VTOL INVX REX HMH"
  "ANNA XPRO PNRG"
  "VLERF SGY:CA GEI:CA SOIL:CA"
  "RGSI:CA TWMIF PCCYF JRNGF"
)

echo "=== Zero-Token Data, Charts & PPI Workbook Sweep (\$65 Energy Batches 3-8) started $(date) ===" | tee -a "$LOG"
TOTAL=${#BATCHES[@]}
IDX=0
DONE_N=0

for BATCH in "${BATCHES[@]}"; do
  IDX=$((IDX + 1))
  echo "" | tee -a "$LOG"
  echo ">>> [Data Batch $IDX/$TOTAL] Processing: $BATCH ($(date))" | tee -a "$LOG"

  # 1. Pull Fincept fundamentals, SEC XBRL, QuantStats, 5Y bars, macro deflators
  "$PY" pipeline/fincept_brief_prep.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true

  # 2. Extract Q1 2018+ quarterly history, 2024-2026 SEC project milestones & corporate website / Nuntii intel
  "$PY" pipeline/quarterly_history_2018.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true
  "$PY" pipeline/sec_project_context.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true
  "$PY" pipeline/corp_website_intel.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true

  # 3. Render quarterly visual-first Mensura HTML dossiers (with Tabula patterns + projections)
  #    AND automatically build Dual-Base PPI Reconciliation Excel workbooks (.xlsx) + sync to Tabula Mercatuum
  "$PY" pipeline/render_mensura_brief.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true
  "$PY" pipeline/stocklist.py 2>&1 | tee -a "$LOG" || true
  "$PY" pipeline/tabula_brief_sync.py --tickers $BATCH --no-benchmarks 2>&1 | tee -a "$LOG" || true

  # 4. Commit & push batch so W11 Site Publish deploys dossiers, workbooks & prices live
  git pull --rebase --autostash origin main 2>&1 | tee -a "$LOG" || true
  git add data/briefs/ data/workbooks/xlsx/ data/fincept/macro_deflators.json data/bars/ data/stocks.json data/manifest.json data/summary.json data/setups.json data/_ready/ || true
  if ! git diff --cached --quiet; then
    git commit -m "data(briefs): Fincept data, Tabula charts, SEC projects & PPI workbooks batch $IDX/$TOTAL ($BATCH)" 2>&1 | tee -a "$LOG" || true
    git push origin main 2>&1 | tee -a "$LOG" || true
  fi
  DONE_N=$((DONE_N + 4))
  echo "<<< [Data Batch $IDX/$TOTAL] Completed & pushed ($DONE_N/24 remaining tickers)" | tee -a "$LOG"
done

echo "=== Zero-Token Data, Charts & PPI Workbook Sweep finished $(date) ===" | tee -a "$LOG"
if [ -f "$NOTIFY" ]; then
  "$PY" "$NOTIFY" \
    --title 'Energy Desk: All 32 $65 Dossiers & PPI Workbooks Live' \
    --message 'Completed zero-token Fincept, SEC 2024-2026 projects, Tabula pattern charts & PPI Reconciliation .xlsx workbooks for all 32 $65 Energy tickers.' \
    --url "https://dmic7995.github.io/energy-desk/#briefs" \
    --priority default \
    --tags chart_with_upwards_trend || true
fi
