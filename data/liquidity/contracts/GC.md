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
| large net settlement (drain) | pre | +1.6% | 39 | -0.7% | 32 | not significant |
| large net settlement (drain) | event | +6.1% | 39 | +2.2% | 32 | not significant |
| large net settlement (drain) | post | +5.8% | 39 | +13.8% | 32 | not significant |
| large net paydown (add) | pre | -3.8% | 34 | -3.1% | 23 | not significant |
| large net paydown (add) | event | +13.3% | 34 | -1.0% | 23 | not significant |
| large net paydown (add) | post | -8.7% | 34 | +5.8% | 23 | not significant |
| tax due date | pre | -3.7% | 25 | +4.7% | 13 | too few to judge |
| tax due date | event | +3.1% | 25 | -3.7% | 13 | too few to judge |
| tax due date | post | -10.1% | 25 | +4.5% | 13 | too few to judge |
| quarter-end | pre | +4.1% | 20 | +16.3% | 9 | too few to judge |
| quarter-end | event | +27.7% | 20 | +4.6% | 9 | too few to judge |
| quarter-end | post | +15.9% | 20 | +2.0% | 9 | too few to judge |
| month-end | pre | +0.3% | 38 | -1.5% | 22 | not significant |
| month-end | event | +16.5% | 38 | +20.3% | 21 | not significant |
| month-end | post | +13.2% | 38 | +16.9% | 21 | not significant |
| FOMC decision | pre | -16.1% | 39 | -14.3% | 21 | not significant |
| FOMC decision | event | +21.6% | 39 | +32.1% | 21 | not significant |
| FOMC decision | post | +7.9% | 39 | +7.5% | 21 | not significant |
| buyback blackout turns heavy | pre | -12.3% | 19 | -16.1% | 10 | too few to judge |
| buyback blackout turns heavy | event | -8.9% | 19 | +0.2% | 10 | too few to judge |
| buyback blackout turns heavy | post | +3.2% | 19 | +10.3% | 10 | too few to judge |
| buyback window reopens | pre | +5.0% | 19 | +24.6% | 11 | too few to judge |
| buyback window reopens | event | +4.4% | 19 | +6.2% | 11 | too few to judge |
| buyback window reopens | post | +16.1% | 19 | +14.8% | 11 | too few to judge |
| scheduled drains (pooled) | pre | +0.2% | 63 | +2.2% | 39 | not significant |
| scheduled drains (pooled) | event | +11.7% | 63 | +3.1% | 39 | not significant |
| scheduled drains (pooled) | post | +1.8% | 63 | +13.7% | 39 | not significant |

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