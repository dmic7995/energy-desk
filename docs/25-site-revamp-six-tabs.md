# 25 — Energy Desk site revamp: six tabs, desk pulse, market analytics

*Merged 2027-01-01 as PR #50 (`dmic7995/energy-desk`). Live at https://dmic7995.github.io/energy-desk/.*

Routed through the skills library: `resolve_chain` route `re53195`, chain `desk-dashboard`. **dashboard-design** led; the ml4t regime and risk principles shaped the numbers; **axe-accessibility** finished the work. The desk's `DESIGN.md` overrides every skill on palette, fonts and tone.

## 1. Tab map (8 → 6)

| Tab | Sections and sub-tabs | Old links that land here |
|---|---|---|
| I. Today | Desk Pulse · Liquidity today · coverage table · briefs · top setups | `#overview` |
| II. Markets | Tabula · Board · Swing Setups · Crypto Tape & Flow | `#markets/setups` |
| III. Energy | Coverage · Inventories · Universe (Factor Betas & VaR moved here) | `#coverage/…`, `#eia`, `#universe/…`, `#risk/factors` |
| IV. Money & Rates | Liquidity (Regime & Calendar · Events & Study · Flows & History · Buyback Windows · Briefs) · Rates, Vol & FX (Curve · Swaps · FX & VaR · Volatility) | `#liquidity`, `#risk/…` |
| V. Research & Briefs | Chart Workbench (Chart · Report-Day Reaction · PPI) · Briefs & Downloads | `#workbench…` (shared `?wb=` charts kept), `#briefs` |
| VI. Operations | Launcher · Status & Run Ledger | `#ops/…` |

On phones, the bottom bar shows Today, Markets, Energy and Money; Research and Operations are in **More**.

## 2. New analytics

Every figure is computed from files the desk commits. Nothing is estimated, and a missing input says so.

**`pipeline/market_stats.py` → `data/markets/stats.json`.** Built at site build time.
- Inputs: final daily bars only, so it matches `summary.json`.
- Moves: yields and swap rates move in basis points; everything else uses percent, with log returns for volatility and z.
- Computed for each of the 174 series:
  - 20- and 60-day realised volatility, annualised.
  - The last move in σ against the previous 60 moves. |z| ≥ 2.5 counts as unusual.
  - 52-week position and the 5-year percentile (needs 250 or more closes).
  - Gaps to the 50- and 200-day averages, and a trend regime (up / down / mixed).
  - Drawdown from the 52-week high.
  - 60-day correlation with WTI and with the S&P 500.
  - A six-month sparkline.
- A cross-asset correlation matrix for 14 benchmarks over 60 days, over 252 days, and the change (shifts of 0.30 or more are ringed).

**`pipeline/desk_pulse.py` → `data/desk/pulse.json`.** Rendered into the page at build time.
- The question it answers: *what is unusual right now, and compared to what?*
- 12 tiles:
  - Money & rates: funding, ON RRP buffer, largest cash drain ahead, 10y–2y slope.
  - Risk & cross-asset: OVX, VIX, unusual moves, whether energy trades with oil.
  - Energy: crude and gas storage surprise, 3-2-1 crack, breadth.
- Each tile shows its baseline, a tone word, its as-of date, a stale flag (inputs older than 8 days) and a link to its detail.
- Tones: *Outside its band*, *Near a band*, *Inside its band*.

**Section additions:**
- Rates → Curve: a curve-shape table (10y–2y, 10y–3m, 30y–5y).
  - Each slope is ranked among daily readings since 2018, with its 4-week change and how long its sign has held.
  - The pulse uses the same arithmetic, so the two agree. On 2026-12-31: +23 bp, 42nd percentile.
- Markets → Setups: stop distance from entry in daily σ. A stop inside 1σ is flagged as within an ordinary day's move.
- Research → Briefs: a readiness funnel over the 62 coverage and queue names: history floor, deflator, summary, published, published within 90 days.
  - Reading on 2027-01-01: 30 of 62 have the complete Q1 2018 history; 57 of 62 have a published brief.

## 3. Interface
- **Jump-to palette:** Ctrl/⌘-K or `/` opens it over every tab, section, series and brief (Preset C, M6).
- **Board:** sortable headers, detail popovers, and trend and unusual-move filters.
- **Phones:** nested sections no longer overflow at 390 px. The chart-set PDF bar is desktop-only; per-card PNG buttons stay.
- **Build fix:** `site/build.py` was missing its `pathlib` import, so the PPI collation step was being skipped. It runs again.

## 4. Readings at the merge (research, not a recommendation)
- Funding: *pressure, at the ceiling*. SOFR 4.20% was 5 bp over IORB 4.15%, and the ON RRP buffer had drained to $22.3 bn. Both were outside their bands in METHOD.md §3.
- Crude stocks: +5.0 MMbbl against a 5-year normal of −1.8 MMbbl for the week (percentile 100 of 11 years).
- Unusual last moves: OVX +3.2σ; US5Y, US2Y and US10Y about +2.6–2.7σ.

## 5. Checks
- `pytest pipeline/tests`: 138 passed.
- `check_history_2018.py`: exit 0.
- `tools/site_quality.py`: **PASS**.
  - 25 views render, and 154 of 154 links open the right tab.
  - Axe: 0 critical or serious issues, in light and dark.
  - Max CLS 0.014; home transfer 935 KB.
  - No overflow at 390 or 320 px.

## 6. Left for later
- Operations reliability and feed-health cards: held back, because Daniel said "not yet".
- Still open from before: the email secrets for the 7:20 brief, stale AETUF bars, SEDAR+ for TSX issuers, and `OILPRICEAPI_KEY` for WCS.

## Files
`pipeline/market_stats.py` · `pipeline/desk_pulse.py` · `site/src/tracker/{market_board,desk_pulse,palette,brief_readiness}.js` · `site/src/app.js` (section groups) · `site/src/index.html` · `site/src/styles.css` · `site/build.py` · `tools/site_quality.py`
