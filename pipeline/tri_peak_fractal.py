#!/usr/bin/env python3
"""Tri-peak fractal pattern detector & chart generator for dmic7995/energy-desk.

Detects the sequential descending tri-peak fractal structure:
  1. Three descending sequential peaks: P1 > P2 > P3 (each peak lower than
     the previous one, across distinct swing highs).
  2. Trough / bottoming out at the start of an ascent spanning ~46 bars
     (or a multiple thereof, e.g., 46, 92, 138, 184 bars, within a configurable
     tolerance window).
  3. Ascent proceeding into a consolidation zone (compressed range / narrow
     band width) before a bull run / breakout that clears or shatters the
     price level of the first peak (P1).

Emits structured JSON findings to data/ta/tri_peak_fractals.json and renders
color-coded SVG charts into data/briefs/charts/<KEY>_tripeak.svg.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

TRIPLE_PALETTE = {
    "descending_peaks": {"label": "Descending Peaks (P1 > P2 > P3)", "stroke": "#A11A1E"},
    "trough_anchor": {"label": "Trough / Bottom Anchor", "stroke": "#1D4ED8"},
    "ascent_46x": {"label": "46-Bar (or Multiple) Ascent", "stroke": "#1B6E42"},
    "consolidation": {"label": "Consolidation Base", "stroke": "#A97C36"},
    "p1_breakout": {"label": "P1 Breakout / Bull Run", "stroke": "#5B21B6"},
}


def load_bars(csv_path: str) -> list[dict]:
    rows = []
    with open(csv_path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            try:
                d = (r.get("date") or "").strip()
                o = float(r["open"])
                h = float(r["high"])
                l = float(r["low"])
                c = float(r["close"])
                v = float(r.get("volume") or 0.0)
                if d and all(math.isfinite(x) for x in (o, h, l, c)):
                    rows.append({
                        "date": d,
                        "open": o,
                        "high": h,
                        "low": l,
                        "close": c,
                        "volume": v if math.isfinite(v) else 0.0,
                    })
            except (KeyError, TypeError, ValueError):
                continue
    rows.sort(key=lambda x: x["date"])
    return rows


def find_swing_extrema(bars: list[dict], radius: int = 2) -> tuple[list[dict], list[dict]]:
    highs, lows = [], []
    n = len(bars)
    for i in range(radius, n - radius):
        win_h = max(bars[j]["high"] for j in range(i - radius, i + radius + 1))
        win_l = min(bars[j]["low"] for j in range(i - radius, i + radius + 1))
        if bars[i]["high"] == win_h and bars[i]["high"] > bars[i - 1]["high"]:
            highs.append({"idx": i, "date": bars[i]["date"], "price": bars[i]["high"]})
        if bars[i]["low"] == win_l and bars[i]["low"] < bars[i - 1]["low"]:
            lows.append({"idx": i, "date": bars[i]["date"], "price": bars[i]["low"]})
    return highs, lows


def detect_tri_peak_fractals(
    bars: list[dict],
    base_cycle: int = 46,
    max_mult: int = 4,
    tol_bars: int = 6,
) -> list[dict]:
    """Scan bar history for 3 descending peaks -> bottoming trough -> ~46*k bar
    ascent -> consolidation -> bull run shattering P1."""
    n = len(bars)
    if n < base_cycle + 10:
        return []

    swing_highs, swing_lows = find_swing_extrema(bars, radius=2)
    matches: list[dict] = []

    # Candidate triples of sequential descending peaks: P1 > P2 > P3
    recent_highs = swing_highs[-18:] if len(swing_highs) > 18 else swing_highs
    for a in range(len(recent_highs)):
        for b in range(a + 1, len(recent_highs)):
            for c in range(b + 1, len(recent_highs)):
                p1, p2, p3 = recent_highs[a], recent_highs[b], recent_highs[c]
                if not (p1["price"] > p2["price"] > p3["price"]):
                    continue

                # Bottoming trough at or after P3
                cand_troughs = [l for l in swing_lows if l["idx"] >= p3["idx"]]
                if not cand_troughs:
                    # Fallback to minimum low between p3["idx"] and min(n - 1, p3["idx"] + 25)
                    search_end = min(n, p3["idx"] + 25)
                    if p3["idx"] < search_end:
                        min_i = min(range(p3["idx"], search_end), key=lambda k: bars[k]["low"])
                        cand_troughs = [{"idx": min_i, "date": bars[min_i]["date"], "price": bars[min_i]["low"]}]

                for trough in cand_troughs:
                    t_idx = trough["idx"]
                    # Check ascent bars from trough toward current/later bars
                    for mult in range(1, max_mult + 1):
                        target_len = base_cycle * mult
                        min_end = t_idx + max(10, target_len - tol_bars)
                        max_end = min(n - 1, t_idx + target_len + tol_bars)
                        if min_end > max_end:
                            continue

                        # Ascent peak / pre-consolidation high
                        ascent_slice = bars[t_idx:max_end + 1]
                        if len(ascent_slice) < 5:
                            continue
                        ascent_high = max(x["high"] for x in ascent_slice)
                        if ascent_high <= trough["price"] * 1.03:
                            continue

                        # Consolidation check over the tail of the ascent window (last ~25% of ascent or >=6 bars)
                        cons_len = max(6, target_len // 5)
                        cons_start = max(t_idx + 1, min_end - cons_len)
                        cons_end = min(n - 1, max_end)
                        cons_bars = bars[cons_start:cons_end + 1]
                        if len(cons_bars) < 4:
                            continue
                        cons_hi = max(x["high"] for x in cons_bars)
                        cons_lo = min(x["low"] for x in cons_bars)
                        cons_mid = (cons_hi + cons_lo) / 2.0
                        cons_span_pct = ((cons_hi - cons_lo) / max(cons_mid, 1e-9)) * 100.0
                        is_consolidating = cons_span_pct <= 12.0

                        # Bull run shattering P1 after consolidation
                        post_bars = bars[cons_end:]
                        breakout_bar = next((x for x in post_bars if x["high"] > p1["price"]), None)
                        max_post_high = max((x["high"] for x in post_bars), default=0.0)
                        shattered_p1 = max_post_high > p1["price"]

                        actual_bars = (breakout_bar["date"] if breakout_bar else bars[-1]["date"])
                        ascent_bars_count = (
                            next((i for i, x in enumerate(bars) if x["date"] == actual_bars), n - 1) - t_idx
                        )

                        status = "p1_shattered" if shattered_p1 else ("consolidating_for_breakout" if is_consolidating else "ascending_46x")
                        matches.append({
                            "status": status,
                            "cycle_multiple": mult,
                            "target_ascent_bars": target_len,
                            "measured_ascent_bars": max(0, ascent_bars_count),
                            "peaks": [
                                {"peak": 1, **p1},
                                {"peak": 2, **p2},
                                {"peak": 3, **p3},
                            ],
                            "trough": trough,
                            "consolidation": {
                                "start_date": cons_bars[0]["date"],
                                "end_date": cons_bars[-1]["date"],
                                "high": round(cons_hi, 4),
                                "low": round(cons_lo, 4),
                                "range_pct": round(cons_span_pct, 2),
                                "tight_consolidation": is_consolidating,
                            },
                            "p1_level": round(p1["price"], 4),
                            "p1_shattered": shattered_p1,
                            "breakout_date": breakout_bar["date"] if breakout_bar else None,
                            "breakout_price": round(breakout_bar["high"], 4) if breakout_bar else None,
                            "max_subsequent_high": round(max_post_high, 4),
                        })

    # Rank strongest / most complete patterns first
    rank_order = {"p1_shattered": 0, "consolidating_for_breakout": 1, "ascending_46x": 2}
    matches.sort(key=lambda m: (rank_order.get(m["status"], 9), -m["cycle_multiple"]))
    return matches[:8]


def render_tripeak_svg(ticker: str, bars: list[dict], pattern: dict) -> str:
    width, height = 920, 480
    pad_l, pad_r, pad_t, pad_b = 64, 28, 56, 68
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    p1_idx = pattern["peaks"][0]["idx"]
    start_idx = max(0, p1_idx - 8)
    sub = bars[start_idx:]
    n = len(sub)
    if n < 2:
        return ""

    p_vals = [b["high"] for b in sub] + [b["low"] for b in sub] + [pattern["p1_level"]]
    p_min = min(p_vals)
    p_max = max(p_vals)
    span = (p_max - p_min) or 1.0
    p_min -= span * 0.04
    p_max += span * 0.05

    def x_pos(orig_idx: int) -> float:
        rel = max(0, min(n - 1, orig_idx - start_idx))
        return pad_l + (rel / (n - 1)) * plot_w

    def y_pos(val: float) -> float:
        return pad_t + (1.0 - (val - p_min) / (p_max - p_min)) * plot_h

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        '<rect width="100%" height="100%" fill="#FDFAF2"/>',
        f'<rect x="10" y="10" width="{width-20}" height="{height-20}" fill="none" stroke="#A11A1E" stroke-width="1.5"/>',
        f'<text x="{pad_l}" y="34" font-family="EB Garamond, Georgia, serif" font-size="19" font-weight="600" fill="#22190F">{ticker} — Tri-Peak Fractal ({pattern["status"]} · {pattern["target_ascent_bars"]}d cycle)</text>',
    ]

    for t in range(5):
        frac = t / 4.0
        val = p_max - frac * (p_max - p_min)
        yy = pad_t + frac * plot_h
        svg.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l+plot_w}" y2="{yy:.1f}" stroke="#D9CBAE" stroke-width="0.8"/>')
        svg.append(f'<text x="{pad_l-8}" y="{yy+4:.1f}" text-anchor="end" font-family="IBM Plex Mono, monospace" font-size="11" fill="#5A4E3E">{val:.2f}</text>')

    # P1 breakout threshold line (Violet)
    p1_y = y_pos(pattern["p1_level"])
    svg.append(f'<line x1="{pad_l}" y1="{p1_y:.1f}" x2="{pad_l+plot_w}" y2="{p1_y:.1f}" stroke="#5B21B6" stroke-width="1.5" stroke-dasharray="6,3"/>')
    svg.append(f'<text x="{pad_l+plot_w-6}" y="{p1_y-5:.1f}" text-anchor="end" font-family="IBM Plex Mono, monospace" font-size="10" fill="#5B21B6">Peak 1 Level ({pattern["p1_level"]:.2f})</text>')

    # Descending peaks polyline (Crimson)
    pk_pts = " ".join(f"{x_pos(pk['idx']):.1f},{y_pos(pk['price']):.1f}" for pk in pattern["peaks"])
    svg.append(f'<polyline points="{pk_pts}" fill="none" stroke="#A11A1E" stroke-width="1.8" stroke-dasharray="4,2"/>')
    for pk in pattern["peaks"]:
        cx, cy = x_pos(pk["idx"]), y_pos(pk["price"])
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.5" fill="#A11A1E"/>')
        svg.append(f'<text x="{cx:.1f}" y="{cy-8:.1f}" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-size="10" fill="#A11A1E">P{pk["peak"]} {pk["price"]:.2f}</text>')

    # Trough -> Ascent vector (Blue trough dot + Emerald ascent line)
    tr = pattern["trough"]
    tx, ty = x_pos(tr["idx"]), y_pos(tr["price"])
    end_idx = min(len(bars) - 1, tr["idx"] + pattern["target_ascent_bars"])
    ex, ey = x_pos(end_idx), y_pos(bars[end_idx]["close"])
    svg.append(f'<line x1="{tx:.1f}" y1="{ty:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="#1B6E42" stroke-width="1.8"/>')
    svg.append(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="4.5" fill="#1D4ED8"/>')
    svg.append(f'<text x="{tx:.1f}" y="{ty+14:.1f}" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-size="10" fill="#1D4ED8">Trough ({tr["date"]})</text>')

    # Close price curve (Ink)
    c_pts = " ".join(
        f"{x_pos(start_idx + i):.1f},{y_pos(sub[i]['close']):.1f}"
        for i in range(n)
    )
    svg.append(f'<polyline points="{c_pts}" fill="none" stroke="#22190F" stroke-width="2.0"/>')

    # Legend
    lx = pad_l
    ly = height - 22
    for meta in TRIPLE_PALETTE.values():
        svg.append(f'<rect x="{lx}" y="{ly-9}" width="11" height="11" fill="{meta["stroke"]}" rx="2"/>')
        svg.append(f'<text x="{lx+15}" y="{ly}" font-family="IBM Plex Sans, sans-serif" font-size="10.5" fill="#22190F">{meta["label"]}</text>')
        lx += 174

    svg.append("</svg>")
    return "\n".join(svg)


def main():
    p = argparse.ArgumentParser(description="Detect descending tri-peak fractals and ~46-bar ascent/breakout structures.")
    p.add_argument("--bars-dir", default="data/bars")
    p.add_argument("--out-dir", default="data/briefs/charts")
    p.add_argument("--out-json", default="data/ta/tri_peak_fractals.json")
    p.add_argument("--base-cycle", type=int, default=46)
    p.add_argument("--max-mult", type=int, default=4)
    args = p.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    os.makedirs(os.path.dirname(args.out_json), exist_ok=True)

    findings = {}
    if os.path.isdir(args.bars_dir):
        for fn in sorted(os.listdir(args.bars_dir)):
            if not fn.endswith(".csv"):
                continue
            key = fn[:-4]
            bars = load_bars(os.path.join(args.bars_dir, fn))
            matches = detect_tri_peak_fractals(bars, base_cycle=args.base_cycle, max_mult=args.max_mult)
            if matches:
                top = matches[0]
                svg_path = os.path.join(args.out_dir, f"{key}_tripeak.svg")
                svg_txt = render_tripeak_svg(key, bars, top)
                if svg_txt:
                    with open(svg_path, "w", encoding="utf-8") as f:
                        f.write(svg_txt)
                findings[key] = {
                    "series_key": key,
                    "asof": bars[-1]["date"],
                    "svg_path": svg_path,
                    "match_count": len(matches),
                    "top_match": top,
                    "matches": matches,
                }

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "date": today,
        "base_cycle_bars": args.base_cycle,
        "max_cycle_multiple": args.max_mult,
        "palette": TRIPLE_PALETTE,
        "matched_series": len(findings),
        "series": findings,
    }
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"Tri-peak fractal scan complete: {len(findings)} series matched -> {args.out_json}")


if __name__ == "__main__":
    main()
