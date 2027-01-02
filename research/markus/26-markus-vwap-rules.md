# 26 · Markus VWAP Band Pullbacks: Rules for the Backtest (draft v0.2)

**Status:** draft v0.2, 2027-01-02. This is not locked yet. v0.2 takes Daniel's answers: 24/7 crypto, previous-period bands that keep developing, ATR(14) on each chart, yearly on the 4-hour chart, and a stop 1 ATR beyond the line. Lines marked **[assumed]** are Claude's defaults where the rules still leave a gap. Once the two **open questions** at the end are settled, this file becomes v1.0: the YAML in §10 is frozen and hashed, and the backtest refuses to run against any other version (the `event-study-ranges` method).

**Scope:** VWAP ±1σ bands only. Value area and POC are a separate strategy with their own rules later.

**Skills route (hierarchy + sweeper, r4fd2f6):** `event-study-ranges` leads (pre-registration, controls, BH, discovery/holdout, verdict wording), supported by `ml4t-triple-barrier` (outcomes) and `ml4t-point-in-time` / `ml4t-lookahead-bias` (what is known at each bar).

---

## 1. Data
- **Instruments:** Coinbase BTC-USD and ETH-USD, every trade, from the T27 archive on the Mac (`~/EnergyDeskData/trades`). Bands and bars are built from trades, not from vendor bars.
- **Hours (Daniel: 24/7 crypto):** every trade counts, weekends included. The day boundary is the Globex open, 17:00 Chicago time, daylight-saving aware.
  - **Sessions [assumed; open question 1]:** every calendar day D is a session, from 17:00 CT on day D−1 to 17:00 CT on day D. That makes 7 sessions a week, and the Saturday and Sunday sessions belong to the week that is ending.
- **Periods tested:** discovery is 2022-01-01 to 2024-12-31 and holdout is 2025-01-01 to 2026-12-31, both dated by the signal bar.
- **Warm-up:**
  - The archive starts 2022-01-01 00:00 UTC, one hour after the Globex-style anchor of 2021-12-31 17:00 CT. So the 2022 yearly, Q1 and January developing lines start at the first archived trade, one hour late. The first daily session (Jan 1, 2022) and the partial first week (it began Sunday 2021-12-26) are left out.
  - The previous-period lines need the previous period's start, so they exist only from the second period of each kind: previous-yearly from 2023, previous-quarterly from Q2 2022, and so on.
  - ATR needs 14 bars on each chart before any line can arm.

## 2. Periods and anchors (Daniel's rule)
Every period starts at the **Globex open, 17:00 CT, on the evening before its first day**.

| Period | Starts at | Example |
|---|---|---|
| Daily | 17:00 CT the evening before each calendar day | Tuesday's daily begins Monday 17:00 CT |
| Weekly | Sunday 17:00 CT | the Globex weekly open |
| Monthly | 17:00 CT the evening before the 1st | the month begins on a Tuesday → Monday 17:00 CT (Daniel's example) |
| Quarterly | 17:00 CT the evening before Jan 1, Apr 1, Jul 1, Oct 1 | 2026-07-01 (Wed) → Tue 2026-06-30 17:00 CT |
| Yearly | 17:00 CT on Dec 31 | 2027 → Thu 2026-12-31 17:00 CT |

## 3. The lines
For each period there are **two sets**, each with a **+1σ** and a **−1σ** line. That makes 5 periods × 2 sets × 2 = **20 lines** at any moment. The VWAP centre line is computed but is not a trading line.

- **Developing set:** anchored at the period's start and updated on every trade.
  - VWAP = Σ(price·size) / Σsize, over the trades since the anchor.
  - σ = √(Σ(price²·size) / Σsize − VWAP²): the volume-weighted standard deviation of trade prices since the anchor.
  - The lines are VWAP ± 1σ. The T27 minute files hold these sums, so the values are exact.
  - **[assumed; open question 2]** This is the volume-weighted, every-trade σ. Her Sierra study may compute σ another way (bar-based, or not volume-weighted), which would move the bands.
- **Previous-period set (Daniel: keeps developing):** the VWAP and ±1σ anchored at the **previous** period's start, which keep taking in every trade through the current period, so they keep moving. At each new period the anchors move up by one period. The new developing set starts from the new period's start, and the previous set is now anchored at the start of the period that just ended.
- **Value at a bar:** a line's value at a bar is its value at that bar's close, as the chart draws it. Entries are at the close, so nothing later is used.

## 4. Which chart each period is traded on (Daniel's rule)
| Period | Chart |
|---|---|
| Yearly | 4-hour (Daniel) |
| Quarterly | 1-hour |
| Monthly | 30-minute |
| Weekly | 5-minute |
| Daily | 1-minute |

Bars are built from every trade and aligned to the 17:00 CT session start: 4-hour bars start at 17:00, 21:00, 01:00, 05:00, 09:00 and 13:00 CT, and shorter bars on their own boundaries. A period's lines are armed, tagged and traded **only on its own chart**. Other periods' lines count only for confluence (§6).

- **ATR (Daniel):** ATR(14) on that same chart, using Wilder smoothing of true range **[assumed: Wilder]**. Its value at a bar includes the bar.

## 5. The signal (Daniel's rule, written as a state machine per line)
For each of a chart's 4 lines (developing ±1, previous ±1):

1. **Arm.** The line is armed on the side where price has traded at least **2 ATR** away from it:
   - above, when a bar's `high − line ≥ 2·ATR`;
   - below, when a bar's `line − low ≥ 2·ATR`.
   If price later reaches 2 ATR on the other side, the arm switches to that side.
2. **Tag (pullback).** After arming, the first later bar that reaches the line triggers the signal. Armed above, that is a bar whose low ≤ line. Armed below, a bar whose high ≥ line. The candle only has to touch the line; it doesn't have to close beyond it. A bar that jumps past the line also counts.
3. **Entry.** At the **close of the tagging bar**. The trade goes **in the direction of the armed side**: long if armed above (the pullback comes down to the line), short if armed below.
4. **Reset.** After a tag the line is unarmed. It can arm again with a new 2-ATR move on either side, so one line can give several signals in a period.
5. **New period.** The new developing lines start unarmed. The old developing lines carry on as the previous-period lines, the same lines uninterrupted, so they keep their arm state. The old previous-period lines end.

**Setup label** (kept on every signal; a descriptive split, not a separate rule):
- **through:** before arming, price was on the **other** side of the line (a close beyond it), then crossed and ran 2 ATR. This is Daniel's "go up through the −1 … pull back to it".
- **bounce:** before arming, price came from the armed side and tagged the line without a close beyond it. This is Daniel's "tag the −1 from below, drop, then short the pullback tag".
- **open:** the line began the period with price already on the armed side.

The same rule covers both of Daniel's setups, because it only asks which side price ran 2 ATR on.

## 6. Confluence ("the more lines there, the better")
- **Count [assumed]:** at the signal bar, the number of the other 19 lines whose value is within **0.5 × ATR** (the entry chart's ATR) of the tagged line.
- **Direction note:** the count is computed the same way for longs and shorts.

## 7. Outcomes (Daniel has no target yet, so the primary outcome needs none)
- **Primary:** the signed move from entry to the close 20 bars later on the entry chart, in that chart's ATR. It is positive when the trade direction was right. **[assumed: 20 bars]**
- **Secondary, provisional bracket** (`ml4t-triple-barrier`):
  - target: the opposite line of the same set (long off −1 → the +1 line, using its value at each later bar);
  - stop: **1 ATR beyond the tagged line** (Daniel);
  - time limit: 50 bars.
  It is reported as the share of signals reaching the target first, and the average result in R.
- **Also recorded:** largest favourable and adverse moves within 50 bars (MFE/MAE, in ATR).
- **Costs:** results are gross, with Coinbase fee and spread scenarios shown beside them. On the 1-minute daily setups costs can decide the answer.

## 8. Combos and the hierarchy
- **Active higher period:** a signal on a higher period H is *active* for 20 bars of H's chart after its entry **[assumed]**. It stops being active early if its bracket (§7) finishes.
- **Combo of a signal:** the signal's own period plus the set of higher periods with an active signal **in the same direction**.
  - There are 31 combos: the daily has 16 (any subset of W, M, Q, Y), the weekly 8, the monthly 4, the quarterly 2 and the yearly 1.
  - This is the table Daniel asked for ("if a yearly and daily is good…").
- **Confluence test:** one more test per period, the rank correlation between the confluence count and the primary outcome.
- **Split:** results are shown for BTC and ETH, and pooled.

## 9. Statistics and verdicts
- **Controls:** for each signal, up to 30 bars on the same chart, in the same direction and the same hour-of-day bucket, within ±5 trade dates and at least 10 bars from any signal. The signal's outcome is compared with the **median of its controls** (at least 10 controls, or the signal is dropped). This shows whether the tag adds anything beyond the drift.
- **Tests:** a sign-flip test on (signal − control) per combo. Benjamini-Hochberg at q = 0.10 across all 31 combos plus the 5 confluence tests, in discovery.
- **Verdicts (exact wording):**
  - *replicated:* BH-significant in discovery, and in the holdout the same sign with one-sided p < 0.10 and n ≥ 10;
  - *not replicated*, *holdout too small*, *not significant*;
  - *too few to judge:* fewer than 30 discovery signals.
  - Expect yearly combos to land here: 2022–2024 holds only 3 yearly periods.
- **Lookahead guards:**
  - lines and ATR use only trades up to each bar's close;
  - the previous-period lines are running sums too, taken only up to each bar's close;
  - entries happen at the close of the tagging bar, never earlier.
  - A second reader checks the code against this file line by line before results are shown.
- **Seed:** 20270102.

## 10. Pre-registration (frozen at v1.0; values below are the v0.2 draft)
```yaml
study: markus-vwap-band-pullbacks
version: 0.2-draft
instruments: [coinbase:BTC-USD, coinbase:ETH-USD]
source: T27 archive (every trade, 24/7, weekends included)
anchor: 17:00 America/Chicago on the evening before the period's first calendar day (sessions every day, weekly from Sunday 17:00)
periods: {daily: 1m, weekly: 5m, monthly: 30m, quarterly: 1h, yearly: 4h}
lines: {sets: [developing, previous_still_developing], bands: [+1sd, -1sd], sd: volume_weighted_every_trade}
atr: {length: 14, smoothing: wilder, chart: own}
arm: {distance_atr: 2.0, measure: bar_extreme}
tag: {rule: bar_reaches_line, close_beyond_required: false}
entry: close_of_tag_bar
direction: armed_side (above=long, below=short)
reset: after_tag; at a new period the developing lines continue as the previous set (arm kept), new developing lines start unarmed
confluence: {other_lines_within_atr: 0.5}
outcome_primary: {signed_close_to_close_bars: 20, units: atr_entry_chart}
outcome_secondary: {target: opposite_line_same_set, stop_atr_beyond_line: 1.0, time_bars: 50}
active_higher_period: {bars_own_chart: 20, ends_early_on_bracket_exit: true}
combos: 31
controls: {per_signal_max: 30, min: 10, same: [chart, direction, hour_bucket], window_trade_dates: 5, min_gap_bars: 10}
tests: {per_combo: sign_flip, confluence: spearman, bh_q: 0.10, family: 36}
discovery: [2022-01-01, 2024-12-31]
holdout: [2025-01-01, 2026-12-31]
verdicts: [replicated, not replicated, holdout too small, not significant, too few to judge]
seed: 20270102
```

## 11. Open questions for Daniel
1. **Weekend sessions:** with 24/7 crypto, the default gives every calendar day its own daily session, from 17:00 CT the evening before, with Saturday and Sunday belonging to the ending week. Is that how your charts draw it? The alternative is to fold the weekend into Monday's session.
2. **σ in her Sierra study:** every trade, volume-weighted (default), or bar-based? A screenshot of the VWAP study's settings would settle it, because it moves every band.

**Answered 2027-01-02:**
- 24/7 crypto, not CME hours.
- The previous-period bands keep developing.
- ATR(14) on each chart.
- Yearly on the 4-hour chart.
- Stop 1 ATR beyond the tagged line.

**Also assumed, to review when convenient:** confluence within 0.5 ATR; primary horizon 20 bars; a higher-period signal stays active for 20 bars of its own chart; Wilder ATR.
