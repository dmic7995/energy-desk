# SeekingAlpha Research Hub — Master Index

*Compiled 2026-08-23 by integrating the full contents of Daniel's local "Articles" folder (device: daniels-macbook-pro-2-local, ~/Desktop/Articles) with the Project's existing files. Updated 2026-08-24 to add doc 17 (EQT). Updated 2026-08-27 to add doc 18 (Helmerich & Payne / HP). Updated 2026-09-02 to add docs 19 and 19b (Ecopetrol / EC). Updated 2026-09-03 to add docs 19c (production & product portfolio) and 19d (event-to-price timeline). Updated 2026-09-08 to add docs 19e (PPI reconciliation & provenance) and 19f (quarterly reconciliation, provenance and events-vs-price), and to record that 19f supersedes 19e's annual deflator indices. This index ties together the background documents built to be a durable reference for future Seeking Alpha writing sessions. Read this file first; it points to the rest.*

---

## 1. How this knowledge base is organized

Each of the following documents lives alongside this index in the Project (`claude/` namespace) and stands on its own:

| # | Document | Ticker(s) | Status |
|---|---|---|---|
| 00 | Macro / Commodity Themes | (framework) | Published series, 2021 |
| 01 | ARC Resources / AETUF | ARX / AETUF | Pre-publication research — **live M&A situation** |
| 02 | TotalEnergies | TTE | Pre-publication research |
| 03 | Thin Profiles: Alvopetro, NESR, Camber Energy | ALVOF / NESR / CEI | Early-stage notes only |
| 04 | Phillips 66 | PSX | Published Jul 28, 2026 |
| 05 | RSP Equal-Weight ETF | RSP | Published Jul 28, 2026 |
| 06 | Valero Energy | VLO | Published Jul 29, 2026 |
| 07 | Antero Resources | AR | Published Jul 30, 2026 |
| 08 | Range Resources | RRC | Published Jul 31, 2026 |
| 09 | Williams Companies | WMB | Published Aug 3, 2026 |
| 10 | MPLX LP | MPLX | Published Aug 4, 2026 |
| 11 | Par Pacific Holdings | PARR | Published Aug 5, 2026 |
| 12 | Cheniere Energy | LNG | Published Aug 8, 2026 |
| 13 | Amplify Energy | AMPY | Published Aug 13, 2026 |
| 14 | APA Corporation | APA | Published Aug 16, 2026 |
| 15 | Helix Energy Solutions | HLX (→HOS) | Published Aug 20, 2026 |
| 16 | Frontline | FRO | Published Aug 21, 2026 |
| 17 | EQT Corporation | EQT | Pre-publication research — chart + news synthesis only, no primary filings staged yet |
| 18 | Helmerich & Payne | HP | Pre-publication research — chart + web-news synthesis only, no primary filings staged yet |
| 19 | Ecopetrol — technical | EC | Pre-publication research — **numerically extracted chart analysis with price targets** |
| 19b | Ecopetrol — corporate overview & fundamentals | EC | Pre-publication research — primary-source IR pass; 20-F pass still outstanding |
| 19c | Ecopetrol — production & product portfolio | EC | Crude assays, product slate, gas position, price-realization chain, FEPC |
| 19d | Ecopetrol — segmented overview & event-to-price timeline | EC | **Daily price series extracted from the full-history chart, every 2020–2026 event mapped to the move it produced**. Published as the artifact "Ecopetrol Dossier" |
| 19e | Ecopetrol — PPI reconciliation & provenance (annual) | EC | Three-lens deflator methodology and the original citation register. **Its annual index values are superseded by 19f**; its methodology stands |
| 19f | Ecopetrol — quarterly reconciliation, provenance & events-vs-price | EC | **The current authority for the EC number set.** 22 quarters of company-reported financials, quarterly deflators, 82 sourced events with measured price reactions, 123 link-checked sources |

Every document from 01–16 was built the same way: exhaustively read every primary source in the corresponding folder (published/draft articles, SEC filings, annual reports, quarterly books, earnings decks, and any supporting spreadsheets), then synthesized into Company Overview / Investment Thesis / Financial Trend / Technical-Ratio Analysis / Risks / Source List sections. Nothing was skipped — where a document was corrupted, mislabeled, or missing, that is flagged explicitly in the relevant file rather than silently omitted (see Section 5 below). **Exception: docs 17 (EQT), 18 (HP) and the 19-series (EC)** were built from user-supplied chart images plus targeted web research rather than a staged local folder of primary sources. Docs 17 and 18 should be deepened with a 10-Q/earnings deck/transcript pass before publication, same as ALVOF/NESR in doc 03; the EC set has had a real primary-source IR pass (results decks, reserves release, all 22 quarterly reports, 6-Ks, assay sheets, the FY2025 20-F summary) and is now by a wide margin the deepest research set in this project, published or not.

## 2. The publication timeline

Daniel published sixteen pieces in a five-week run, **July 28 – August 21, 2026**, at a pace of roughly one every 1–2 days:

Jul 28 → PSX, RSP · Jul 29 → VLO · Jul 30 → AR · Jul 31 → RRC · Aug 3 → WMB · Aug 4 → MPLX · Aug 5 → PARR · Aug 8 → LNG · Aug 13 → AE · Aug 16 → APA · Aug 20 → HLX · Aug 21 → FRO.

Six additional tickers have research in progress but no finished article yet: **ARC Resources/AETUF** (extensive — 39 source documents plus four of Daniel's own drafts, complicated by the Shell acquisition), **TotalEnergies/TTE** (his own draft notes plus a full Q1 2024–Q2 2026 quarterly data set), lighter sketches on **Alvopetro (ALVOF)** and **NESR** (technical-only notes, no fundamentals yet), **EQT Corporation** (doc 17), **Helmerich & Payne (HP)** (doc 18), and **Ecopetrol (EC)** (docs 19 through 19f — by some distance the most complete of the unpublished set, and effectively ready to write). **Camber Energy (CEI)** was intended as a fourth thin profile but the only staged source under that name is actually Cheniere Energy's FY2025 10-K, misfiled — see Section 5.

## 3. The recurring analytical framework

Nearly every piece in this series reuses the same handful of tools, first laid out in the 2021 macro series (see doc 00):

- **Asset-to-gold (or -to-silver) ratios** as a way of stripping currency/inflation distortion out of a nominal stock chart, to see whether a move is "real" appreciation or just monetary debasement. Applied directly to PSX (vs. silver), AR, WMB, APA (vs. gold, linear and log), ALVOF (vs. gold), and framed as the founding method in the WTI/gold-ratio piece. **Doc 19 adds the methodological discipline this framework was missing**: a ratio breakout must be decomposed before it is claimed. EC/silver broke a six-year downtrend at 0.2682 on Sep 2, 2026, and the nominal chart confirmed it was EC-driven rather than a silver correction — but EC/silver remained ~28% below its 0.3744 shelf, so the honest claim was "EC has stopped losing to the debasement," not "EC is beating it." Reuse that two-step test on every future ratio chart.
- **The "tri-peak fractal" pattern** — a recurring chart-pattern vocabulary (alongside cup-and-handle, descending/ascending channels, head-and-shoulders, double bottoms) applied across PSX, AR, RRC, WMB, and the original oil/gold fractal-comparison piece. Doc 17 (EQT) adds an unmarked **cup-and-handle** (2024–2026 base) and a tentative **double-top/head-and-shoulders** at the 2026 highs. Doc 18 (HP) adds a daily **cup-and-handle** that fails classic depth criteria (~63% retracement vs. the ~12–33% textbook range), a competing weekly **long-term double bottom**, a **multi-year descending trendline breakout**, a **2022–2024 descending triangle** that resolved bearishly, and a tentative **inverse head-and-shoulders**. Doc 19 (EC) adds a **falling wedge resolved ~70% of the way to its apex**, a **ten-year contracting coil (2016–2026)**, and a **five-line parallel channel with a measurable RSI↔channel-position mapping**.
- **Pixel-calibrated chart extraction (doc 19, extended in docs 19d and 19f).** The most transferable technique added since the PPI workbooks. Doc 19 established it on a zoomed chart and produced pivots; **doc 19d extends it to a full-history screenshot and recovers a genuine daily high/low series**; **doc 19f aggregates the weekly series to quarters and uses it to measure event reactions at +2/+4/+8 weeks**. Procedure: solve pixel→price on two or three labelled horizontals; solve pixel→date on the detected calendar gridlines; segment candles by TradingView's *exact* body colours (teal `38,166,154`, red `239,83,80`) — exact matching alone separates price from drawn overlays, which use `242,54,69` and `255,235,59`. **Two gotchas, both cost real time: (a) the dotted last-price line is drawn in the exact candle red and must be masked out by row or every column reports a spurious high at the current price; (b) the resulting series carries a ~2-day drift that one known event date corrects.** Validate by checking that the last column reproduces the reported OHLC of the last bar. **Use this on every chart-only ticker from now on.**
- **PPI-based "real" reconciliation workbooks** — spreadsheets that cross-check a TradingView earnings/revenue card against primary-source filings, nominal and PPI-deflated, built for **APA** (`APA_reconciliation_PPI.xlsx`, deflator: FRED `PCU21112111`), **Frontline** (`FRO_reconciliation_PPI_filled-2.xlsx`, deflator: FRED `PCU483111483111`), and now — much more ambitiously — for **EC** (`EC_quarterly_databook.xlsx`, doc 19f). **The EC build is the template to copy from now on**, because it solved the two problems the earlier ones did not:
  - **Circularity.** Deflating an oil producer's revenue by an oil-price PPI returns volume, not real value. Measured quarterly over 22 observations, `PCU21112111` correlates **+0.855** with Brent and `PCU324110324110` **+0.944**. Any conclusion drawn through them is an artefact. Test every candidate deflator against the commodity before using it.
  - **The fix.** A segment-weighted composite built only from series independent of the oil price — upstream deflated by a 60/40 drilling/support-activities cost blend, midstream by pipeline-tariff PPI, downstream and transmission by US CPI, weights taken from disclosed quarterly segment EBITDA. Correlation with Brent **+0.065**.
  - **The FX decision, resolved.** Convert COP to USD at the *period-matched quarterly rate* (company-reported where printed, OECD monthly mean otherwise — the two agree to within 0.18%), then deflate in USD. Not a single spot rate, and not a COP deflator, because Colombia's own IPP correlates +0.93 with the US oil PPI and so reproduces the same circularity in Spanish.
- **M2 / monetary-liquidity distortion** as the connective macro thread across RSP (S&P 500 concentration), VLO ("M2 Expansions Unwind"), AE ("Macro Data Demands A Capital Rotation"), and the gold-resistance piece — doc 05's research found the RSP piece is the most fully worked-out version of this argument.
- **Event-to-price attribution with measured lead/lag (new in doc 19f).** Tag every dated development, measure the forward move at +2/+4/+8 weeks, then correlate the quarterly return against *both* the concurrent and the following quarter's fundamentals. On EC the concurrent correlation with USD EBITDA change is **+0.05** and the one-quarter-ahead correlation is **+0.51** — the stock leads by a quarter. Run this test before writing any "the market ignored the results" line; it is cheap and it either supports the claim or kills it.
- **Earnings & Revenue "Rep and Est" cards** — a recurring image-based TradingView export used as a supporting exhibit for LNG, PARR, APA, HLX, and FRO. These are consistently image-only PDFs; extracting them requires visual reading rather than pdftotext.

## 4. Coverage-selection tooling

`/mnt/user-data/uploads/Articles/Code/Stocks_Searcher` (a personal Python script) is Daniel's own workflow tool for deciding what to cover next: it loads a CSV export, cleans a "Current Payment" price column, sorts by price offered (descending) and date-last-covered (ascending), then lets him filter by GICS industry and payment tier to surface "potential stocks to cover." This is the mechanism that likely generated this entire pipeline of energy/shipping names — a future session could run it against a fresh CSV export to identify the next candidates.

## 5. Data-integrity flags found during this pass

1. **"Contrary To Belief, More Pain For Oil Ahead" is corrupted in both the local folder and the Project copy** — pdftotext recovers only headers/footers/URLs, no article body. Both copies are byte-identical in their emptiness. Needs re-sourcing from Seeking Alpha.
2. **`CEI 2025 Form 10K (AR - no hyperlinks).pdf` is mislabeled** — its content is Cheniere Energy's (LNG) genuine FY2025 10-K. Useful (it became the deepest source for doc 12) but it means there is **no real Camber Energy source material** anywhere in the archive.
3. **`Corporate Numbers.numbers`** — all 14 tables rendered structurally but with zero populated data cells. An empty template, nothing to extract.
4. **The Frontline PPI reconciliation workbooks were missed on the first staging pass**; corrected — see doc 16 §4.
5. **"Test" folder and duplicate copies** — `Test/` duplicates `Published Articles/`; skipped, as were `... copy.pdf` duplicates in `AETUF/`.
6. **Chart image library not deep-analyzed** — the `Charts/` folder was cataloged by filename only in doc 00. Given the doc-19/19d extraction method, this folder is now worth revisiting properly.
7. One personal, non-research file found mixed into `Articles and Reports` was excluded. *(Repo copy: the file's name and description are left out here.)*
8. **Docs 17 (EQT) and 18 (HP) have no staged local source folder** — built from user-supplied charts and web research. Treat fundamentals as sketches.
9. **The EC docs likewise have no local folder**, but 19b/19c/19d/19f all got real primary-source passes. Cautions recorded: (a) small-model PDF extraction produced **three mutually contradictory refining margins** before the 2Q25 report settled it — never trust a single fetch of a figure that matters; (b) the FY2025 reserves statement books production at 248.0 mmboe (679 kboed) against the operational 745 kboed, a ~9% gap that is still unreconciled.
10. **Doc 19's weekly pivot dates are superseded by doc 19d §1.1.** They were read off a lower-resolution weekly image and run one to four weeks early. The correction that matters interpretively: **the 2022 cycle high was April, not May — i.e. EC topped two months *before* Petro's win, not after it.** Doc 19's *price* levels and its channel geometry are unaffected.
11. **Doc 19e's annual deflator index values are withdrawn and replaced by doc 19f.** The monthly source data was re-fetched and matched digit-for-digit against FRED; the recomputed annual indices differ from 19e's by up to **3.35 index points** (2022 oil PPI: 169.611 published, 166.259 recomputed). 19e's *methodology* — the three-lens framework, the circularity argument, the citation register — stands. Only its numbers are superseded. **General lesson: any series transcribed through a summarizing fetch must be re-verified against the source before it is published, and the cheapest re-verification is to re-fetch two full years and compare digit by digit.**
12. **Third-party operating income does not match Ecopetrol's own** in most quarters, by 10% in 4Q25. It is a line-item definition difference, not an error in either. Doc 19f carries both and uses only the company figure. Expect the same on any foreign private issuer.

## 6. Open items / natural next steps

- **ARC Resources (doc 01)** remains the most time-sensitive: the Shell acquisition was expected to close in Q3 2026. Standalone-company piece or merger-arb piece — Daniel's four drafts show him still working that out.
- **TotalEnergies (doc 02)** has a complete Q1 2024–Q2 2026 quarterly data set ready to write from; his draft notes sketch a cup-and-handle target ($102–$117) and a TTE/Brent ratio divergence he flags himself as requiring an implausible Brent price to reconcile.
- **ALVOF and NESR (doc 03)** both have technical-only sketches with no fundamental writeup.
- **EQT (doc 17)** needs a 10-Q/earnings deck/transcript pass, plus a decision on whether the unconfirmed double-top read is worth featuring.
- **HP (doc 18)** needs a 10-K/10-Q/transcript pass, a decision on which technical read to lead with, and a PPI workbook — build it on the doc-19f template, not the APA one.
- **EC (docs 19 through 19f)** is the closest to publishable of the whole pre-publication set, and the number set behind it is now finished: chart, fundamentals, product portfolio, event history, a 22-quarter reconciliation, a defensible custom deflator, and a fully link-checked provenance register. **The remaining work is writing, not research.**
  - **Closed since the last index update:** the 2Q26 report PDF is located (`https://files.ecopetrol.com.co/web/esp/inversionista/reporte-2q-2026.pdf`; the 2026 naming convention changed to `reporte-2q-2026.pdf`, which is why the guessed `reporte-2q26-eng.pdf` shapes 404); the PPI workbook exists with the COP/USD decision resolved; all 22 quarterly reports are sourced and reconcile to the company's own full-year figures.
  - **Still outstanding:** the 20-F pass for Permian working interest, field-level production rates in kboed, export destinations by region, Cartagena's true nameplate, historical FEPC balances quarter by quarter, and a monthly Colombian IPP panel (~100 DANE bulletin fetches, and not an independent check anyway).
  - **Four angles are now identified, each differentiated.** (1) *Recovery, not discovery* — of 2025's ~300 mmboe of gross additions, **48% came from enhanced recovery and 47% from revisions; only 5% from extensions and discoveries**, with ~42% of production already injection-supported. This is what a national oil company does when it is forbidden to explore. (2) *The barrel is the problem, not the barrel count* — a heavy, high-metal, high-residue slate carrying a structural ~$6.50 discount, against a product basket whose premium over Brent went from +$7 to +$32 (doc 19c §5.2). (3) *What re-rated is Colombia, not the barrels* — doc 19d maps every leg of the advance to an election, a crude shock or a crack spread, and almost none of it to volumes. (4) **New, and the strongest of the four:** *the stock leads its own earnings by a quarter, and the deflator everyone uses is broken.* Concurrent correlation of quarterly return with USD EBITDA change is +0.05; one-quarter-ahead is +0.51. Twice in five years EC's worst quarter coincided with its best operating quarter — 2Q22 (−41.9% on the tape against the panel's highest EBITDA) and 4Q25 (+15.7% against the panel's lowest). Meanwhile the standard oil PPI deflator reports **+29.7% real EBITDA growth** from the 2Q22 peak to 2Q26 where every non-circular basis reports a **~20% real decline**. That is a sign flip, not a rounding difference, and no one else is going to have it.
  - **Timing.** The 15 September EGM replaces six of nine directors — and on the evidence of 3Q24 and 2Q22, governance events move this stock harder than earnings do. The 3Q26 print lands in the week of 16 November, which is also the week the 2026 advance channel's lower rail reaches the current $17.25. Management's own FEPC guidance assumes Brent falls to $72 in 2027.
- A genuine **Camber Energy** source document is still needed if that ticker is to be covered.

---

*This index and its supporting documents were compiled from the full local "Articles" folder plus the Project's existing files, per Daniel's request for a comprehensive background for future SeekingAlpha writing.*
