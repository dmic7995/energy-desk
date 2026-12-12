# Sierra Chart micro layer (order flow) for energy-desk

The plan is to use energy-desk's daily macro setups to choose the instrument, direction and key levels, and her Sierra Chart order-flow method to time entries on the 30-minute and 5-minute charts.

## Files
- `MetricsOutlierMarkerV2.cpp`: her ACSIL study, unchanged.
- `MetricsOutlierZonesV3.cpp`: V3, built on her V2. It draws extending rectangles on delta pushes and erases them once price passes through (see below). Its input metric is Up/Down Volume Difference Bars (study ID 454), whose Close is up volume minus down volume (the bar's delta).

## How her outlier level works
For each bar it takes a rolling window of N bars (her setting is 100) and computes the mean and standard deviation of the metric. It then scores the bar as `pos = (value - mean) / (clamp × sd)`, limited to −1…+1.
- With a clamp of 2 (her setting; the file's default is 2.5), threshold 0.5 means z ≥ 1.0 and threshold 0.75 means z ≥ 1.5.
- The sign gives the direction: buying pushes are positive and selling pushes negative.

## Plan
1. **Macro (energy-desk, daily):** `data/setups.json` gives direction, the level and the ATR stop and target. It also lists the nearby levels in `cluster`.
2. **30-minute map (Sierra):** delta-push rectangles at ≥ 0.5 and ≥ 0.75 that extend to the right, plus volume-profile levels. Keep a zone where it overlaps the macro level.
3. **5-minute trigger (Sierra):** a closed 5-minute bar inside the zone with a delta push in the setup's direction and relative volume above 100%.
4. **Link:** the *Write Bar and Study Data To File* study on both charts writes a text file, and a small Python script on the same computer reads each new row and raises an alert.

## Known limits (checked against Sierra Chart's support board)
- A bar is written only after the next trade arrives. The last bar of a session is not written until the next session opens.
- Hidden subgraphs are not written. The file contains no symbol or bar-period column, so put both in the file name.
- Older versions forced the output into `SierraChart\Data`.
- `.scid` files hold bars only, with no study values.
- Crypto data comes from Binance, Bitfinex, BitMEX and Deribit; Coinbase isn't offered.

## V3: extending zones (`MetricsOutlierZonesV3.cpp`)
**Install:**
1. Copy the file into `SierraChart\ACS_Source`.
2. Go to Analysis >> Build Custom Studies DLL >> Remote Build, then add *Metrics Outlier Zones V3* to the price region.
3. Set **Select Metric Indicator** to *Up/Down Volume Difference Bars → Close*.

| Setting | Default | Meaning |
|---|---|---|
| Rolling Window | 100 bars | Window for the mean and standard deviation |
| Clamp Multiplier | 2.0 | pos = z / clamp, so 0.5 is z ≥ 1.0 and 0.75 is z ≥ 1.5 |
| Zone Threshold A / B | 0.50 / 0.75 | A = lighter zone, B = stronger zone (thicker border) |
| Zone Height | Bar high–low | Or the bar body (open–close) |
| Erase Zone When Price | Trades through | Buying zone: price goes below its low. Selling zone: price goes above its high. "Closes through" waits for a bar close |
| Max Active Zones | 60 | Oldest removed first |
| Show Threshold A Zones | Yes | No = only the stronger B zones |
| Show Marker / Color Candles | No / No | Same as V2, for the same bars |

**Rules:**
- Only closed bars create zones, so nothing flickers while a bar forms.
- A full recalculation redraws the zones from scratch.
- Removing the study deletes its drawings.

**Values for Write Bar and Study Data To File:**
- **Signed Level**: +2 / +1 for buying pushes at B / A, −1 / −2 for selling pushes, 0 for none.
- **Norm Pos** and **Z Score**.

These three are hidden on the chart. If the export file leaves them out, set their Draw Style to *Subgraph Name and Value Labels Only*.

**Checked here:** it compiles (g++ with -Wall, against a stand-in for Sierra's header) and was simulated on synthetic bars covering zone creation for both directions, tier B, a zone erased on the very next bar, erasure on a later drop, and cleanup when the study is removed. It has not yet been compiled in Sierra Chart itself.
