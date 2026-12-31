# ZN — 10-year Treasury note: liquidity brief

Dec 31, 2026. Research, not a recommendation. Front-month continuous futures (Yahoo ZN=F).

## Where it trades
- Close 105.8125 points (32nds as decimals) on 2026-12-30.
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
| large net settlement (drain) | pre | +3.9% | 40 | -8.8% | 32 | not significant |
| large net settlement (drain) | event | +1.6% | 40 | +4.2% | 32 | not significant |
| large net settlement (drain) | post | +7.3% | 40 | +6.8% | 32 | not significant |
| large net paydown (add) | pre | +2.9% | 34 | +0.6% | 23 | not significant |
| large net paydown (add) | event | +3.1% | 34 | -1.8% | 23 | not significant |
| large net paydown (add) | post | -3.5% | 34 | +2.8% | 23 | not significant |
| tax due date | pre | +14.9% | 25 | +1.5% | 13 | too few to judge |
| tax due date | event | -13.4% | 25 | -8.0% | 13 | too few to judge |
| tax due date | post | -8.3% | 25 | -9.7% | 13 | too few to judge |
| quarter-end | pre | +5.2% | 21 | -13.3% | 9 | too few to judge |
| quarter-end | event | +11.9% | 21 | +22.8% | 9 | too few to judge |
| quarter-end | post | +26.3% | 21 | +9.4% | 9 | too few to judge |
| month-end | pre | +0.3% | 38 | -3.8% | 22 | not significant |
| month-end | event | +11.9% | 38 | +13.3% | 21 | not significant |
| month-end | post | +18.2% | 38 | +14.2% | 21 | replicated |
| FOMC decision | pre | -13.4% | 39 | -29.8% | 21 | not significant |
| FOMC decision | event | +16.1% | 39 | +17.8% | 21 | replicated |
| FOMC decision | post | +12.2% | 39 | +4.6% | 21 | not significant |
| buyback blackout turns heavy | pre | -13.9% | 19 | -22.9% | 10 | too few to judge |
| buyback blackout turns heavy | event | -19.6% | 19 | -16.2% | 10 | too few to judge |
| buyback blackout turns heavy | post | -4.0% | 19 | +3.3% | 10 | too few to judge |
| buyback window reopens | pre | +19.4% | 19 | +24.0% | 11 | too few to judge |
| buyback window reopens | event | +9.0% | 19 | +7.8% | 11 | too few to judge |
| buyback window reopens | post | +18.6% | 19 | +10.5% | 11 | too few to judge |
| scheduled drains (pooled) | pre | +6.6% | 65 | -5.6% | 39 | not significant |
| scheduled drains (pooled) | event | +0.6% | 65 | +5.1% | 39 | not significant |
| scheduled drains (pooled) | post | +6.6% | 65 | +4.7% | 39 | not significant |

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
- Coupon supply settling in the next 10 sessions: 7-Year note 12-31 (44 bn, announced), 2-Year note 12-31 (69 bn, announced), 5-Year note 12-31 (70 bn, announced), 4-Year 10-Month note 12-31 (24 bn, announced).
- 10-year Treasury yield 5.06% on 2026-12-30.

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.