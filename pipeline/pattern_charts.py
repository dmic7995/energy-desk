#!/usr/bin/env python3
"""Build color-coded, color-categorized pattern charts from Tabula Mercatuum daily bars
for brief construction (§2.5 T10/T11, §2.11).

Uses color families aligned with Tabula Mercatuum's drawing/indicator palette so
chart patterns are visually categorized at a glance:
  - Support / Bullish structure / Measured upside : emerald/teal (#1b7a4a / #0f766e)
  - Resistance / Bearish structure / Downside obj: crimson/coral (#a11a1e / #c2410c)
  - Channels / Trendlines / Triangles / Wedges   : violet/indigo (#5b21b6 / #4338ca)
  - Moving averages / VWAP / Liquidity levels   : amber/gold (#a97c36 / #d97706)
  - Momentum / Volatility / Gaps / Confluence    : slate/cerulean (#1d4ed8 / #475569)

Reads data/bars/<KEY>.csv (and optional chart_reading/<id>.json overlays), renders
clean SVG + high-DPI PNG charts into data/briefs/charts/<TK>_patterns.svg/.png,
and emits a structured JSON manifest for brief builders instead of or alongside
creating new chart captures."""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

CATEGORY_PALETTE = {
    "support_bull": {
        "label": "Support & Bullish Structure",
        "stroke": "#1B6E42",
        "fill": "rgba(27, 110, 66, 0.14)",
        "dash": "",
    },
    "resistance_bear": {
        "label": "Resistance & Bearish Structure",
        "stroke": "#A11A1E",
        "fill": "rgba(161, 26, 30, 0.14)",
        "dash": "6,3",
    },
    "channel_geometry": {
        "label": "Channels, Wedges & Triangles",
        "stroke": "#5B21B6",
        "fill": "rgba(91, 33, 182, 0.08)",
        "dash": "4,2",
    },
    "levels_ma": {
        "label": "Key Levels & Moving Averages",
        "stroke": "#A97C36",
        "fill": "rgba(169, 124, 54, 0.10)",
        "dash": "2,2",
    },
    "regime_momentum": {
        "label": "Regime, RSI & Breakouts",
        "stroke": "#1D4ED8",
        "fill": "rgba(29, 78, 216, 0.10)",
        "dash": "",
    },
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


def sma(vals: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    acc = 0.0
    for i, v in enumerate(vals):
        acc += v
        if i >= n:
            acc -= vals[i - n]
        if i >= n - 1:
            out[i] = acc / n
    return out


def rsi14(closes: list[float]) -> list[float | None]:
    n = len(closes)
    out: list[float | None] = [None] * n
    if n <= 14:
        return out
    gains, losses = [], []
    for i in range(1, 15):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_g = sum(gains) / 14.0
    avg_l = sum(losses) / 14.0
    out[14] = 100.0 if avg_l == 0 else 100.0 - (100.0 / (1.0 + avg_g / avg_l))
    for i in range(15, n):
        diff = closes[i] - closes[i - 1]
        g = max(diff, 0.0)
        l = max(-diff, 0.0)
        avg_g = (avg_g * 13.0 + g) / 14.0
        avg_l = (avg_l * 13.0 + l) / 14.0
        out[i] = 100.0 if avg_l == 0 else 100.0 - (100.0 / (1.0 + avg_g / avg_l))
    return out


def detect_patterns(bars: list[dict], window: int = 120) -> dict:
    sub = bars[-window:] if len(bars) > window else bars
    m = len(sub)
    closes = [b["close"] for b in sub]
    highs = [b["high"] for b in sub]
    lows = [b["low"] for b in sub]
    dates = [b["date"] for b in sub]

    ma20 = sma(closes, 20)
    ma50 = sma(closes, 50)
    rsi = rsi14(closes)

    # Swing pivots (3-bar local extrema)
    swing_highs, swing_lows = [], []
    for i in range(1, m - 1):
        if highs[i] >= highs[i - 1] and highs[i] >= highs[i + 1]:
            swing_highs.append({"idx": i, "date": dates[i], "price": highs[i]})
        if lows[i] <= lows[i - 1] and lows[i] <= lows[i + 1]:
            swing_lows.append({"idx": i, "date": dates[i], "price": lows[i]})

    # Linear regression channel over window
    xs = list(range(m))
    mean_x = (m - 1) / 2.0
    mean_y = sum(closes) / m
    num = sum((xs[i] - mean_x) * (closes[i] - mean_y) for i in range(m))
    den = sum((xs[i] - mean_x) ** 2 for i in range(m)) or 1.0
    slope = num / den
    intercept = mean_y - slope * mean_x
    line_y = [intercept + slope * i for i in xs]
    residuals = [closes[i] - line_y[i] for i in range(m)]
    std_err = math.sqrt(sum(r * r for r in residuals) / m)
    ss_tot = sum((y - mean_y) ** 2 for y in closes) or 1.0
    ss_res = sum(r * r for r in residuals)
    r2 = max(0.0, 1.0 - ss_res / ss_tot)

    patterns = []
    # 1. Channel / Trend structure
    if r2 >= 0.45:
        kind_code = "support_bull" if slope >= 0 else "resistance_bear"
        title = "Ascending Channel" if slope >= 0 else "Descending Channel"
        patterns.append({
            "id": "reg-channel",
            "category": kind_code,
            "color_name": "Emerald/Bullish" if slope >= 0 else "Crimson/Bearish",
            "pattern": title,
            "r2": round(r2, 3),
            "upper": [round(line_y[i] + 2.0 * std_err, 4) for i in xs],
            "mid": [round(line_y[i], 4) for i in xs],
            "lower": [round(line_y[i] - 2.0 * std_err, 4) for i in xs],
        })
    else:
        patterns.append({
            "id": "reg-envelope",
            "category": "channel_geometry",
            "color_name": "Violet/Range",
            "pattern": "Range / Mean-Reversion Band",
            "r2": round(r2, 3),
            "upper": [round(line_y[i] + 2.0 * std_err, 4) for i in xs],
            "mid": [round(line_y[i], 4) for i in xs],
            "lower": [round(line_y[i] - 2.0 * std_err, 4) for i in xs],
        })

    # 2. Double Bottom / Double Top detection from recent swing pivots
    if len(swing_lows) >= 2:
        l1, l2 = swing_lows[-2], swing_lows[-1]
        if abs(l2["price"] - l1["price"]) / max(l1["price"], 1e-9) <= 0.035 and (l2["idx"] - l1["idx"]) >= 8:
            mid_highs = [h["price"] for h in swing_highs if l1["idx"] < h["idx"] < l2["idx"]]
            neck = max(mid_highs) if mid_highs else max(highs[l1["idx"]:l2["idx"] + 1])
            patterns.append({
                "id": "double-bottom",
                "category": "support_bull",
                "color_name": "Emerald/Bullish",
                "pattern": "Double Bottom",
                "p1": l1,
                "p2": l2,
                "neckline": round(neck, 4),
            })

    if len(swing_highs) >= 2:
        h1, h2 = swing_highs[-2], swing_highs[-1]
        if abs(h2["price"] - h1["price"]) / max(h1["price"], 1e-9) <= 0.035 and (h2["idx"] - h1["idx"]) >= 8:
            mid_lows = [l["price"] for l in swing_lows if h1["idx"] < l["idx"] < h2["idx"]]
            neck = min(mid_lows) if mid_lows else min(lows[h1["idx"]:h2["idx"] + 1])
            patterns.append({
                "id": "double-top",
                "category": "resistance_bear",
                "color_name": "Crimson/Bearish",
                "pattern": "Double Top",
                "p1": h1,
                "p2": h2,
                "neckline": round(neck, 4),
            })

    # 3. Triangle / Wedge convergence from last 3 swing highs & swing lows
    if len(swing_highs) >= 3 and len(swing_lows) >= 3:
        h_a, h_b = swing_highs[-3], swing_highs[-1]
        l_a, l_b = swing_lows[-3], swing_lows[-1]
        h_slope = (h_b["price"] - h_a["price"]) / max(1, h_b["idx"] - h_a["idx"])
        l_slope = (l_b["price"] - l_a["price"]) / max(1, l_b["idx"] - l_a["idx"])
        span_start = min(h_a["idx"], l_a["idx"])
        t_name = "Converging Wedge / Triangle"
        if h_slope < 0 and l_slope > 0:
            t_name = "Symmetrical Triangle"
        elif abs(h_slope) < abs(closes[-1]) * 0.0005 and l_slope > 0:
            t_name = "Ascending Triangle"
        elif abs(l_slope) < abs(closes[-1]) * 0.0005 and h_slope < 0:
            t_name = "Descending Triangle"
        elif h_slope > 0 and l_slope > 0:
            t_name = "Rising Wedge"
        elif h_slope < 0 and l_slope < 0:
            t_name = "Falling Wedge"
        patterns.append({
            "id": "triangle-wedge",
            "category": "channel_geometry",
            "color_name": "Violet/Geometry",
            "pattern": t_name,
            "upper_line": {
                "x1": h_a["idx"], "y1": h_a["price"],
                "x2": m - 1, "y2": h_a["price"] + h_slope * (m - 1 - h_a["idx"]),
            },
            "lower_line": {
                "x1": l_a["idx"], "y1": l_a["price"],
                "x2": m - 1, "y2": l_a["price"] + l_slope * (m - 1 - l_a["idx"]),
            },
            "start_idx": span_start,
        })

    # 4. Key horizontal support/resistance levels from recent highs/lows
    hi_win = max(highs[-min(m, 60):])
    lo_win = min(lows[-min(m, 60):])
    levels = [
        {"label": "60d Resistance", "price": round(hi_win, 4), "category": "resistance_bear"},
        {"label": "60d Support", "price": round(lo_win, 4), "category": "support_bull"},
    ]
    if ma50[-1] is not None:
        levels.append({"label": "50-SMA", "price": round(ma50[-1], 4), "category": "levels_ma"})
    if ma20[-1] is not None:
        levels.append({"label": "20-SMA", "price": round(ma20[-1], 4), "category": "levels_ma"})

    return {
        "bars": sub,
        "ma20": ma20,
        "ma50": ma50,
        "rsi14": rsi,
        "patterns": patterns,
        "levels": levels,
        "swing_highs": swing_highs[-5:],
        "swing_lows": swing_lows[-5:],
    }


def render_svg(ticker: str, analysis: dict) -> str:
    width, height = 920, 520
    pad_l, pad_r, pad_t, pad_b = 64, 28, 56, 78
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    bars = analysis["bars"]
    n = len(bars)
    prices_all = [b["high"] for b in bars] + [b["low"] for b in bars]
    for p in analysis["patterns"]:
        for key in ("upper", "mid", "lower"):
            if key in p:
                prices_all.extend(v for v in p[key] if v is not None)
    for lv in analysis["levels"]:
        prices_all.append(lv["price"])

    p_min = min(prices_all)
    p_max = max(prices_all)
    span = (p_max - p_min) or 1.0
    p_min -= span * 0.04
    p_max += span * 0.04

    def x_pos(idx: int) -> float:
        if n <= 1:
            return pad_l + plot_w / 2
        return pad_l + (idx / (n - 1)) * plot_w

    def y_pos(val: float) -> float:
        return pad_t + (1.0 - (val - p_min) / (p_max - p_min)) * plot_h

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        '<rect width="100%" height="100%" fill="#FDFAF2"/>',
        f'<rect x="10" y="10" width="{width-20}" height="{height-20}" fill="none" stroke="#A11A1E" stroke-width="1.5"/>',
        f'<text x="{pad_l}" y="34" font-family="EB Garamond, Georgia, serif" font-size="20" font-weight="600" fill="#22190F">{ticker} — Color-Coded Pattern Synthesis ({bars[0]["date"]} to {bars[-1]["date"]})</text>',
    ]

    # Horizontal grid + price ticks
    for t in range(5):
        frac = t / 4.0
        val = p_max - frac * (p_max - p_min)
        yy = pad_t + frac * plot_h
        svg.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l+plot_w}" y2="{yy:.1f}" stroke="#D9CBAE" stroke-width="0.8"/>')
        svg.append(f'<text x="{pad_l-8}" y="{yy+4:.1f}" text-anchor="end" font-family="IBM Plex Mono, monospace" font-size="11" fill="#5A4E3E">{val:.2f}</text>')

    # Shaded channel / pattern regions
    for p in analysis["patterns"]:
        cat = CATEGORY_PALETTE.get(p["category"], CATEGORY_PALETTE["channel_geometry"])
        if "upper" in p and "lower" in p:
            up_pts = " ".join(f"{x_pos(i):.1f},{y_pos(p['upper'][i]):.1f}" for i in range(n))
            lo_pts = " ".join(f"{x_pos(i):.1f},{y_pos(p['lower'][i]):.1f}" for i in reversed(range(n)))
            svg.append(f'<polygon points="{up_pts} {lo_pts}" fill="{cat["fill"]}" stroke="none"/>')
            mid_pts = " ".join(f"{x_pos(i):.1f},{y_pos(p['mid'][i]):.1f}" for i in range(n))
            svg.append(f'<polyline points="{mid_pts}" fill="none" stroke="{cat["stroke"]}" stroke-width="1.2" stroke-dasharray="3,3"/>')
        if "upper_line" in p and "lower_line" in p:
            ul, ll = p["upper_line"], p["lower_line"]
            svg.append(f'<line x1="{x_pos(ul["x1"]):.1f}" y1="{y_pos(ul["y1"]):.1f}" x2="{x_pos(ul["x2"]):.1f}" y2="{y_pos(ul["y2"]):.1f}" stroke="{cat["stroke"]}" stroke-width="1.8" stroke-dasharray="5,3"/>')
            svg.append(f'<line x1="{x_pos(ll["x1"]):.1f}" y1="{y_pos(ll["y1"]):.1f}" x2="{x_pos(ll["x2"]):.1f}" y2="{y_pos(ll["y2"]):.1f}" stroke="{cat["stroke"]}" stroke-width="1.8" stroke-dasharray="5,3"/>')
        if "neckline" in p:
            ny = y_pos(p["neckline"])
            svg.append(f'<line x1="{pad_l}" y1="{ny:.1f}" x2="{pad_l+plot_w}" y2="{ny:.1f}" stroke="{cat["stroke"]}" stroke-width="1.5" stroke-dasharray="6,3"/>')
            svg.append(f'<text x="{pad_l+plot_w-6}" y="{ny-5:.1f}" text-anchor="end" font-family="IBM Plex Mono, monospace" font-size="10" fill="{cat["stroke"]}">{p["pattern"]} Neckline {p["neckline"]:.2f}</text>')

    # Horizontal levels & moving averages
    for lv in analysis["levels"]:
        cat = CATEGORY_PALETTE.get(lv["category"], CATEGORY_PALETTE["levels_ma"])
        yy = y_pos(lv["price"])
        dash_attr = f' stroke-dasharray="{cat["dash"]}"' if cat["dash"] else ""
        svg.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l+plot_w}" y2="{yy:.1f}" stroke="{cat["stroke"]}" stroke-width="1.2"{dash_attr}/>')
        svg.append(f'<text x="{pad_l+6}" y="{yy-4:.1f}" font-family="IBM Plex Mono, monospace" font-size="10" fill="{cat["stroke"]}">{lv["label"]} ({lv["price"]:.2f})</text>')

    # Close series line in deep ink (#22190F)
    close_pts = " ".join(f"{x_pos(i):.1f},{y_pos(bars[i]['close']):.1f}" for i in range(n))
    svg.append(f'<polyline points="{close_pts}" fill="none" stroke="#22190F" stroke-width="2.1"/>')

    # Swing pivot markers (Emerald for swing lows, Crimson for swing highs)
    for sh in analysis["swing_highs"]:
        svg.append(f'<circle cx="{x_pos(sh["idx"]):.1f}" cy="{y_pos(sh["price"]):.1f}" r="3.5" fill="#A11A1E"/>')
    for sl in analysis["swing_lows"]:
        svg.append(f'<circle cx="{x_pos(sl["idx"]):.1f}" cy="{y_pos(sl["price"]):.1f}" r="3.5" fill="#1B6E42"/>')

    # Color-category legend at bottom
    lx = pad_l
    ly = height - 30
    detected_labels = [p["pattern"] for p in analysis["patterns"]]
    for cat_key, meta in CATEGORY_PALETTE.items():
        svg.append(f'<rect x="{lx}" y="{ly-9}" width="12" height="12" fill="{meta["stroke"]}" rx="2"/>')
        svg.append(f'<text x="{lx+17}" y="{ly+1}" font-family="IBM Plex Sans, sans-serif" font-size="11" fill="#22190F">{meta["label"]}</text>')
        lx += 176
    svg.append(f'<text x="{pad_l}" y="{height-10}" font-family="IBM Plex Mono, monospace" font-size="10" fill="#5A4E3E">Detected: {", ".join(detected_labels) if detected_labels else "Baseline structure"} · Source: Tabula Mercatuum (data/bars)</text>')
    svg.append("</svg>")
    return "\n".join(svg)


def build_pattern_chart(ticker: str, bars_dir: str, out_dir: str, window: int = 120) -> dict | None:
    key = ticker if ticker.startswith("S_") or ticker in ("WTI", "BRENT", "GOLD", "SILVER", "PALLADIUM", "SPX", "DJI", "RUT") else f"S_{ticker.replace(':', '_')}"
    csv_path = os.path.join(bars_dir, f"{key}.csv")
    if not os.path.exists(csv_path):
        return None
    bars = load_bars(csv_path)
    if len(bars) < 20:
        return None

    analysis = detect_patterns(bars, window=window)
    os.makedirs(out_dir, exist_ok=True)
    svg_path = os.path.join(out_dir, f"{key}_patterns.svg")
    with open(svg_path, "w", encoding="utf-8") as f:
        f.write(render_svg(ticker, analysis))

    pattern_summary = [
        {
            "id": p["id"],
            "pattern": p["pattern"],
            "category": p["category"],
            "color_name": p["color_name"],
            "stroke": CATEGORY_PALETTE[p["category"]]["stroke"],
        }
        for p in analysis["patterns"]
    ]
    return {
        "ticker": ticker,
        "series_key": key,
        "asof": bars[-1]["date"],
        "svg_path": svg_path,
        "replaces_new_capture": True,
        "palette": CATEGORY_PALETTE,
        "patterns": pattern_summary,
        "levels": analysis["levels"],
    }


def main():
    p = argparse.ArgumentParser(description="Generate color-coded pattern charts from Mercatuum bars for brief construction.")
    p.add_argument("--tickers", required=True, help="Comma-separated tickers or series keys")
    p.add_argument("--bars-dir", default="data/bars")
    p.add_argument("--out-dir", default="data/briefs/charts")
    p.add_argument("--manifest-out", default="data/briefs/pattern_charts.json")
    p.add_argument("--window", type=int, default=120)
    args = p.parse_args()

    tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
    results = {}
    for tk in tickers:
        res = build_pattern_chart(tk, args.bars_dir, args.out_dir, window=args.window)
        if res:
            results[tk] = res

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "date": today,
        "source": "Mercatuum daily bars + color-coded pattern synthesizer",
        "charts": results,
    }
    os.makedirs(os.path.dirname(args.manifest_out), exist_ok=True)
    with open(args.manifest_out, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"Built color-coded pattern charts for {len(results)}/{len(tickers)} tickers -> {args.manifest_out}")


if __name__ == "__main__":
    main()
