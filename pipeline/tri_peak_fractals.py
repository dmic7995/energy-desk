#!/usr/bin/env python3
"""Tri-peak fractal pattern detector & chart builder for dmic7995/energy-desk.

Detects three-swing structural formations across price bar series (data/bars/<KEY>.csv):
  - Tri-Peak Top / Exhaustion Structure: three local swing peaks (H1, H2, H3) separated
    by intervening troughs (L1, L2), classified by progression (ascending three drives,
    triple/head-and-shoulders-like peak structure, or descending/distribution peaks)
    with baseline/neckline breakout & measured-move projection.
  - Tri-Peak Base / Accumulation Structure: three local swing lows (L1, L2, L3) separated
    by intervening highs (H1, H2), classified by progression (descending three drives,
    triple/inverse-head-and-shoulders-like trough structure, or ascending accumulation
    lows) with baseline/neckline breakout & measured-move projection.

Outputs structured analysis JSON (data/ta/tri_peak_fractals.json) and color-coded
SVG visuals (data/briefs/charts/<KEY>_tri_peak.svg) for brief construction.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

PALETTE = {
    "bull_trough": "#1B6E42",
    "bear_peak": "#A11A1E",
    "neckline": "#5B21B6",
    "target": "#1D4ED8",
    "price_line": "#22190F",
    "grid": "#D9CBAE",
    "paper": "#FDFAF2",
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
                    rows.append({"date": d, "open": o, "high": h, "low": l, "close": c, "volume": v})
            except (KeyError, TypeError, ValueError):
                continue
    rows.sort(key=lambda x: x["date"])
    return rows


def extract_alternating_pivots(bars: list[dict], window: int = 180, span: int = 3) -> list[dict]:
    """Extract alternating swing highs ('H') and swing lows ('L') over the recent window."""
    sub = bars[-window:] if len(bars) > window else bars
    n = len(sub)
    if n < span * 2 + 1:
        return []

    raw = []
    for i in range(span, n - span):
        hi = sub[i]["high"]
        lo = sub[i]["low"]
        is_high = all(hi >= sub[j]["high"] for j in range(i - span, i + span + 1) if j != i)
        is_low = all(lo <= sub[j]["low"] for j in range(i - span, i + span + 1) if j != i)
        if is_high and not is_low:
            raw.append({"type": "H", "idx": i, "date": sub[i]["date"], "price": hi})
        elif is_low and not is_high:
            raw.append({"type": "L", "idx": i, "date": sub[i]["date"], "price": lo})

    alt: list[dict] = []
    for p in raw:
        if not alt:
            alt.append(p)
            continue
        prev = alt[-1]
        if prev["type"] == p["type"]:
            if p["type"] == "H" and p["price"] >= prev["price"]:
                alt[-1] = p
            elif p["type"] == "L" and p["price"] <= prev["price"]:
                alt[-1] = p
        else:
            alt.append(p)
    return alt


def classify_tri_peak_top(h1: dict, l1: dict, h2: dict, l2: dict, h3: dict, last_close: float) -> dict:
    p1, p2, p3 = h1["price"], h2["price"], h3["price"]
    neckline = min(l1["price"], l2["price"])
    peak_high = max(p1, p2, p3)
    height = max(0.0, peak_high - neckline)
    measured_down = round(max(0.0, neckline - height), 4)

    tol = 0.025
    same_12 = abs(p2 - p1) / max(p1, 1e-9) <= tol
    same_23 = abs(p3 - p2) / max(p2, 1e-9) <= tol

    if p2 > p1 * (1 + tol) and p3 > p2 * (1 + tol):
        subtype = "Ascending Tri-Peak (Three Drives Up)"
    elif same_12 and same_23:
        subtype = "Triple Top / Level Tri-Peak"
    elif p2 > p1 * (1 + tol) and p3 < p2 * (1 - tol):
        subtype = "Crowned / Head-and-Shoulders Tri-Peak"
    elif p2 < p1 * (1 - tol) and p3 < p2 * (1 - tol):
        subtype = "Descending / Distribution Tri-Peak"
    else:
        subtype = "Mixed Tri-Peak Top"

    if last_close < neckline:
        breakout_state = "breakdown_confirmed"
    elif last_close <= neckline * 1.015:
        breakout_state = "testing_neckline"
    else:
        breakout_state = "intact_above_neckline"

    return {
        "structure": "tri_peak_top",
        "subtype": subtype,
        "peaks": [h1, h2, h3],
        "troughs": [l1, l2],
        "neckline": round(neckline, 4),
        "peak_extreme": round(peak_high, 4),
        "measured_downside_target": measured_down,
        "breakout_state": breakout_state,
    }


def classify_tri_peak_bottom(l1: dict, h1: dict, l2: dict, h2: dict, l3: dict, last_close: float) -> dict:
    p1, p2, p3 = l1["price"], l2["price"], l3["price"]
    neckline = max(h1["price"], h2["price"])
    trough_low = min(p1, p2, p3)
    depth = max(0.0, neckline - trough_low)
    measured_up = round(neckline + depth, 4)

    tol = 0.025
    same_12 = abs(p2 - p1) / max(p1, 1e-9) <= tol
    same_23 = abs(p3 - p2) / max(p2, 1e-9) <= tol

    if p2 < p1 * (1 - tol) and p3 < p2 * (1 - tol):
        subtype = "Descending Tri-Peak Base (Three Drives Down)"
    elif same_12 and same_23:
        subtype = "Triple Bottom / Level Tri-Peak Base"
    elif p2 < p1 * (1 - tol) and p3 > p2 * (1 + tol):
        subtype = "Inverted Crown / Inverse-H&S Tri-Peak Base"
    elif p2 > p1 * (1 + tol) and p3 > p2 * (1 + tol):
        subtype = "Ascending Accumulation Tri-Peak Base"
    else:
        subtype = "Mixed Tri-Peak Base"

    if last_close > neckline:
        breakout_state = "breakout_confirmed"
    elif last_close >= neckline * 0.985:
        breakout_state = "testing_neckline"
    else:
        breakout_state = "base_forming_below_neckline"

    return {
        "structure": "tri_peak_bottom",
        "subtype": subtype,
        "troughs": [l1, l2, l3],
        "peaks": [h1, h2],
        "neckline": round(neckline, 4),
        "trough_extreme": round(trough_low, 4),
        "measured_upside_target": measured_up,
        "breakout_state": breakout_state,
    }


def detect_tri_peaks(bars: list[dict], window: int = 180, span: int = 3) -> dict:
    sub = bars[-window:] if len(bars) > window else bars
    pivots = extract_alternating_pivots(sub, window=window, span=span)
    last_close = sub[-1]["close"]

    top_patterns = []
    bottom_patterns = []

    for i in range(len(pivots) - 4):
        p0, p1, p2, p3, p4 = pivots[i:i + 5]
        if [x["type"] for x in (p0, p1, p2, p3, p4)] == ["H", "L", "H", "L", "H"]:
            top_patterns.append(classify_tri_peak_top(p0, p1, p2, p3, p4, last_close))
        elif [x["type"] for x in (p0, p1, p2, p3, p4)] == ["L", "H", "L", "H", "L"]:
            bottom_patterns.append(classify_tri_peak_bottom(p0, p1, p2, p3, p4, last_close))

    return {
        "bars": sub,
        "pivots": pivots,
        "latest_top": top_patterns[-1] if top_patterns else None,
        "latest_bottom": bottom_patterns[-1] if bottom_patterns else None,
        "top_count": len(top_patterns),
        "bottom_count": len(bottom_patterns),
    }


def render_tri_peak_svg(ticker: str, result: dict) -> str:
    width, height = 860, 390
    pad_l, pad_r, pad_t, pad_b = 62, 24, 46, 54
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    bars = result["bars"]
    n = len(bars)
    all_vals = [b["high"] for b in bars] + [b["low"] for b in bars]
    for key in ("latest_top", "latest_bottom"):
        pat = result.get(key)
        if pat:
            all_vals.append(pat["neckline"])
            if "measured_downside_target" in pat:
                all_vals.append(pat["measured_downside_target"])
            if "measured_upside_target" in pat:
                all_vals.append(pat["measured_upside_target"])

    p_min = min(all_vals)
    p_max = max(all_vals)
    pad_y = (p_max - p_min or 1.0) * 0.05
    p_min -= pad_y
    p_max += pad_y

    def x_pos(idx: int) -> float:
        return pad_l + (idx / max(1, n - 1)) * plot_w

    def y_pos(val: float) -> float:
        return pad_t + (1.0 - (val - p_min) / (p_max - p_min)) * plot_h

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{ticker} Tri-Peak Fractal Candlestick Chart">',
        f'<rect width="100%" height="100%" fill="{PALETTE["paper"]}"/>',
        f'<rect x="8" y="8" width="{width-16}" height="{height-16}" fill="none" stroke="{PALETTE["bear_peak"]}" stroke-width="1.3"/>',
        f'<text x="{pad_l}" y="30" font-family="EB Garamond, Georgia, serif" font-size="17" font-weight="600" fill="{PALETTE["price_line"]}">{ticker} — Tri-Peak Fractal Candlesticks ({bars[0]["date"]} to {bars[-1]["date"]})</text>',
    ]

    for t in range(5):
        frac = t / 4.0
        val = p_max - frac * (p_max - p_min)
        yy = pad_t + frac * plot_h
        svg.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l+plot_w}" y2="{yy:.1f}" stroke="{PALETTE["grid"]}" stroke-width="0.8"/>')
        svg.append(f'<text x="{pad_l-8}" y="{yy+4:.1f}" text-anchor="end" font-family="IBM Plex Mono, monospace" font-size="11" fill="#5A4E3E">{val:.2f}</text>')

    top_pat = result.get("latest_top")
    if top_pat:
        ny = y_pos(top_pat["neckline"])
        ty = y_pos(top_pat["measured_downside_target"])
        svg.append(f'<line x1="{pad_l}" y1="{ny:.1f}" x2="{pad_l+plot_w}" y2="{ny:.1f}" stroke="{PALETTE["neckline"]}" stroke-width="1.4" stroke-dasharray="6,3"/>')
        svg.append(f'<line x1="{pad_l}" y1="{ty:.1f}" x2="{pad_l+plot_w}" y2="{ty:.1f}" stroke="{PALETTE["target"]}" stroke-width="1.2" stroke-dasharray="3,3"/>')
        pk_pts = " ".join(f"{x_pos(pk['idx']):.1f},{y_pos(pk['price']):.1f}" for pk in top_pat["peaks"])
        svg.append(f'<polyline points="{pk_pts}" fill="none" stroke="{PALETTE["bear_peak"]}" stroke-width="1.8"/>')
        for idx_k, pk in enumerate(top_pat["peaks"], 1):
            cx, cy = x_pos(pk["idx"]), y_pos(pk["price"])
            svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{PALETTE["bear_peak"]}"/>')
            svg.append(f'<text x="{cx:.1f}" y="{cy-9:.1f}" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-size="11" font-weight="600" fill="{PALETTE["bear_peak"]}">P{idx_k} ({pk["price"]:.2f})</text>')

    bot_pat = result.get("latest_bottom")
    if bot_pat:
        ny = y_pos(bot_pat["neckline"])
        ty = y_pos(bot_pat["measured_upside_target"])
        svg.append(f'<line x1="{pad_l}" y1="{ny:.1f}" x2="{pad_l+plot_w}" y2="{ny:.1f}" stroke="{PALETTE["neckline"]}" stroke-width="1.4" stroke-dasharray="6,3"/>')
        svg.append(f'<line x1="{pad_l}" y1="{ty:.1f}" x2="{pad_l+plot_w}" y2="{ty:.1f}" stroke="{PALETTE["target"]}" stroke-width="1.2" stroke-dasharray="3,3"/>')
        tr_pts = " ".join(f"{x_pos(tr['idx']):.1f},{y_pos(tr['price']):.1f}" for tr in bot_pat["troughs"])
        svg.append(f'<polyline points="{tr_pts}" fill="none" stroke="{PALETTE["bull_trough"]}" stroke-width="1.8"/>')
        for idx_k, tr in enumerate(bot_pat["troughs"], 1):
            cx, cy = x_pos(tr["idx"]), y_pos(tr["price"])
            svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{PALETTE["bull_trough"]}"/>')
            svg.append(f'<text x="{cx:.1f}" y="{cy+15:.1f}" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-size="11" font-weight="600" fill="{PALETTE["bull_trough"]}">B{idx_k} ({tr["price"]:.2f})</text>')

    # Render OHLC candlesticks (green up, crimson down) with zoomed-in crisp proportions
    cw = max(2.4, min(6.8, (plot_w / max(1, n)) * 0.72))
    for i, b in enumerate(bars):
        cx = x_pos(i)
        yo, yh, yl, yc = y_pos(b["open"]), y_pos(b["high"]), y_pos(b["low"]), y_pos(b["close"])
        up = b["close"] >= b["open"]
        col = PALETTE["bull_trough"] if up else PALETTE["bear_peak"]
        svg.append(f'<line x1="{cx:.1f}" y1="{yh:.1f}" x2="{cx:.1f}" y2="{yl:.1f}" stroke="{col}" stroke-width="1.0" opacity="0.9"/>')
        top_y = min(yo, yc)
        bh = max(1.4, abs(yc - yo))
        fill_c = PALETTE["paper"] if up else col
        svg.append(f'<rect x="{cx - cw * 0.5:.1f}" y="{top_y:.1f}" width="{cw:.1f}" height="{bh:.1f}" fill="{fill_c}" stroke="{col}" stroke-width="0.95"/>')

    summary_bits = []
    if top_pat:
        summary_bits.append(f"Top: {top_pat['subtype']} [{top_pat['breakout_state']}]")
    if bot_pat:
        summary_bits.append(f"Base: {bot_pat['subtype']} [{bot_pat['breakout_state']}]")
    label_txt = " | ".join(summary_bits) if summary_bits else "No 5-pivot tri-peak sequence in window"
    svg.append(f'<text x="{pad_l}" y="{height-20}" font-family="IBM Plex Mono, monospace" font-size="11" fill="#22190F">{label_txt}</text>')
    svg.append("</svg>")
    return "\n".join(svg)


def build_tri_peak_for_ticker(ticker: str, bars_dir: str, out_dir: str, window: int = 180, span: int = 3) -> dict | None:
    key = (
        ticker
        if ticker.startswith("S_") or ticker in ("WTI", "BRENT", "GOLD", "SILVER", "PALLADIUM", "SPX", "DJI", "RUT", "DXY")
        else f"S_{ticker.replace(':', '_')}"
    )
    csv_path = os.path.join(bars_dir, f"{key}.csv")
    if not os.path.exists(csv_path):
        return None
    bars = load_bars(csv_path)
    if len(bars) < span * 2 + 5:
        return None

    res = detect_tri_peaks(bars, window=window, span=span)
    os.makedirs(out_dir, exist_ok=True)
    svg_path = os.path.join(out_dir, f"{key}_tri_peak.svg")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(render_tri_peak_svg(ticker, res))

    return {
        "ticker": ticker,
        "series_key": key,
        "asof": bars[-1]["date"],
        "close": bars[-1]["close"],
        "svg_path": svg_path,
        "latest_top": res["latest_top"],
        "latest_bottom": res["latest_bottom"],
        "top_count": res["top_count"],
        "bottom_count": res["bottom_count"],
    }


def main():
    p = argparse.ArgumentParser(description="Detect tri-peak fractal structures and render color-coded SVG charts.")
    p.add_argument("--tickers", required=True, help="Comma-separated tickers or series keys")
    p.add_argument("--bars-dir", default="data/bars")
    p.add_argument("--out-dir", default="data/briefs/charts")
    p.add_argument("--out-json", default="data/ta/tri_peak_fractals.json")
    p.add_argument("--window", type=int, default=180)
    p.add_argument("--span", type=int, default=3)
    args = p.parse_args()

    tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
    found = {}
    missing = []
    for tk in tickers:
        item = build_tri_peak_for_ticker(tk, args.bars_dir, args.out_dir, window=args.window, span=args.span)
        if item:
            found[tk] = item
        else:
            missing.append(tk)

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "date": today,
        "window": args.window,
        "span": args.span,
        "count": len(found),
        "missing": missing,
        "series": found,
    }
    os.makedirs(os.path.dirname(args.out_json), exist_ok=True)
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"Tri-peak scan complete: {len(found)}/{len(tickers)} tickers -> {args.out_json}")


if __name__ == "__main__":
    main()
