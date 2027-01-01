# GC — Gold: liquidity brief

Jan 1, 2027. Research, not a recommendation. Front-month continuous futures (Yahoo GC=F).

## Where it trades
- Close 3,596.7 USD/oz on 2026-12-31.
- Typical daily range (median, 60 sessions) 85.8 (2.16%); last session 86.6; last three sessions' swing 118.3.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $22.3 bn: drains now fall on reserves.
- Reserves $2,954 bn on 2026-12-30 (+43 bn over 4 weeks).
- TGA $925 bn vs Treasury's $1,000 bn assumption for 2027-03-31: $75 bn still to raise (drain).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | +6.4% | 38 | -0.4% | 31 | not significant |
| large net settlement (drain) | event | +5.2% | 38 | +0.2% | 31 | not significant |
| large net settlement (drain) | post | +5.8% | 38 | +10.8% | 31 | not significant |
| large net paydown (add) | pre | +4.2% | 26 | -2.1% | 14 | too few to judge |
| large net paydown (add) | event | +11.7% | 26 | +5.2% | 14 | too few to judge |
| large net paydown (add) | post | -7.2% | 26 | -2.2% | 14 | too few to judge |
| tax due date | pre | -4.1% | 24 | +6.4% | 14 | too few to judge |
| tax due date | event | +7.3% | 24 | -6.9% | 14 | too few to judge |
| tax due date | post | -9.2% | 24 | -0.9% | 14 | too few to judge |
| quarter-end | pre | +3.1% | 19 | +15.8% | 9 | too few to judge |
| quarter-end | event | +27.3% | 19 | +3.6% | 9 | too few to judge |
| quarter-end | post | +18.3% | 19 | +1.6% | 9 | too few to judge |
| month-end | pre | -1.9% | 37 | -1.2% | 22 | not significant |
| month-end | event | +16.5% | 37 | +20.1% | 22 | not significant |
| month-end | post | +12.5% | 37 | +16.4% | 22 | not significant |
| FOMC decision | pre | -15.8% | 38 | -14.8% | 22 | not significant |
| FOMC decision | event | +22.6% | 38 | +30.3% | 22 | not significant |
| FOMC decision | post | +10.2% | 38 | +3.8% | 22 | not significant |
| buyback blackout turns heavy | pre | -13.3% | 19 | -15.9% | 11 | too few to judge |
| buyback blackout turns heavy | event | -9.4% | 19 | -4.7% | 11 | too few to judge |
| buyback blackout turns heavy | post | +2.8% | 19 | +0.1% | 11 | too few to judge |
| buyback window reopens | pre | +8.8% | 17 | +17.8% | 11 | too few to judge |
| buyback window reopens | event | +10.5% | 17 | +12.8% | 11 | too few to judge |
| buyback window reopens | post | +24.6% | 17 | +15.0% | 11 | too few to judge |
| scheduled drains (pooled) | pre | +0.4% | 60 | +3.3% | 39 | not significant |
| scheduled drains (pooled) | event | +12.8% | 60 | +0.6% | 39 | not significant |
| scheduled drains (pooled) | post | +3.2% | 60 | +9.3% | 39 | not significant |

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
- Dollar index 107.00 on 2026-12-30.

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.