# CL — WTI crude oil: liquidity brief

Dec 31, 2026. Research, not a recommendation. Front-month continuous futures (Yahoo CL=F).

## Where it trades
- Close 76.36 USD/bbl on 2026-12-30.
- Typical daily range (median, 60 sessions) 3.29 (3.69%); last session 2.67; last three sessions' swing 6.00.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $0.6 bn: drains now fall on reserves.
- Reserves $3,006 bn on 2026-12-23 (+77 bn over 4 weeks).
- TGA $914 bn vs Treasury's $850 bn assumption for 2026-12-31: $64 bn to run down (adds).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | -2.2% | 40 | +4.6% | 32 | not significant |
| large net settlement (drain) | event | +9.8% | 40 | +16.9% | 32 | not significant |
| large net settlement (drain) | post | -1.1% | 40 | +3.3% | 32 | not significant |
| large net paydown (add) | pre | +8.1% | 33 | +14.2% | 23 | not significant |
| large net paydown (add) | event | +5.0% | 33 | +10.3% | 23 | not significant |
| large net paydown (add) | post | -5.2% | 33 | +4.1% | 23 | not significant |
| tax due date | pre | -9.9% | 25 | +27.2% | 13 | too few to judge |
| tax due date | event | -4.6% | 25 | +18.6% | 13 | too few to judge |
| tax due date | post | -2.8% | 25 | +7.4% | 13 | too few to judge |
| quarter-end | pre | -4.3% | 21 | -3.7% | 9 | too few to judge |
| quarter-end | event | +23.5% | 21 | +5.9% | 9 | too few to judge |
| quarter-end | post | +16.3% | 21 | +1.6% | 9 | too few to judge |
| month-end | pre | -1.3% | 38 | +4.7% | 22 | not significant |
| month-end | event | +15.5% | 38 | +22.4% | 21 | replicated |
| month-end | post | +6.5% | 38 | +5.2% | 21 | not significant |
| FOMC decision | pre | +0.9% | 39 | +13.1% | 21 | not significant |
| FOMC decision | event | +4.0% | 39 | +11.2% | 21 | not significant |
| FOMC decision | post | +11.9% | 39 | +10.5% | 21 | replicated |
| buyback blackout turns heavy | pre | -4.7% | 19 | +9.7% | 10 | too few to judge |
| buyback blackout turns heavy | event | +5.4% | 19 | +11.8% | 10 | too few to judge |
| buyback blackout turns heavy | post | +2.3% | 19 | +4.2% | 10 | too few to judge |
| buyback window reopens | pre | +9.3% | 19 | +19.2% | 11 | too few to judge |
| buyback window reopens | event | +9.0% | 19 | +13.3% | 11 | too few to judge |
| buyback window reopens | post | +4.9% | 19 | -0.5% | 11 | too few to judge |
| scheduled drains (pooled) | pre | -6.3% | 65 | +8.4% | 39 | not significant |
| scheduled drains (pooled) | event | +8.3% | 65 | +17.3% | 39 | not significant |
| scheduled drains (pooled) | post | +2.7% | 65 | +7.3% | 39 | not significant |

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
- EIA commercial crude stocks 423309.0 () for the week of 2026-12-18, change None; the weekly report is Wednesday 10:30 AM ET (Thursday after a Monday holiday).

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.