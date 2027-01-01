# Liquidity desk — method

What the desk tracks every weekday: the dated cash events that move bank reserves, how big each one is, and how sure the figure is. It also checks, with a test fixed in advance, whether ES, NQ, CL, GC, ZN and 6J trade in wider multi-day ranges around those dates. Code: `pipeline/liquidity/`. Output: `data/liquidity/`. Pre-registration: `prereg.yml` (locked in `PREREG_LOCK.json`).

This is research. Nothing here is a trade recommendation.

## 1. Sources (all official or the exchange's own data)

| What | Source | Published |
|---|---|---|
| Auction announcements and results; publicly held amount maturing | TreasuryDirect auction web service (TA_WS); Treasury Fiscal Data `auctions_query` for history | announcements a few days before; results at 11:30 AM ET (bills) and 1:00 PM ET (coupons) |
| TGA balance, debt cash issues and redemptions, tax receipts | Daily Treasury Statement (Fiscal Data API) | 4:00 PM ET for the previous business day |
| SOFR (with 1st and 99th percentiles), EFFR | NY Fed Markets API | 8:00 AM and 9:00 AM ET for the previous business day |
| ON RRP results; standing repo facility results and rate; Fed bill purchases | NY Fed Markets API | RRP 1:15 PM ET; repo 8:30 AM and 1:45 PM ET |
| Fed holdings by CUSIP (SOMA) | NY Fed Markets API | weekly (Wednesday as-of) |
| Reserves and TGA, Wednesday level; IORB; target range | FRED (Federal Reserve Board H.4.1 and policy rates) | H.4.1 Thursday 4:30 PM ET |
| FOMC meeting dates | Federal Reserve Board calendar pages | yearly; tentative dates for the next year |
| Treasury's assumed end-of-quarter cash balance | Treasury's quarterly borrowing estimates (`treasury_targets.json`) | early Feb, May, Aug, Nov |
| Fiscal quarters, earnings releases, shares, buybacks | SEC EDGAR submissions and XBRL (10-Q, 10-K, 8-K Item 2.02) | as filed |
| Futures daily bars | Yahoo Finance chart API, front-month continuous | after each session |

Cross-checks run on every build (`status.json`): the auction-based net settlement against the Daily Treasury Statement's net debt cash (they should correlate above 0.9), and the H.4.1 Wednesday TGA against the DTS closing balance.

## 2. The calendar

**Direction.** Cash paid into the TGA leaves the banking system: it comes out of reserves, or out of ON RRP while RRP still holds money. Positive net = drain; negative = add.

**Treasury settlements.** Gross = the public offering amounts settling that day (Fed add-ons are not new cash). Maturing = Treasury's own announced figure for publicly held securities maturing on the issue date. Treasury states it once for bills and once for notes and bonds together, so the two are summed, not each row. Where a group has no announced figure (TreasuryDirect does not carry it, and Fiscal Data's copy lags), that group's maturing amount is estimated: par issued for the CUSIPs maturing, less what the Fed held in the weekly SOMA holdings just before the date (the latest holdings for dates ahead). Securities maturing on a weekend or holiday are paid the next business day, so that is where they count. After the fact, a day's settlement net is the Daily Treasury Statement's debt cash issues less redemptions (known); the auction-based figure stays in the detail.

**Labels.**
- *Known*: published after the fact (auction results, the Daily Treasury Statement, outstanding debt).
- *Announced*: published ahead (an auction announcement, the FOMC calendar, Treasury's quarter-end cash assumption).
- *Estimated*: computed here with a stated rule. A day's label is the weakest of its parts.

**§2.3 Estimated issues.** A bill or coupon term not yet announced repeats its own cycle at the size of its latest auction. The cycle is the median gap of its last four issue dates: weekly, every four weeks, monthly (the 2-, 5- and 7-year notes settle at month-end) or quarterly. Cash management bills are not projected.

**Tax dates.** IRS due dates (Jan 15, Apr 15, Jun 15, Sep 15, Dec 15), moved to the next business day. After the fact, the amount is the corporate plus non-withheld individual receipts in the DTS (known). Ahead of it, the amount is the same due date a year earlier (estimated).

**Scale.** Each day's net is shown as a share of reserves, with `rrp_cover`: the share of a drain that ON RRP could absorb before reserves fall.

## 3. Regime (descriptive thresholds, fixed)

| Measure | Bands |
|---|---|
| SOFR − IORB | below −5 bp: soft; −5 to +2 bp: firm; above +2 bp: pressure |
| At the ceiling | SOFR's 99th percentile at or above the standing repo minimum bid rate, or standing repo take-up above $1 bn that day |
| ON RRP | above $200 bn: ample; $50–200 bn: thin; below $50 bn: drained |
| Reserves | Wednesday level, and its change over 4 weeks |
| TGA | latest balance against Treasury's assumed quarter-end balance (the gap is cash still to raise or release) |

The bands label the state; they are not forecasts. A regime explains why the same amount can matter more one week than another. Big announced numbers tend to be traded ahead of the settlement date (the user's own premise). The study's *pre* window looks for that.

## 4. Buyback windows (estimated)

The universe is the top 50 US-headquartered companies by market cap, plus the energy coverage list (`data/stocks.json`, group Coverage). Market cap = latest close × shares on the latest 10-Q/10-K cover. Multi-class companies are read from the filing's XBRL instance; Berkshire's Class A counts as 1,500 Class B shares.

- **Blackout:** from 14 calendar days before the fiscal quarter-end through the first business day after the earnings release. The window reopens on the second business day after it.
- **Release:** the last 8-K with Item 2.02 filed after the quarter-end and no later than that quarter's 10-Q/10-K (within 75 days). An earlier Item 2.02 in that window is usually deliveries, a pre-announcement or a charge (TSLA, ABBV). Without one, the 10-Q/10-K filing date.
- **Next quarter:** month-end filers add three months. 52/53-week filers add 13 weeks, except that the fiscal-year quarter ends where the company's year ends: the last given weekday of its month (NVDA) or that weekday nearest the month-end (DIS), so it runs 13 or 14 weeks. The next release is the quarter-end plus the company's lag for the same fiscal quarter a year earlier, or the median of its last four interim lags.
- **Cycles:** companies are grouped by quarter-end month: Mar/Jun/Sep/Dec, Jan/Apr/Jul/Oct, Feb/May/Aug/Nov.
- **Buyback dollars:** the repurchase tag the company reports now (`PaymentsForRepurchaseOfCommonStock` or `PaymentsForRepurchaseOfEquity`). Trailing four quarters = latest year-to-date + prior fiscal year − prior year's same year-to-date, from reported facts (company facts when the concept endpoint is partial). A figure older than 200 days is not used for the yield.
- **Market cap** only for 10-Q filers: a 20-F/40-F cover counts ordinary shares while the US price is per ADR.

Caveats:
- Company policies differ and are rarely published.
- Rule 10b5-1 plans keep buying through blackouts.
- The history uses today's top 50 (survivorship).
- Foreign filers (20-F/40-F) get no window estimate.

## 5. Swing-range study

The test is fixed in `prereg.yml` (questions, events, windows, controls, statistics, verdicts) and summarised here.

Implementation notes (choices the file does not spell out, and corrections made after an independent review on 2026-12-31) are listed in `pipeline/liquidity/swing_study.py` and printed in every result file. The pre-registration itself did not change.

**Primary outcome: daily log range.** The mean daily log(high/low) in a window, against its own median over sessions t0−62..t0−3. Each session's high and low come from one contract, so roll jumps between contracts do not enter. This follows `ml4t-continuous-futures`.

**Secondary outcome: 3-session swing.** Swings that span a suspected roll gap are dropped.

**Windows.** pre (t0−2..t0−1), event (t0..t0+2), post (t0+3..t0+5).

**Events.** Each event class is defined from figures known before the date (`ml4t-point-in-time`).
- Settlement deciles use only the previous 252 business days (`ml4t-lookahead-bias`).
- FOMC and tax dates are scheduled.
- Buyback blackouts use the stated rule.

**Controls.** Sessions within ±30 sessions that are at least 3 sessions away from any event of any class. Each event's outcome is compared with the median of its controls.

**Statistics.**
- Bootstrap 95% CI and a sign-flip randomization p-value.
- Benjamini–Hochberg across every primary test, at q = 0.10 (`ml4t-backtest-overfitting`).
- Fewer than 30 events in discovery is "too few to judge" (desk rule MIN_OBS).

**Discovery and holdout.** Discovery is 2018–2023; holdout is 2024 to the latest session. A finding counts only if the holdout agrees.

**Reading a result.** "Ranges about 12% wider than usual over the three sessions from the event, replicated in the holdout" describes range expansion. It is not a direction. Effects are reported in percent and in the contract's points at today's typical range.

## 5b. Analytics (descriptive, `pipeline/liquidity/analytics.py` → `analytics.json`)

Nothing here is a test or a forecast, and nothing changes §5.
- **Stress map.** Eight gauges, each the percentile of today's value among every observation of that series since it starts, oriented so 100 = the tightest it has been: SOFR − IORB; SOFR 99th percentile − SOFR; SOFR 75th − 25th percentile; ON RRP; reserves as a four-week change (the level drifts for years, so it is ranked as a change); standing repo take-up over 20 sessions; 3-month AA financial CP − 3-month T-bill (FRED `DCPF3M`, `DTB3`); 10-year SOFR swap − 10-year Treasury par yield (DTCC, since 2025-12). A series with fewer than 20 observations is shown unranked.
- **Rate gauge.** SOFR with its 1st/25th/75th/99th percentiles inside the target range, IORB and the standing repo minimum bid rate.
- **Regime history.** The §3 bands applied to every day: the buffer since 2018, funding since IORB began (2021-07-29).
- **Event tiles.** Next dates come from `swing_study.event_dates` run on `history.csv` extended forward (the calendar's known and announced settlements, tax days, month and quarter ends, scheduled FOMC days, estimated blackout shares). E1/E2 look only as far as the calendar's amounts; E7/E8 only as far as the blackout estimates.
- **Since the lock.** `swing_study.json` counts, per test, the events after `PREREG_LOCK.json` `locked_at`: how many and how many were wider. These are part of the holdout; no new p-value is computed from them.
- **Weekly flows.** Net settlement cash per week as a share of reserves since 2018.

## 6. Briefs

- **Morning brief.** Weekdays, sent by 7:20 AM CT. It covers the regime, today's and the next 10 sessions' events, buyback windows, and per-contract notes with the study's verdicts. Every number comes from `data/liquidity/`.
- **Contract briefs.** ES, NQ, CL, GC, ZN, 6J.
- **Per-ticker liquidity context.** Feeds the equity briefs: buyback window, trailing buybacks and yield, next estimated release.

The gate (`pipeline/brief_gates.py liquidity|contract`) checks four things:
- Every number traces to a file.
- Every amount carries a label.
- The data is fresh.
- No buy/sell language.

## 7. What can go wrong

- Treasury changes auction sizes between announcements, so the estimated issues are only a guide beyond the announced week.
- The tax estimate repeats last year. Receipts move with profits, and in 2020 the IRS moved the April and June dates to July 15 (the study keeps the statutory dates).
- GSE cash, Treasury buybacks and Fed bill purchases also move reserves. Fed bill purchases are shown in the regime; the other two are not modelled.
- An event can coincide with others (a mid-month coupon settlement on a tax date). The study reports how often each class overlaps.
