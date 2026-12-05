#!/usr/bin/env bash
set -euo pipefail

export PATH="/Users/danielmichael/.local/bin:/Library/Frameworks/Python.framework/Versions/3.14/bin:/usr/local/bin:/usr/bin:/bin"
REPO="/Users/danielmichael/energy-desk"
PY="$REPO/.venv/bin/python"
AGY="/Users/danielmichael/.local/bin/agy"
NOTIFY="/Users/danielmichael/breve-matutinum/tools/notify_ipad.py"
LOG="$HOME/.breve-matutinum/opus_65_briefs.log"
mkdir -p "$HOME/.breve-matutinum" "$REPO/data/briefs/opus_reviews"

cd "$REPO"

# Prioritized 32 distinct non-pending GICS Energy $65 payout tickers from undercovered-stocks-26-12-04.csv
# (Tier 1 Covered -> Tier 2 Queued -> Tier 3 Stalest & Highest-PV; excludes preferred EBBNF & OTC duplicates SGYEF/OILSF)
BATCHES=(
  "AMPY BDCO EROK CLB"
  "CRC PBT WHK WBI"
  "TTI NBR CNX BKV"
  "TK TBN TGS ESOA"
  "VTOL INVX REX HMH"
  "ANNA XPRO PNRG LODE"
  "VLERF SGY:CA GEI:CA SOIL:CA"
  "RGSI:CA TWMIF PCCYF JRNGF"
)

echo "=== Opus 5.5 Medium Batch Brief Builder (\$65 Energy Undercovered) started $(date) ===" | tee -a "$LOG"
TOTAL=${#BATCHES[@]}
IDX=0
BUILT_COUNT=0

for BATCH in "${BATCHES[@]}"; do
  IDX=$((IDX + 1))
  echo "" | tee -a "$LOG"
  echo ">>> [Batch $IDX/$TOTAL] Processing: $BATCH ($(date))" | tee -a "$LOG"

  # 1. Pull Fincept fundamentals, SEC XBRL, QuantStats, bars, macro deflators
  "$PY" pipeline/fincept_brief_prep.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true

  # 2. Initial Mensura render
  "$PY" pipeline/render_mensura_brief.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true

  # 3. Claude Opus 5.5 Medium editorial synthesis & data-integrity audit
  OPUS_PROMPT="You are running in /Users/danielmichael/energy-desk. For EACH ticker in this batch ($BATCH):
1. Read data/briefs/data/<SAFE_TK>.json (where ':' becomes '_' for Canadian tickers like SGY_CA) — focus on profile, info, ratios, financials, events, sec_xbrl, analytics, and quantstats.
2. Write a concise, deeply stock-specific 2-paragraph Seeking Alpha editorial & thesis-fit synthesis to data/briefs/opus_reviews/<SAFE_TK>.md covering:
   - Paragraph 1: What the business actually owns/operates, its key valuation/cash-flow/leverage posture (citing only exact numbers from the JSON — never invent figures), and any data-integrity caveats (e.g., low-beta CAPM distortion, negative FCF, IFRS/CAD currency reporting, thin analyst coverage, or SEC-vs-vendor gaps).
   - Paragraph 2: Seeking Alpha undercovered thesis-fit framing (\$65 payout tier): what operational or commodity catalyst would re-rate the stock in real (hard-asset/PPI-deflated) terms, and the concrete falsification trigger that breaks the thesis.
3. Strict rules: NO buy/sell recommendations or price targets; plain text paragraphs (no markdown headers, no bullet lists, max ~170 words per file).
4. Write only the .md files in data/briefs/opus_reviews/ and exit cleanly."

  "$AGY" -p "$OPUS_PROMPT" --model claude-opus-5-5-medium --dangerously-skip-permissions 2>&1 | tee -a "$LOG" || true

  # 4. Re-render Mensura HTML dossiers with Opus 5.5 editorial boxes embedded
  "$PY" pipeline/render_mensura_brief.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true
  "$PY" pipeline/stocklist.py 2>&1 | tee -a "$LOG" || true

  # 5. Commit & push batch so W11 Site Publish deploys each batch live
  git pull --rebase --autostash origin main 2>&1 | tee -a "$LOG" || true
  git add data/briefs/ data/fincept/macro_deflators.json data/bars/ data/stocks.json data/_ready/ || true
  if ! git diff --cached --quiet; then
    git commit -m "data(briefs): Opus 5.5 Medium Mensura briefs batch $IDX/$TOTAL ($BATCH)" 2>&1 | tee -a "$LOG" || true
    git push origin main 2>&1 | tee -a "$LOG" || true
  fi
  BUILT_COUNT=$((BUILT_COUNT + 4))
  echo "<<< [Batch $IDX/$TOTAL] Completed & pushed ($BUILT_COUNT/32 tickers)" | tee -a "$LOG"
done

echo "=== Opus 5.5 Medium Batch Brief Builder finished $(date) ===" | tee -a "$LOG"
if [ -f "$NOTIFY" ]; then
  "$PY" "$NOTIFY" \
    --title 'Energy Desk: $65 Undercovered Briefs Ready' \
    --message 'Completed Opus 5.5 Medium Mensura briefs for 32 non-pending $65 Energy tickers. Live on GitHub Pages.' \
    --url "https://dmic7995.github.io/energy-desk/#briefs" \
    --priority default \
    --tags chart_with_upwards_trend || true
fi
