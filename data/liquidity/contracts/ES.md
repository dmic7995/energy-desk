# ES — E-mini S&P 500: liquidity brief

Dec 31, 2026. Research, not a recommendation. Front-month continuous futures (Yahoo ES=F).

## Where it trades
- Close 7,391.50 index points on 2026-12-30.
- Typical daily range (median, 60 sessions) 114.88 (1.55%); last session 113.00; last three sessions' swing 139.00.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $0.6 bn: drains now fall on reserves.
- Reserves $3,006 bn on 2026-12-23 (+77 bn over 4 weeks).
- TGA $914 bn vs Treasury's $850 bn assumption for 2026-12-31: $64 bn to run down (adds).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | -8.4% | 40 | -10.8% | 32 | not significant |
| large net settlement (drain) | event | -4.0% | 40 | +9.6% | 32 | not significant |
| large net settlement (drain) | post | +0.6% | 40 | +8.1% | 32 | not significant |
| large net paydown (add) | pre | +8.5% | 33 | -2.8% | 23 | not significant |
| large net paydown (add) | event | +21.7% | 33 | -5.3% | 23 | not significant |
| large net paydown (add) | post | +13.4% | 33 | -4.5% | 23 | not significant |
| tax due date | pre | -4.1% | 25 | +14.6% | 13 | too few to judge |
| tax due date | event | -5.4% | 25 | +11.8% | 13 | too few to judge |
| tax due date | post | +10.6% | 25 | -1.5% | 13 | too few to judge |
| quarter-end | pre | -5.9% | 21 | -24.4% | 9 | too few to judge |
| quarter-end | event | +17.3% | 21 | -5.8% | 9 | too few to judge |
| quarter-end | post | +22.8% | 21 | -14.6% | 9 | too few to judge |
| month-end | pre | +10.4% | 38 | -2.6% | 22 | not significant |
| month-end | event | +13.7% | 38 | +21.7% | 21 | not significant |
| month-end | post | +8.7% | 38 | +16.3% | 21 | not significant |
| FOMC decision | pre | -5.0% | 39 | -13.7% | 21 | not significant |
| FOMC decision | event | +25.8% | 39 | +22.6% | 21 | replicated |
| FOMC decision | post | +11.5% | 39 | +4.5% | 21 | not significant |
| buyback blackout turns heavy | pre | -6.8% | 19 | -13.4% | 10 | too few to judge |
| buyback blackout turns heavy | event | +0.6% | 19 | +8.9% | 10 | too few to judge |
| buyback blackout turns heavy | post | +9.5% | 19 | -13.1% | 10 | too few to judge |
| buyback window reopens | pre | +13.7% | 19 | +39.2% | 11 | too few to judge |
| buyback window reopens | event | -0.9% | 19 | +11.3% | 11 | too few to judge |
| buyback window reopens | post | +5.8% | 19 | +6.0% | 11 | too few to judge |
| scheduled drains (pooled) | pre | -5.0% | 65 | -3.4% | 39 | not significant |
| scheduled drains (pooled) | event | +1.9% | 65 | +12.9% | 39 | not significant |
| scheduled drains (pooled) | post | +8.4% | 65 | +8.2% | 39 | not significant |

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
- Buybacks: 34 of 45 of the top 50 are in an estimated blackout (76% of their cap); companies with open windows bought back $93.1 bn over their last four quarters.

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.