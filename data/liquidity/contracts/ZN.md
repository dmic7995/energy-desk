# ZN — 10-year Treasury note: liquidity brief

Dec 31, 2026. Research, not a recommendation. Front-month continuous futures (Yahoo ZN=F).

## Where it trades
- Close 105.812 points (32nds as decimals) on 2026-12-30.
- Typical daily range (median, 60 sessions) 0.4688 (0.45%); last session 0.3281; last three sessions' swing 0.6406.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $0.6 bn: drains now fall on reserves.
- Reserves $3,006 bn on 2026-12-23 (+77 bn over 4 weeks).
- TGA $914 bn vs Treasury's $850 bn assumption for 2026-12-31: $64 bn to run down (adds).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | +11.1% | 46 | -12.1% | 36 | not significant |
| large net settlement (drain) | event | +4.8% | 46 | +4.9% | 36 | not significant |
| large net settlement (drain) | post | +4.0% | 46 | +0.4% | 36 | not significant |
| large net paydown (add) | pre | +8.9% | 42 | -3.2% | 27 | not significant |
| large net paydown (add) | event | +13.5% | 42 | -7.3% | 26 | not significant |
| large net paydown (add) | post | +4.0% | 42 | -3.2% | 26 | not significant |
| tax due date | pre | +10.5% | 28 | -4.9% | 14 | too few to judge |
| tax due date | event | -13.3% | 28 | -4.7% | 14 | too few to judge |
| tax due date | post | -9.2% | 28 | -11.6% | 14 | too few to judge |
| quarter-end | pre | +4.9% | 22 | -7.2% | 9 | too few to judge |
| quarter-end | event | +8.6% | 22 | +20.5% | 9 | too few to judge |
| quarter-end | post | +20.4% | 22 | +7.0% | 9 | too few to judge |
| month-end | pre | +3.3% | 43 | -5.9% | 24 | not significant |
| month-end | event | +15.0% | 43 | +10.0% | 23 | not replicated |
| month-end | post | +19.1% | 43 | +10.7% | 23 | replicated |
| FOMC decision | pre | -12.6% | 44 | -30.5% | 23 | not significant |
| FOMC decision | event | +17.8% | 44 | +11.8% | 23 | replicated |
| FOMC decision | post | +11.1% | 44 | +0.2% | 23 | not significant |
| buyback blackout turns heavy | pre |  | 0 |  | 0 | too few to judge |
| buyback blackout turns heavy | event |  | 0 |  | 0 | too few to judge |
| buyback blackout turns heavy | post |  | 0 |  | 0 | too few to judge |
| buyback window reopens | pre |  | 0 |  | 0 | too few to judge |
| buyback window reopens | event |  | 0 |  | 0 | too few to judge |
| buyback window reopens | post |  | 0 |  | 0 | too few to judge |
| scheduled drains (pooled) | pre | +9.6% | 73 | -9.0% | 43 | not significant |
| scheduled drains (pooled) | event | +2.3% | 73 | +6.1% | 43 | not significant |
| scheduled drains (pooled) | post | +4.1% | 73 | -0.2% | 43 | not significant |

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
- Coupon supply settling in the next 10 sessions: 7-Year note 12-31 (44 bn, announced), 2-Year note 12-31 (69 bn, announced), 5-Year note 12-31 (70 bn, announced), 4-Year 10-Month note 12-31 (24 bn, announced).
- 10-year Treasury yield 5.06% on 2026-12-30.

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.