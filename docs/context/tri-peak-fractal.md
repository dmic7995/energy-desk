# Tri-Peak Fractal Pattern (`pipeline/tri_peak_fractal.py`)

Models the three-stage structure across Mercatuum daily bar series (`data/bars/*.csv`):

1. **Three Sequential Descending Peaks ($P_1 > P_2 > P_3$):** Identifies three successive swing highs where each peak is lower than the prior peak.
2. **Bottoming Trough & $46\times k$-Bar Ascent:** Anchors a bottoming trough at or after $P_3$ and checks multi-bar ascents near $46 \times k$ bars ($k \in \{1,\dots,4\}$, i.e., $46, 92, 138, 184$ bars within a configurable tolerance window).
3. **Consolidation & $P_1$ Breakout:** Evaluates range compression/consolidation near the ascent window and flags whether subsequent price action consolidates (`consolidating_for_breakout`) or shatters the level of Peak 1 (`p1_shattered`).

## Color Coding
- **Crimson (`#A11A1E`):** Descending peaks $P_1 > P_2 > P_3$.
- **Blue (`#1D4ED8`):** Bottoming trough anchor.
- **Emerald (`#1B6E42`):** $46 \times k$-bar ascent trajectory.
- **Amber/Gold (`#A97C36`):** Consolidation zone metrics.
- **Violet (`#5B21B6`):** Peak 1 ($P_1$) breakout threshold line.

## Usage
```bash
python3 pipeline/tri_peak_fractal.py --base-cycle 46 --max-mult 4
```
