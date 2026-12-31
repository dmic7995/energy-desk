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
| large net settlement (drain) | pre | -0.2% | 40 | -0.9% | 32 | not significant |
| large net settlement (drain) | event | +4.9% | 40 | +2.4% | 32 | not significant |
| large net settlement (drain) | post | +5.4% | 40 | +13.7% | 32 | not significant |
| large net paydown (add) | pre | -5.0% | 35 | -2.9% | 23 | not significant |
| large net paydown (add) | event | +12.9% | 35 | -1.0% | 23 | not significant |
| large net paydown (add) | post | -8.0% | 35 | +5.8% | 23 | not significant |
| tax due date | pre | -3.6% | 25 | +4.8% | 13 | too few to judge |
| tax due date | event | +3.2% | 25 | -3.6% | 13 | too few to judge |
| tax due date | post | -10.1% | 25 | +4.4% | 13 | too few to judge |
| quarter-end | pre | -0.0% | 21 | +16.1% | 9 | too few to judge |
| quarter-end | event | +23.1% | 21 | +4.7% | 9 | too few to judge |
| quarter-end | post | +14.6% | 21 | +2.1% | 9 | too few to judge |
| month-end | pre | +0.4% | 38 | -1.4% | 22 | not significant |
| month-end | event | +17.0% | 38 | +20.6% | 21 | not significant |
| month-end | post | +13.3% | 38 | +16.9% | 21 | not significant |
| FOMC decision | pre | -16.1% | 39 | -14.0% | 21 | not significant |
| FOMC decision | event | +22.0% | 39 | +32.3% | 21 | not significant |
| FOMC decision | post | +8.3% | 39 | +7.4% | 21 | not significant |
| buyback blackout turns heavy | pre | -12.4% | 19 | -15.6% | 10 | too few to judge |
| buyback blackout turns heavy | event | -8.3% | 19 | +0.3% | 10 | too few to judge |
| buyback blackout turns heavy | post | +3.2% | 19 | +10.3% | 10 | too few to judge |
| buyback window reopens | pre | +3.5% | 19 | +15.7% | 11 | too few to judge |
| buyback window reopens | event | +6.5% | 19 | +13.0% | 11 | too few to judge |
| buyback window reopens | post | +15.8% | 19 | +16.0% | 11 | too few to judge |
| scheduled drains (pooled) | pre | -0.9% | 64 | +2.1% | 39 | not significant |
| scheduled drains (pooled) | event | +10.8% | 64 | +3.2% | 39 | not significant |
| scheduled drains (pooled) | post | +1.7% | 64 | +13.6% | 39 | not significant |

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
- Dollar index 106.81 on 2026-12-29.

Sources: data/liquidity/ (calendar, regime, buybacks, swing_study, bars); method research/liquidity/METHOD.md.