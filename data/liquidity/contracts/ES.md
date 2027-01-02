# ES — E-mini S&P 500: liquidity brief

Jan 1, 2027. Research, not a recommendation. Front-month continuous futures (Yahoo ES=F).

## Where it trades
- Close 7,315.50 index points on 2026-12-31.
- Typical daily range (median, 60 sessions) 119.12 (1.58%); last session 121.50; last three sessions' swing 216.00.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $22.3 bn: drains now fall on reserves.
- Reserves $2,954 bn on 2026-12-30 (+43 bn over 4 weeks).
- TGA $925 bn vs Treasury's $1,000 bn assumption for 2027-03-31: $75 bn still to raise (drain).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | +5.1% | 39 | -11.5% | 31 | not significant |
| large net settlement (drain) | event | +4.9% | 39 | +3.2% | 31 | not significant |
| large net settlement (drain) | post | +8.0% | 39 | -1.0% | 31 | not significant |
| large net paydown (add) | pre | +10.4% | 27 | -9.4% | 14 | too few to judge |
| large net paydown (add) | event | +17.0% | 27 | -4.2% | 14 | too few to judge |
| large net paydown (add) | post | +12.2% | 27 | -9.7% | 14 | too few to judge |
| tax due date | pre | -4.6% | 25 | +12.2% | 14 | too few to judge |
| tax due date | event | -4.6% | 25 | +9.9% | 14 | too few to judge |
| tax due date | post | +12.6% | 25 | -8.9% | 14 | too few to judge |
| quarter-end | pre | -6.3% | 19 | -25.2% | 9 | too few to judge |
| quarter-end | event | +20.4% | 19 | -6.6% | 9 | too few to judge |
| quarter-end | post | +31.3% | 19 | -14.3% | 9 | too few to judge |
| month-end | pre | +12.1% | 38 | -3.1% | 22 | not significant |
| month-end | event | +15.0% | 38 | +15.6% | 22 | not significant |
| month-end | post | +9.0% | 38 | +12.4% | 22 | not significant |
| FOMC decision | pre | -2.8% | 39 | -16.5% | 22 | not significant |
| FOMC decision | event | +27.5% | 39 | +20.0% | 22 | replicated |
| FOMC decision | post | +11.8% | 39 | +2.0% | 22 | not significant |
| buyback blackout turns heavy | pre | -4.8% | 19 | -14.6% | 11 | too few to judge |
| buyback blackout turns heavy | event | +1.7% | 19 | +2.0% | 11 | too few to judge |
| buyback blackout turns heavy | post | +8.5% | 19 | -20.3% | 11 | too few to judge |
| buyback window reopens | pre | +15.6% | 19 | +34.2% | 11 | too few to judge |
| buyback window reopens | event | +4.4% | 19 | +15.2% | 11 | too few to judge |
| buyback window reopens | post | +5.9% | 19 | +5.0% | 11 | too few to judge |
| scheduled drains (pooled) | pre | -0.5% | 63 | -4.1% | 39 | not significant |
| scheduled drains (pooled) | event | +4.3% | 63 | +7.3% | 39 | not significant |
| scheduled drains (pooled) | post | +12.3% | 63 | -1.8% | 39 | not significant |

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
- Buybacks: 39 of 50 of the top 50 are in an estimated blackout (78% of their cap); companies with open windows bought back $93.9 bn over their last four quarters.

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.