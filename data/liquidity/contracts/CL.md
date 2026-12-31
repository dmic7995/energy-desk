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
| large net settlement (drain) | pre | -2.1% | 40 | +4.5% | 32 | not significant |
| large net settlement (drain) | event | +10.2% | 40 | +16.7% | 32 | not significant |
| large net settlement (drain) | post | -1.1% | 40 | +3.4% | 32 | not significant |
| large net paydown (add) | pre | +10.8% | 34 | +14.1% | 23 | not significant |
| large net paydown (add) | event | +7.1% | 34 | +10.4% | 23 | not significant |
| large net paydown (add) | post | -4.4% | 34 | +4.1% | 23 | not significant |
| tax due date | pre | -9.8% | 25 | +27.4% | 13 | too few to judge |
| tax due date | event | -4.6% | 25 | +18.2% | 13 | too few to judge |
| tax due date | post | -2.9% | 25 | +8.1% | 13 | too few to judge |
| quarter-end | pre | -4.2% | 21 | -3.8% | 9 | too few to judge |
| quarter-end | event | +24.2% | 21 | +5.9% | 9 | too few to judge |
| quarter-end | post | +16.6% | 21 | +1.4% | 9 | too few to judge |
| month-end | pre | -1.1% | 38 | +4.7% | 22 | not significant |
| month-end | event | +15.8% | 38 | +22.5% | 21 | replicated |
| month-end | post | +6.2% | 38 | +5.5% | 21 | not significant |
| FOMC decision | pre | +1.0% | 39 | +13.0% | 21 | not significant |
| FOMC decision | event | +4.3% | 39 | +11.0% | 21 | not significant |
| FOMC decision | post | +11.7% | 39 | +10.8% | 21 | not significant |
| buyback blackout turns heavy | pre | -4.7% | 19 | +9.7% | 10 | too few to judge |
| buyback blackout turns heavy | event | +5.4% | 19 | +11.4% | 10 | too few to judge |
| buyback blackout turns heavy | post | +2.2% | 19 | +4.2% | 10 | too few to judge |
| buyback window reopens | pre | +8.6% | 19 | +22.2% | 11 | too few to judge |
| buyback window reopens | event | +11.3% | 19 | +11.4% | 11 | too few to judge |
| buyback window reopens | post | +2.9% | 19 | -0.4% | 11 | too few to judge |
| scheduled drains (pooled) | pre | -6.2% | 65 | +8.4% | 39 | not significant |
| scheduled drains (pooled) | event | +8.6% | 65 | +17.2% | 39 | not significant |
| scheduled drains (pooled) | post | +2.7% | 65 | +7.6% | 39 | not significant |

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