# CL — WTI crude oil: liquidity brief

Jan 1, 2027. Research, not a recommendation. Front-month continuous futures (Yahoo CL=F).

## Where it trades
- Close 80.87 USD/bbl on 2026-12-31.
- Typical daily range (median, 60 sessions) 3.39 (3.77%); last session 4.45; last three sessions' swing 5.46.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $22.3 bn: drains now fall on reserves.
- Reserves $2,954 bn on 2026-12-30 (+43 bn over 4 weeks).
- TGA $925 bn vs Treasury's $1,000 bn assumption for 2027-03-31: $75 bn still to raise (drain).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | -4.7% | 39 | +7.1% | 31 | not significant |
| large net settlement (drain) | event | +2.0% | 39 | +14.5% | 31 | not significant |
| large net settlement (drain) | post | -4.6% | 39 | +3.0% | 31 | not significant |
| large net paydown (add) | pre | +17.3% | 27 | +8.5% | 14 | too few to judge |
| large net paydown (add) | event | +7.8% | 27 | +21.7% | 14 | too few to judge |
| large net paydown (add) | post | -4.6% | 27 | +2.9% | 14 | too few to judge |
| tax due date | pre | -7.2% | 25 | +28.8% | 14 | too few to judge |
| tax due date | event | -5.2% | 25 | +17.9% | 14 | too few to judge |
| tax due date | post | -2.7% | 25 | +5.5% | 14 | too few to judge |
| quarter-end | pre | -7.6% | 19 | -3.9% | 9 | too few to judge |
| quarter-end | event | +16.9% | 19 | +6.6% | 9 | too few to judge |
| quarter-end | post | +17.2% | 19 | +1.6% | 9 | too few to judge |
| month-end | pre | -0.3% | 38 | +5.7% | 22 | not significant |
| month-end | event | +14.6% | 38 | +21.2% | 22 | replicated |
| month-end | post | +3.8% | 38 | +6.5% | 22 | not significant |
| FOMC decision | pre | +2.2% | 39 | +12.3% | 22 | not significant |
| FOMC decision | event | +3.4% | 39 | +10.8% | 22 | not significant |
| FOMC decision | post | +9.3% | 39 | +8.8% | 22 | not significant |
| buyback blackout turns heavy | pre | -3.8% | 19 | +8.8% | 11 | too few to judge |
| buyback blackout turns heavy | event | +5.1% | 19 | +8.5% | 11 | too few to judge |
| buyback blackout turns heavy | post | +0.4% | 19 | +3.0% | 11 | too few to judge |
| buyback window reopens | pre | +11.6% | 19 | +23.7% | 11 | too few to judge |
| buyback window reopens | event | +8.1% | 19 | +11.5% | 11 | too few to judge |
| buyback window reopens | post | +0.9% | 19 | -0.4% | 11 | too few to judge |
| scheduled drains (pooled) | pre | -6.5% | 63 | +11.5% | 39 | not significant |
| scheduled drains (pooled) | event | +4.4% | 63 | +15.2% | 39 | not significant |
| scheduled drains (pooled) | post | +0.5% | 63 | +6.5% | 39 | not significant |

## Next 10 sessions for this contract
- Mon 2027-01-04: no scheduled event.
- Tue 2027-01-05: Treasury settlement, net -$22.0 bn (est.).
- Wed 2027-01-06: no scheduled event.
- Thu 2027-01-07: Treasury settlement, net +$14.0 bn (est.).
- Fri 2027-01-08: no scheduled event.
- Mon 2027-01-11: no scheduled event.
- Tue 2027-01-12: Treasury settlement, net -$18.1 bn (est.).
- Wed 2027-01-13: no scheduled event.
- Thu 2027-01-14: Treasury settlement, net +$14.0 bn (est.).
- Fri 2027-01-15: Treasury settlement; Tax due date, net +$61.0 bn (est.).

## Contract-specific context
- EIA commercial crude stocks (ex-SPR) 428,269 thousand barrels for the week to 2026-12-25, +4,960 on the week, +1.31% against the 5-year average. The weekly report is Wednesday 10:30 AM ET (Thursday after a Monday holiday).

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.