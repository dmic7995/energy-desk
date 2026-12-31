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
| large net settlement (drain) | pre | -5.0% | 40 | -10.3% | 32 | not significant |
| large net settlement (drain) | event | -7.3% | 40 | +9.5% | 32 | not significant |
| large net settlement (drain) | post | -0.9% | 40 | +6.4% | 32 | not significant |
| large net paydown (add) | pre | +10.7% | 34 | -2.4% | 23 | not significant |
| large net paydown (add) | event | +13.7% | 34 | -8.3% | 23 | not significant |
| large net paydown (add) | post | +1.7% | 34 | -1.9% | 23 | not significant |
| tax due date | pre | -1.7% | 25 | +3.7% | 13 | too few to judge |
| tax due date | event | -6.7% | 25 | +6.7% | 13 | too few to judge |
| tax due date | post | +4.1% | 25 | -0.5% | 13 | too few to judge |
| quarter-end | pre | -1.3% | 21 | -23.6% | 9 | too few to judge |
| quarter-end | event | +6.1% | 21 | -3.8% | 9 | too few to judge |
| quarter-end | post | +17.6% | 21 | -14.6% | 9 | too few to judge |
| month-end | pre | +12.1% | 38 | +5.0% | 22 | not significant |
| month-end | event | +6.6% | 38 | +19.9% | 21 | not significant |
| month-end | post | +5.3% | 38 | +14.8% | 21 | not significant |
| FOMC decision | pre | +1.8% | 39 | -7.5% | 21 | not significant |
| FOMC decision | event | +18.2% | 39 | +16.1% | 21 | replicated |
| FOMC decision | post | +8.1% | 39 | +7.5% | 21 | not significant |
| buyback blackout turns heavy | pre | -5.9% | 19 | -15.0% | 10 | too few to judge |
| buyback blackout turns heavy | event | -3.3% | 19 | +2.7% | 10 | too few to judge |
| buyback blackout turns heavy | post | +1.8% | 19 | -11.9% | 10 | too few to judge |
| buyback window reopens | pre | +16.4% | 19 | +34.4% | 11 | too few to judge |
| buyback window reopens | event | -4.2% | 19 | +14.4% | 11 | too few to judge |
| buyback window reopens | post | +3.1% | 19 | +2.8% | 11 | too few to judge |
| scheduled drains (pooled) | pre | -1.9% | 65 | -3.8% | 39 | not significant |
| scheduled drains (pooled) | event | -2.7% | 65 | +11.1% | 39 | not significant |
| scheduled drains (pooled) | post | +5.9% | 65 | +6.8% | 39 | not significant |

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
- Buybacks: 13 of 22 of the Nasdaq-listed members of the top 50 (a proxy for Nasdaq-100 weight) are in an estimated blackout (70% of their cap); companies with open windows bought back $93.9 bn over their last four quarters.

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.