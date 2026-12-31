# CL — WTI crude oil: liquidity brief

Dec 31, 2026. Research, not a recommendation. Front-month continuous futures (Yahoo CL=F).

## Where it trades
- Close 76.36 USD/bbl on 2026-12-30.
- Typical daily range (median, 60 sessions) 3.295 (3.69%); last session 2.67; last three sessions' swing 6.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $0.6 bn: drains now fall on reserves.
- Reserves $3,006 bn on 2026-12-23 (+77 bn over 4 weeks).
- TGA $914 bn vs Treasury's $850 bn assumption for 2026-12-31: $64 bn to run down (adds).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | +3.5% | 46 | +5.9% | 36 | not significant |
| large net settlement (drain) | event | +15.4% | 46 | +14.9% | 36 | replicated |
| large net settlement (drain) | post | +6.0% | 46 | +0.2% | 36 | not significant |
| large net paydown (add) | pre | +16.8% | 42 | +9.9% | 27 | not significant |
| large net paydown (add) | event | +14.8% | 42 | +6.6% | 26 | not significant |
| large net paydown (add) | post | +3.5% | 42 | +2.2% | 26 | not significant |
| tax due date | pre | -10.7% | 28 | +27.8% | 14 | too few to judge |
| tax due date | event | -5.8% | 28 | +20.7% | 14 | too few to judge |
| tax due date | post | -3.9% | 28 | +8.8% | 14 | too few to judge |
| quarter-end | pre | -3.5% | 22 | -4.1% | 9 | too few to judge |
| quarter-end | event | +26.6% | 22 | +8.5% | 9 | too few to judge |
| quarter-end | post | +15.4% | 22 | +2.3% | 9 | too few to judge |
| month-end | pre | +0.2% | 43 | +4.6% | 24 | not significant |
| month-end | event | +17.4% | 43 | +25.8% | 23 | replicated |
| month-end | post | +10.4% | 43 | +7.4% | 23 | not significant |
| FOMC decision | pre | +3.0% | 44 | +14.5% | 23 | not significant |
| FOMC decision | event | +9.1% | 44 | +11.6% | 23 | not significant |
| FOMC decision | post | +13.6% | 44 | +12.0% | 23 | replicated |
| buyback blackout turns heavy | pre |  | 0 |  | 0 | too few to judge |
| buyback blackout turns heavy | event |  | 0 |  | 0 | too few to judge |
| buyback blackout turns heavy | post |  | 0 |  | 0 | too few to judge |
| buyback window reopens | pre |  | 0 |  | 0 | too few to judge |
| buyback window reopens | event |  | 0 |  | 0 | too few to judge |
| buyback window reopens | post |  | 0 |  | 0 | too few to judge |
| scheduled drains (pooled) | pre | -3.6% | 73 | +9.4% | 43 | not significant |
| scheduled drains (pooled) | event | +11.7% | 73 | +16.9% | 43 | replicated |
| scheduled drains (pooled) | post | +6.2% | 73 | +4.9% | 43 | not significant |

## Next 10 sessions for this contract
- Thu 2026-12-31: Treasury settlement; Year-end, net +$61.7 bn (announced). large net settlement (drain): ranges over the event session and the next two ran +15% against matched days (2018-23, n=46; 2024-26 +15%, n=36), about 0.51 USD/bbl at the current typical daily range; replicated. scheduled drains (pooled): ranges over the event session and the next two ran +12% against matched days (2018-23, n=73; 2024-26 +17%, n=43), about 0.39 USD/bbl at the current typical daily range; replicated.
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
- EIA commercial crude stocks 423309.0 () for the week of 2026-12-18, change None; the weekly report is Wednesday 10:30 AM ET (Thursday after a Monday holiday).

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.