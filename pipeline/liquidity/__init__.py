"""Liquidity desk: Treasury and Fed cash-flow calendar, buyback windows, swing-range study, briefs.

Modules (run each with `python -m pipeline.liquidity.<name>` from the repo root):
  sources       fetchers for the official sources (Treasury Fiscal Data, NY Fed, FRED, Fed, SEC, Yahoo bars)
  build         fetch everything and write data/liquidity/ (raw series, calendar, regime, history panel)
  liq_calendar  dated cash events with net amounts, each labelled known / announced / estimated
  regime        SOFR against IORB and the standing repo rate, ON RRP, reserves, TGA against Treasury's target
  buybacks      top 50 US companies by market cap plus the coverage list: fiscal quarters, estimated blackouts
  swing_study   pre-registered test of multi-day ranges around the events since Q1 2018 (research/liquidity/)
  briefs        the weekday 7:20 AM CT liquidity brief, the six contract briefs and the per-ticker context
  mail          send the morning brief by SMTP to the addresses in a GitHub secret

Every figure written here carries its source and a label: known (published), announced (Treasury or the
Fed has said it), or estimated (computed here from a stated rule). See research/liquidity/METHOD.md.
"""
