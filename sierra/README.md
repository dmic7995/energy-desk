# Sierra Chart micro layer (order flow) for energy-desk

The plan is to use energy-desk's daily macro setups to choose the instrument, direction and key levels, and her Sierra Chart order-flow method to time entries on the 30-minute and 5-minute charts.

## Files
- `MetricsOutlierMarkerV2.cpp`: her ACSIL study, unchanged. Its input metric is Up/Down Volume Difference Bars (study ID 454), whose Close is up volume minus down volume (the bar's delta).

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
