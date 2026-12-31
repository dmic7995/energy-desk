# NQ — E-mini Nasdaq-100: liquidity brief

Dec 31, 2026. Research, not a recommendation. Front-month continuous futures (Yahoo NQ=F).

## Where it trades
- Close 27,819.25 index points on 2026-12-30.
- Typical daily range (median, 60 sessions) 694.12 (2.52%); last session 565.00; last three sessions' swing 652.00.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $0.6 bn: drains now fall on reserves.
- Reserves $3,006 bn on 2026-12-23 (+77 bn over 4 weeks).
- TGA $914 bn vs Treasury's $850 bn assumption for 2026-12-31: $64 bn to run down (adds).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | -5.3% | 40 | -10.3% | 32 | not significant |
| large net settlement (drain) | event | -7.4% | 40 | +9.7% | 32 | not significant |
| large net settlement (drain) | post | -0.7% | 40 | +6.5% | 32 | not significant |
| large net paydown (add) | pre | +9.7% | 33 | -2.3% | 23 | not significant |
| large net paydown (add) | event | +13.8% | 33 | -8.7% | 23 | not significant |
| large net paydown (add) | post | +2.2% | 33 | -2.7% | 23 | not significant |
| tax due date | pre | -2.0% | 25 | +3.3% | 13 | too few to judge |
| tax due date | event | -6.7% | 25 | +6.3% | 13 | too few to judge |
| tax due date | post | +4.1% | 25 | -1.8% | 13 | too few to judge |
| quarter-end | pre | -1.5% | 21 | -23.8% | 9 | too few to judge |
| quarter-end | event | +5.8% | 21 | -3.5% | 9 | too few to judge |
| quarter-end | post | +17.8% | 21 | -14.7% | 9 | too few to judge |
| month-end | pre | +11.9% | 38 | +4.9% | 22 | not significant |
| month-end | event | +6.7% | 38 | +20.0% | 21 | not significant |
| month-end | post | +5.2% | 38 | +14.8% | 21 | not significant |
| FOMC decision | pre | +1.6% | 39 | -7.8% | 21 | not significant |
| FOMC decision | event | +18.2% | 39 | +15.5% | 21 | replicated |
| FOMC decision | post | +8.1% | 39 | +6.6% | 21 | not significant |
| buyback blackout turns heavy | pre | -6.1% | 19 | -15.3% | 10 | too few to judge |
| buyback blackout turns heavy | event | -3.3% | 19 | +1.8% | 10 | too few to judge |
| buyback blackout turns heavy | post | +1.7% | 19 | -13.1% | 10 | too few to judge |
| buyback window reopens | pre | +15.4% | 19 | +36.5% | 11 | too few to judge |
| buyback window reopens | event | -6.0% | 19 | +10.4% | 11 | too few to judge |
| buyback window reopens | post | +3.9% | 19 | +1.2% | 11 | too few to judge |
| scheduled drains (pooled) | pre | -2.2% | 65 | -4.0% | 39 | not significant |
| scheduled drains (pooled) | event | -2.8% | 65 | +11.0% | 39 | not significant |
| scheduled drains (pooled) | post | +6.0% | 65 | +6.4% | 39 | not significant |

## Next 10 sessions for this contract
- Thu 2026-12-31: Treasury settlement; Year-end, net +$61.7 bn (announced).
- Mon 2027-01-04: no scheduled event.
- Tue 2027-01-05: Treasury settlement, net -$3.8 bn (announced).
- Wed 2027-01-06: no scheduled event.
- Thu 2027-01-07: Treasury settlement, net +$20.9 bn (announced).
- Fri 2027-01-08: no scheduled event.
- Mon 2027-01-11: no scheduled event.
- Tue 2027-01-12: Treasury settlement, net -$0.9 bn (est.).
- Wed 2027-01-13: no scheduled event.
- Thu 2027-01-14: Treasury settlement, net +$19.8 bn (est.).

## Contract-specific context
- Buybacks: 13 of 22 of the Nasdaq-listed members of the top 50 (a proxy for Nasdaq-100 weight) are in an estimated blackout (70% of their cap); companies with open windows bought back $93.0 bn over their last four quarters.

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.