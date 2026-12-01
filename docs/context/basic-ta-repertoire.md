# Basic Technical Analysis Repertoire (`pipeline/basic_ta.py`)

Combines classical technical indicators commonly used in Seeking Alpha equity/commodity notes and broad market analysis across every ticker in `data/stocks.json` (`Coverage`, `Queue`) and `data/lists/tradify247.json` (read-only per R4):

- **Trend & Moving Averages:** `20`, `50`, `100`, and `200`-day Simple Moving Averages (`SMA`), `21`-day `EMA`, distance from `200-SMA` (`%`), and recent `50/200` Golden/Death cross detection.
- **Momentum:** `14`-period `RSI` (with overbought `>=70` / oversold `<=30` flags) and `MACD (12, 26, 9)` line, signal, histogram, and crossover bias.
- **Volatility & Range:** `14`-period `ATR` and `ATR%`, `20`-bar Bollinger Band width and 1-year percentile (flagging `<10th` percentile squeezes), and `52-week` high/low range position (`%`).
- **Structure & Volume:** Recent swing highs/lows (`3`-bar pivots over the last `90` sessions), nearest support/resistance levels, and current volume vs. `20`-day average.

## Usage
```bash
python3 pipeline/basic_ta.py --out data/ta/basic_ta.json
```
