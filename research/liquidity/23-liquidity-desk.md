# 23 — Liquidity desk (Treasury/Fed cash calendar, buyback windows, swing-range study)

Built 2026-12-31 in `dmic7995/energy-desk` (PR #38). Library skills `treasury-liquidity`, `buyback-windows` and `event-study-ranges` were added in ai-skills-library PRs #50 and #51.

## What it is
- **Cash calendar**, by business day:
  - Treasury settlements: public offering less publicly held maturing amount.
  - Tax dates, month-ends and quarter-ends, FOMC decisions.
  - Each day shows the net to the TGA, its direction (drain or add), its share of reserves, and how much ON RRP can absorb.
  - Every amount is labelled known, announced or estimated.
  - Cross-check: correlation 0.977 with the Daily Treasury Statement over 1,146 settlement days.
- **Regime**:
  - SOFR against IORB and the standing repo rate (4.25% on 2026-12-31).
  - ON RRP (about $0.6 bn: drained), reserves, and the TGA against Treasury's quarter-end assumption.
  - Treasury's assumptions are $850 bn at end-Dec 2026 and $1.000 tn at end-Mar 2027, from press release sb0675 of 2026-11-02.
- **Buyback windows**:
  - Covers the top 50 US companies by market cap plus the coverage list.
  - Blackouts are estimated from SEC filings: from 14 days before the quarter-end through the first business day after the earnings 8-K.
  - Trailing buybacks and buyback yield come from XBRL.
- **Swing-range study**:
  - Pre-registered in `research/liquidity/prereg.yml` and hash-locked before any result.
  - Covers ES, NQ, CL, GC, ZN and 6J from Q1 2018: 162 primary tests, Benjamini–Hochberg at q 0.10, at least 30 events per test. Discovery is 2018–23; the holdout is 2024–26.

## Study results (data through 2026-12-30)
Ranges against matched ordinary days. These are ranges, not direction.

| Event | Contract | Window | 2018–23 | 2024–26 | Verdict |
|---|---|---|---|---|---|
| FOMC decision | ES | event day and next 2 | +27.5% | +20.0% | replicated |
| FOMC decision | NQ | event day and next 2 | +18.9% | +13.4% | replicated |
| FOMC decision | ZN | event day and next 2 | +16.4% | +14.9% | replicated |
| FOMC decision | 6J | event day and next 2 | +21.2% | +78.9% | replicated |
| Month-end | CL | event day and next 2 | +14.6% | +21.2% | replicated |
| Month-end | ZN | sessions 3–5 after | +19.3% | +12.9% | replicated |

What did not show up:
- **Large net settlement days (drains or paydowns):** not significant on any contract.
- **Tax dates and quarter-ends taken alone:** too few events to judge.
- **Buyback blackout turns:** too few to judge, and they use today's top 50 for every year (survivorship).

## Where to find it
- **Desk:** the X. Liquidity tab, plus a "Liquidity Today" card on the Overview.
- **Files:**
  - Morning brief: `data/liquidity/brief/latest.html`.
  - Contract briefs: `data/liquidity/contracts/<C>.html`.
  - Per-ticker context: `data/briefs/liquidity/<TK>.json`, which equity drafts may cite through the new `liquidity` stage.
- **Brief priority** (`data/lists/priority.json`): contracts first, then XOM, CNX, VLO, DINO, EOG, LNG, VTOL, PSX, PNRG, CLB, PARR, CRC.
- **Morning brief:** sent weekdays by 7:20 AM CT. A scheduled task dispatches W19 at 7:14 CT; email needs the Actions secrets LIQUIDITY_BRIEF_TO, MAIL_USERNAME and MAIL_APP_PASSWORD.

## Using it in articles
- Quote blackout and release dates as estimates.
- Quote buyback dollars as SEC-filed.
- Cite study effects only with their verdict and n.
- No trading calls.
