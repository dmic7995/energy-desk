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
| large net settlement (drain) | pre | +3.8% | 40 | -8.7% | 32 | not significant |
| large net settlement (drain) | event | +1.6% | 40 | +4.5% | 32 | not significant |
| large net settlement (drain) | post | +7.3% | 40 | +6.9% | 32 | not significant |
| large net paydown (add) | pre | +2.2% | 33 | +0.5% | 23 | not significant |
| large net paydown (add) | event | +3.3% | 33 | -1.7% | 23 | not significant |
| large net paydown (add) | post | -3.1% | 33 | +2.9% | 23 | not significant |
| tax due date | pre | +14.6% | 25 | +1.5% | 13 | too few to judge |
| tax due date | event | -13.6% | 25 | -8.0% | 13 | too few to judge |
| tax due date | post | -8.1% | 25 | -9.8% | 13 | too few to judge |
| quarter-end | pre | +5.1% | 21 | -13.2% | 9 | too few to judge |
| quarter-end | event | +12.5% | 21 | +23.0% | 9 | too few to judge |
| quarter-end | post | +26.0% | 21 | +10.0% | 9 | too few to judge |
| month-end | pre | +0.4% | 38 | -3.7% | 22 | not significant |
| month-end | event | +11.8% | 38 | +13.6% | 21 | not significant |
| month-end | post | +18.2% | 38 | +14.6% | 21 | replicated |
| FOMC decision | pre | -13.5% | 39 | -29.7% | 21 | not significant |
| FOMC decision | event | +16.0% | 39 | +18.0% | 21 | replicated |
| FOMC decision | post | +12.1% | 39 | +4.9% | 21 | not significant |
| buyback blackout turns heavy | pre | -13.9% | 19 | -23.2% | 10 | too few to judge |
| buyback blackout turns heavy | event | -19.6% | 19 | -16.2% | 10 | too few to judge |
| buyback blackout turns heavy | post | -4.3% | 19 | +3.2% | 10 | too few to judge |
| buyback window reopens | pre | +15.8% | 19 | +23.3% | 11 | too few to judge |
| buyback window reopens | event | +8.4% | 19 | +6.3% | 11 | too few to judge |
| buyback window reopens | post | +20.8% | 19 | +11.0% | 11 | too few to judge |
| scheduled drains (pooled) | pre | +6.5% | 65 | -5.5% | 39 | not significant |
| scheduled drains (pooled) | event | +0.6% | 65 | +5.3% | 39 | not significant |
| scheduled drains (pooled) | post | +6.6% | 65 | +4.8% | 39 | not significant |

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