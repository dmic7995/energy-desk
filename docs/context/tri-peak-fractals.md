# Tri-Peak Fractal Pattern Tool (`pipeline/tri_peak_fractals.py`)

Identifies three-swing structural formations (`H-L-H-L-H` tri-peak tops and `L-H-L-H-L` tri-peak bases) across Mercatuum bar histories (`data/bars/<KEY>.csv`), classifies their progression, measures baseline/neckline breakout status and range projections, and renders color-coded SVGs (`data/briefs/charts/<KEY>_tri_peak.svg`).

## Structure Types & Color Coding
- **Tri-Peak Tops (`H1 - L1 - H2 - L2 - H3`) — Crimson (`#A11A1E`):** Ascending three drives, level/triple top, crowned/head-and-shoulders-like peak progression, or descending/distribution peaks; watches breakdown below the intervening trough neckline (`#5B21B6`) and projects measured downside (`#1D4ED8`).
- **Tri-Peak Bases (`L1 - H1 - L2 - H2 - L3`) — Emerald (`#1B6E42`):** Descending three drives, level/triple bottom, inverted crown/inverse-H&S-like base, or ascending accumulation lows; watches breakout above the intervening peak neckline (`#5B21B6`) and projects measured upside (`#1D4ED8`).

## Usage
```bash
python3 pipeline/tri_peak_fractals.py --tickers PSX,VLO,RRC,LNG,WTI,GOLD --out-json data/ta/tri_peak_fractals.json
```
