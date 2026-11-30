# Brief Construction: Color-Coded Mercatuum Pattern Charts

When constructing a research brief (T10 / T11):
1. Check `data/bars/<KEY>.csv` (from the Mercatuum price store) for the target ticker (`S_<TICKER>` or commodity/index key).
2. Run `python3 pipeline/pattern_charts.py --tickers <TK,...>` to generate a color-coded, color-categorized SVG chart and manifest (`data/briefs/pattern_charts.json`) directly from the recognized chart structures (channels, double bottoms/tops, triangles/wedges, key support/resistance/MA levels, and swing pivots).
3. **Color-Coding & Color-Categorization Rules:**
   - **Emerald (`#1B6E42`):** Support levels, bullish channels, double-bottom structure, swing lows.
   - **Crimson (`#A11A1E`):** Resistance levels, bearish channels, double-top structure, swing highs.
   - **Violet (`#5B21B6`):** Converging triangles, wedges, and range envelopes.
   - **Gilt/Amber (`#A97C36`):** Moving averages (20-SMA, 50-SMA) and reference levels.
   - **Cerulean (`#1D4ED8`):** Regime/momentum indicators and breakout markers.
4. **Reuse Instead of New Capture:** Insert the generated pattern chart (`replaces_new_capture: true`) into the brief in place of requesting or capturing a new chart whenever fresh Mercatuum bar data is already available.
