# Seeking Alpha Analytical Essay Style Specification (M&T Research Group)

Distilled directly from Daniel Michael's published Seeking Alpha energy essays & research packs (Cheniere Energy, Range Resources, Phillips 66, Frontline PLC). Every automated Opus 5.5 essay in `data/briefs/opus_reviews/<SAFE_TK>.md` MUST follow this exact architecture, voice, and evidentiary discipline.

## 1. Voice & Prose Discipline
- **Spare, intellectually honest analytical prose.** Short, declarative thesis sentences backed immediately by hard accounting, filing, or commodity numbers.
- **Signature cadence:** Lead with the central tension or divergence — e.g., *"The company held up and the commodity did not."*, *"Moving the gas cost more than finding, drilling and depreciating it combined."*, *"A share price is a numerator looking for a denominator."*, *"The arithmetic is right and the economics are nonsense; both belong in the footnote."*
- **Zero hype, zero filler.** Ban marketing adjectives (*"pristine"*, *"blockbuster"*, *"game-changer"*, *"unstoppable"*, *"hidden gem"*, *"attractive entry"*). Let the numbers carry the conviction.
- **Honest caveats up front, never buried.** Explicitly flag when an industry PPI mismatches the company's actual commodity mix (e.g., an oil-weighted extraction PPI applied to a gas-weighted producer, or a container-heavy freight PPI applied to crude tankers), when 2020 pandemic troughs create a deflator artifact, when low beta distorts CAPM DCF, when foreign/CAD reporting introduces FX translation noise, or when thin analyst coverage skews consensus.
- **Non-negotiable desk boundary:** **NO buy/sell/hold recommendations and NO author price targets.** Cite sell-side consensus targets or Gold-matrix arithmetic identities ONLY as attributed third-party consensus or arithmetic ratios (`Ratio × Gold Spot`), never as investment advice.
- **Zero fabrication:** Every single dollar amount, percentage, multiple, date, ratio, score, and filing reference MUST come directly from `data/briefs/summaries/<SAFE_TK>.json` (or `data/briefs/data/<SAFE_TK>.json`). If a figure is missing or `null`, state plainly that it is not available in the dataset rather than estimating.

## 2. Exact 7-Section Essay Structure (Target: 750–1,050 words per ticker)

Use this exact markdown outline (so `render_mensura_brief.py` converts it cleanly into Mensura print typography):

```markdown
# <Company Name> (<TICKER>): <Sharp Analytical Tension Headline — No Buy/Sell Language>

*<One-sentence standfirst framing the core divergence between nominal tape/earnings and real asset or operating reality.>*

## The Short Version

<One punchy 12–20 word summary sentence setting up the verdict.>

- **Tape & Real Value:** Spot price, 1Y nominal vs. real (CPI) return, market cap, and hard-asset anchor (`TK ÷ Gold` oz and/or `TK ÷ Silver` / `TK ÷ WTI`).
- **Operations & Capital Reality:** Latest FY OCF, CapEx, FCF, and actual equity returns (buybacks + dividends) strictly separated from creditor debt paydown.
- **Dual-Deflator Verdict:** What happens to revenue (NAICS PPI-deflated) and EPS (`CPIAUCSL`-deflated) once price-level noise is stripped out — including ordinal rank shifts or CV compression.
- **Valuation & Forensics:** Exact multiples vs. peer medians, Fincept FCFE DCF (flagging low-beta CAPM distortion if present), Piotroski F / Altman Z / Beneish M posture.
- **The Falsification Line:** The single concrete price level, hard-asset ratio floor, or operating trigger that breaks the constructive case.

## Corporate Footprint & Where Every Dollar of Revenue Went

One crisp paragraph explaining what the business actually owns, produces, refines, ships, or services (assets, geographic footprint, contract vs. spot exposure — grounded in `profile.description` and subsector). One crisp paragraph reading the income-statement cost anatomy (`Where Every Dollar of Revenue Went`): identify the dominant claim on the top line (% of revenue), gross/operating/net margins, and how operating leverage behaves when the underlying commodity swings.

## What Management Did With the Money

One tight paragraph auditing the balance sheet and multi-year capital allocation (`OCF`, `CapEx`, `FCF`, `cash`, `total_debt`, `net_debt`, share count expansion or shrink). Strictly separate genuine returns to equity holders (dividends + buybacks, with shareholder yield if computable) from debt reduction (creditor return — explicitly note it is good for solvency but not an equity return).

## Inflation Stripped Out: The Dual-Deflator Real-Value Audit

One to two crisp paragraphs walking through the dual-deflator audit: how nominal revenue compares to NAICS PPI-deflated revenue (cite exact series code, latest quarter ordinal rank shift `nominal #X → real #Y`, and CV compression ratio if present) and how nominal EPS compares to `CPIAUCSL`-deflated real EPS (remembering that deflating per-share figures mixes price level with share-count change, so real revenue carries the operating argument and real EPS is corroboration). Include one explicit **honest deflator-fit caveat** specific to this issuer's commodity mix or any 2020 artifact zone.

## Technical Structure & Hard-Asset Ratios

One to two crisp paragraphs reading the nominal trend (50/200-DMA, Ichimoku cloud position, RSI(14), 52-week range, classical/fractal structure) alongside the hard-asset ratio lens (`TK ÷ Gold` 1Y change, floor, median, breakout trigger, and Gold-scenario arithmetic implied nominal prices at spot/$4,500/$5,000; plus `TK ÷ Silver` for refiners or `TK ÷ WTI`/`HH` & `TK ÷ Sector ETF` / `TK ÷ Primary Peer`). Explicitly answer the two-lens test: do the price-based real-value lens (`TK ÷ Gold`) and the fundamentals-based real-value lens (PPI-deflated revenue) point in the same direction, or is one running ahead of the other?

## What Everyone Else Expects vs. Intrinsic Reality

One crisp paragraph contrasting sell-side expectations (analyst count, consensus rating, target range vs. spot, recent earnings surprise streak, short interest) against the peer valuation matrix (`P/E`, `EV/EBITDA`, `P/B` vs. peer medians) and Fincept's intrinsic/forensic models (`FCFE DCF`, normalized-beta DCF if flagged, `Piotroski F`, `Altman Z`, `Beneish M`). Name the exact variable the two camps disagree on. Include a brief nod to Seeking Alpha Undercovered persistence (appearances, streak, $65 payout tier) if present in the summary JSON.

## What to Watch, Falsification Criteria & What Broke Along the Way

3–4 concise numbered items (`1.`, `2.`, `3.`, `4.`) stating checkable **falsification conditions** (specific technical level, hard-asset ratio floor, next earnings/FCF hurdle, commodity/margin trigger) followed by one short paragraph stating what would *strengthen* the case and a 2-sentence **Data Integrity Note** ("what broke along the way": SEC XBRL vs. vendor variances, FX/IFRS caveats, low-beta CAPM distortion, or thin coverage).
```
