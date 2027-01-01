# Tabula Mercatuum: price database and chart viewer

Built 12 Nov 2026; v2 (dark viewer, history to 1930), v3 (tracker stocks) and v4 (government bond yields) the same night. Artifact: https://claude.ai/artifact/RhPEr74iQkkCqoFBw48UHT (slug c7fec8a3-a6e9-4b06-9730-f9f32130c80e).

## Coverage and sources (spliced, each row tagged)
CSV columns: `date,open,high,low,close,volume,final,q,src`. q: 0 OHLC, 1 close only, 2 monthly average, 3 annual average.

| Series | From | Sources (oldest first) |
|---|---|---|
| DJI | 1930 | Stooq DJIA daily OHLC 1930–91 (via GitHub jingerzz/historical-index-api; matches Yahoo at the 1992 splice), Yahoo ^DJI |
| SPX | 1930 | Yahoo ^GSPC (close only to 1961, OHLC from 1962) |
| GOLD | 1930 | Timothy Green annual averages 1930–59, World Bank monthly averages 1960–Jul 2000, Yahoo GC=F (close only to 2007) |
| WTI / BRENT | 1986 / 1987 | EIA daily spot (RWTCD / RBRTED), then Yahoo CL=F from 2000 / BZ=F from 2007 |
| USDJPY, GBPUSD, USDCAD | 1971 | Fed H.10 daily, then Yahoo |
| EURUSD | 1999 | Fed H.10, then Yahoo (2003) |
| DXY | 1971 | Yahoo DX-Y.NYB (close only to 1985) |
| RUT | 1987 | Yahoo ^RUT |
| SILVER / PALLADIUM | 2000 / 1998 | Yahoo SI=F / PA=F (palladium mostly close only) |
| WCS | — | needs an OilPriceAPI key |
| CPI-U | 1913 | BLS via datahub core/cpi-us (for the real-dollar view) |

## Government bond yields (%, close only unless noted)
| Series | From | Source |
|---|---|---|
| US 3M / 5Y / 10Y / 30Y | 1960 / 1962 / 1962 / 1977 | Yahoo ^IRX / ^FVX / ^TNX / ^TYX (OHLC from Nov 1993) |
| US 10Y before 1962 | 1930 | Shiller long government bond yield (monthly) to Mar 1953, then FRED GS10 monthly average |
| US 2Y | 1990 | US Treasury daily par yield curve |
| UK 5Y / 10Y / 20Y | 1982 / 1982 / 1992 | Bank of England nominal zero-coupon yields |
| JGB 2Y / 5Y / 10Y / 30Y | 1974 / 1974 / 1986 / 1999 | Japan Ministry of Finance |
| Euro area 2Y / 5Y / 10Y / 30Y | 2004 | ECB euro area AAA government spot curve |
| Euro area 10Y before Sep 2004 | 1990 | ECB euro area 10-year long-term interest rate (monthly, IRS) |

Gaps: UK before 1982 and a UK 2-year series weren't reachable (BoE monthly codes didn't resolve); the ECB curve is AAA issuers only, not a Bund or all-issuer curve. BoE, MOF and ECB post a day or so behind Yahoo/Treasury.

Not reachable from the workspace: FRED (times out), Stooq direct. Pre-1986 oil and pre-2000 silver would need another source.

## Tracker stocks (follow the Energy coverage tracker)
Each morning brief reads the tracker's coverage file (rows not retired or closed → "Coverage") and its `autobrief/queue` (→ "To write"), writes `data/stocks.json`, and fetches each as series `S_<TICKER>` from Yahoo (split-adjusted, not dividend-adjusted; full history from listing). First list (13 Nov 2026): Coverage VLO, HOS, PARR, PSX, RRC, FRO, ALVOF, NESR, AR, TTE, LNG, WMB, AMPY, APA, MPLX; To write LBRT, NUCL, EROK, BDCO, TVK:CA (TVK.TO, CAD), CPK, KLXE, NC. Check before citing early history: Yahoo's HOS series starts 1997 (pre-merger history under the ticker) and NESR only 2024.

## Viewer features
D / W / M / 3M bars; log / linear / % scale (yields and spreads default to linear; log falls back to linear when values reach zero or below); Real $ (CPI-U, prices only); ratio (÷) or spread (−) of any pair; curves & spreads presets (US 10Y−2Y, 10Y−3M, 30Y−5Y, UK 10Y−5Y, JGB 10Y−2Y, EA 10Y−2Y, US−EA, US−JGB, UK−US 10Y) with changes in bp; selecting a stock adds ÷ Gold, ÷ Silver, ÷ WTI, ÷ S&P shortcuts; compare overlays; SMA/EMA, Bollinger, RSI, volume; ZigZag pivots labelled with bar counts (gold when within one bar of a multiple of 23; swing in bp on yield charts); drawing tools: trend, ray, horizontal, parallel channel, Fibonacci (geometric levels on log scale), measured move A→B from C (geometric and arithmetic targets), measure (bars with ×23 flag, % or bp, ×, time), rectangle; magnet snap; Copy CSV of visible bars. Drawings sync across devices via the artifact's per-user store. Links: `#wti-gold-monthly`, `#dji-quarterly`, `#vlo-weekly`, `#us10y-monthly`, `#us10y-minus-us2y-daily`, `#jp10y-weekly`.

## Notes for articles
- Front-month continuous futures: contract rolls show as jumps; WTI's negative April 2020 print is excluded (log scale). Check settlement data before citing a specific day.
- Gold before Aug 2000 is averages, not closes; ratio charts on that stretch inherit it (shown as a line, flagged in the legend).
- Hard-asset ratios for publication still use TVC:GOLD spot; GC=F is the COMEX front month.
- UK yields are zero-coupon curve points, not benchmark gilt yields; quote them as such.
