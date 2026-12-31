# Liquidity brief — Thu Dec 31, 2026, 10:40 AM CT

Data as of 2026-12-30 (SOFR), calendar from 2026-12-31. Research, not a recommendation. Labels: known / announced / est.

## Regime
- Funding pressure, at the ceiling: SOFR 4.20% is +5 bp to IORB 4.15%; standing repo rate 4.25%.
- ON RRP buffer drained at $0.6 bn: drains now fall on reserves.
- Reserves $3,006 bn on 2026-12-23 (+77 bn over 4 weeks).
- TGA $914 bn vs Treasury's $850 bn assumption for 2026-12-31: $64 bn to run down (adds).

## Today
- Treasury settlement: $474.0 bn new, $412.3 bn maturing, net +$61.7 bn to the TGA (est.) — 6-Week bill, 7-Year note, 13-Week bill, 26-Week bill, 2-Year note, 5-Year note, 4-Year 10-Month note.
- Year-end (known): balance-sheet date: dealer and bank window dressing; repo rates tend to firm.

## Next 10 sessions

| Date | Events | Net to TGA | Label | % of reserves | RRP can absorb | Study class |
|---|---|---|---|---|---|---|
| Thu 12-31 | Treasury settlement (6-Week bill, 7-Year note, 13-Week bill, 26-Week bill, 2-Year); Year-end | +$61.7 bn | est. | +2.05% | 1% | large net settlement (drain), quarter-end |
| Mon 01-04 | — | n/a |  |  |  |  |
| Tue 01-05 | Treasury settlement (4-Week bill, 8-Week bill, 17-Week bill) | -$3.8 bn | est. | -0.13% |  |  |
| Wed 01-06 | — | n/a |  |  |  |  |
| Thu 01-07 | Treasury settlement (6-Week bill, 13-Week bill, 26-Week bill) | +$20.9 bn | est. | +0.70% | 3% |  |
| Fri 01-08 | — | n/a |  |  |  |  |
| Mon 01-11 | — | n/a |  |  |  |  |
| Tue 01-12 | Treasury settlement (4-Week bill (estimated), 8-Week bill (estimated), 17-Week bi) | -$0.9 bn | est. | -0.03% |  |  |
| Wed 01-13 | — | n/a |  |  |  |  |
| Thu 01-14 | Treasury settlement (26-Week bill (estimated), 13-Week bill (estimated), 6-Week b) | +$19.8 bn | est. | +0.66% | 3% |  |

Large-settlement classes use the last 252 business days: drains above +57.2 bn, paydowns below -17.1 bn.

## Buyback windows (top 50, estimated)
- 39 of 50 companies, 77% of their market cap, are in an estimated blackout today.
- Estimated releases in the next 10 sessions: JPM 01-13, BAC 01-14, WFC 01-14.
- Rule: blackout from 14 days before the quarter-end through the first business day after the earnings 8-K; open from the second business day after it. 10b5-1 plans keep buying through blackouts.

## Contracts
- **ES** (E-mini S&P 500) 7,391.50 on 2026-12-30; typical daily range 114.88 (1.55%).
  - No replicated range effect falls in the next 10 sessions.
- **NQ** (E-mini Nasdaq-100) 27,819.25 on 2026-12-30; typical daily range 694.12 (2.52%).
  - No replicated range effect falls in the next 10 sessions.
- **CL** (WTI crude oil) 76.36 on 2026-12-30; typical daily range 3.29 (3.69%).
  - No replicated range effect falls in the next 10 sessions.
- **GC** (Gold) 3,533.6 on 2026-12-30; typical daily range 83.4 (2.13%).
  - No replicated range effect falls in the next 10 sessions.
- **ZN** (10-year Treasury note) 105.8125 on 2026-12-30; typical daily range 0.4688 (0.45%).
  - No replicated range effect falls in the next 10 sessions.
- **6J** (Japanese yen) 0.0061650 on 2026-12-30; typical daily range 0.0000265 (0.42%).
  - No replicated range effect falls in the next 10 sessions.

## Data notes
- td_auctions: https://www.treasurydirect.gov/TA_WS/securities/search: HTTPSConnectionPool(host='www.treasurydirect.gov', port=443): Max retries exceeded with url: /TA_WS/securities/search?… (Caused by NewConnectionError("HTTPSConnection(host='www.treasurydirect.gov', port=443): Failed to establish a new connectio
- Settlement amounts agree with the Daily Treasury Statement at a correlation of 0.98 over 1146 days.

Sources: TreasuryDirect and Treasury Fiscal Data (auctions, Daily Treasury Statement), NY Fed Markets API, FRED (H.4.1, IORB), Federal Reserve Board (FOMC calendar), Treasury borrowing estimates, SEC EDGAR, Yahoo Finance (futures bars). Method: research/liquidity/METHOD.md. Desk: https://dmic7995.github.io/energy-desk/#liquidity