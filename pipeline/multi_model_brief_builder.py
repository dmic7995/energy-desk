#!/usr/bin/env python3
"""Multi-model, section-proportionate Seeking Alpha article builder for Energy Desk.

Models every brief strictly after Daniel Michael's Seeking Alpha articles in
~/Desktop/Articles/Published Articles, routing each section to the model family
and effort tier proportionate to its analytical complexity across BOTH quota pools
(Gemini 4 Hydrogen/Carbon/Neon + Claude 5.5 Sonnet/Opus) with automatic failover:

  Stage 1 (Parallel across 3 distinct model families):
    - Part A [Low-Med effort — Corporate Intro + 2026/2025/2024 Project Chronology]:
        4 paragraphs: Corporate Intro, 2026 Projects, 2025 Projects, 2024 Projects.
        Primary:  gemini-4-hydrogen-medium
        Fallback: gemini-4-carbon-low -> claude-sonnet-5-5-low

    - Part B [Med-High effort — Financials (Sankey + Nominal vs. Inflation-Adjusted)]:
        2 paragraphs: P1 Latest Earnings & Where Every Dollar Went;
                      P2 Nominal vs. Dual-Deflator (NAICS PPI + CPIAUCSL) Quarterly Context.
        Primary:  gemini-4-carbon-medium
        Fallback: gemini-4-neon-medium -> claude-sonnet-5-5-medium

    - Part C [Med-High effort — Technical Analysis (Nominal + ETF/Peer + Hard-Asset Scenarios)]:
        3 paragraphs: P1 Nominal Chart, Technicals & Pattern Projections;
                      P2 Stock-to-ETF / Peer Ratio Chart & Implied Nominal Scenarios;
                      P3 Stock-to-Hard-Asset (Gold/Silver/WTI) Ratio & Nearest-100 / ±500 Nominal Comparison.
        Primary:  claude-sonnet-5-5-medium
        Fallback: gemini-4-neon-medium -> gemini-4-carbon-high

  Stage 2 (Highest-effort editorial synthesizer — reads Parts A, B, C + summary JSON):
    - Part D [Highest effort — Headline, Standfirst, Thesis Paragraph, Conclusions/Outlook,
              Price Target Range & Wall Street Analyst Cross-Check]:
        Writes:
          _partD_head.md   (# Headline + *Standfirst*)
          _partD_thesis.md (Paragraph 5 of Section 1 — Thesis Summary across fundamentals & technicals)
          _partD_tail.md   (## Conclusions and Outlook — Outlook, Target Range, Street Cross-Check)
        Primary:  claude-opus-5-5-medium
        Fallback: gemini-4-neon-high -> claude-sonnet-5-5-high

  Stage 3 (Deterministic Stitcher):
    Stitches all sections with inline {{CHART:...}} placements (Sankey, Dual-Deflator,
    Nominal TA, ETF/Peer Ratio, Hard-Asset Ratio + Dynamic 100/500 Matrix) into
    data/briefs/opus_reviews/<SAFE_TK>.md and writes per-section model provenance
    into data/briefs/opus_reviews/<SAFE_TK>.meta.json.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parent.parent
AGY = Path("/Users/danielmichael/.local/bin/agy")
PARTS_DIR = REPO / "data" / "briefs" / "parts"
REVIEWS_DIR = REPO / "data" / "briefs" / "opus_reviews"
SUMMARIES_DIR = REPO / "data" / "briefs" / "summaries"

FORMAT_VERSION = "sa-v2-4section"
MIN_QUOTA_PCT = 25  # Hard floor: stop using any model pool immediately if < 25% remaining
LOCAL_TZ = ZoneInfo("America/New_York")
_QUOTA_LOCK = threading.Lock()
_QUOTA_CACHE: Tuple[float, Dict[str, Dict[str, Any]]] = (0.0, {})
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|\r")

MODEL_CHAINS: Dict[str, List[str]] = {
    "partA": ["claude-sonnet-5-5-low", "claude-sonnet-5-5-medium"],
    "partB": ["claude-sonnet-5-5-medium", "claude-sonnet-5-5-high"],
    "partC": ["claude-sonnet-5-5-medium", "claude-sonnet-5-5-high"],
    "partD": ["claude-opus-5-5-medium", "claude-opus-5-5-low", "claude-sonnet-5-5-high"],
}

SHORT_LABELS = {
    "gemini-4-hydrogen-low": "Gemini 4 Hydrogen (Low)",
    "gemini-4-hydrogen-medium": "Gemini 4 Hydrogen (Med)",
    "gemini-4-hydrogen-high": "Gemini 4 Hydrogen (High)",
    "gemini-4-carbon-low": "Gemini 4 Carbon (Low)",
    "gemini-4-carbon-medium": "Gemini 4 Carbon (Med)",
    "gemini-4-carbon-high": "Gemini 4 Carbon (High)",
    "gemini-4-neon-low": "Gemini 4 Neon (Low)",
    "gemini-4-neon-medium": "Gemini 4 Neon (Med)",
    "gemini-4-neon-high": "Gemini 4 Neon (High)",
    "gemini-4-neon-xhigh": "Gemini 4 Neon (XHigh)",
    "claude-sonnet-5-5-low": "Claude Sonnet 5.5 (Low)",
    "claude-sonnet-5-5-medium": "Claude Sonnet 5.5 (Med)",
    "claude-sonnet-5-5-high": "Claude Sonnet 5.5 (High)",
    "claude-opus-5-5-low": "Claude Opus 5.5 (Low)",
    "claude-opus-5-5-medium": "Claude Opus 5.5 (Med)",
    "claude-opus-5-5-high": "Claude Opus 5.5 (High)",
}

QUOTA_ERR_RE = re.compile(
    r"quota|rate.?limit|429|exhausted|capacity|limit reached|overloaded|try again|no output produced|auto-denied",
    re.I,
)


def safe_tk(tk: str) -> str:
    return tk.strip().upper().replace(":", "_")


def pool_for_model(model: str) -> str:
    return "gemini" if model.lower().startswith("gemini") else "claude"


def _parse_reset_ts(ts_str: str) -> Optional[datetime]:
    s = ts_str.strip()
    m_iso = re.search(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})Z", s)
    if m_iso:
        try:
            return datetime.strptime(m_iso.group(1), "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).astimezone(LOCAL_TZ)
        except ValueError:
            pass
    m = re.search(r"(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})", s)
    if m:
        try:
            return datetime.strptime(m.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=LOCAL_TZ)
        except ValueError:
            pass
    return None


def fetch_quota_status(force: bool = False) -> Dict[str, Dict[str, Any]]:
    """Query `agy usage` and parse 5-hour & weekly remaining % + reset timestamps per pool."""
    global _QUOTA_CACHE
    with _QUOTA_LOCK:
        now = time.time()
        if not force and _QUOTA_CACHE[1] and (now - _QUOTA_CACHE[0]) < 20.0:
            return _QUOTA_CACHE[1]
        out: Dict[str, Dict[str, Any]] = {}
        try:
            proc = subprocess.run(
                [str(AGY), "usage"],
                cwd=str(REPO),
                capture_output=True,
                text=True,
                timeout=30,
            )
            txt = ANSI_RE.sub("", (proc.stdout or "") + "\n" + (proc.stderr or ""))
            for line in txt.splitlines():
                m = re.search(
                    r"^(Gemini Models|Claude and GPT models)\s+(Weekly|Five Hour)\s+Limit Remaining\s+(\d+)%\s+(.+)$",
                    line.strip(),
                    re.I,
                )
                if not m:
                    continue
                pool = "gemini" if m.group(1).lower().startswith("gemini") else "claude"
                kind = "weekly" if m.group(2).lower().startswith("weekly") else "five_hour"
                pct = int(m.group(3))
                reset_dt = _parse_reset_ts(m.group(4))
                entry = out.setdefault(pool, {})
                entry[f"{kind}_pct"] = pct
                entry[f"{kind}_reset"] = reset_dt
                entry[f"{kind}_reset_raw"] = m.group(4).strip()
        except Exception as exc:
            print(f"  [quota-guard] WARN failed to fetch `agy usage`: {exc}", flush=True)
        if out:
            _QUOTA_CACHE = (time.time(), out)
        return out


def pool_is_eligible(quota: Dict[str, Dict[str, Any]], pool: str) -> Tuple[bool, str]:
    info = quota.get(pool)
    if not info:
        return False, f"{pool} quota unknown (fail-safe block)"
    fh = info.get("five_hour_pct")
    wk = info.get("weekly_pct")
    if fh is None or wk is None:
        return False, f"{pool} incomplete quota reading (5h={fh}, wk={wk})"
    if fh < MIN_QUOTA_PCT:
        return False, f"{pool} 5-hour limit {fh}% < {MIN_QUOTA_PCT}% floor (resets {info.get('five_hour_reset_raw', '?')})"
    if wk < MIN_QUOTA_PCT:
        return False, f"{pool} weekly limit {wk}% < {MIN_QUOTA_PCT}% floor (resets {info.get('weekly_reset_raw', '?')})"
    return True, f"{pool} OK (5h={fh}%, wk={wk}%)"


def earliest_reset_for_chain(quota: Dict[str, Dict[str, Any]], chain: List[str]) -> Optional[datetime]:
    pools = sorted({pool_for_model(m) for m in chain})
    candidates: List[datetime] = []
    for p in pools:
        info = quota.get(p) or {}
        wk = info.get("weekly_pct", 0)
        fh = info.get("five_hour_pct", 0)
        if wk < MIN_QUOTA_PCT and info.get("weekly_reset"):
            candidates.append(info["weekly_reset"])
        elif fh < MIN_QUOTA_PCT and info.get("five_hour_reset"):
            candidates.append(info["five_hour_reset"])
    return min(candidates) if candidates else None


PART_STAGES = {  # which stage packets and gate reports each part's model reads (pipeline/brief_pipeline.py)
    "partA": ["prep", "liquidity", "draft"],
    "partB": ["recon", "draft"],
    "partC": ["quant", "liquidity", "draft"],
    "partD": ["quant", "recon", "liquidity", "draft"],
}


def skills_note(part: str, tickers: List[str]) -> str:
    """When run by brief_pipeline.py: point the model at its stage's skill packets and the cite rules."""
    rdir = os.environ.get("BRIEF_RUN_DIR")
    if not rdir:
        return ""
    rd = Path(rdir)
    lines = ["\nSkills and checks for this section (from the repo's ai-skills-library chains):"]
    for st in PART_STAGES.get(part, []):
        pk = rd / f"{st}.packet.md"
        if pk.exists():
            lines.append(f"- Read {pk} first; load only the SKILL.md files it lists, in its frame order.")
    for tk in tickers:
        lp = Path(__file__).resolve().parent.parent / "data" / "briefs" / "liquidity" / f"{tk.replace(':', '_')}.json"
        if part in ("partA", "partC", "partD") and lp.exists():
            ctx = json.loads(lp.read_text())
            lines.append(f"- Liquidity context for {tk} (data/briefs/liquidity/{tk.replace(':', '_')}.json): " + " ".join(ctx.get("text") or [])
                         + " Say 'estimated' for any blackout or release date; buyback dollars are from SEC filings. No trading calls.")
    q = rd / "quant_gate.json"
    if part in ("partC", "partD") and q.exists():
        cite = {t: v.get("cite") for t, v in json.loads(q.read_text()).get("tickers", {}).items() if t in tickers}
        lines.append("- Quant results you may cite, and how (from quant_gate.json; never cite one marked citable=false "
                     "except to say it is too few to judge): " + json.dumps(cite, ensure_ascii=False))
    r = rd / "recon_gate.json"
    if part in ("partB", "partD") and r.exists():
        must = {t: v.get("must_disclose") for t, v in json.loads(r.read_text()).get("tickers", {}).items() if t in tickers and v.get("must_disclose")}
        if must:
            lines.append("- Deflator caveats you must state in plain words (from recon_gate.json): " + json.dumps(must, ensure_ascii=False))
    lines.append("- Every number must appear in the ticker's data files or chart labels. Shares of revenue, margins, "
                 "changes and distances from moving averages are already computed in data/briefs/figures/<SAFE_TK>.json: "
                 "quote them from there and do not compute new ratios in the prose. If a figure you need is missing, "
                 "leave it out and say so. "
                 "The draft gate (pipeline/brief_gates.py draft) rejects any other number and any buy/sell wording.\n")
    return "\n".join(lines)


def build_prompt(part: str, tickers: List[str]) -> str:
    return _build_prompt(part, tickers) + skills_note(part, tickers)


def _build_prompt(part: str, tickers: List[str]) -> str:
    tk_list = ", ".join(tickers)
    safe_list = ", ".join(safe_tk(t) for t in tickers)
    common_rules = (
        "You are running in /Users/danielmichael/energy-desk.\n"
        "First read pipeline/sa_essay_style.md carefully for Daniel Michael's exact Seeking Alpha article structure and M&T Research Group voice.\n"
        "Strict rules: cite ONLY exact verified numbers, filings, and events from data/briefs/summaries/<SAFE_TK>.json (and data/briefs/data/<SAFE_TK>.json if extra filing/news context helps). Never fabricate projects, dates, or figures; if a year's project disclosure is limited in the feed, anchor that year's paragraph in verified financial/capital/filing milestones from the JSON.\n"
    )

    if part == "partA":
        return (
            common_rules
            + f"\nTask (Part A — Corporate Intro & Detailed 2026/2025/2024 Project Chronology) for tickers: {tk_list} (file stems: {safe_list}).\n"
            "For EACH ticker:\n"
            "1. Read data/briefs/summaries/<SAFE_TK>.json — PAY SPECIAL ATTENTION to `project_context_2024_2026` (direct excerpts from SEC 10-K, 10-Q, and 8-K filings + news), `corporate_website_intel` (direct operational/asset/project disclosures & IR releases crawled from the corporation's own website), `nuntii_and_news_intel` (Nuntii wire hits, subsector backdrop & full-text news-source article excerpts), `description`, `recent_events`, and `income_and_capital_fy`.\n"
            "2. Write EXACTLY four rich, substantive narrative paragraphs (~320–420 words total, NO headings, separated by blank lines) modeled after Daniel Michael's Frontline, APA, and Cheniere Seeking Alpha openings to data/briefs/parts/<SAFE_TK>_partA.md:\n"
            "   - Paragraph 1 (Corporate Introduction): Headquarters, exchange, subsector, exact assets/fleet/basins/segments/plants owned and operated (drawing directly on `corporate_website_intel['operations_facts']` for operational specifics absent from generic news), how it generates revenue (spot vs. contracted/fee exposure), and its structural cost profile.\n"
            "   - Paragraph 2 (2026 Projects & How They Are Going): Write a concrete operational narrative of 2026 projects and developments from `project_context_2024_2026['2026']`, `corporate_website_intel`, `nuntii_and_news_intel`, and `recent_events` — naming specific fields, wells, vessels, pipelines, royalty relief, acquisitions/divestitures, capex spending, credit facility redeterminations, or contract wins, and how execution is progressing.\n"
            "   - Paragraph 3 (2025 Projects & How They Went): Concrete operational and strategic milestones from `project_context_2024_2026['2025']` paired with FY2025 execution (divestitures/acquisitions, drilling/fleet/refining programs, capex deployed, FCF, debt restructuring, and equity returns strictly separated from debt paydown).\n"
            "   - Paragraph 4 (2024 Projects & Foundation): Concrete 2024 operational/regulatory/project milestones from `project_context_2024_2026['2024']` paired with FY2024 baseline execution (revenue, capex, FCF, asset base, and balance-sheet setup heading into 2025–2026).\n"
            "3. Never fabricate projects; cite the exact SEC filing/news milestones in `project_context_2024_2026`. Write ONLY data/briefs/parts/<SAFE_TK>_partA.md files and exit cleanly."
        )

    if part == "partB":
        return (
            common_rules
            + f"\nTask (Part B — Quarterly Financials: Sankey Money Flow + Inflation-Adjusted vs. Nominal Quarterly Context) for tickers: {tk_list} (file stems: {safe_list}).\n"
            "For EACH ticker:\n"
            "1. Read data/briefs/summaries/<SAFE_TK>.json — use `quarterly_financials` (QUARTERLY basis, NOT yearly!) and `dual_deflator`.\n"
            "   If `anomaly_notes` lists a quarter you mention, give its explanation in one sentence (corrected values: say so); never call such a quarter a trend.\n"
            "2. Write TWO files per ticker (plain prose paragraphs, NO markdown headings, illustrative prose interpreting the embedded quarterly SVG charts — raw multi-quarter schedules live in the accompanying `<SAFE_TK>_PPI_Reconciliation.xlsx` workbook):\n"
            "   a) data/briefs/parts/<SAFE_TK>_partB_p1.md (~135–175 words — Latest Quarterly Earnings & Where Every Dollar Went):\n"
            "      Walk through the latest quarterly earnings release (`quarterly_financials[0]` vs. prior quarters) and interpret the quarterly Sankey revenue waterfall shown above: trace where every dollar of quarterly revenue went (dominant cost line % of revenue, D&A, interest, tax, net income/margin) plus quarterly OCF, CapEx, FCF, and equity returns strictly separated from debt paydown.\n"
            "   b) data/briefs/parts/<SAFE_TK>_partB_p2.md (~165–215 words — Quarterly Revenue & Cash Flows [Q1 2018+] in Nominal vs. Inflation-Adjusted Bases):\n"
            "      First state clearly WHICH exact deflator was selected (`ppi_series`, native BLS or custom weighted composite `deflator_components`), WHY it matches what the company sells (`deflator_rationale`), and the pre-application check on its quarterly cash-flow basis (`cash_flow_basis_check`). Then interpret the Q1 2018+ Nominal vs. Real Revenue (`ppi_series`), Nominal vs. Real Operating Cash Flow (OCF under both `ppi_series` and `CPIAUCSL`), and Nominal vs. Real EPS (`CPIAUCSL`) trend charts shown above using `dual_deflator`: highlight exact ordinal rank shifts, CV volatility compression on BOTH Revenue and OCF, whether cash-flow strength is real or price-level illusion, an explicit honest deflator-fit caveat, and any 2020 artifact zone (pointing to `<SAFE_TK>_PPI_Reconciliation.xlsx` for the full raw Q1 2018+ live-formula schedules).\n"
            "3. Write ONLY _partB_p1.md and _partB_p2.md files in data/briefs/parts/ and exit cleanly."
        )

    if part == "partC":
        return (
            common_rules
            + f"\nTask (Part C — Technical Analysis: Tabula Pattern Snippets, Relevance & Measured Price Projections across Nominal, ETF/Peer & Hard-Asset Ratios) for tickers: {tk_list} (file stems: {safe_list}).\n"
            "For EACH ticker:\n"
            "1. Read data/briefs/summaries/<SAFE_TK>.json — ESPECIALLY `tabula_pattern_projections` (`nominal`, `etf_ratio`, `gold_ratio`), `technicals`, `returns`, and `hard_asset_and_ratios` (`etf_scenario_matrix`, `gold_scenario_matrix`).\n"
            "2. Write THREE files per ticker (plain prose paragraphs, NO markdown headings — each paragraph directly interprets the Tabula Mercatuum chart snippet, detected pattern card, and measured projections embedded right above it):\n"
            "   a) data/briefs/parts/<SAFE_TK>_partC_p1.md (~150–195 words — Nominal Chart, Pattern Relevance & Measured Price Projections):\n"
            "      Interpret the nominal Ichimoku/RSI/MACD + Tabula Mercatuum Pattern & Tri-Peak Fractal chart snippets shown above (`tabula_pattern_projections['nominal']`). Explicitly name EACH detected pattern (e.g., Ascending/Descending Channel, Double Bottom/Top, Triangle/Wedge, Tri-Peak Base/Top), explain WHY that pattern is structurally relevant right now (accumulation base, distribution cap, volatility squeeze, or trend channel), and state the EXACT measured price projections (`projection`) and invalidation levels (`invalidation`) derived from those patterns alongside 50/200-DMA, Ichimoku cloud, and RSI(14).\n"
            "   b) data/briefs/parts/<SAFE_TK>_partC_p2.md (~140–185 words — Stock-to-ETF / Benchmark Corp Ratio Patterns & Implied Nominal Scenarios):\n"
            "      Interpret the Stock ÷ Sector ETF (`etf_tk`) and Stock ÷ Primary Peer (`peer_tk`) Tabula ratio chart snippets (`tabula_pattern_projections['etf_ratio']` and `etf_scenario_matrix`). Explain the relevance of any detected ratio patterns (channels, wedges, double tops/bottoms, tri-peaks) and translate their measured ratio targets and 1Y ratio boundaries into exact implied nominal USD share prices across clean ETF benchmark levels below, near, and above spot.\n"
            "   c) data/briefs/parts/<SAFE_TK>_partC_p3.md (~150–195 words — Stock-to-Hard-Asset Ratio Patterns & Dynamic 100 / ±500 Nominal Comparison):\n"
            "      Interpret the Stock ÷ Gold (plus Silver if refiner / WTI if oil E&P) Tabula ratio chart snippets (`tabula_pattern_projections['gold_ratio']` and `gold_scenario_matrix`). Detail the relevance of detected Gold-ratio patterns (e.g., Tri-Peak Base/Top, Channel, Wedge, Double Bottom) and explicitly calculate/compare implied nominal USD share prices at today's Gold spot, the **nearest multiple of $500 below spot**, the **nearest hundred**, and the **nearest multiple of $500 above spot** across both 1Y ratio boundaries and pattern-projected ratio targets.\n"
            "3. Write ONLY _partC_p1.md, _partC_p2.md, and _partC_p3.md files in data/briefs/parts/ and exit cleanly."
        )

    # partD — Highest-effort editorial synthesizer
    return (
        common_rules
        + f"\nTask (Part D — Headline, Thesis Paragraph & Conclusions/Outlook with Target Range + Street Cross-Check) for tickers: {tk_list} (file stems: {safe_list}).\n"
        "You are the senior editor finishing each Seeking Alpha article.\n"
        "For EACH ticker:\n"
        "1. Read data/briefs/summaries/<SAFE_TK>.json AND all already-drafted sections in data/briefs/parts/ (`_partA.md`, `_partB_p1.md`, `_partB_p2.md`, `_partC_p1.md`, `_partC_p2.md`, `_partC_p3.md`) so every figure harmonizes cleanly.\n"
        "2. Write THREE files per ticker:\n"
        "   a) data/briefs/parts/<SAFE_TK>_partD_head.md (~35–55 words):\n"
        "      - `# <Company Name> (<TICKER>): <Sharp Editorial Headline>`\n"
        "      - `*<One-sentence italic standfirst capturing the core thesis tension.>*`\n"
        "   b) data/briefs/parts/<SAFE_TK>_partD_thesis.md (~95–135 words — Paragraph 5 of Section 1, NO heading):\n"
        "      One tight thesis paragraph summarizing expectations across BOTH fundamentals (real/deflated earnings, balance sheet, FCF, valuation) and technicals (nominal pattern setup + benchmark & hard-asset ratio posture) before handing off to the Financials section.\n"
        "   c) data/briefs/parts/<SAFE_TK>_partD_tail.md (~210–270 words — `## Conclusions and Outlook`):\n"
        "      Start with `## Conclusions and Outlook`, then write TWO crisp paragraphs:\n"
        "      - Paragraph 1 (Outlook & Price Target / Target Range): Based on the 2024–2026 projects, official corporate website operational disclosures (`corporate_website_intel`), current Nuntii energy wire & news-source catalysts (`nuntii_and_news_intel`), real vs. nominal fundamentals (including Fincept FCFE DCF / normalized-beta check, Piotroski F, Altman Z/Z'', Beneish M), and technical/ratio architecture, suggest a clear analytical **outlook** (constructive, neutral/range-bound, or cautious) and give a **measured price target or price target range** anchored explicitly to the chart projections, Gold/ETF ratio scenario math, and valuation bounds — along with the concrete invalidation level that breaks the outlook.\n"
        "      - Paragraph 2 (Street & Analyst Cross-Check): Compare our outlook and target range directly against Wall Street sell-side consensus (`recommendation_key`, analyst count, low/mean/high targets, recent earnings surprise streak, short interest) and peer multiples (`P/E`, `EV/EBITDA`, `P/B` vs. peer medians), stating explicitly whether Street analysts fall in line with or disagree with expectations and why. Close with a concise nod to Seeking Alpha Undercovered persistence (`undercovered_archive`, `$65` tier) and any key `audit_flags` (e.g., low-beta CAPM distortion, thin coverage, or FX/IFRS caveats).\n"
        "3. Write ONLY _partD_head.md, _partD_thesis.md, and _partD_tail.md files in data/briefs/parts/ and exit cleanly."
    )


def part_files_for_ticker(part: str, tk: str) -> List[Path]:
    s = safe_tk(tk)
    if part == "partA":
        return [PARTS_DIR / f"{s}_partA.md"]
    if part == "partB":
        return [PARTS_DIR / f"{s}_partB_p1.md", PARTS_DIR / f"{s}_partB_p2.md"]
    if part == "partC":
        return [PARTS_DIR / f"{s}_partC_p1.md", PARTS_DIR / f"{s}_partC_p2.md", PARTS_DIR / f"{s}_partC_p3.md"]
    return [PARTS_DIR / f"{s}_partD_head.md", PARTS_DIR / f"{s}_partD_thesis.md", PARTS_DIR / f"{s}_partD_tail.md"]


def missing_tickers(part: str, tickers: List[str]) -> List[str]:
    miss: List[str] = []
    min_bytes = 90 if part == "partD" else 160
    for tk in tickers:
        files = part_files_for_ticker(part, tk)
        if not all(f.exists() and f.stat().st_size >= min_bytes for f in files):
            miss.append(tk)
    return miss


def run_part_with_failover(
    part: str,
    tickers: List[str],
    timeout_sec: int = 240,
    wait_on_quota: bool = True,
) -> Tuple[str, Optional[str], List[str]]:
    """Run agy for one section part with hard <25% quota guard and cross-pool failover."""
    chain = MODEL_CHAINS[part]
    used_model: Optional[str] = None
    remaining = missing_tickers(part, tickers)
    if not remaining:
        return part, "cached", []

    while remaining:
        quota = fetch_quota_status(force=True)
        tried_any = False
        for model in chain:
            if not remaining:
                break
            pool = pool_for_model(model)
            ok_q, reason_q = pool_is_eligible(quota, pool)
            if not ok_q:
                print(f"  [{part}] [quota-guard] SKIP {model}: {reason_q}", flush=True)
                continue

            tried_any = True
            prompt = build_prompt(part, remaining)
            t0 = time.time()
            print(f"  [{part}] Dispatching {len(remaining)} ticker(s) ({', '.join(remaining)}) -> {model} [{reason_q}] ...", flush=True)
            try:
                proc = subprocess.run(
                    [str(AGY), "-p", prompt, "--model", model, "--dangerously-skip-permissions"],
                    cwd=str(REPO),
                    capture_output=True,
                    text=True,
                    timeout=timeout_sec,
                )
                dt = time.time() - t0
                combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
                still_missing = missing_tickers(part, remaining)
                if not still_missing:
                    used_model = model
                    print(f"  [{part}] OK via {model} in {dt:.1f}s", flush=True)
                    remaining = []
                    break
                quota_hit = bool(QUOTA_ERR_RE.search(combined))
                reason = "quota/rate-limit" if quota_hit else f"rc={proc.returncode}, incomplete ({len(still_missing)} missing)"
                print(f"  [{part}] {model} stopped ({reason}, {dt:.1f}s) -> checking quota & next model...", flush=True)
                if len(still_missing) < len(remaining):
                    used_model = model
                remaining = still_missing
                quota = fetch_quota_status(force=True)
            except subprocess.TimeoutExpired:
                print(f"  [{part}] {model} timed out after {timeout_sec}s -> checking next model...", flush=True)
                remaining = missing_tickers(part, remaining)
                quota = fetch_quota_status(force=True)
            except Exception as exc:
                print(f"  [{part}] {model} error: {exc} -> checking next model...", flush=True)
                remaining = missing_tickers(part, remaining)

        if not remaining:
            break

        if not tried_any:
            reset_dt = earliest_reset_for_chain(quota, chain)
            if not wait_on_quota:
                print(f"  [{part}] [quota-guard] All pools < {MIN_QUOTA_PCT}% floor and --no-wait set; stopping cleanly.", flush=True)
                break
            now_dt = datetime.now(LOCAL_TZ)
            wake_dt = (reset_dt + timedelta(seconds=90)) if reset_dt else (now_dt + timedelta(minutes=15))
            sleep_sec = max(60, int((wake_dt - now_dt).total_seconds()))
            print(
                f"  [{part}] [quota-guard] All pools < {MIN_QUOTA_PCT}% floor. Pausing {sleep_sec // 60}m until {wake_dt.strftime('%Y-%m-%d %H:%M %Z')} ...",
                flush=True,
            )
            time.sleep(sleep_sec)
        else:
            # Tried eligible models and still missing (non-quota failure) — do not spin forever
            break

    return part, used_model, remaining


def _read_txt(p: Path) -> str:
    return p.read_text(encoding="utf-8").strip() if p.exists() else ""


def _strip_leading_heading(txt: str) -> str:
    lines = txt.splitlines()
    while lines and lines[0].strip().startswith("#"):
        lines.pop(0)
    return "\n".join(lines).strip()


def stitch_ticker(tk: str, models_used: Dict[str, Optional[str]]) -> bool:
    s = safe_tk(tk)
    sum_doc = json.loads((SUMMARIES_DIR / f"{s}.json").read_text(encoding="utf-8"))
    comp_name = sum_doc.get("name") or tk.upper()

    head = _read_txt(PARTS_DIR / f"{s}_partD_head.md")
    intro_26_25_24 = _strip_leading_heading(_read_txt(PARTS_DIR / f"{s}_partA.md"))
    thesis = _strip_leading_heading(_read_txt(PARTS_DIR / f"{s}_partD_thesis.md"))
    fin_p1 = _strip_leading_heading(_read_txt(PARTS_DIR / f"{s}_partB_p1.md"))
    fin_p2 = _strip_leading_heading(_read_txt(PARTS_DIR / f"{s}_partB_p2.md"))
    ta_p1 = _strip_leading_heading(_read_txt(PARTS_DIR / f"{s}_partC_p1.md"))
    ta_p2 = _strip_leading_heading(_read_txt(PARTS_DIR / f"{s}_partC_p2.md"))
    ta_p3 = _strip_leading_heading(_read_txt(PARTS_DIR / f"{s}_partC_p3.md"))
    tail = _read_txt(PARTS_DIR / f"{s}_partD_tail.md")
    if tail and not tail.startswith("##"):
        tail = "## Conclusions and Outlook\n\n" + tail

    present = sum(1 for x in (head, intro_26_25_24, thesis, fin_p1, fin_p2, ta_p1, ta_p2, ta_p3, tail) if x)
    if present < 5:
        print(f"  [stitch] WARN: {tk} only has {present}/9 blocks; skipping overwrite.", flush=True)
        return False

    sections: List[str] = []
    if head:
        sections.append(head)
    else:
        sections.append(f"# {comp_name} ({tk.upper()}): Fundamentals, Real-Value Audit & Ratio Technicals")

    sec1_parts = [f"## {comp_name} ({tk.upper()})"]
    if intro_26_25_24:
        sec1_parts.append(intro_26_25_24)
    if thesis:
        sec1_parts.append(thesis)
    sections.append("\n\n".join(sec1_parts))

    sec2_parts = ["## Financials", "{{CHART:SANKEY}}"]
    if fin_p1:
        sec2_parts.append(fin_p1)
    sec2_parts.append("{{CHART:DEFLATOR}}")
    if fin_p2:
        sec2_parts.append(fin_p2)
    sections.append("\n\n".join(sec2_parts))

    sec3_parts = ["## Technical Analysis", "{{CHART:NOMINAL_TA}}"]
    if ta_p1:
        sec3_parts.append(ta_p1)
    sec3_parts.append("{{CHART:ETF_PEER_RATIO}}")
    if ta_p2:
        sec3_parts.append(ta_p2)
    sec3_parts.append("{{CHART:HARD_ASSET_RATIO}}")
    if ta_p3:
        sec3_parts.append(ta_p3)
    sections.append("\n\n".join(sec3_parts))

    if tail:
        sections.append(tail)

    full_md = "\n\n".join(sections) + "\n"
    REVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    out_md = REVIEWS_DIR / f"{s}.md"
    out_md.write_text(full_md, encoding="utf-8")

    meta = {
        "ticker": tk.upper(),
        "format_version": FORMAT_VERSION,
        "assembled_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "multi-model-section-proportionate",
        "sections": {
            "intro_2026_2025_2024": models_used.get("partA"),
            "financials_sankey_deflator": models_used.get("partB"),
            "technical_nominal_etf_hard_asset": models_used.get("partC"),
            "headline_thesis_conclusions_outlook": models_used.get("partD"),
        },
        "labels": [
            SHORT_LABELS.get(m, m)
            for m in [
                models_used.get("partA"),
                models_used.get("partB"),
                models_used.get("partC"),
                models_used.get("partD"),
            ]
            if m and m != "cached"
        ],
    }
    (REVIEWS_DIR / f"{s}.meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    words = len(full_md.split())
    print(f"  [stitch] {tk} -> {out_md.relative_to(REPO)} ({words} words, {present}/9 blocks, format={FORMAT_VERSION})", flush=True)
    return True


def is_current_format_complete(s: str) -> bool:
    md_p = REVIEWS_DIR / f"{s}.md"
    meta_p = REVIEWS_DIR / f"{s}.meta.json"
    if not (md_p.exists() and md_p.stat().st_size >= 2500 and meta_p.exists()):
        return False
    try:
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        return meta.get("format_version") == FORMAT_VERSION
    except Exception:
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description="Multi-model section-proportionate Seeking Alpha article builder.")
    ap.add_argument("--tickers", nargs="+", help="Tickers in this batch")
    ap.add_argument("--force", action="store_true", help="Rebuild even if current-format essay already exists")
    ap.add_argument("--no-wait", action="store_true", help="Exit cleanly instead of waiting when all model pools are below 25 percent")
    ap.add_argument("--check-quota", action="store_true", help="Print parsed quota status and exit")
    args = ap.parse_args()

    if args.check_quota:
        q = fetch_quota_status(force=True)
        for p in ("gemini", "claude"):
            ok, msg = pool_is_eligible(q, p)
            print(f"  {p}: eligible={ok} | {msg}")
        return 0
    if not args.tickers:
        ap.error("--tickers is required unless --check-quota is passed")

    PARTS_DIR.mkdir(parents=True, exist_ok=True)
    REVIEWS_DIR.mkdir(parents=True, exist_ok=True)

    tickers: List[str] = []
    for raw in args.tickers:
        for t in raw.split(","):
            t = t.strip().upper()
            if not t:
                continue
            s = safe_tk(t)
            if not (SUMMARIES_DIR / f"{s}.json").exists():
                print(f"  [skip] {t}: missing data/briefs/summaries/{s}.json (run render_mensura_brief.py first)", flush=True)
                continue
            if not args.force and is_current_format_complete(s):
                print(f"  [skip] {t}: up-to-date {FORMAT_VERSION} essay already exists", flush=True)
                continue
            tickers.append(t)

    if not tickers:
        print(f"  -> All tickers in batch already have complete {FORMAT_VERSION} essays.", flush=True)
        return 0

    # Preserve already-generated current-format parts; clear only on --force or stale format marker
    for tk in tickers:
        s = safe_tk(tk)
        fmt_marker = PARTS_DIR / f"{s}.fmt"
        cur_fmt = fmt_marker.read_text(encoding="utf-8").strip() if fmt_marker.exists() else ""
        if args.force or (cur_fmt and cur_fmt != FORMAT_VERSION):
            for fp in PARTS_DIR.glob(f"{s}_part*.md"):
                fp.unlink()
        fmt_marker.write_text(FORMAT_VERSION + "\n", encoding="utf-8")

    # Pre-flight quota check banner
    q0 = fetch_quota_status(force=True)
    for p in ("gemini", "claude"):
        _ok, msg = pool_is_eligible(q0, p)
        print(f"  [quota-guard] {msg}", flush=True)

    print(f"=== Claude Section-Proportionate Seeking Alpha Builder ({FORMAT_VERSION}): {', '.join(tickers)} ===", flush=True)
    print("  Stage 1 (Parallel): Part A [Sonnet 5.5 Low] | Part B [Sonnet 5.5 Med] | Part C [Sonnet 5.5 Med]", flush=True)

    wait_flag = not args.no_wait
    models_used: Dict[str, Optional[str]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futs = [pool.submit(run_part_with_failover, p, tickers, 240, wait_flag) for p in ("partA", "partB", "partC")]
        for fut in concurrent.futures.as_completed(futs):
            part, model, still_miss = fut.result()
            models_used[part] = model
            if still_miss:
                print(f"  [{part}] WARN still missing after guard/fallbacks: {', '.join(still_miss)}", flush=True)

    print("  Stage 2 (Editorial Finisher): Part D [Opus 5.5 Med -> fallback Opus Low / Sonnet High]", flush=True)
    _, model_d, miss_d = run_part_with_failover("partD", tickers, 300, wait_flag)
    models_used["partD"] = model_d
    if miss_d:
        print(f"  [partD] WARN still missing after guard/fallbacks: {', '.join(miss_d)}", flush=True)

    ok_n = 0
    for tk in tickers:
        if stitch_ticker(tk, models_used):
            ok_n += 1

    print(f"=== Assembled {ok_n}/{len(tickers)} {FORMAT_VERSION} Seeking Alpha articles ===", flush=True)
    return 0 if ok_n > 0 else 1


if __name__ == "__main__":
    sys.exit(main())
