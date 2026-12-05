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
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
AGY = Path("/Users/danielmichael/.local/bin/agy")
PARTS_DIR = REPO / "data" / "briefs" / "parts"
REVIEWS_DIR = REPO / "data" / "briefs" / "opus_reviews"
SUMMARIES_DIR = REPO / "data" / "briefs" / "summaries"

FORMAT_VERSION = "sa-v2-4section"

MODEL_CHAINS: Dict[str, List[str]] = {
    "partA": ["gemini-4-hydrogen-medium", "gemini-4-carbon-low", "claude-sonnet-5-5-low"],
    "partB": ["gemini-4-carbon-medium", "gemini-4-neon-medium", "claude-sonnet-5-5-medium"],
    "partC": ["claude-sonnet-5-5-medium", "gemini-4-neon-medium", "gemini-4-carbon-high"],
    "partD": ["claude-opus-5-5-medium", "gemini-4-neon-high", "claude-sonnet-5-5-high"],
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


def build_prompt(part: str, tickers: List[str]) -> str:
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
            + f"\nTask (Part A — Corporate Intro & 2026/2025/2024 Chronology) for tickers: {tk_list} (file stems: {safe_list}).\n"
            "For EACH ticker:\n"
            "1. Read data/briefs/summaries/<SAFE_TK>.json.\n"
            "2. Write EXACTLY four crisp paragraphs (~260–340 words total, NO headings, separated by blank lines) to data/briefs/parts/<SAFE_TK>_partA.md:\n"
            "   - Paragraph 1 (Corporate Introduction): Headquarters, exchange, subsector, exact assets/fleet/basins/segments operated, revenue model (spot vs. fee/contract exposure), and cost structure.\n"
            "   - Paragraph 2 (2026 Projects & Developments): Concrete 2026 operational/strategic developments, capex, filings/events, earnings headlines, or balance-sheet moves documented in the JSON.\n"
            "   - Paragraph 3 (2025 Projects & Execution): FY2025 operational and financial execution — revenue, capex deployed, FCF, debt changes, and equity returns (strictly separating buybacks/dividends from debt reduction).\n"
            "   - Paragraph 4 (2024 Projects & Foundation): FY2024 operational and financial baseline — revenue, capex, FCF, balance-sheet posture, share count trend, and how 2024 set up 2025–2026.\n"
            "3. Write ONLY data/briefs/parts/<SAFE_TK>_partA.md files and exit cleanly."
        )

    if part == "partB":
        return (
            common_rules
            + f"\nTask (Part B — Financials: Sankey Money Flow + Inflation-Adjusted vs. Nominal Quarterly Context) for tickers: {tk_list} (file stems: {safe_list}).\n"
            "For EACH ticker:\n"
            "1. Read data/briefs/summaries/<SAFE_TK>.json.\n"
            "2. Write TWO files per ticker (plain prose paragraphs, NO markdown headings):\n"
            "   a) data/briefs/parts/<SAFE_TK>_partB_p1.md (~130–170 words — Latest Earnings & Where Every Dollar Went):\n"
            "      Walk through the latest earnings release (latest quarter & FY breakdown) and reference the Sankey revenue breakdown shown above it: trace where every dollar of revenue went (cost of revenue / operating expenses — naming the dominant % claim on the top line — D&A, interest, tax, net income/margin, plus OCF, CapEx, FCF, and equity returns vs. debt paydown).\n"
            "   b) data/briefs/parts/<SAFE_TK>_partB_p2.md (~140–185 words — Quarterly Earnings in Nominal vs. Inflation-Adjusted Bases):\n"
            "      Contextualize quarterly earnings in BOTH nominal and inflation-adjusted bases using `dual_deflator`: NAICS industry PPI (`ppi_series`) for revenue (exact ordinal rank shift `nominal #X -> real #Y`, CV volatility compression ratio, real vs. nominal trend) and `CPIAUCSL` for EPS purchasing power (noting share-count mixing). Include an explicit, honest subsector PPI-fit caveat and flag any 2020 artifact zone.\n"
            "3. Write ONLY _partB_p1.md and _partB_p2.md files in data/briefs/parts/ and exit cleanly."
        )

    if part == "partC":
        return (
            common_rules
            + f"\nTask (Part C — Technical Analysis: Nominal + ETF/Peer Ratio + Hard-Asset Ratio Scenarios) for tickers: {tk_list} (file stems: {safe_list}).\n"
            "For EACH ticker:\n"
            "1. Read data/briefs/summaries/<SAFE_TK>.json — especially `returns`, `technicals`, and `hard_asset_and_ratios` (including `etf_scenario_matrix`, `peer_scenario_matrix`, and `gold_scenario_matrix`).\n"
            "2. Write THREE files per ticker (plain prose paragraphs, NO markdown headings):\n"
            "   a) data/briefs/parts/<SAFE_TK>_partC_p1.md (~130–175 words — Nominal Price Chart & Pattern Projections):\n"
            "      Analyze the nominal price chart shown above: spot price vs. 52-week range, 50-DMA, 200-DMA, Ichimoku Cloud posture, RSI(14), MACD, and detected Tri-Peak Fractal / classical pattern signals. State clear nominal support/invalidation levels and measured nominal price projections derived from the chart levels.\n"
            "   b) data/briefs/parts/<SAFE_TK>_partC_p2.md (~130–175 words — Stock-to-ETF / Benchmark Corp Ratio Chart & Nominal Scenarios):\n"
            "      Analyze the Stock ÷ Sector ETF (`etf_tk`) and Stock ÷ Primary Peer (`peer_tk`) ratio charts shown above (1Y change, correlation, 1Y floor, median, current ratio, 1Y high). Cite exact pre-computed implied nominal share prices from `etf_scenario_matrix` (and `peer_scenario_matrix` if present) across the clean benchmark price levels below, near, and above spot.\n"
            "   c) data/briefs/parts/<SAFE_TK>_partC_p3.md (~140–185 words — Stock-to-Hard-Asset Ratio Chart & Dynamic 100 / ±500 Nominal Comparison):\n"
            "      Analyze the Stock ÷ Gold (plus Silver if refiner / WTI if oil E&P) ratio chart shown above. Explicitly cite today's live Gold spot and the exact `gold_scenario_matrix` dynamic scenarios — the **nearest multiple of $500 below spot**, the **nearest hundred**, and the **nearest multiple of $500 above spot** — comparing implied nominal stock prices at the 1Y ratio floor, median, current ratio, and 1Y breakout high.\n"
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
        "      - Paragraph 1 (Outlook & Price Target / Target Range): Based on the 2024–2026 projects, real vs. nominal fundamentals (including Fincept FCFE DCF / normalized-beta check, Piotroski F, Altman Z/Z'', Beneish M), and technical/ratio architecture, suggest a clear analytical **outlook** (constructive, neutral/range-bound, or cautious) and give a **measured price target or price target range** anchored explicitly to the chart projections, Gold/ETF ratio scenario math, and valuation bounds — along with the concrete invalidation level that breaks the outlook.\n"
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


def run_part_with_failover(part: str, tickers: List[str], timeout_sec: int = 240) -> Tuple[str, Optional[str], List[str]]:
    """Run agy for one section part across the batch with automatic cross-pool failover."""
    chain = MODEL_CHAINS[part]
    used_model: Optional[str] = None
    remaining = missing_tickers(part, tickers)
    if not remaining:
        return part, "cached", []

    for model in chain:
        if not remaining:
            break
        prompt = build_prompt(part, remaining)
        t0 = time.time()
        print(f"  [{part}] Dispatching {len(remaining)} ticker(s) ({', '.join(remaining)}) -> {model} ...", flush=True)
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
            print(f"  [{part}] {model} stopped ({reason}, {dt:.1f}s) -> failing over to next model...", flush=True)
            if len(still_missing) < len(remaining):
                used_model = model
            remaining = still_missing
        except subprocess.TimeoutExpired:
            print(f"  [{part}] {model} timed out after {timeout_sec}s -> failing over...", flush=True)
            remaining = missing_tickers(part, remaining)
        except Exception as exc:
            print(f"  [{part}] {model} error: {exc} -> failing over...", flush=True)
            remaining = missing_tickers(part, remaining)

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
    ap.add_argument("--tickers", nargs="+", required=True, help="Tickers in this batch")
    ap.add_argument("--force", action="store_true", help="Rebuild even if current-format essay already exists")
    args = ap.parse_args()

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

    # Clear stale part files from older format versions for tickers we are rebuilding
    for tk in tickers:
        s = safe_tk(tk)
        if args.force or not is_current_format_complete(s):
            for fp in PARTS_DIR.glob(f"{s}_part*.md"):
                fp.unlink()

    print(f"=== Multi-Model Seeking Alpha Article Builder ({FORMAT_VERSION}): {', '.join(tickers)} ===", flush=True)
    print("  Stage 1 (Parallel): Part A [Hydrogen] | Part B [Carbon Med] | Part C [Sonnet 5.5]", flush=True)

    models_used: Dict[str, Optional[str]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futs = [pool.submit(run_part_with_failover, p, tickers, 240) for p in ("partA", "partB", "partC")]
        for fut in concurrent.futures.as_completed(futs):
            part, model, still_miss = fut.result()
            models_used[part] = model
            if still_miss:
                print(f"  [{part}] WARN still missing after all fallbacks: {', '.join(still_miss)}", flush=True)

    print("  Stage 2 (Editorial Finisher): Part D [Opus 5.5 Med -> fallback Neon High]", flush=True)
    _, model_d, miss_d = run_part_with_failover("partD", tickers, timeout_sec=300)
    models_used["partD"] = model_d
    if miss_d:
        print(f"  [partD] WARN still missing after all fallbacks: {', '.join(miss_d)}", flush=True)

    ok_n = 0
    for tk in tickers:
        if stitch_ticker(tk, models_used):
            ok_n += 1

    print(f"=== Assembled {ok_n}/{len(tickers)} {FORMAT_VERSION} Seeking Alpha articles ===", flush=True)
    return 0 if ok_n > 0 else 1


if __name__ == "__main__":
    sys.exit(main())
