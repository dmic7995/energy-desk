#!/usr/bin/env python3
"""Standard technical analysis repertoire for dmic7995/energy-desk.

Combines classical Seeking Alpha & broad-market technical tools over Mercatuum
daily bar series (data/bars/<KEY>.csv), covering:
  - Trend & Moving Averages (20/50/100/200-SMA & EMA, Golden/Death cross,
    price-vs-200MA regime, rolling 52-week range & breakout position)
  - Momentum & Volatility (RSI-14, MACD + signal + histogram, ATR-14 & ATR%,
    20-bar Bollinger Band width / volatility squeeze)
  - Volume & Flow (Force Index from mercatus/setups, volume trend vs. 20d avg)
  - Classical Price Structure & Levels (swing highs/lows, nearest support/resistance
    zones, unfilled price gaps)

Supports both Energy Coverage/Queue tickers (data/stocks.json) and Tradify247
(data/lists/tradify247.json) while keeping tradify247.json read-only.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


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


def ema(vals: list[float], n: int) -> list[float]:
    if not vals:
        return []
    k = 2.0 / (n + 1.0)
    out = [vals[0]]
    for v in vals[1:]:
        out.append(v * k + out[-1] * (1.0 - k))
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


def atr14(bars: list[dict]) -> list[float | None]:
    n = len(bars)
    if n == 0:
        return []
    trs = []
    for i, b in enumerate(bars):
        if i == 0:
            trs.append(b["high"] - b["low"])
        else:
            prev_c = bars[i - 1]["close"]
            trs.append(max(b["high"] - b["low"], abs(b["high"] - prev_c), abs(b["low"] - prev_c)))
    return sma(trs, 14)


def analyze_series(ticker: str, key: str, bars: list[dict], universe: str = "Desk", name: str = "") -> dict:
    last = bars[-1]
    px = last["close"]
    closes = [b["close"] for b in bars]
    highs = [b["high"] for b in bars]
    lows = [b["low"] for b in bars]
    vols = [b["volume"] for b in bars]
    dates = [b["date"] for b in bars]

    ma20 = sma(closes, 20)[-1]
    ma50_list = sma(closes, 50)
    ma100_list = sma(closes, 100)
    ma200_list = sma(closes, 200)
    ma50 = ma50_list[-1]
    ma100 = ma100_list[-1]
    ma200 = ma200_list[-1]

    ema21 = ema(closes, 21)[-1]
    macd_line = [a - b for a, b in zip(ema(closes, 12), ema(closes, 26))]
    signal_line = ema(macd_line, 9)
    macd_val = macd_line[-1]
    sig_val = signal_line[-1]
    hist_val = macd_val - sig_val

    rsi_val = rsi14(closes)[-1]
    atr_val = atr14(bars)[-1]
    atr_pct = (atr_val / px * 100.0) if (atr_val is not None and px > 0) else None

    # 20-bar Bollinger Band width percentile over last 250 bars
    bb_widths: list[float] = []
    for i in range(19, len(closes)):
        win = closes[i - 19:i + 1]
        m = sum(win) / 20.0
        if m > 0:
            sd = math.sqrt(sum((x - m) ** 2 for x in win) / 20.0)
            bb_widths.append((4.0 * sd) / m)
    bb_tail = bb_widths[-250:] if len(bb_widths) > 250 else bb_widths
    cur_bbw = bb_tail[-1] if bb_tail else None
    bbw_pctl = (
        round(sum(1 for w in bb_tail if w < cur_bbw) / len(bb_tail) * 100.0, 1)
        if (cur_bbw is not None and bb_tail)
        else None
    )

    # 52-week (~252 trading sessions) range & position
    win_252 = bars[-252:] if len(bars) >= 252 else bars
    hi_52w = max(b["high"] for b in win_252)
    lo_52w = min(b["low"] for b in win_252)
    range_pos_52w = (
        round((px - lo_52w) / (hi_52w - lo_52w) * 100.0, 1)
        if hi_52w > lo_52w
        else 50.0
    )

    # Recent swing highs & lows (3-bar local extrema over last 90 bars)
    sub_start = max(1, len(bars) - 90)
    swing_highs, swing_lows = [], []
    for i in range(sub_start, len(bars) - 1):
        if highs[i] >= highs[i - 1] and highs[i] >= highs[i + 1]:
            swing_highs.append({"date": dates[i], "price": round(highs[i], 4)})
        if lows[i] <= lows[i - 1] and lows[i] <= lows[i + 1]:
            swing_lows.append({"date": dates[i], "price": round(lows[i], 4)})

    resistances = sorted([s["price"] for s in swing_highs if s["price"] > px])[:3]
    supports = sorted([s["price"] for s in swing_lows if s["price"] < px], reverse=True)[:3]

    # Volume vs 20-day average
    vol_20_avg = (sum(vols[-21:-1]) / max(1, len(vols[-21:-1]))) if len(vols) > 1 else 0.0
    vol_ratio = round(vols[-1] / vol_20_avg, 2) if vol_20_avg > 0 else None

    # Trend / Momentum summary flags
    trend_bias = "neutral"
    if ma200 is not None and px > ma200 and (ma50 is None or px >= ma50):
        trend_bias = "bullish"
    elif ma200 is not None and px < ma200 and (ma50 is None or px <= ma50):
        trend_bias = "bearish"

    ma_cross = None
    for i in range(max(1, len(bars) - 120), len(bars)):
        if ma50_list[i] is not None and ma200_list[i] is not None and ma50_list[i - 1] is not None and ma200_list[i - 1] is not None:
            prev_diff = ma50_list[i - 1] - ma200_list[i - 1]
            cur_diff = ma50_list[i] - ma200_list[i]
            if prev_diff <= 0 < cur_diff:
                ma_cross = {"type": "golden_cross", "date": dates[i]}
            elif prev_diff >= 0 > cur_diff:
                ma_cross = {"type": "death_cross", "date": dates[i]}

    return {
        "ticker": ticker,
        "series_key": key,
        "name": name or ticker,
        "universe": universe,
        "asof": last["date"],
        "bars_count": len(bars),
        "close": round(px, 4),
        "trend": {
            "bias": trend_bias,
            "above_sma20": (px > ma20) if ma20 is not None else None,
            "above_sma50": (px > ma50) if ma50 is not None else None,
            "above_sma100": (px > ma100) if ma100 is not None else None,
            "above_sma200": (px > ma200) if ma200 is not None else None,
            "sma20": round(ma20, 4) if ma20 is not None else None,
            "sma50": round(ma50, 4) if ma50 is not None else None,
            "sma100": round(ma100, 4) if ma100 is not None else None,
            "sma200": round(ma200, 4) if ma200 is not None else None,
            "ema21": round(ema21, 4) if ema21 is not None else None,
            "dist_sma200_pct": round((px / ma200 - 1.0) * 100.0, 2) if (ma200 and ma200 > 0) else None,
            "recent_cross": ma_cross,
        },
        "momentum": {
            "rsi14": round(rsi_val, 2) if rsi_val is not None else None,
            "rsi_state": (
                "overbought" if (rsi_val is not None and rsi_val >= 70)
                else "oversold" if (rsi_val is not None and rsi_val <= 30)
                else "neutral"
            ),
            "macd": round(macd_val, 4),
            "macd_signal": round(sig_val, 4),
            "macd_hist": round(hist_val, 4),
            "macd_bullish": macd_val > sig_val,
        },
        "volatility_and_range": {
            "atr14": round(atr_val, 4) if atr_val is not None else None,
            "atr14_pct": round(atr_pct, 2) if atr_pct is not None else None,
            "bbw20": round(cur_bbw, 4) if cur_bbw is not None else None,
            "bbw20_pctl_1y": bbw_pctl,
            "squeeze_1y": bool(bbw_pctl is not None and bbw_pctl < 10.0),
            "hi_52w": round(hi_52w, 4),
            "lo_52w": round(lo_52w, 4),
            "range_pos_52w_pct": range_pos_52w,
        },
        "volume": {
            "last_volume": int(vols[-1]),
            "sma20_volume": int(round(vol_20_avg)),
            "vol_ratio_20d": vol_ratio,
        },
        "levels": {
            "nearest_supports": supports,
            "nearest_resistances": resistances,
            "recent_swing_lows": swing_lows[-4:],
            "recent_swing_highs": swing_highs[-4:],
        },
    }


def collect_universe(stocks_path: str, tradify_path: str, coverage_path: str) -> list[tuple[str, str, str, str]]:
    """Returns [(ticker, series_key, universe, name), ...]. Never modifies tradify247.json."""
    entries: dict[str, tuple[str, str, str]] = {}

    if os.path.exists(coverage_path):
        try:
            cov = json.load(open(coverage_path, encoding="utf-8"))
            if isinstance(cov, list):
                for row in cov:
                    if not isinstance(row, dict) or row.get("action") == "Retire":
                        continue
                    tk = str(row.get("ticker", "")).strip().upper()
                    if tk:
                        key = f"S_{tk.replace(':', '_')}"
                        entries[tk] = (key, "Coverage", row.get("name") or tk)
        except Exception:
            pass

    if os.path.exists(stocks_path):
        try:
            st = json.load(open(stocks_path, encoding="utf-8"))
            for row in (st.get("stocks") or []):
                if not isinstance(row, dict):
                    continue
                tk = str(row.get("ticker", "")).strip().upper()
                if tk:
                    key = f"S_{tk.replace(':', '_')}"
                    grp = row.get("group") or "Coverage"
                    prev = entries.get(tk)
                    entries[tk] = (key, prev[1] if prev else grp, row.get("name") or (prev[2] if prev else tk))
        except Exception:
            pass

    if os.path.exists(tradify_path):
        try:
            tf = json.load(open(tradify_path, encoding="utf-8"))
            raw_list = tf.get("tickers") if isinstance(tf, dict) else tf
            if isinstance(raw_list, list):
                for item in raw_list:
                    tk = (item.get("ticker") if isinstance(item, dict) else str(item)).strip().upper()
                    if not tk:
                        continue
                    key = tk if tk in ("WTI", "BRENT", "GOLD", "SILVER", "PALLADIUM", "SPX", "DJI", "RUT") else f"S_{tk.replace(':', '_')}"
                    if tk not in entries:
                        entries[tk] = (key, "Tradify247", item.get("name", tk) if isinstance(item, dict) else tk)
        except Exception:
            pass

    return [(tk, v[0], v[1], v[2]) for tk, v in sorted(entries.items())]


def main():
    p = argparse.ArgumentParser(description="Compute standard Seeking Alpha & broad-market technical indicators.")
    p.add_argument("--bars-dir", default="data/bars")
    p.add_argument("--stocks", default="data/stocks.json")
    p.add_argument("--coverage", default="data/coverage/coverage.json")
    p.add_argument("--tradify", default="data/lists/tradify247.json")
    p.add_argument("--out", default="data/ta/basic_ta.json")
    args = p.parse_args()

    universe = collect_universe(args.stocks, args.tradify, args.coverage)
    results = {}
    missing_bars = []

    for tk, key, grp, nm in universe:
        csv_path = os.path.join(args.bars_dir, f"{key}.csv")
        if not os.path.exists(csv_path):
            missing_bars.append(tk)
            continue
        bars = load_bars(csv_path)
        if len(bars) < 20:
            missing_bars.append(tk)
            continue
        results[tk] = analyze_series(tk, key, bars, universe=grp, name=nm)

    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "date": today,
        "indicators": [
            "SMA-20/50/100/200",
            "EMA-21",
            "Golden/Death Cross",
            "RSI-14",
            "MACD (12,26,9)",
            "ATR-14 & ATR%",
            "Bollinger Band Width (20, 2) & 1Y Squeeze",
            "52-Week High/Low Range Position",
            "Swing Highs/Lows & Nearest Support/Resistance",
            "Volume vs 20-Day Average",
        ],
        "count": len(results),
        "missing_bars": missing_bars,
        "series": results,
    }

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"Computed basic TA for {len(results)} symbols ({len(missing_bars)} missing bars) -> {args.out}")


if __name__ == "__main__":
    main()
