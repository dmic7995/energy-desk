# ZN — 10-year Treasury note: liquidity brief

Jan 1, 2027. Research, not a recommendation. Front-month continuous futures (Yahoo ZN=F).

## Where it trades
- Close 104.8594 points on 2026-12-31.
- Typical daily range (median, 60 sessions) 0.4688 (0.45%); last session 0.9375; last three sessions' swing 1.1719.

## Money-market regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $22.3 bn: drains now fall on reserves.
- Reserves $2,954 bn on 2026-12-30 (+43 bn over 4 weeks).
- TGA $925 bn vs Treasury's $1,000 bn assumption for 2027-03-31: $75 bn still to raise (drain).

## What the study found for this contract
Pre-registered test (research/liquidity/prereg.yml v1); discovery 2018-2023, holdout 2024 onward; BH q = 0.10 over all primary tests; fewer than 30 events = too few to judge.

| Event | Window | 2018-23 | n | 2024-26 | n | Verdict |
|---|---|---|---|---|---|---|
| large net settlement (drain) | pre | +4.5% | 39 | -9.8% | 31 | not significant |
| large net settlement (drain) | event | -1.7% | 39 | +5.7% | 31 | not significant |
| large net settlement (drain) | post | +7.0% | 39 | +6.1% | 31 | not significant |
| large net paydown (add) | pre | +6.6% | 27 | -10.4% | 14 | too few to judge |
| large net paydown (add) | event | +0.3% | 27 | -14.0% | 14 | too few to judge |
| large net paydown (add) | post | -1.4% | 27 | -8.3% | 14 | too few to judge |
| tax due date | pre | +13.4% | 25 | -2.2% | 14 | too few to judge |
| tax due date | event | -12.7% | 25 | -11.2% | 14 | too few to judge |
| tax due date | post | -7.4% | 25 | -15.5% | 14 | too few to judge |
| quarter-end | pre | +0.4% | 19 | -13.9% | 9 | too few to judge |
| quarter-end | event | +8.3% | 19 | +22.9% | 9 | too few to judge |
| quarter-end | post | +27.7% | 19 | +9.7% | 9 | too few to judge |
| month-end | pre | +0.5% | 38 | -4.5% | 22 | not significant |
| month-end | event | +12.2% | 38 | +11.5% | 22 | not significant |
| month-end | post | +19.3% | 38 | +12.9% | 22 | replicated |
| FOMC decision | pre | -13.5% | 39 | -31.0% | 22 | not significant |
| FOMC decision | event | +16.4% | 39 | +14.9% | 22 | replicated |
| FOMC decision | post | +13.2% | 39 | +1.9% | 22 | not significant |
| buyback blackout turns heavy | pre | -13.7% | 19 | -24.3% | 11 | too few to judge |
| buyback blackout turns heavy | event | -19.4% | 19 | -21.3% | 11 | too few to judge |
| buyback blackout turns heavy | post | -2.5% | 19 | -6.8% | 11 | too few to judge |
| buyback window reopens | pre | +13.5% | 19 | +23.8% | 11 | too few to judge |
| buyback window reopens | event | +9.1% | 19 | +8.0% | 11 | too few to judge |
| buyback window reopens | post | +18.4% | 19 | +10.1% | 11 | too few to judge |
| scheduled drains (pooled) | pre | +6.2% | 63 | -7.4% | 39 | not significant |
| scheduled drains (pooled) | event | -2.0% | 63 | +4.8% | 39 | not significant |
| scheduled drains (pooled) | post | +7.0% | 63 | +1.3% | 39 | not significant |

## Next 10 sessions for this contract
- Mon 2027-01-04: no scheduled event.
- Tue 2027-01-05: Treasury settlement, net -$22.0 bn (est.).
- Wed 2027-01-06: no scheduled event.
- Thu 2027-01-07: Treasury settlement, net +$14.0 bn (est.).
- Fri 2027-01-08: no scheduled event.
- Mon 2027-01-11: no scheduled event.
- Tue 2027-01-12: Treasury settlement, net -$18.1 bn (est.).
- Wed 2027-01-13: no scheduled event.
- Thu 2027-01-14: Treasury settlement, net +$14.0 bn (est.).
- Fri 2027-01-15: Treasury settlement; Tax due date, net +$61.0 bn (est.).

## Contract-specific context
- Nominal coupon supply settling in the next 10 sessions: 29-Year 10-Month bond 01-15 (22 bn, est.), 3-Year note 01-15 (58 bn, est.).
- 10-year Treasury yield 5.20% on 2026-12-31.

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.