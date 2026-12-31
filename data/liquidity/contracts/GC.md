# GC — Gold: liquidity brief

Dec 31, 2026. Research, not a recommendation. Front-month continuous futures (Yahoo GC=F).

## Where it trades
- Close 3,533.6 USD/oz on 2026-12-30.
- Typical daily range (median, 60 sessions) 83.4 (2.13%); last session 58.3; last three sessions' swing 135.2.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $0.6 bn: drains now fall on reserves.
- Reserves $3,006 bn on 2026-12-23 (+77 bn over 4 weeks).
- TGA $914 bn vs Treasury's $850 bn assumption for 2026-12-31: $64 bn to run down (adds).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | +4.0% | 45 | -2.9% | 36 | not significant |
| large net settlement (drain) | event | +11.0% | 45 | -3.4% | 36 | not significant |
| large net settlement (drain) | post | +6.6% | 45 | +6.6% | 36 | not significant |
| large net paydown (add) | pre | -1.8% | 43 | -2.7% | 27 | not significant |
| large net paydown (add) | event | +14.5% | 43 | -1.1% | 26 | not significant |
| large net paydown (add) | post | -5.1% | 43 | +8.1% | 26 | not significant |
| tax due date | pre | -2.3% | 28 | +3.2% | 14 | too few to judge |
| tax due date | event | +3.7% | 28 | -4.2% | 14 | too few to judge |
| tax due date | post | -8.8% | 28 | +2.0% | 14 | too few to judge |
| quarter-end | pre | -1.1% | 21 | +11.9% | 9 | too few to judge |
| quarter-end | event | +24.5% | 21 | -2.8% | 9 | too few to judge |
| quarter-end | post | +13.9% | 21 | -3.6% | 9 | too few to judge |
| month-end | pre | -1.8% | 43 | -2.8% | 24 | not significant |
| month-end | event | +23.5% | 43 | +17.4% | 23 | replicated |
| month-end | post | +13.9% | 43 | +12.1% | 23 | not significant |
| FOMC decision | pre | -15.4% | 44 | -16.1% | 23 | replicated |
| FOMC decision | event | +25.4% | 44 | +24.7% | 23 | replicated |
| FOMC decision | post | +6.3% | 44 | +4.1% | 23 | not significant |
| buyback blackout turns heavy | pre |  | 0 |  | 0 | too few to judge |
| buyback blackout turns heavy | event |  | 0 |  | 0 | too few to judge |
| buyback blackout turns heavy | post |  | 0 |  | 0 | too few to judge |
| buyback window reopens | pre |  | 0 |  | 0 | too few to judge |
| buyback window reopens | event |  | 0 |  | 0 | too few to judge |
| buyback window reopens | post |  | 0 |  | 0 | too few to judge |
| scheduled drains (pooled) | pre | +1.9% | 71 | -0.7% | 43 | not significant |
| scheduled drains (pooled) | event | +14.4% | 71 | -2.8% | 43 | not replicated |
| scheduled drains (pooled) | post | +2.7% | 71 | +6.6% | 43 | not significant |

## Next 10 sessions for this contract
- Thu 2026-12-31: Treasury settlement; Year-end, net +$61.7 bn (announced).
- Mon 2027-01-04: no scheduled event.
- Tue 2027-01-05: Treasury settlement, net -$3.8 bn (announced).
- Wed 2027-01-06: no scheduled event.
- Thu 2027-01-07: Treasury settlement, net +$9.9 bn (est.).
- Fri 2027-01-08: no scheduled event.
- Mon 2027-01-11: no scheduled event.
- Tue 2027-01-12: Treasury settlement, net -$0.9 bn (est.).
- Wed 2027-01-13: no scheduled event.
- Thu 2027-01-14: Treasury settlement, net +$8.8 bn (est.).

## Contract-specific context
- Dollar index 106.81 on 2026-12-29.

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.