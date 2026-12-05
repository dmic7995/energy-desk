#!/usr/bin/env python3
"""Multi-model, section-proportionate Seeking Alpha essay builder for Energy Desk.

Routes each section of the 7-section M&T Research Group / Seeking Alpha essay
to the model family and effort tier proportionate to its analytical complexity,
spreading load across BOTH quota pools (Gemini 4 Hydrogen/Carbon/Neon + Claude
5.5 Sonnet/Opus) with automatic cross-pool failover if a 5-hour bucket depletes:

  Stage 1 (Parallel):
    - Part A [Low-Med effort — Descriptive & Accounting Fact-Mapping]:
        ## Corporate Footprint & Where Every Dollar of Revenue Went
        ## What Management Did With the Money
        Primary: gemini-4-hydrogen-medium
        Fallback: gemini-4-carbon-low -> claude-sonnet-5-5-low

    - Part B [Med-High effort — Dual-Deflator Real Audit & Hard-Asset Ratios]:
        ## Inflation Stripped Out: The Dual-Deflator Real-Value Audit
        ## Technical Structure & Hard-Asset Ratios
        Primary: gemini-4-carbon-high
        Fallback: gemini-4-neon-medium -> claude-sonnet-5-5-medium

    - Part C [Medium effort — Street Expectations, Peer Matrix & Forensics]:
        ## What Everyone Else Expects vs. Intrinsic Reality
        Primary: claude-sonnet-5-5-medium
        Fallback: gemini-4-neon-medium -> gemini-4-carbon-medium

  Stage 2 (Editorial Finisher — reads Parts A, B, C + summary JSON):
    - Part D [Highest effort — Editorial Synthesis, Tension Framing & Falsification]:
        # Headline + *Standfirst* + ## The Short Version   (_partD_head.md)
        ## What to Watch, Falsification Criteria & What Broke Along the Way (_partD_tail.md)
        Primary: claude-opus-5-5-medium
        Fallback: gemini-4-neon-high -> claude-sonnet-5-5-high

  Stage 3 (Deterministic Stitcher):
    Assembles data/briefs/opus_reviews/<SAFE_TK>.md and writes per-section model
    provenance to data/briefs/opus_reviews/<SAFE_TK>.meta.json.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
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

MODEL_CHAINS: Dict[str, List[str]] = {
    "partA": ["gemini-4-hydrogen-medium", "gemini-4-carbon-low", "claude-sonnet-5-5-low"],
    "partB": ["gemini-4-carbon-high", "gemini-4-neon-medium", "claude-sonnet-5-5-medium"],
    "partC": ["claude-sonnet-5-5-medium", "gemini-4-neon-medium", "gemini-4-carbon-medium"],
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
        "First read pipeline/sa_essay_style.md for the exact M&T Research Group / Seeking Alpha voice and rules:\n"
        "- Spare, intellectually honest analytical prose; ZERO marketing adjectives, ZERO buy/sell/hold calls, ZERO author price targets.\n"
        "- Cite ONLY exact verified numbers from data/briefs/summaries/<SAFE_TK>.json — never invent or extrapolate figures. If a figure is null/missing, say so plainly.\n"
    )

    if part == "partA":
        return (
            common_rules
            + f"\nTask (Part A — Accounting & Footprint) for tickers: {tk_list} (file stems: {safe_list}).\n"
            "For EACH ticker:\n"
            "1. Read data/briefs/summaries/<SAFE_TK>.json.\n"
            "2. Write ONLY these two markdown sections (~220–280 words total) to data/briefs/parts/<SAFE_TK>_partA.md:\n"
            "   ## Corporate Footprint & Where Every Dollar of Revenue Went\n"
            "   (2 crisp paragraphs: what assets/basins/vessels/services the business owns & spot-vs-contract posture; then exact income-statement cost anatomy identifying the dominant % claim on revenue, margins, and operating leverage.)\n"
            "   ## What Management Did With the Money\n"
            "   (1–2 tight paragraphs: OCF, CapEx, FCF, total debt vs. net debt vs. cash, share count expansion/shrink, and STRICT separation of actual equity returns [dividends + buybacks] from creditor debt paydown.)\n"
            "3. Write ONLY data/briefs/parts/<SAFE_TK>_partA.md files and exit cleanly."
        )

    if part == "partB":
        return (
            common_rules
            + f"\nTask (Part B — Dual-Deflator Real Audit & Hard-Asset Ratios) for tickers: {tk_list} (file stems: {safe_list}).\n"
            "For EACH ticker:\n"
            "1. Read data/briefs/summaries/<SAFE_TK>.json.\n"
            "2. Write ONLY these two markdown sections (~260–340 words total) to data/briefs/parts/<SAFE_TK>_partB.md:\n"
            "   ## Inflation Stripped Out: The Dual-Deflator Real-Value Audit\n"
            "   (1–2 crisp paragraphs: nominal vs. NAICS PPI-deflated revenue with exact series code, latest quarter ordinal rank shift `nominal #X -> real #Y`, CV compression ratio if available, plus CPIAUCSL-deflated real EPS as corroboration [noting share-count mixing], AND an explicit honest subsector PPI-fit caveat + any 2020 artifact note.)\n"
            "   ## Technical Structure & Hard-Asset Ratios\n"
            "   (1–2 crisp paragraphs: nominal trend [50/200-DMA, Ichimoku cloud, RSI(14), 52W range] paired with hard-asset ratios [`TK ÷ Gold` 1Y change, floor, median, trigger, and Gold-scenario arithmetic implied nominal prices at spot/$4,500/$5,000; plus `TK ÷ Silver` for refiners or `TK ÷ WTI`/`HH` & `TK ÷ Sector ETF`/`Peer`]. Explicitly state whether the price-based real lens and fundamentals-based real lens agree or diverge.)\n"
            "3. Write ONLY data/briefs/parts/<SAFE_TK>_partB.md files and exit cleanly."
        )

    if part == "partC":
        return (
            common_rules
            + f"\nTask (Part C — Consensus, Peers & Forensic/Intrinsic Cross-Check) for tickers: {tk_list} (file stems: {safe_list}).\n"
            "For EACH ticker:\n"
            "1. Read data/briefs/summaries/<SAFE_TK>.json.\n"
            "2. Write ONLY this markdown section (~150–210 words) to data/briefs/parts/<SAFE_TK>_partC.md:\n"
            "   ## What Everyone Else Expects vs. Intrinsic Reality\n"
            "   (1–2 tight paragraphs contrasting sell-side consensus [analyst count, rating, target range as attributed consensus only, short interest, recent earnings surprise record] against peer medians [P/E, EV/EBITDA, P/B], Fincept FCFE DCF [explicitly flagging low-beta CAPM distortion & normalized-beta DCF if beta_flag is true], and Piotroski F / Altman Z & Z'' / Beneish M scores. Name the exact axis of disagreement between camps, and cite Seeking Alpha Undercovered Archive persistence [appearances/streak/$65 tier] if present in `undercovered_archive`.)\n"
            "3. Write ONLY data/briefs/parts/<SAFE_TK>_partC.md files and exit cleanly."
        )

    # partD — Highest-effort editorial finisher
    return (
        common_rules
        + f"\nTask (Part D — Executive Editorial Synthesis, Tension Framing & Falsification) for tickers: {tk_list} (file stems: {safe_list}).\n"
        "You are the senior editor finishing each Seeking Alpha dossier.\n"
        "For EACH ticker:\n"
        "1. Read data/briefs/summaries/<SAFE_TK>.json AND the already-drafted sections in data/briefs/parts/<SAFE_TK>_partA.md, _partB.md, and _partC.md (so every number and claim harmonizes with zero contradiction).\n"
        "2. Write TWO files per ticker:\n"
        "   a) data/briefs/parts/<SAFE_TK>_partD_head.md (~190–240 words):\n"
        "      - `# <Company Name> (<TICKER>): <Sharp Analytical Tension Headline — No Buy/Sell Language>`\n"
        "      - `*<One-sentence italic standfirst framing the core divergence between nominal tape/earnings and real asset or operating reality.>*`\n"
        "      - `## The Short Version`\n"
        "      - One punchy 12–20 word summary sentence + 5 tight bullets (`**Tape & Real Value:**`, `**Operations & Capital Reality:**`, `**Dual-Deflator Verdict:**`, `**Valuation & Forensics:**`, `**The Falsification Line:**`).\n"
        "   b) data/briefs/parts/<SAFE_TK>_partD_tail.md (~170–220 words):\n"
        "      - `## What to Watch, Falsification Criteria & What Broke Along the Way`\n"
        "      - 3–4 numbered checkable falsification conditions (`1.`, `2.`, `3.`, `4.`), one short paragraph on what would strengthen the case, and a crisp 2-sentence **Data Integrity Note** summarizing audit flags (SEC XBRL vs. vendor variances, FX/IFRS caveats, low-beta CAPM distortion, or thin coverage).\n"
        "3. Write ONLY the _partD_head.md and _partD_tail.md files in data/briefs/parts/ and exit cleanly."
    )


def expected_files(part: str, tickers: List[str]) -> List[Path]:
    out: List[Path] = []
    for tk in tickers:
        s = safe_tk(tk)
        if part == "partD":
            out.append(PARTS_DIR / f"{s}_partD_head.md")
            out.append(PARTS_DIR / f"{s}_partD_tail.md")
        else:
            out.append(PARTS_DIR / f"{s}_{part}.md")
    return out


def missing_tickers(part: str, tickers: List[str]) -> List[str]:
    miss: List[str] = []
    for tk in tickers:
        s = safe_tk(tk)
        files = (
            [PARTS_DIR / f"{s}_partD_head.md", PARTS_DIR / f"{s}_partD_tail.md"]
            if part == "partD"
            else [PARTS_DIR / f"{s}_{part}.md"]
        )
        if not all(f.exists() and f.stat().st_size >= 180 for f in files):
            miss.append(tk)
    return miss


def run_part_with_failover(part: str, tickers: List[str], timeout_sec: int = 360) -> Tuple[str, Optional[str], List[str]]:
    """Run agy for one section part across the batch with automatic cross-pool model failover."""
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


def stitch_ticker(tk: str, models_used: Dict[str, Optional[str]]) -> bool:
    s = safe_tk(tk)
    p_head = PARTS_DIR / f"{s}_partD_head.md"
    p_a = PARTS_DIR / f"{s}_partA.md"
    p_b = PARTS_DIR / f"{s}_partB.md"
    p_c = PARTS_DIR / f"{s}_partC.md"
    p_tail = PARTS_DIR / f"{s}_partD_tail.md"

    chunks: List[str] = []
    for fp in (p_head, p_a, p_b, p_c, p_tail):
        if fp.exists():
            txt = fp.read_text(encoding="utf-8").strip()
            if txt:
                chunks.append(txt)

    if len(chunks) < 3:
        print(f"  [stitch] WARN: {tk} only has {len(chunks)}/5 sections; skipping overwrite.", flush=True)
        return False

    full_md = "\n\n".join(chunks) + "\n"
    REVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    out_md = REVIEWS_DIR / f"{s}.md"
    out_md.write_text(full_md, encoding="utf-8")

    meta = {
        "ticker": tk.upper(),
        "assembled_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "multi-model-section-proportionate",
        "sections": {
            "headline_short_version_falsification": models_used.get("partD"),
            "footprint_cost_capital": models_used.get("partA"),
            "dual_deflator_technicals_ratios": models_used.get("partB"),
            "consensus_peers_forensics": models_used.get("partC"),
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
    print(f"  [stitch] {tk} -> {out_md.relative_to(REPO)} ({words} words, {len(chunks)}/5 parts)", flush=True)
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Multi-model section-proportionate Seeking Alpha brief builder.")
    ap.add_argument("--tickers", nargs="+", required=True, help="Tickers in this batch")
    ap.add_argument("--force", action="store_true", help="Rebuild even if opus_reviews/<TK>.md already exists")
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
            if not args.force and (REVIEWS_DIR / f"{s}.md").exists() and (REVIEWS_DIR / f"{s}.md").stat().st_size >= 1500:
                print(f"  [skip] {t}: complete essay already exists at data/briefs/opus_reviews/{s}.md", flush=True)
                continue
            tickers.append(t)

    if not tickers:
        print("  -> All tickers in batch already have complete essays.", flush=True)
        return 0

    if args.force:
        for tk in tickers:
            s = safe_tk(tk)
            for suf in ("_partA.md", "_partB.md", "_partC.md", "_partD_head.md", "_partD_tail.md"):
                fp = PARTS_DIR / f"{s}{suf}"
                if fp.exists():
                    fp.unlink()

    print(f"=== Multi-Model Section-Proportionate Builder: {', '.join(tickers)} ===", flush=True)
    print("  Stage 1 (Parallel): Part A [Hydrogen] | Part B [Carbon High] | Part C [Sonnet 5.5]", flush=True)

    models_used: Dict[str, Optional[str]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futs = [pool.submit(run_part_with_failover, p, tickers) for p in ("partA", "partB", "partC")]
        for fut in concurrent.futures.as_completed(futs):
            part, model, still_miss = fut.result()
            models_used[part] = model
            if still_miss:
                print(f"  [{part}] WARN still missing after all fallbacks: {', '.join(still_miss)}", flush=True)

    print("  Stage 2 (Editorial Finisher): Part D [Opus 5.5 Med -> fallback Neon High]", flush=True)
    _, model_d, miss_d = run_part_with_failover("partD", tickers, timeout_sec=420)
    models_used["partD"] = model_d
    if miss_d:
        print(f"  [partD] WARN still missing after all fallbacks: {', '.join(miss_d)}", flush=True)

    ok_n = 0
    for tk in tickers:
        if stitch_ticker(tk, models_used):
            ok_n += 1

    print(f"=== Assembled {ok_n}/{len(tickers)} Seeking Alpha essays ===", flush=True)
    return 0 if ok_n > 0 else 1


if __name__ == "__main__":
    sys.exit(main())
