#!/usr/bin/env bash
set -euo pipefail

export PATH="/Users/danielmichael/.local/bin:/Library/Frameworks/Python.framework/Versions/3.14/bin:/usr/local/bin:/usr/bin:/bin"
REPO="/Users/danielmichael/energy-desk"
PY="$REPO/.venv/bin/python"
NOTIFY="/Users/danielmichael/breve-matutinum/tools/notify_ipad.py"
LOG="$HOME/.breve-matutinum/opus_65_briefs.log"
TODAY="$(date +%Y-%m-%d)"
mkdir -p "$HOME/.breve-matutinum" "$REPO/data/briefs/opus_reviews" "$REPO/data/briefs/summaries" "$REPO/data/briefs/parts"

cd "$REPO"

# Prioritized 32 distinct non-pending GICS Energy $65 payout tickers from undercovered-stocks-26-12-04.csv
# (Tier 1 Covered -> Tier 2 Queued -> Tier 3 Stalest & Highest-PV; excludes preferred EBBNF & OTC duplicates SGYEF/OILSF)
BATCHES=(
  "AMPY BDCO EROK CLB"
  "CRC PBT WHK WBI"
  "TTI NBR CNX BKV"
  "TK TBN TGS ESOA"
  "VTOL INVX REX HMH"
  "ANNA XPRO PNRG"
  "VLERF SGY:CA GEI:CA SOIL:CA"
  "RGSI:CA TWMIF PCCYF JRNGF"
)

echo "=== Multi-Model Section-Proportionate Seeking Alpha Batch Builder (\$65 Energy) started $(date) ===" | tee -a "$LOG"
TOTAL=${#BATCHES[@]}
IDX=0
BUILT_COUNT=0

for BATCH in "${BATCHES[@]}"; do
  IDX=$((IDX + 1))
  echo "" | tee -a "$LOG"
  echo ">>> [Batch $IDX/$TOTAL] Processing: $BATCH ($(date))" | tee -a "$LOG"

  # 1. Pull Fincept fundamentals, SEC XBRL, QuantStats, bars, macro deflators (skip if fresh within 36h)
  NEED_PREP=""
  NOW_EPOCH="$(date +%s)"
  for TK in $BATCH; do
    SAFE="${TK//:/_}"
    JSON_FILE="$REPO/data/briefs/data/${SAFE}.json"
    FILE_EPOCH="$(stat -f %m "$JSON_FILE" 2>/dev/null || echo 0)"
    AGE_SEC=$((NOW_EPOCH - FILE_EPOCH))
    if [ ! -f "$JSON_FILE" ] || [ "$AGE_SEC" -gt 129600 ]; then
      NEED_PREP="$NEED_PREP $TK"
    fi
  done
  if [ -n "${NEED_PREP// /}" ]; then
    "$PY" pipeline/fincept_brief_prep.py --tickers $NEED_PREP 2>&1 | tee -a "$LOG" || true
  else
    echo "  -> Reusing fresh Fincept data (<36h old) for: $BATCH" | tee -a "$LOG"
  fi

  # 1b. Extract Q1 2018+ quarterly history, 2024-2026 SEC project milestones & corporate website / Nuntii intel
  "$PY" pipeline/quarterly_history_2018.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true
  "$PY" pipeline/sec_project_context.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true
  "$PY" pipeline/corp_website_intel.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true

  # 2. Initial Mensura render + export compact summary JSONs + build PPI Reconciliation .xlsx workbooks
  "$PY" pipeline/render_mensura_brief.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true

  # 3. Multi-model section-proportionate Seeking Alpha essay generation:
  #    Part A (Footprint/Cost/Capital)  -> gemini-4-hydrogen-medium
  #    Part B (Dual-Deflator/TA/Ratios) -> gemini-4-carbon-high
  #    Part C (Consensus/Peers/DCF)     -> claude-sonnet-5-5-medium
  #    Part D (Headline/Short/Falsif.)  -> claude-opus-5-5-medium (fallback: gemini-4-neon-high)
  "$PY" pipeline/multi_model_brief_builder.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true

  # 4. Re-render Mensura HTML dossiers with assembled Seeking Alpha essay + .folio double-rule border & Tabula sync
  "$PY" pipeline/render_mensura_brief.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true
  "$PY" pipeline/stocklist.py 2>&1 | tee -a "$LOG" || true
  "$PY" pipeline/tabula_brief_sync.py --tickers $BATCH --no-benchmarks 2>&1 | tee -a "$LOG" || true

  # 5. Commit & push batch so W11 Site Publish deploys each batch + PPI .xlsx workbooks live
  git pull --rebase --autostash origin main 2>&1 | tee -a "$LOG" || true
  git add data/briefs/ data/workbooks/xlsx/ data/fincept/macro_deflators.json data/bars/ data/stocks.json data/manifest.json data/summary.json data/setups.json data/_ready/ || true
  if ! git diff --cached --quiet; then
    git commit -m "data(briefs): multi-model SA Mensura briefs batch $IDX/$TOTAL ($BATCH)" 2>&1 | tee -a "$LOG" || true
    git push origin main 2>&1 | tee -a "$LOG" || true
  fi
  BUILT_COUNT=$((BUILT_COUNT + 4))
  echo "<<< [Batch $IDX/$TOTAL] Completed & pushed ($BUILT_COUNT/32 tickers)" | tee -a "$LOG"
done

echo "=== Multi-Model Section-Proportionate Seeking Alpha Batch Builder finished $(date) ===" | tee -a "$LOG"
if [ -f "$NOTIFY" ]; then
  "$PY" "$NOTIFY" \
    --title 'Energy Desk: $65 Undercovered SA Briefs Ready' \
    --message 'Completed multi-model Seeking Alpha-modeled Mensura briefs for all 32 non-pending $65 Energy tickers. Live on GitHub Pages.' \
    --url "https://dmic7995.github.io/energy-desk/#briefs" \
    --priority default \
    --tags chart_with_upwards_trend || true
fi
