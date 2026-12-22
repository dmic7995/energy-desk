# Live tape (1m / 15s / 1s / Tick) — Tabula chart

Adds high-resolution timeframes to the main chart window (`/tabula/`). **30m, 1H, D … are unchanged** and still read the archived bars.

- Code: [`site/src/tabula/tape_adapter.js`](../site/src/tabula/tape_adapter.js), injected by `site/build.py`. `index.html` is untouched (its SHA-256 is pinned in `MANIFEST.json`).
- Unlisted ticker industry list: [`data/lists/industry_map.json`](../data/lists/industry_map.json), loaded into Tabula's watchlist & symbol picker by [`site/src/tabula/standalone_adapter.js`](../site/src/tabula/standalone_adapter.js).
- Tests: `node tools/tape_adapter.test.js` (offline unit + mocked mid-stream gap refill, Alpaca IEX, Finnhub) and `LIVE=1 node tools/tape_adapter.test.js` (BTC against Kraken).

## Behaviour
1. Nothing runs until you click a **TAPE** button (`1m`, `15s`, `1s`, `Tick`) or change symbol while one is active.
2. **Exact sync & mid-stream gap refill**: the WebSocket opens first and buffers. REST history (last ~15 min of trades) is merged **by trade ID**. Kraken, Coinbase, and Binance IDs are sequential per market — gaps are checked at initial join **and continuously mid-stream** (on every incoming tick + a 15 s audit timer). Any skipped trade ID triggers a debounced REST backfill so missed mid-stream trades are filled automatically.
3. **Accurate labels**: in tape mode the `1H` button un-highlights, the chart legend displays the active tape resolution & exchange (with seconds / milliseconds), and the sidebar + footer display the live tape provider instead of `Yahoo Finance`.
4. `1m` = exchange minute candles (up to 12 h) up to the first fully covered minute, then bars built from ticks. `15s`, `1s`, `Tick` are built from the trades themselves (Tick = one bar per trade, last 20,000).
5. Clicking any normal timeframe button closes the socket and restores archived labels. Reconnect after sleep/drop backfills from the last tick seen.

## Sources and free keys
| Class | Source | Key? | Tick history | Notes |
|---|---|---|---|---|
| Crypto (30 of 31 on the list) | **Kraken** `wss://ws.kraken.com/v2`, REST `/Trades`, `/OHLC` | none | yes | Primary. Everything on the list except ORDI. |
| Crypto fallback | **Coinbase Exchange** `wss://ws-feed.exchange.coinbase.com` (`matches`) | none | yes | 26 of 31 pairs. |
| ORDI (and any pair neither lists) | **Binance** market-data mirror `data-stream.binance.vision` | none | yes | `aggTrade`. |
| US stocks / ETFs | **Alpaca** free plan, IEX feed — [alpaca.markets](https://alpaca.markets) → free account → API keys | key + secret | yes (latest 10k prints) | Browser CORS verified (`Access-Control-Allow-Origin: *`). Real prints, IEX share of volume only. |
| US stocks / ETFs | **Finnhub** free — [finnhub.io](https://finnhub.io/register) | key | no (live only) | Browser CORS verified. WebSocket trades, 50 symbols. Alpaca is used first if both are set. |
| Gold (`GOLD` chart) | **PAXG token proxy** via Kraken / Coinbase | none | yes | **Not CME GC=F futures.** PAXG is a 1 oz crypto token: price can trade at a slight premium/discount to GC=F, and volume/order flow are PAXG, not COMEX. Optional **Basis** button shifts price by the static offset to the latest GC=F quote (volume stays PAXG). |
| Futures, FX, rates, indices, TSX (`_CA`), OTC (`…F`) | none free | – | – | Archive only. |

Keys: click **Keys** in the chart toolbar. They are stored only in that browser's `localStorage` (never in git, per CLAUDE.md R2).

## Verification
- Crypto path (Kraken) verified live and end-to-end in headless Brave.
- Mid-stream skipped-ID backfill, Alpaca (IEX) auth/WS/REST, and Finnhub WS paths verified with automated mocks in `tools/tape_adapter.test.js`; Alpaca & Finnhub browser CORS headers verified live (`Access-Control-Allow-Origin: *`). Live execution with real personal Alpaca/Finnhub API keys still requires user credentials.
