# Live tape (1m / 15s / 1s / Tick) — Tabula chart

Adds high-resolution timeframes to the main chart window (`/tabula/`). **30m, 1H, D … are unchanged** and still read the archived bars.

- Code: [`site/src/tabula/tape_adapter.js`](../site/src/tabula/tape_adapter.js), injected by `site/build.py`. `index.html` is untouched (its SHA-256 is pinned in `MANIFEST.json`).
- Tests: `node tools/tape_adapter.test.js` (offline) and `LIVE=1 node tools/tape_adapter.test.js` (BTC against Kraken).

## Behaviour
1. Nothing runs until you click a **TAPE** button (1m, 15s, 1s, Tick) or change symbol while one is active.
2. The WebSocket opens first and buffers. Then the REST history (last ~15 min of trades) is fetched and merged **by trade id**. Kraken, Coinbase and Binance ids are sequential per market, so the join is checked: any missing id triggers a refetch. The status line shows `joined, no missing trades`.
3. `1m` = archive-grade exchange candles (up to 12 h) up to the first fully covered minute, then bars built from ticks. `15s`, `1s`, `Tick` are built from the trades themselves (Tick = one bar per trade, last 20,000).
4. Clicking any normal timeframe button closes the socket. Reconnect after sleep/drop backfills from the last tick seen.

## Sources and free keys
| Class | Source | Key? | Tick history | Notes |
|---|---|---|---|---|
| Crypto (30 of 31 on the list) | **Kraken** `wss://ws.kraken.com/v2`, REST `/Trades`, `/OHLC` | none | yes | Primary. Everything on the list except ORDI. |
| Crypto fallback | **Coinbase Exchange** `wss://ws-feed.exchange.coinbase.com` (`matches`) | none | yes | 26 of 31 pairs. |
| ORDI (and any pair neither lists) | **Binance** market-data mirror `data-stream.binance.vision` | none | yes | `aggTrade`. |
| US stocks / ETFs | **Alpaca** free plan, IEX feed — [alpaca.markets](https://alpaca.markets) → free account → API keys | key + secret | yes (latest 10k prints) | Real prints but only the IEX share of volume (a few % of consolidated). |
| US stocks / ETFs | **Finnhub** free — [finnhub.io](https://finnhub.io/register) | key | no (live only) | WebSocket trades, 50 symbols. Alpaca is used first if both are set. |
| Futures, FX, rates, indices, TSX (`_CA`), OTC (`…F`) | none free | – | – | Archive only. **Gold:** the `GOLD` chart (GC=F futures) runs its tape from the PAXG token (Kraken/Coinbase), 24/7. |

Keys: click **Keys** in the chart toolbar. They are stored only in that browser's `localStorage` (never in git, per CLAUDE.md R2). Use read-only market-data keys (Alpaca paper account is fine).

## Not verified here
Alpaca/Finnhub paths were written to their documented APIs but not run (no keys available); Alpaca browser CORS in particular should be checked on first use. Crypto path was tested live (Kraken) and driven end-to-end in headless Brave.
