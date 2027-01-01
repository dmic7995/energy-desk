# NQ — E-mini Nasdaq-100: liquidity brief

Jan 1, 2027. Research, not a recommendation. Front-month continuous futures (Yahoo NQ=F).

## Where it trades
- Close 27,493.25 index points on 2026-12-31.
- Typical daily range (median, 60 sessions) 694.12 (2.52%); last session 617.00; last three sessions' swing 995.25.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $22.3 bn: drains now fall on reserves.
- Reserves $2,954 bn on 2026-12-30 (+43 bn over 4 weeks).
- TGA $925 bn vs Treasury's $1,000 bn assumption for 2027-03-31: $75 bn still to raise (drain).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | +2.0% | 39 | -12.6% | 31 | not significant |
| large net settlement (drain) | event | -1.3% | 39 | +4.5% | 31 | not significant |
| large net settlement (drain) | post | +3.6% | 39 | -1.1% | 31 | not significant |
| large net paydown (add) | pre | +4.1% | 27 | -8.0% | 14 | too few to judge |
| large net paydown (add) | event | +7.1% | 27 | -9.3% | 14 | too few to judge |
| large net paydown (add) | post | +1.2% | 27 | -8.7% | 14 | too few to judge |
| tax due date | pre | -3.6% | 25 | +2.0% | 14 | too few to judge |
| tax due date | event | -6.5% | 25 | +4.3% | 14 | too few to judge |
| tax due date | post | +5.6% | 25 | -8.4% | 14 | too few to judge |
| quarter-end | pre | -2.8% | 19 | -24.3% | 9 | too few to judge |
| quarter-end | event | +8.3% | 19 | -4.9% | 9 | too few to judge |
| quarter-end | post | +23.0% | 19 | -15.2% | 9 | too few to judge |
| month-end | pre | +13.1% | 38 | +3.8% | 22 | not significant |
| month-end | event | +7.6% | 38 | +14.8% | 22 | not significant |
| month-end | post | +5.8% | 38 | +12.3% | 22 | not significant |
| FOMC decision | pre | +2.7% | 39 | -11.0% | 22 | not significant |
| FOMC decision | event | +18.9% | 39 | +13.4% | 22 | replicated |
| FOMC decision | post | +8.3% | 39 | +3.6% | 22 | not significant |
| buyback blackout turns heavy | pre | -5.2% | 19 | -18.5% | 11 | too few to judge |
| buyback blackout turns heavy | event | -3.6% | 19 | -4.5% | 11 | too few to judge |
| buyback blackout turns heavy | post | +0.9% | 19 | -18.9% | 11 | too few to judge |
| buyback window reopens | pre | +17.6% | 19 | +31.9% | 11 | too few to judge |
| buyback window reopens | event | -1.9% | 19 | +12.8% | 11 | too few to judge |
| buyback window reopens | post | +3.4% | 19 | +1.2% | 11 | too few to judge |
| scheduled drains (pooled) | pre | -0.1% | 63 | -5.9% | 39 | not significant |
| scheduled drains (pooled) | event | -0.0% | 63 | +6.1% | 39 | not significant |
| scheduled drains (pooled) | post | +9.0% | 63 | -2.2% | 39 | not significant |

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
- Buybacks: 13 of 22 of the Nasdaq-listed members of the top 50 (a proxy for Nasdaq-100 weight) are in an estimated blackout (70% of their cap); companies with open windows bought back $93.9 bn over their last four quarters.

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.