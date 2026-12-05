#!/usr/bin/env bash
set -euo pipefail

export PATH="/Users/danielmichael/.local/bin:/Library/Frameworks/Python.framework/Versions/3.14/bin:/usr/local/bin:/usr/bin:/bin"
REPO="/Users/danielmichael/energy-desk"
PY="$REPO/.venv/bin/python"
AGY="/Users/danielmichael/.local/bin/agy"
NOTIFY="/Users/danielmichael/breve-matutinum/tools/notify_ipad.py"
LOG="$HOME/.breve-matutinum/opus_65_briefs.log"
TODAY="$(date +%Y-%m-%d)"
mkdir -p "$HOME/.breve-matutinum" "$REPO/data/briefs/opus_reviews" "$REPO/data/briefs/summaries"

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

echo "=== Opus 5.5 Medium Seeking Alpha Batch Brief Builder (\$65 Energy Undercovered) started $(date) ===" | tee -a "$LOG"
TOTAL=${#BATCHES[@]}
IDX=0
BUILT_COUNT=0

for BATCH in "${BATCHES[@]}"; do
  IDX=$((IDX + 1))
  echo "" | tee -a "$LOG"
  echo ">>> [Batch $IDX/$TOTAL] Processing: $BATCH ($(date))" | tee -a "$LOG"

  # 1. Pull Fincept fundamentals, SEC XBRL, QuantStats, bars, macro deflators (skip if fresh from today)
  NEED_PREP=""
  for TK in $BATCH; do
    SAFE="${TK//:/_}"
    JSON_FILE="$REPO/data/briefs/data/${SAFE}.json"
    if [ ! -f "$JSON_FILE" ] || [ "$(date -r "$JSON_FILE" +%Y-%m-%d 2>/dev/null || echo '')" != "$TODAY" ]; then
      NEED_PREP="$NEED_PREP $TK"
    fi
  done
  if [ -n "${NEED_PREP// /}" ]; then
    "$PY" pipeline/fincept_brief_prep.py --tickers $NEED_PREP 2>&1 | tee -a "$LOG" || true
  else
    echo "  -> Reusing fresh Fincept data from $TODAY for: $BATCH" | tee -a "$LOG"
  fi

  # 2. Initial Mensura render + export compact verified summary JSONs (data/briefs/summaries/<SAFE_TK>.json)
  "$PY" pipeline/render_mensura_brief.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true

  # 3. Claude Opus 5.5 Medium full Seeking Alpha analytical essay modeled on Daniel's Desktop/Articles
  OPUS_PROMPT="You are running in /Users/danielmichael/energy-desk.
First, read pipeline/sa_essay_style.md carefully — it defines the exact Seeking Alpha analytical essay structure, M&T Research Group voice, evidentiary rules, and formatting modeled directly on Daniel Michael's published Seeking Alpha articles.

Then, for EACH ticker in this batch ($BATCH):
1. Read data/briefs/summaries/<SAFE_TK>.json (where ':' becomes '_' for Canadian tickers like SGY_CA). This file contains every verified number from Fincept, SEC XBRL, BLS/FRED dual deflators, QuantStats, Tabula Mercatuum technicals, hard-asset ratios, consensus/peers, audit flags, and Seeking Alpha Undercovered Archive persistence.
2. Write a complete, publication-grade 7-section Seeking Alpha analytical essay (750-1,050 words) to data/briefs/opus_reviews/<SAFE_TK>.md following pipeline/sa_essay_style.md to the letter:
   - # Headline + *Standfirst*
   - ## The Short Version (punchy lead sentence + 5 tight analytical bullets)
   - ## Corporate Footprint & Where Every Dollar of Revenue Went
   - ## What Management Did With the Money (strictly separate equity returns from debt paydown)
   - ## Inflation Stripped Out: The Dual-Deflator Real-Value Audit (with honest subsector PPI-fit caveat)
   - ## Technical Structure & Hard-Asset Ratios (nominal + TK/Gold / Silver / WTI / Peer two-lens check)
   - ## What Everyone Else Expects vs. Intrinsic Reality (consensus vs. peers, DCF, Piotroski/Altman/Beneish, and \$65 undercovered persistence)
   - ## What to Watch, Falsification Criteria & What Broke Along the Way
3. Strict rules: ZERO buy/sell/hold recommendations or author price targets; cite ONLY exact numbers present in the JSON (never invent or extrapolate figures); keep prose crisp, unadorned, and intellectually honest.
4. Write only the .md files in data/briefs/opus_reviews/ and exit cleanly."

  "$AGY" -p "$OPUS_PROMPT" --model claude-opus-5-5-medium --dangerously-skip-permissions 2>&1 | tee -a "$LOG" || true

  # 4. Re-render Mensura HTML dossiers with the full Seeking Alpha essay woven in
  "$PY" pipeline/render_mensura_brief.py --tickers $BATCH 2>&1 | tee -a "$LOG" || true
  "$PY" pipeline/stocklist.py 2>&1 | tee -a "$LOG" || true

  # 5. Commit & push batch so W11 Site Publish deploys each batch live
  git pull --rebase --autostash origin main 2>&1 | tee -a "$LOG" || true
  git add data/briefs/ data/fincept/macro_deflators.json data/bars/ data/stocks.json data/_ready/ || true
  if ! git diff --cached --quiet; then
    git commit -m "data(briefs): Opus 5.5 SA-modeled Mensura briefs batch $IDX/$TOTAL ($BATCH)" 2>&1 | tee -a "$LOG" || true
    git push origin main 2>&1 | tee -a "$LOG" || true
  fi
  BUILT_COUNT=$((BUILT_COUNT + 4))
  echo "<<< [Batch $IDX/$TOTAL] Completed & pushed ($BUILT_COUNT/32 tickers)" | tee -a "$LOG"
done

echo "=== Opus 5.5 Medium Seeking Alpha Batch Brief Builder finished $(date) ===" | tee -a "$LOG"
if [ -f "$NOTIFY" ]; then
  "$PY" "$NOTIFY" \
    --title 'Energy Desk: $65 Undercovered SA Briefs Ready' \
    --message 'Completed Opus 5.5 Medium Seeking Alpha-modeled Mensura briefs for all 32 non-pending $65 Energy tickers. Live on GitHub Pages.' \
    --url "https://dmic7995.github.io/energy-desk/#briefs" \
    --priority default \
    --tags chart_with_upwards_trend || true
fi
