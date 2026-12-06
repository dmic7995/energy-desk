#!/usr/bin/env python3
"""Inline SVG chart generators styled in the Mensura, Numerus, Pondus aesthetic.

All charts use CSS custom properties (--paper, --surface, --ink, --soft, --hair,
--red, --azure, --gold, --up, --down) so they automatically adapt between
Mensura cream daylight and Marian Nocturne dark mode and print cleanly on Letter.

Chart suite mirrors Daniel's Seeking Alpha articles:
  1. Nominal Daily Price + Ichimoku Cloud (9,26,52,26) + 50/200-DMA + RSI(14) + MACD(12,26,9)
  2. Single-Axis Indexed Divergence Overlay (rebased to 100 — never dual y-axes)
  3. Hard-Asset / Peer-Pair Ratio Charts (with median + floor/trigger bands)
  4. Sankey Revenue-to-Net-Income Flow Diagram ("Where Every Dollar Went")
  5. Grouped Nominal vs. Real (PPI-Deflated) Quarterly Revenue Bars
  6. Horizontal Comparison Bars (Peers / Annual Cash Flows)
"""
from __future__ import annotations

import html
import math
import statistics
from typing import Any, Callable, Dict, List, Optional, Tuple


def esc(s: Any) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def _sma(vals: List[float], n: int) -> List[Optional[float]]:
    out: List[Optional[float]] = []
    acc = 0.0
    for i, v in enumerate(vals):
        acc += v
        if i >= n:
            acc -= vals[i - n]
        out.append(acc / n if i >= n - 1 else None)
    return out


def _ema(vals: List[float], n: int) -> List[Optional[float]]:
    if len(vals) < n:
        return [None] * len(vals)
    k = 2.0 / (n + 1.0)
    out: List[Optional[float]] = [None] * (n - 1)
    e = sum(vals[:n]) / n
    out.append(e)
    for v in vals[n:]:
        e = v * k + e * (1.0 - k)
        out.append(e)
    return out


def _rsi(closes: List[float], n: int = 14) -> List[Optional[float]]:
    if len(closes) <= n:
        return [None] * len(closes)
    out: List[Optional[float]] = [None] * n
    gains, losses = 0.0, 0.0
    for i in range(1, n + 1):
        d = closes[i] - closes[i - 1]
        if d >= 0:
            gains += d
        else:
            losses -= d
    ag, al = gains / n, losses / n
    out.append(100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al))
    for i in range(n + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        g = d if d > 0 else 0.0
        l = -d if d < 0 else 0.0
        ag = (ag * (n - 1) + g) / n
        al = (al * (n - 1) + l) / n
        out.append(100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al))
    return out


def _ichimoku(bars: List[Dict[str, Any]]) -> Dict[str, List[Optional[float]]]:
    """Compute standard Ichimoku (9, 26, 52, 26) aligned to bar index."""
    n = len(bars)
    hi = [b["high"] for b in bars]
    lo = [b["low"] for b in bars]

    def mid(idx: int, period: int) -> Optional[float]:
        if idx < period - 1:
            return None
        return 0.5 * (max(hi[idx - period + 1 : idx + 1]) + min(lo[idx - period + 1 : idx + 1]))

    tenkan = [mid(i, 9) for i in range(n)]
    kijun = [mid(i, 26) for i in range(n)]
    span_a: List[Optional[float]] = [None] * n
    span_b: List[Optional[float]] = [None] * n
    for i in range(n):
        src = i - 26
        if src >= 0:
            if tenkan[src] is not None and kijun[src] is not None:
                span_a[i] = 0.5 * (tenkan[src] + kijun[src])
            span_b[i] = mid(src, 52)
    return {"tenkan": tenkan, "kijun": kijun, "span_a": span_a, "span_b": span_b}


def compute_technical_snapshot(bars: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Return latest Ichimoku cloud posture, RSI(14) + RSI MA(14), MACD(12,26,9), 50/200-DMA."""
    if len(bars) < 35:
        return {}
    closes = [b["close"] for b in bars]
    sma50 = _sma(closes, 50)
    sma200 = _sma(closes, 200)
    rsi14 = _rsi(closes, 14)
    valid_rsi = [v for v in rsi14 if v is not None]
    rsi_ma14 = sum(valid_rsi[-14:]) / len(valid_rsi[-14:]) if len(valid_rsi) >= 5 else None
    ema12 = _ema(closes, 12)
    ema26 = _ema(closes, 26)
    macd_line = [(a - b) if (a is not None and b is not None) else None for a, b in zip(ema12, ema26)]
    macd_valid = [v for v in macd_line if v is not None]
    sig_valid = _ema(macd_valid, 9) if len(macd_valid) >= 9 else []
    macd_val = macd_valid[-1] if macd_valid else None
    macd_sig = sig_valid[-1] if sig_valid else None
    macd_hist = (macd_val - macd_sig) if (macd_val is not None and macd_sig is not None) else None
    ichi = _ichimoku(bars)
    sa = ichi["span_a"][-1]
    sb = ichi["span_b"][-1]
    px = closes[-1]
    cloud_posture = None
    if sa is not None and sb is not None:
        top, bot = max(sa, sb), min(sa, sb)
        if px > top:
            cloud_posture = "Above Kumo (bullish)"
        elif px < bot:
            cloud_posture = "Below Kumo (bearish)"
        else:
            cloud_posture = "Inside Kumo (equilibrium / transition)"
    return {
        "close": px,
        "sma50": sma50[-1],
        "sma200": sma200[-1],
        "rsi14": rsi14[-1],
        "rsi_ma14": rsi_ma14,
        "macd": macd_val,
        "macd_signal": macd_sig,
        "macd_hist": macd_hist,
        "tenkan": ichi["tenkan"][-1],
        "kijun": ichi["kijun"][-1],
        "span_a": sa,
        "span_b": sb,
        "cloud_posture": cloud_posture,
    }


def _render_pattern_overlays(
    sl_bars: List[Dict[str, Any]],
    fx: Callable[[int], float],
    fy: Callable[[float], float],
    x_left: float,
    x_right: float,
    y_top: float,
    y_bot: float,
    pat_result: Optional[Dict[str, Any]],
    tp_result: Optional[Dict[str, Any]],
    fmt_val: Callable[[float], str],
    right_pills: List[Tuple[float, str, str]],
) -> Tuple[str, List[str]]:
    """Draw the most probable detected chart patterns DIRECTLY on top of the candlestick chart,
    modeled on Daniel Michael's TradingView annotations in the Articles folder:
      - Bold gold/amber converging Triangle & Wedge rails with pivot dots & apex shading
      - Channel / Range upper & lower rails with soft translucent envelope
      - Smooth golden parabolic Double-Bottom / Double-Top arcs + dashed neckline + bar-count pill
      - Tri-Peak Base/Top 3-pivot curve (B1-B2-B3 / P1-P2-P3) + dashed neckline + measured target rail
      - Right-axis TradingView-style price tag pills (collected into right_pills for collision-free stacking)."""
    if not sl_bars or (not pat_result and not tp_result):
        return "", []
    n = len(sl_bars)
    sl_dates = [str(b["date"])[:10] for b in sl_bars]

    def date_to_idx(dt_str: str) -> Optional[int]:
        if not dt_str:
            return None
        d = str(dt_str)[:10]
        if d < sl_dates[0] or d > sl_dates[-1]:
            # Snap if within 10 calendar days of start/end
            if d < sl_dates[0]:
                return 0
            return n - 1
        lo, hi = 0, n - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if sl_dates[mid] < d:
                lo = mid + 1
            else:
                hi = mid
        return lo

    def clamp_y(y: float) -> float:
        return max(y_top + 2.0, min(y_bot - 2.0, y))

    elems: List[str] = []
    legend_tags: List[str] = []

    # 1. Classical Patterns from pattern_charts.detect_patterns()
    if isinstance(pat_result, dict) and pat_result.get("bars"):
        p_bars = pat_result["bars"]
        p_n = len(p_bars)
        for p in (pat_result.get("patterns") or []):
            pid = p.get("id")
            pname = str(p.get("pattern") or "")
            if pid in ("reg-channel", "reg-envelope") and p.get("upper") and p.get("lower"):
                # Align upper/lower arrays by date onto visible sl_bars
                up_pts, lo_pts = [], []
                for k_i, pb in enumerate(p_bars):
                    d_k = str(pb["date"])[:10]
                    if d_k < sl_dates[0] or d_k > sl_dates[-1]:
                        continue
                    ix = date_to_idx(d_k)
                    if ix is not None and k_i < len(p["upper"]) and k_i < len(p["lower"]):
                        uv, lv = p["upper"][k_i], p["lower"][k_i]
                        if uv is not None and lv is not None and uv > 0 and lv > 0:
                            up_pts.append((fx(ix), clamp_y(fy(uv))))
                            lo_pts.append((fx(ix), clamp_y(fy(lv))))
                if len(up_pts) >= 4:
                    col = "var(--up)" if "Ascending" in pname else ("var(--down)" if "Descending" in pname else "var(--azure)")
                    poly_pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in up_pts) + " " + " ".join(f"{x:.1f},{y:.1f}" for x, y in reversed(lo_pts))
                    elems.append(f'<polygon points="{poly_pts}" fill="{col}" fill-opacity="0.065" stroke="none"/>')
                    elems.append(f'<polyline fill="none" stroke="{col}" stroke-width="1.25" stroke-dasharray="5 3" opacity="0.78" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in up_pts)}"/>')
                    elems.append(f'<polyline fill="none" stroke="{col}" stroke-width="1.25" stroke-dasharray="5 3" opacity="0.78" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in lo_pts)}"/>')
                    lx, ly = up_pts[0]
                    elems.append(f'<text x="{lx + 4:.1f}" y="{max(y_top + 11, ly - 4):.1f}" font-size="8.6" font-weight="600" fill="{col}">{esc(pname)}</text>')
                    legend_tags.append(pname)

            elif pid == "triangle-wedge" and p.get("upper_line") and p.get("lower_line"):
                ul, ll = p["upper_line"], p["lower_line"]
                u_i1 = date_to_idx(p_bars[max(0, min(p_n - 1, int(ul["x1"])))]["date"])
                u_i2 = date_to_idx(p_bars[max(0, min(p_n - 1, int(ul["x2"])))]["date"])
                l_i1 = date_to_idx(p_bars[max(0, min(p_n - 1, int(ll["x1"])))]["date"])
                l_i2 = date_to_idx(p_bars[max(0, min(p_n - 1, int(ll["x2"])))]["date"])
                if None not in (u_i1, u_i2, l_i1, l_i2) and ul["y1"] > 0 and ul["y2"] > 0 and ll["y1"] > 0 and ll["y2"] > 0:
                    ux1, uy1, ux2, uy2 = fx(u_i1), clamp_y(fy(ul["y1"])), fx(u_i2), clamp_y(fy(ul["y2"]))
                    lx1, ly1, lx2, ly2 = fx(l_i1), clamp_y(fy(ll["y1"])), fx(l_i2), clamp_y(fy(ll["y2"]))
                    # Translucent gold wedge fill + crisp gold TradingView-style rails
                    elems.append(f'<polygon points="{ux1:.1f},{uy1:.1f} {ux2:.1f},{uy2:.1f} {lx2:.1f},{ly2:.1f} {lx1:.1f},{ly1:.1f}" fill="var(--gold)" fill-opacity="0.09" stroke="none"/>')
                    elems.append(f'<line x1="{ux1:.1f}" y1="{uy1:.1f}" x2="{ux2:.1f}" y2="{uy2:.1f}" stroke="var(--gold)" stroke-width="1.8" opacity="0.95"/>')
                    elems.append(f'<line x1="{lx1:.1f}" y1="{ly1:.1f}" x2="{lx2:.1f}" y2="{ly2:.1f}" stroke="var(--gold)" stroke-width="1.8" opacity="0.95"/>')
                    for px_d, py_d in ((ux1, uy1), (lx1, ly1)):
                        elems.append(f'<circle cx="{px_d:.1f}" cy="{py_d:.1f}" r="3.2" fill="var(--gold)" stroke="var(--surface)" stroke-width="1"/>')
                    # Clean inline pattern pill near apex/midpoint
                    mid_x = max(x_left + 48, min(x_right - 56, 0.5 * (ux1 + ux2)))
                    mid_y = max(y_top + 13, min(y_bot - 8, min(uy1, uy2) - 6))
                    tag_w = max(64, len(pname) * 5.2 + 12)
                    elems.append(
                        f'<rect x="{mid_x - tag_w * 0.5:.1f}" y="{mid_y - 10.5:.1f}" width="{tag_w:.1f}" height="13.5" rx="2.5" fill="var(--gold)" fill-opacity="0.92"/>'
                        f'<text x="{mid_x:.1f}" y="{mid_y - 1.0:.1f}" text-anchor="middle" font-size="8.4" font-weight="600" fill="#1A1308">{esc(pname)}</text>'
                    )
                    legend_tags.append(pname)

            elif pid in ("double-bottom", "double-top") and p.get("p1") and p.get("p2") and p.get("neckline"):
                is_bot = pid == "double-bottom"
                p1, p2 = p["p1"], p["p2"]
                i1, i2 = date_to_idx(p1.get("date", "")), date_to_idx(p2.get("date", ""))
                neck = float(p["neckline"])
                if i1 is not None and i2 is not None and neck > 0 and p1["price"] > 0 and p2["price"] > 0:
                    x1, y1 = fx(i1), clamp_y(fy(float(p1["price"])))
                    x2, y2 = fx(i2), clamp_y(fy(float(p2["price"])))
                    yn = clamp_y(fy(neck))
                    col = "var(--up)" if is_bot else "var(--down)"
                    # Smooth golden parabolic cup/arch arc like Daniel's LNG & PSX TradingView charts!
                    xm = 0.5 * (x1 + x2)
                    ctrl_y = clamp_y(max(y1, y2) + 18.0) if is_bot else clamp_y(min(y1, y2) - 18.0)
                    elems.append(f'<path d="M {x1:.1f} {y1:.1f} Q {xm:.1f} {ctrl_y:.1f} {x2:.1f} {y2:.1f}" fill="none" stroke="var(--gold)" stroke-width="2.0" opacity="0.95"/>')
                    # Dashed neckline extending from first pivot to right axis
                    elems.append(f'<line x1="{x1:.1f}" y1="{yn:.1f}" x2="{x_right:.1f}" y2="{yn:.1f}" stroke="{col}" stroke-width="1.35" stroke-dasharray="5 3" opacity="0.9"/>')
                    for px_d, py_d, t_lbl in ((x1, y1, "L1" if is_bot else "H1"), (x2, y2, "L2" if is_bot else "H2")):
                        elems.append(f'<circle cx="{px_d:.1f}" cy="{py_d:.1f}" r="3.6" fill="{col}" stroke="var(--surface)" stroke-width="1.1"/>')
                        elems.append(f'<text x="{px_d:.1f}" y="{py_d + (12 if is_bot else -7):.1f}" text-anchor="middle" font-size="8.2" font-weight="600" fill="{col}">{t_lbl}</text>')
                    # Bar-span callout pill (just like TradingView's "23 bars" blue box!)
                    span_b = abs(int(p2.get("idx", i2)) - int(p1.get("idx", i1)))
                    if span_b >= 4:
                        pill_txt = f"{pname} ({span_b} bars)"
                        pw_b = max(72, len(pill_txt) * 4.9 + 10)
                        py_b = clamp_y(yn - 14) if is_bot else clamp_y(yn + 14)
                        elems.append(
                            f'<rect x="{xm - pw_b * 0.5:.1f}" y="{py_b - 9:.1f}" width="{pw_b:.1f}" height="13" rx="2.5" fill="var(--azure)" fill-opacity="0.9"/>'
                            f'<text x="{xm:.1f}" y="{py_b + 0.5:.1f}" text-anchor="middle" font-size="8.1" font-weight="600" fill="#FFFFFF">{esc(pill_txt)}</text>'
                        )
                    right_pills.append((yn, f"Neck {fmt_val(neck)}", col))
                    # Measured target rail
                    depth = abs(neck - min(p1["price"], p2["price"])) if is_bot else abs(max(p1["price"], p2["price"]) - neck)
                    tgt = (neck + depth) if is_bot else max(1e-6, neck - depth)
                    yt = clamp_y(fy(tgt))
                    elems.append(f'<line x1="{x2:.1f}" y1="{yt:.1f}" x2="{x_right:.1f}" y2="{yt:.1f}" stroke="{col}" stroke-width="1.1" stroke-dasharray="2 3" opacity="0.8"/>')
                    right_pills.append((yt, f"Tgt {fmt_val(tgt)}", col))
                    legend_tags.append(pname)

    # 2. Tri-Peak Base / Top (highest-conviction 3-pivot fractal structure)
    if isinstance(tp_result, dict):
        for kind_k, is_bot in (("latest_bottom", True), ("latest_top", False)):
            tp = tp_result.get(kind_k)
            if not isinstance(tp, dict):
                continue
            pts_raw = tp.get("troughs" if is_bot else "peaks") or []
            if len(pts_raw) < 3:
                continue
            coords = []
            for pt in pts_raw:
                ix = date_to_idx(pt.get("date", ""))
                pv = float(pt.get("price") or 0)
                if ix is not None and pv > 0:
                    coords.append((fx(ix), clamp_y(fy(pv)), pv))
            if len(coords) < 3:
                continue
            col = "var(--up)" if is_bot else "var(--down)"
            # Draw smooth golden 3-pivot connector + crisp numbered dots (B1/B2/B3 or P1/P2/P3)
            c_str = " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in coords)
            elems.append(f'<polyline fill="none" stroke="{col}" stroke-width="1.75" stroke-dasharray="3 2" opacity="0.92" points="{c_str}"/>')
            for idx_p, (x, y, _pv) in enumerate(coords, 1):
                lbl_p = f"B{idx_p}" if is_bot else f"P{idx_p}"
                elems.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" fill="{col}" stroke="var(--surface)" stroke-width="1.1"/>')
                elems.append(f'<text x="{x:.1f}" y="{y + (12 if is_bot else -7):.1f}" text-anchor="middle" font-size="8.1" font-weight="600" fill="{col}">{lbl_p}</text>')
            neck = tp.get("neckline")
            tgt = tp.get("measured_upside_target" if is_bot else "measured_downside_target")
            if neck and neck > 0:
                yn = clamp_y(fy(float(neck)))
                elems.append(f'<line x1="{coords[0][0]:.1f}" y1="{yn:.1f}" x2="{x_right:.1f}" y2="{yn:.1f}" stroke="{col}" stroke-width="1.25" stroke-dasharray="5 3" opacity="0.85"/>')
                right_pills.append((yn, f"Neck {fmt_val(float(neck))}", col))
            if tgt and tgt > 0:
                yt = clamp_y(fy(float(tgt)))
                elems.append(f'<line x1="{coords[-1][0]:.1f}" y1="{yt:.1f}" x2="{x_right:.1f}" y2="{yt:.1f}" stroke="{col}" stroke-width="1.15" stroke-dasharray="2 3" opacity="0.82"/>')
                right_pills.append((yt, f"Tgt {fmt_val(float(tgt))}", col))
            legend_tags.append(f"Tri-Peak {'Base' if is_bot else 'Top'}")
            break  # Plot single clearest Tri-Peak structure to keep chart uncluttered!

    return "\n  ".join(elems), legend_tags


def _render_right_axis_pills(
    pills: List[Tuple[float, str, str]],
    x_right: float,
    y_top: float,
    y_bot: float,
    pill_w: float = 68.0,
) -> str:
    """Render collision-free TradingView-style colored price/ratio pills along the right axis gutter."""
    if not pills:
        return ""
    # Deduplicate near-identical labels and sort top-to-bottom
    cleaned = sorted(pills, key=lambda t: t[0])[:5]
    placed: List[Tuple[float, str, str]] = []
    min_gap = 15.0
    for y, txt, col in cleaned:
        yy = max(y_top + 7.5, min(y_bot - 7.5, y))
        if placed and yy - placed[-1][0] < min_gap:
            yy = min(y_bot - 7.5, placed[-1][0] + min_gap)
        placed.append((yy, txt, col))
    out: List[str] = []
    for yy, txt, col in placed:
        short = txt if len(txt) <= 13 else txt[:12] + "…"
        out.append(
            f'<rect x="{x_right + 3:.1f}" y="{yy - 6.8:.1f}" width="{pill_w:.1f}" height="13.6" rx="2" fill="{col}"/>'
            f'<text x="{x_right + 3 + pill_w * 0.5:.1f}" y="{yy + 3.0:.1f}" text-anchor="middle" font-size="7.8" font-weight="600" fill="#FFFFFF">{esc(short)}</text>'
        )
    return "\n  ".join(out)


def svg_ichimoku_price_rsi_macd(
    tk: str,
    bars: List[Dict[str, Any]],
    levels: Optional[List[Tuple[str, float]]] = None,
    window: int = 252,
    pattern_pack: Optional[Dict[str, Any]] = None,
) -> str:
    """Three-panel technical chart: Price+Ichimoku+50/200-DMA+Detected Patterns | RSI(14)+MA(14) | MACD(12,26,9)."""
    if len(bars) < 35:
        return ""
    closes = [b["close"] for b in bars]
    sma50_all = _sma(closes, 50)
    sma200_all = _sma(closes, 200)
    rsi_all = _rsi(closes, 14)
    rsi_clean = [v if v is not None else 50.0 for v in rsi_all]
    rsi_ma_all = _sma(rsi_clean, 14)
    ema12 = _ema(closes, 12)
    ema26 = _ema(closes, 26)
    macd_all = [(a - b) if (a is not None and b is not None) else None for a, b in zip(ema12, ema26)]
    # Signal line aligned to bars
    sig_all: List[Optional[float]] = [None] * len(bars)
    m_idx = [i for i, v in enumerate(macd_all) if v is not None]
    m_vals = [macd_all[i] for i in m_idx]
    s_vals = _ema(m_vals, 9)
    for idx_pos, sv in zip(m_idx, s_vals):
        sig_all[idx_pos] = sv
    ichi = _ichimoku(bars)

    start = max(0, len(bars) - min(window, 115))
    sl_bars = bars[start:]
    n = len(sl_bars)
    sl_close = closes[start:]
    sl_s50 = sma50_all[start:]
    sl_s200 = sma200_all[start:]
    sl_sa = ichi["span_a"][start:]
    sl_sb = ichi["span_b"][start:]
    sl_tenk = ichi["tenkan"][start:]
    sl_kij = ichi["kijun"][start:]
    sl_rsi = rsi_all[start:]
    sl_rsi_ma = rsi_ma_all[start:]
    sl_macd = macd_all[start:]
    sl_sig = sig_all[start:]

    W = 860
    PL, PR = 62, 78
    pw = W - PL - PR
    # Vertical bands: Header (0..40), Price (42..268), RSI (284..348), MACD (364..424), Footer (424..448)
    P_TOP, P_BOT = 42, 268
    R_TOP, R_BOT = 284, 348
    M_TOP, M_BOT = 364, 424
    H = 448

    def fx(i: int) -> float:
        return PL + (i / max(1, n - 1)) * pw

    # Price scale (include key pattern necklines/targets if within reasonable band of visible price range)
    p_vals = [b["high"] for b in sl_bars] + [b["low"] for b in sl_bars]
    raw_lo, raw_hi = min(p_vals), max(p_vals)
    for arr in (sl_s50, sl_s200, sl_sa, sl_sb):
        p_vals.extend(v for v in arr if v is not None and raw_lo * 0.72 <= v <= raw_hi * 1.35)
    if levels:
        p_vals.extend(v for _, v in levels if v is not None and raw_lo * 0.75 <= v <= raw_hi * 1.30)
    p_lo, p_hi = min(p_vals), max(p_vals)
    pad = (p_hi - p_lo) * 0.10 or 1.0
    p_lo, p_hi = p_lo - pad, p_hi + pad

    def fy_p(v: float) -> float:
        return P_TOP + (1.0 - (v - p_lo) / (p_hi - p_lo)) * (P_BOT - P_TOP)

    def poly(arr: List[Optional[float]], y_fn: Callable[[float], float]) -> str:
        pts = [f"{fx(i):.1f},{y_fn(v):.1f}" for i, v in enumerate(arr) if v is not None]
        return " ".join(pts)

    # Ichimoku Cloud polygon segments (green when Span A >= Span B, crimson when Span A < Span B)
    cloud_elems: List[str] = []
    i = 0
    while i < n - 1:
        if sl_sa[i] is None or sl_sb[i] is None or sl_sa[i + 1] is None or sl_sb[i + 1] is None:
            i += 1
            continue
        bull = sl_sa[i] >= sl_sb[i]
        j = i + 1
        while j < n and sl_sa[j] is not None and sl_sb[j] is not None and ((sl_sa[j] >= sl_sb[j]) == bull):
            j += 1
        seg_top = [f"{fx(k):.1f},{fy_p(sl_sa[k]):.1f}" for k in range(i, j)]
        seg_bot = [f"{fx(k):.1f},{fy_p(sl_sb[k]):.1f}" for k in range(j - 1, i - 1, -1)]
        fill = "var(--up)" if bull else "var(--down)"
        cloud_elems.append(f'<polygon points="{" ".join(seg_top + seg_bot)}" fill="{fill}" fill-opacity="0.11" stroke="none"/>')
        i = j

    # Grid lines for price
    grid_p = []
    for k in range(5):
        v = p_lo + (p_hi - p_lo) * k / 4.0
        y = fy_p(v)
        grid_p.append(
            f'<line x1="{PL}" y1="{y:.1f}" x2="{W - PR}" y2="{y:.1f}" stroke="var(--hair)" stroke-width="0.6" stroke-dasharray="2 3"/>'
            f'<text x="{PL - 6}" y="{y + 3:.1f}" text-anchor="end" font-size="8.8" fill="var(--soft)">${v:,.2f}</text>'
        )

    # Structural level overlays (max 2 subtle lines so pattern overlays remain crystal clear!)
    lvl_svg = []
    for lbl, lv in (levels or [])[:2]:
        if lv is None or not (p_lo <= lv <= p_hi):
            continue
        y = fy_p(lv)
        lvl_svg.append(
            f'<line x1="{PL}" y1="{y:.1f}" x2="{W - PR}" y2="{y:.1f}" stroke="var(--soft)" stroke-width="0.75" stroke-dasharray="3 3" opacity="0.55"/>'
            f'<text x="{PL + 4}" y="{y - 3:.1f}" text-anchor="start" font-size="8.0" fill="var(--soft)">{esc(lbl)} (${lv:,.2f})</text>'
        )

    # Detected Pattern Overlays drawn directly onto the candlestick chart!
    right_pills: List[Tuple[float, str, str]] = [(fy_p(sl_close[-1]), f"${sl_close[-1]:,.2f}", "var(--azure)")]
    pat_res = (pattern_pack or {}).get("pat_result") if isinstance(pattern_pack, dict) else None
    tp_res = (pattern_pack or {}).get("tp_result") if isinstance(pattern_pack, dict) else None
    pat_overlay_svg, pat_tags = _render_pattern_overlays(
        sl_bars, fx, fy_p, PL, W - PR, P_TOP, P_BOT, pat_res, tp_res,
        lambda v: f"${v:,.2f}", right_pills,
    )
    right_pills_svg = _render_right_axis_pills(right_pills, W - PR, P_TOP, P_BOT, pill_w=70.0)

    # RSI panel (+ Yellow RSI-MA14 matching Daniel's TradingView charts!)
    def fy_r(v: float) -> float:
        return R_TOP + (1.0 - max(0.0, min(100.0, v)) / 100.0) * (R_BOT - R_TOP)

    rsi_pts = poly(sl_rsi, fy_r)
    rsi_ma_pts = poly(sl_rsi_ma, fy_r)
    rsi_last = next((v for v in reversed(sl_rsi) if v is not None), None)
    rsi_ma_last = next((v for v in reversed(sl_rsi_ma) if v is not None), None)

    # MACD panel
    m_all_nums = [v for v in sl_macd if v is not None] + [v for v in sl_sig if v is not None]
    m_abs = max((abs(v) for v in m_all_nums), default=1.0) * 1.15 or 1.0

    def fy_m(v: float) -> float:
        return M_TOP + (1.0 - (v + m_abs) / (2.0 * m_abs)) * (M_BOT - M_TOP)

    m_zero = fy_m(0.0)
    macd_bars = []
    bw = max(1.0, pw / max(1, n) * 0.72)
    for idx_b in range(n):
        mv, sv = sl_macd[idx_b], sl_sig[idx_b]
        if mv is None or sv is None:
            continue
        hv = mv - sv
        x = fx(idx_b) - bw * 0.5
        y1 = fy_m(max(0.0, hv))
        y2 = fy_m(min(0.0, hv))
        col = "var(--up)" if hv >= 0 else "var(--down)"
        macd_bars.append(f'<rect x="{x:.1f}" y="{y1:.1f}" width="{bw:.1f}" height="{max(0.6, y2 - y1):.1f}" fill="{col}" opacity="0.45"/>')

    # OHLC Candlesticks (crisp zoomed-in hollow green up-candles, filled crimson down-candles)
    cw = max(2.4, min(6.2, (pw / max(1, n)) * 0.72))
    candles_svg: List[str] = []
    for idx_c, b in enumerate(sl_bars):
        cx = fx(idx_c)
        yo, yh, yl, yc = fy_p(b["open"]), fy_p(b["high"]), fy_p(b["low"]), fy_p(b["close"])
        up = b["close"] >= b["open"]
        col = "var(--up)" if up else "var(--down)"
        candles_svg.append(f'<line x1="{cx:.1f}" y1="{yh:.1f}" x2="{cx:.1f}" y2="{yl:.1f}" stroke="{col}" stroke-width="0.95" opacity="0.92"/>')
        top_y = min(yo, yc)
        bh = max(1.4, abs(yc - yo))
        fill_c = "var(--surface)" if up else col
        candles_svg.append(f'<rect x="{cx - cw * 0.5:.1f}" y="{top_y:.1f}" width="{cw:.1f}" height="{bh:.1f}" fill="{fill_c}" stroke="{col}" stroke-width="0.9"/>')

    # Date ticks
    ticks = []
    for pos in (0, n // 4, n // 2, (3 * n) // 4, n - 1):
        ticks.append(f'<text x="{fx(pos):.1f}" y="{H - 5}" text-anchor="middle" font-size="9.5" fill="var(--soft)">{esc(sl_bars[pos]["date"][:7])}</text>')

    pat_line = (
        f'\n  <text x="{PL}" y="29" font-size="8.6" fill="var(--soft)">Drawn Patterns: {esc(", ".join(dict.fromkeys(pat_tags)))}</text>'
        if pat_tags else ""
    )
    return f"""<div class="chart-box">
<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(tk)} Ichimoku Candlestick Pattern RSI MACD chart">
  <text x="{PL}" y="16" font-family="IM FELL English SC, serif" font-size="11.6" fill="var(--red)">{esc(tk)} · Daily OHLC Candlesticks, Detected Patterns, Ichimoku Cloud, RSI &amp; MACD</text>
  <text x="{W - PR}" y="16" text-anchor="end" font-size="9.0" font-weight="600" fill="var(--ink)">Close ${sl_close[-1]:,.2f}</text>{pat_line}
  {''.join(grid_p)}
  {''.join(cloud_elems)}
  {''.join(lvl_svg)}
  <polyline fill="none" stroke="var(--gold)" stroke-width="1.05" opacity="0.72" points="{poly(sl_s50, fy_p)}"/>
  <polyline fill="none" stroke="var(--azure)" stroke-width="1.05" stroke-dasharray="3 2" opacity="0.78" points="{poly(sl_s200, fy_p)}"/>
  <polyline fill="none" stroke="var(--soft)" stroke-width="0.6" opacity="0.45" points="{poly(sl_tenk, fy_p)}"/>
  <polyline fill="none" stroke="var(--red)" stroke-width="0.65" opacity="0.4" points="{poly(sl_kij, fy_p)}"/>
  {''.join(candles_svg)}
  {pat_overlay_svg}
  {right_pills_svg}

  <!-- RSI(14) + MA(14) Panel -->
  <line x1="{PL}" y1="{R_TOP}" x2="{W - PR}" y2="{R_TOP}" stroke="var(--hair)" stroke-width="0.7"/>
  <rect x="{PL}" y="{fy_r(70):.1f}" width="{pw}" height="{fy_r(30) - fy_r(70):.1f}" fill="var(--tint)" opacity="0.38"/>
  <line x1="{PL}" y1="{fy_r(70):.1f}" x2="{W - PR}" y2="{fy_r(70):.1f}" stroke="var(--down)" stroke-width="0.5" stroke-dasharray="2 3"/>
  <line x1="{PL}" y1="{fy_r(50):.1f}" x2="{W - PR}" y2="{fy_r(50):.1f}" stroke="var(--hair)" stroke-width="0.6"/>
  <line x1="{PL}" y1="{fy_r(30):.1f}" x2="{W - PR}" y2="{fy_r(30):.1f}" stroke="var(--up)" stroke-width="0.5" stroke-dasharray="2 3"/>
  <text x="{PL - 6}" y="{fy_r(70) + 3:.1f}" text-anchor="end" font-size="8.2" fill="var(--soft)">70</text>
  <text x="{PL - 6}" y="{fy_r(30) + 3:.1f}" text-anchor="end" font-size="8.2" fill="var(--soft)">30</text>
  <text x="{PL + 4}" y="{R_TOP + 10}" font-size="8.4" fill="var(--red)">RSI(14){f": {rsi_last:.1f}" if rsi_last is not None else ""}{f" · MA14: {rsi_ma_last:.1f}" if rsi_ma_last is not None else ""}</text>
  <polyline fill="none" stroke="var(--azure)" stroke-width="1.25" points="{rsi_pts}"/>
  <polyline fill="none" stroke="var(--gold)" stroke-width="1.15" opacity="0.9" points="{rsi_ma_pts}"/>

  <!-- MACD(12,26,9) Panel -->
  <line x1="{PL}" y1="{M_TOP}" x2="{W - PR}" y2="{M_TOP}" stroke="var(--hair)" stroke-width="0.7"/>
  <line x1="{PL}" y1="{m_zero:.1f}" x2="{W - PR}" y2="{m_zero:.1f}" stroke="var(--hair)" stroke-width="0.7"/>
  <text x="{PL + 4}" y="{M_TOP + 10}" font-size="8.4" fill="var(--red)">MACD (12, 26, 9)</text>
  {''.join(macd_bars)}
  <polyline fill="none" stroke="var(--ink)" stroke-width="1.1" points="{poly(sl_macd, fy_m)}"/>
  <polyline fill="none" stroke="var(--red)" stroke-width="0.95" points="{poly(sl_sig, fy_m)}"/>

  <line x1="{PL}" y1="{M_BOT}" x2="{W - PR}" y2="{M_BOT}" stroke="var(--ink)" stroke-width="0.8"/>
  {''.join(ticks)}
</svg>
</div>"""


def _resample_weekly_ohlc(ohlc_bars: List[Dict[str, Any]], max_weeks: int = 120) -> List[Dict[str, Any]]:
    """Resample daily OHLC bars into clean ISO-week OHLC candlesticks for crisp ratio rendering."""
    import datetime as _dt
    buckets: Dict[Tuple[int, int], Dict[str, Any]] = {}
    order: List[Tuple[int, int]] = []
    for b in ohlc_bars:
        try:
            d = _dt.date.fromisoformat(str(b["date"])[:10])
            wk = (d.isocalendar()[0], d.isocalendar()[1])
        except Exception:
            continue
        o, h, l, c = float(b["open"]), float(b["high"]), float(b["low"]), float(b["close"])
        if c <= 0 or l <= 0:
            continue
        if wk not in buckets:
            buckets[wk] = {"date": str(b["date"])[:10], "open": o, "high": max(h, o, c), "low": min(l, o, c), "close": c}
            order.append(wk)
        else:
            cur = buckets[wk]
            cur["high"] = max(cur["high"], h, o, c)
            cur["low"] = min(cur["low"], l, o, c)
            cur["close"] = c
            cur["date"] = str(b["date"])[:10]
    out = [buckets[wk] for wk in order]
    return out[-max_weeks:] if len(out) > max_weeks else out


def svg_ratio_panel(
    title: str,
    pts: List[Tuple[str, float]],
    unit_suffix: str = "",
    floor_val: Optional[float] = None,
    trigger_val: Optional[float] = None,
    log_scale: bool = True,
    ohlc_bars: Optional[List[Dict[str, Any]]] = None,
    pattern_pack: Optional[Dict[str, Any]] = None,
) -> str:
    """Hard-asset, sector, or peer-pair ratio chart rendered as log-scaled Weekly OHLC Candlesticks
    with detected pattern overlays & TradingView-style right-axis pills."""
    candles: List[Dict[str, Any]] = []
    if ohlc_bars and len(ohlc_bars) >= 15:
        candles = _resample_weekly_ohlc(ohlc_bars, max_weeks=92) if len(ohlc_bars) > 105 else [
            b for b in ohlc_bars if b.get("close", 0) > 0 and b.get("low", 0) > 0
        ]
    elif pts and len(pts) >= 15:
        # Synthesize weekly OHLC candlesticks directly from daily ratio closes!
        pseudo = [{"date": d, "open": v, "high": v, "low": v, "close": v} for d, v in pts[-460:] if v and v > 0]
        candles = _resample_weekly_ohlc(pseudo, max_weeks=92) if len(pseudo) > 35 else pseudo

    if len(candles) < 8:
        return ""
    closes = [b["close"] for b in candles]
    highs = [b["high"] for b in candles]
    lows = [b["low"] for b in candles]
    dates = [b["date"] for b in candles]
    med = statistics.median(closes)
    last_v = closes[-1]
    n = len(candles)

    use_log = log_scale and min(lows) > 0
    tr = (lambda x: math.log(x)) if use_log else (lambda x: x)
    all_v = list(highs) + list(lows) + [med]
    if floor_val and floor_val > 0:
        all_v.append(floor_val)
    if trigger_val and trigger_val > 0:
        all_v.append(trigger_val)
    t_lo, t_hi = min(tr(x) for x in all_v), max(tr(x) for x in all_v)
    pad = (t_hi - t_lo) * 0.11 or 0.1
    t_lo, t_hi = t_lo - pad, t_hi + pad

    W, H = 860, 286
    PL, PR, PT, PB = 66, 78, 42, 28
    pw, ph = W - PL - PR, H - PT - PB

    def fx(i: int) -> float:
        return PL + (i / max(1, n - 1)) * pw

    def fy(v: float) -> float:
        return PT + (1.0 - (tr(v) - t_lo) / (t_hi - t_lo)) * ph

    med_y = fy(med)

    grid = []
    for k in range(4):
        tv = t_lo + (t_hi - t_lo) * k / 3.0
        rv = math.exp(tv) if use_log else tv
        y = fy(rv)
        lbl = f"{rv:.4f}" if rv < 1 else f"{rv:.2f}"
        grid.append(
            f'<line x1="{PL}" y1="{y:.1f}" x2="{W - PR}" y2="{y:.1f}" stroke="var(--hair)" stroke-width="0.6" stroke-dasharray="2 3"/>'
            f'<text x="{PL - 6}" y="{y + 3:.1f}" text-anchor="end" font-size="8.6" fill="var(--soft)">{lbl}</text>'
        )

    extra = []
    if floor_val and floor_val > 0:
        fy_f = fy(floor_val)
        extra.append(
            f'<line x1="{PL}" y1="{fy_f:.1f}" x2="{W - PR}" y2="{fy_f:.1f}" stroke="var(--down)" stroke-width="0.9" stroke-dasharray="4 3" opacity="0.72"/>'
            f'<text x="{PL + 4}" y="{fy_f - 3:.1f}" font-size="8.2" fill="var(--down)">1Y Floor {floor_val:.4f}</text>'
        )
    if trigger_val and trigger_val > 0:
        fy_t = fy(trigger_val)
        extra.append(
            f'<line x1="{PL}" y1="{fy_t:.1f}" x2="{W - PR}" y2="{fy_t:.1f}" stroke="var(--up)" stroke-width="0.9" stroke-dasharray="4 3" opacity="0.72"/>'
            f'<text x="{PL + 4}" y="{fy_t + 10:.1f}" font-size="8.2" fill="var(--up)">1Y Breakout {trigger_val:.4f}</text>'
        )

    cw = max(2.8, min(7.4, (pw / max(1, n)) * 0.72))
    candles_svg = []
    for i, b in enumerate(candles):
        cx = fx(i)
        yo, yh, yl, yc = fy(b["open"]), fy(b["high"]), fy(b["low"]), fy(b["close"])
        up = b["close"] >= b["open"]
        col = "var(--up)" if up else "var(--down)"
        candles_svg.append(f'<line x1="{cx:.1f}" y1="{yh:.1f}" x2="{cx:.1f}" y2="{yl:.1f}" stroke="{col}" stroke-width="1.05" opacity="0.92"/>')
        top_y = min(yo, yc)
        bh = max(1.4, abs(yc - yo))
        fill_c = "var(--surface)" if up else col
        candles_svg.append(f'<rect x="{cx - cw * 0.5:.1f}" y="{top_y:.1f}" width="{cw:.1f}" height="{bh:.1f}" fill="{fill_c}" stroke="{col}" stroke-width="0.95"/>')

    # Detected pattern overlays drawn directly on top of the ratio candlesticks!
    fmt_r = lambda v: (f"{v:.4f}" if v < 1 else f"{v:.2f}")
    right_pills: List[Tuple[float, str, str]] = [(fy(last_v), fmt_r(last_v), "var(--azure)")]
    pat_res = (pattern_pack or {}).get("pat_result") if isinstance(pattern_pack, dict) else None
    tp_res = (pattern_pack or {}).get("tp_result") if isinstance(pattern_pack, dict) else None
    pat_overlay_svg, pat_tags = _render_pattern_overlays(
        candles, fx, fy, PL, W - PR, PT, H - PB, pat_res, tp_res, fmt_r, right_pills,
    )
    right_pills_svg = _render_right_axis_pills(right_pills, W - PR, PT, H - PB, pill_w=70.0)

    ticks = [
        f'<text x="{fx(pos):.1f}" y="{H - 7}" text-anchor="middle" font-size="9.5" fill="var(--soft)">{esc(dates[pos][:7])}</text>'
        for pos in (0, n // 3, (2 * n) // 3, n - 1)
    ]
    fmt_last = fmt_r(last_v)
    fmt_med = fmt_r(med)
    scale_tag = "Weekly Candlesticks · log" if use_log else "Weekly Candlesticks · linear"
    pat_line = (
        f'\n  <text x="{PL}" y="29" font-size="8.6" fill="var(--soft)">Drawn Patterns: {esc(", ".join(dict.fromkeys(pat_tags)))}</text>'
        if pat_tags else ""
    )

    return f"""<div class="chart-box">
<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)}">
  <text x="{PL}" y="16" font-family="IM FELL English SC, serif" font-size="11.4" fill="var(--red)">{esc(title)} ({scale_tag})</text>
  <text x="{W - PR}" y="16" text-anchor="end" font-size="8.9" font-weight="600" fill="var(--ink)">Spot {fmt_last}{esc(unit_suffix)} · Med {fmt_med}</text>{pat_line}
  {''.join(grid)}
  <line x1="{PL}" y1="{med_y:.1f}" x2="{W - PR}" y2="{med_y:.1f}" stroke="var(--gold)" stroke-width="0.95" stroke-dasharray="4 3" opacity="0.65"/>
  {''.join(extra)}
  {''.join(candles_svg)}
  {pat_overlay_svg}
  {right_pills_svg}
  <line x1="{PL}" y1="{H - PB}" x2="{W - PR}" y2="{H - PB}" stroke="var(--ink)" stroke-width="0.8"/>
  {''.join(ticks)}
</svg>
</div>"""


def svg_indexed_divergence(
    title: str,
    series_list: List[Tuple[str, str, List[Tuple[str, float]]]],
) -> str:
    """Single-axis indexed comparison (rebased to 100 at common start — NEVER dual y-axes)."""
    if len(series_list) < 2:
        return ""
    # Find common date intersection across all non-empty series
    maps = []
    valid_series = []
    for label, color, pts in series_list:
        m = {d: v for d, v in pts if v is not None and v > 0}
        if len(m) >= 20:
            maps.append(m)
            valid_series.append((label, color, m))
    if len(valid_series) < 2:
        return ""
    common_dates = sorted(set.intersection(*(set(m.keys()) for m in maps)))[-252:]
    if len(common_dates) < 20:
        return ""

    rebased = []
    all_vals = [100.0]
    for label, color, m in valid_series:
        base = m[common_dates[0]]
        vals = [m[d] / base * 100.0 for d in common_dates]
        all_vals.extend(vals)
        rebased.append((label, color, vals))

    lo, hi = min(all_vals), max(all_vals)
    pad = (hi - lo) * 0.09 or 5.0
    lo, hi = lo - pad, hi + pad
    n = len(common_dates)

    W, H = 860, 250
    PL, PR, PT, PB = 56, 20, 32, 28
    pw, ph = W - PL - PR, H - PT - PB

    def fx(i: int) -> float:
        return PL + (i / max(1, n - 1)) * pw

    def fy(v: float) -> float:
        return PT + (1.0 - (v - lo) / (hi - lo)) * ph

    grid = []
    for k in range(5):
        v = lo + (hi - lo) * k / 4.0
        y = fy(v)
        grid.append(
            f'<line x1="{PL}" y1="{y:.1f}" x2="{W - PR}" y2="{y:.1f}" stroke="var(--hair)" stroke-width="0.6" stroke-dasharray="2 3"/>'
            f'<text x="{PL - 6}" y="{y + 3:.1f}" text-anchor="end" font-size="8.3" fill="var(--soft)">{v:.0f}</text>'
        )

    lines_svg = []
    legend_parts = []
    for idx_s, (label, color, vals) in enumerate(rebased):
        sw = "1.95" if idx_s == 0 else "1.35"
        dash = "" if idx_s < 2 else ' stroke-dasharray="4 2"'
        poly = " ".join(f"{fx(i):.1f},{fy(v):.1f}" for i, v in enumerate(vals))
        lines_svg.append(f'<polyline fill="none" stroke="{color}" stroke-width="{sw}"{dash} points="{poly}"/>')
        lines_svg.append(f'<circle cx="{fx(n - 1):.1f}" cy="{fy(vals[-1]):.1f}" r="2.8" fill="{color}"/>')
        chg = vals[-1] - 100.0
        legend_parts.append(f'{esc(label)} {vals[-1]:.1f} ({chg:+.1f}%)')

    ticks = [
        f'<text x="{fx(pos):.1f}" y="{H - 6}" text-anchor="middle" font-size="8.2" fill="var(--soft)">{esc(common_dates[pos][:7])}</text>'
        for pos in (0, n // 3, (2 * n) // 3, n - 1)
    ]

    return f"""<div class="chart-box">
<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)}">
  <text x="{PL}" y="14" font-family="IM FELL English SC, serif" font-size="10.5" fill="var(--red)">{esc(title)} (Base = 100 on {esc(common_dates[0])})</text>
  <text x="{W - PR}" y="14" text-anchor="end" font-size="8.2" fill="var(--soft)">{' · '.join(legend_parts)}</text>
  {''.join(grid)}
  <line x1="{PL}" y1="{fy(100.0):.1f}" x2="{W - PR}" y2="{fy(100.0):.1f}" stroke="var(--ink)" stroke-width="0.8" stroke-dasharray="3 3" opacity="0.6"/>
  {''.join(lines_svg)}
  <line x1="{PL}" y1="{H - PB}" x2="{W - PR}" y2="{H - PB}" stroke="var(--ink)" stroke-width="0.8"/>
  {''.join(ticks)}
</svg>
</div>"""


def svg_revenue_sankey(
    tk: str,
    period_label: str,
    revenue: float,
    branches: List[Tuple[str, float, str]],
    fmt_usd: Callable[[Optional[float]], str],
) -> str:
    """Clean inline SVG Sankey flow diagram: Total Revenue -> Cost components & Net Income.

    `branches` is a list of (label, positive_dollar_magnitude, color_var) that sum
    approximately to revenue (or slightly differ due to non-operating income/loss).
    """
    if not revenue or revenue <= 0 or not branches:
        return ""
    valid = [(lbl, abs(val), col) for lbl, val, col in branches if val is not None and abs(val) > 0]
    if not valid:
        return ""
    total_right = sum(v for _, v, _ in valid)
    scale_denom = max(revenue, total_right)

    W = 680
    LX, LW = 34, 16
    RX, RW = 448, 16
    TOP, BOT = 36, 250
    avail_h = BOT - TOP
    gap = 7.0
    usable_h = max(80.0, avail_h - gap * max(0, len(valid) - 1))

    # Left source bar (Total Revenue)
    rev_h = max(40.0, (revenue / scale_denom) * usable_h)
    rev_y0 = TOP + (avail_h - rev_h) * 0.5

    # Right target nodes & curved Bezier ribbons
    ribbons: List[str] = []
    right_nodes: List[str] = []
    cur_ly = rev_y0
    cur_ry = TOP
    total_node_h = sum(max(8.0, (v / scale_denom) * usable_h) for _, v, _ in valid) + gap * max(0, len(valid) - 1)
    if total_node_h < avail_h:
        cur_ry = TOP + (avail_h - total_node_h) * 0.5
    H = max(270, int(cur_ry + total_node_h + 24))

    mx = 0.5 * (LX + LW + RX)
    for lbl, val, col in valid:
        rh = max(8.0, (val / scale_denom) * usable_h)
        lh = max(2.5, (val / total_right) * rev_h)
        y1_t, y1_b = cur_ly, cur_ly + lh
        y2_t, y2_b = cur_ry, cur_ry + rh
        x1, x2 = LX + LW, RX
        path_d = (
            f"M {x1:.1f} {y1_t:.1f} "
            f"C {mx:.1f} {y1_t:.1f}, {mx:.1f} {y2_t:.1f}, {x2:.1f} {y2_t:.1f} "
            f"L {x2:.1f} {y2_b:.1f} "
            f"C {mx:.1f} {y2_b:.1f}, {mx:.1f} {y1_b:.1f}, {x1:.1f} {y1_b:.1f} Z"
        )
        ribbons.append(f'<path d="{path_d}" fill="{col}" fill-opacity="0.28" stroke="{col}" stroke-opacity="0.45" stroke-width="0.6"/>')
        right_nodes.append(f'<rect x="{RX}" y="{y2_t:.1f}" width="{RW}" height="{rh:.1f}" fill="{col}" rx="1.5"/>')
        pct = (val / revenue) * 100.0
        mid_y = y2_t + rh * 0.5 + 3.5
        right_nodes.append(
            f'<text x="{RX + RW + 8}" y="{mid_y:.1f}" font-size="9.3" fill="var(--ink)">'
            f'<tspan font-weight="600">{esc(lbl)}</tspan> · {esc(fmt_usd(val))} ({pct:.1f}%)</text>'
        )
        cur_ly += lh
        cur_ry += rh + gap

    return f"""<div class="chart-box">
<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(tk)} revenue flow Sankey">
  <text x="{LX}" y="18" font-family="IM FELL English SC, serif" font-size="10.8" fill="var(--red)">{esc(tk)} · Where Every Dollar of Revenue Went ({esc(period_label)})</text>
  <text x="{W - 18}" y="18" text-anchor="end" font-size="8.4" fill="var(--soft)">Total Revenue {esc(fmt_usd(revenue))} = 100%</text>
  {''.join(ribbons)}
  <rect x="{LX}" y="{rev_y0:.1f}" width="{LW}" height="{rev_h:.1f}" fill="var(--ink)" rx="1.5"/>
  <text x="{LX + LW + 8}" y="{rev_y0 - 6:.1f}" font-size="9.2" font-weight="600" fill="var(--ink)">Total Revenue: {esc(fmt_usd(revenue))}</text>
  {''.join(right_nodes)}
</svg>
</div>"""


def svg_dual_deflator_bars(
    title: str,
    rows: List[Dict[str, Any]],
    fmt_usd: Callable[[Optional[float]], str],
    base_label: str = "",
) -> str:
    """Grouped vertical bar chart: Nominal Revenue (grey/soft) vs PPI-Deflated Real Revenue (crimson)."""
    pts = [r for r in rows if r.get("rev_best") is not None and r.get("real_rev") is not None][-12:]
    if len(pts) < 2:
        return ""
    vmax = max(max(r["rev_best"], r["real_rev"]) for r in pts) * 1.12 or 1.0
    W, H = 680, 210
    PL, PR, PT, PB = 58, 16, 28, 32
    pw, ph = W - PL - PR, H - PT - PB
    n = len(pts)
    slot = pw / n
    bw = max(5.0, min(18.0, slot * 0.34))

    def fy(v: float) -> float:
        return PT + (1.0 - max(0.0, v) / vmax) * ph

    grid = []
    for k in range(4):
        v = vmax * k / 3.0
        y = fy(v)
        grid.append(
            f'<line x1="{PL}" y1="{y:.1f}" x2="{W - PR}" y2="{y:.1f}" stroke="var(--hair)" stroke-width="0.6" stroke-dasharray="2 3"/>'
            f'<text x="{PL - 6}" y="{y + 3:.1f}" text-anchor="end" font-size="8.2" fill="var(--soft)">{esc(fmt_usd(v))}</text>'
        )

    bars_svg = []
    for i, r in enumerate(pts):
        cx = PL + (i + 0.5) * slot
        yn = fy(r["rev_best"])
        yr = fy(r["real_rev"])
        bars_svg.append(f'<rect x="{cx - bw - 1:.1f}" y="{yn:.1f}" width="{bw:.1f}" height="{max(1.0, PT + ph - yn):.1f}" fill="var(--grey)" opacity="0.65"/>')
        bars_svg.append(f'<rect x="{cx + 1:.1f}" y="{yr:.1f}" width="{bw:.1f}" height="{max(1.0, PT + ph - yr):.1f}" fill="var(--red)" opacity="0.88"/>')
        bars_svg.append(f'<text x="{cx:.1f}" y="{H - 12}" text-anchor="middle" font-size="7.8" fill="var(--soft)">{esc(r["qkey"][2:])}</text>')

    return f"""<div class="chart-box">
<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)}">
  <text x="{PL}" y="15" font-family="IM FELL English SC, serif" font-size="10.5" fill="var(--red)">{esc(title)}</text>
  <text x="{W - PR}" y="15" text-anchor="end" font-size="8.2" fill="var(--soft)">Grey: Nominal · Crimson: PPI-Deflated Real ({esc(base_label)} $)</text>
  {''.join(grid)}
  {''.join(bars_svg)}
  <line x1="{PL}" y1="{PT + ph}" x2="{W - PR}" y2="{PT + ph}" stroke="var(--ink)" stroke-width="0.8"/>
</svg>
</div>"""


def svg_hbars(
    title: str,
    rows: List[Tuple[str, float, bool]],
    fmt_fn: Callable[[float], str],
    median_val: Optional[float] = None,
) -> str:
    """Horizontal comparison bar chart (Peers / FCF / Multiples)."""
    clean = [(k, v, hi) for k, v, hi in rows if v is not None and math.isfinite(v)]
    if not clean:
        return ""
    vmax = max(abs(v) for _, v, _ in clean) or 1.0
    if median_val is not None and math.isfinite(median_val):
        vmax = max(vmax, abs(median_val))
    W = 680
    PL, PR, PT, RH = 96, 84, 28, 22
    H = PT + len(clean) * RH + 14
    pw = W - PL - PR
    elems = []
    for i, (lbl, val, is_subj) in enumerate(clean):
        y = PT + i * RH
        bw = max(2.0, (abs(val) / vmax) * pw)
        fill = "var(--red)" if is_subj else ("var(--azure)" if val >= 0 else "var(--down)")
        fw = "700" if is_subj else "400"
        elems.append(
            f'<text x="{PL - 8}" y="{y + 13}" text-anchor="end" font-size="9.4" font-weight="{fw}" fill="var(--ink)">{esc(lbl)}</text>'
            f'<rect x="{PL}" y="{y + 3}" width="{bw:.1f}" height="13" fill="{fill}" opacity="{0.92 if is_subj else 0.56}" rx="1.5"/>'
            f'<text x="{PL + bw + 6:.1f}" y="{y + 13}" font-size="9.2" font-weight="{fw}" fill="var(--ink)">{esc(fmt_fn(val))}</text>'
        )
    med_svg = ""
    if median_val is not None and median_val > 0:
        mx = PL + (median_val / vmax) * pw
        med_svg = (
            f'<line x1="{mx:.1f}" y1="{PT - 2}" x2="{mx:.1f}" y2="{H - 10}" stroke="var(--gold)" stroke-width="1.2" stroke-dasharray="3 2"/>'
            f'<text x="{mx:.1f}" y="{PT - 5}" text-anchor="middle" font-size="8.2" fill="var(--gold)">Peer Median {esc(fmt_fn(median_val))}</text>'
        )
    return f"""<div class="chart-box">
<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)}">
  <text x="12" y="16" font-family="IM FELL English SC, serif" font-size="10.5" fill="var(--red)">{esc(title)}</text>
  {med_svg}
  {''.join(elems)}
</svg>
</div>"""


def svg_nominal_vs_real_lines(
    title: str,
    rows: List[Dict[str, Any]],
    nom_key: str,
    real_key: str,
    fmt_fn: Callable[[Optional[float]], str],
    real_label: str = "Real",
) -> str:
    """Two-line quarterly chart comparing Nominal (azure) vs. Inflation-Adjusted Real (crimson) — modeled on Daniel's RRC Page 9 chart."""
    pts = [r for r in rows if r.get(nom_key) is not None and r.get(real_key) is not None][-24:]
    if len(pts) < 2:
        return ""
    vals = [float(r[nom_key]) for r in pts] + [float(r[real_key]) for r in pts]
    lo, hi = min(vals), max(vals)
    if lo > 0:
        lo = min(0.0, lo * 0.85)
    pad = (hi - lo) * 0.12 or 1.0
    lo, hi = lo - pad * 0.25, hi + pad

    W, H = 680, 205
    PL, PR, PT, PB = 62, 20, 30, 28
    pw, ph = W - PL - PR, H - PT - PB
    n = len(pts)

    def fx(i: int) -> float:
        return PL + (i / max(1, n - 1)) * pw

    def fy(v: float) -> float:
        return PT + (1.0 - (v - lo) / (hi - lo)) * ph

    grid = []
    for k in range(5):
        v = lo + (hi - lo) * k / 4.0
        y = fy(v)
        grid.append(
            f'<line x1="{PL}" y1="{y:.1f}" x2="{W - PR}" y2="{y:.1f}" stroke="var(--hair)" stroke-width="0.6" stroke-dasharray="2 3"/>'
            f'<text x="{PL - 6}" y="{y + 3:.1f}" text-anchor="end" font-size="8.1" fill="var(--soft)">{esc(fmt_fn(v))}</text>'
        )
    zero_line = ""
    if lo < 0 < hi:
        zy = fy(0.0)
        zero_line = f'<line x1="{PL}" y1="{zy:.1f}" x2="{W - PR}" y2="{zy:.1f}" stroke="var(--ink)" stroke-width="0.8" stroke-dasharray="3 2" opacity="0.6"/>'

    nom_poly = " ".join(f"{fx(i):.1f},{fy(float(r[nom_key])):.1f}" for i, r in enumerate(pts))
    real_poly = " ".join(f"{fx(i):.1f},{fy(float(r[real_key])):.1f}" for i, r in enumerate(pts))

    # Highlight 2020 artifact dots & latest endpoints
    dots = [
        f'<circle cx="{fx(n - 1):.1f}" cy="{fy(float(pts[-1][nom_key])):.1f}" r="3" fill="var(--azure)"/>',
        f'<circle cx="{fx(n - 1):.1f}" cy="{fy(float(pts[-1][real_key])):.1f}" r="3.2" fill="var(--red)"/>',
    ]
    for i, r in enumerate(pts):
        if r.get("is_2020_artifact"):
            dots.append(f'<circle cx="{fx(i):.1f}" cy="{fy(float(r[real_key])):.1f}" r="3.5" fill="none" stroke="var(--gold)" stroke-width="1.4"/>')

    step = max(1, n // 6)
    ticks = [
        f'<text x="{fx(i):.1f}" y="{H - 8}" text-anchor="middle" font-size="7.9" fill="var(--soft)">{esc(pts[i]["qkey"])}</text>'
        for i in sorted(set(list(range(0, n, step)) + [n - 1]))
    ]
    last_n = fmt_fn(pts[-1][nom_key])
    last_r = fmt_fn(pts[-1][real_key])

    return f"""<div class="chart-box">
<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)}">
  <text x="{PL}" y="15" font-family="IM FELL English SC, serif" font-size="10.4" fill="var(--red)">{esc(title)}</text>
  <text x="{W - PR}" y="15" text-anchor="end" font-size="8.2" fill="var(--soft)">Blue: Nominal ({esc(last_n)}) · Crimson: {esc(real_label)} ({esc(last_r)})</text>
  {''.join(grid)}
  {zero_line}
  <polyline fill="none" stroke="var(--azure)" stroke-width="1.65" points="{nom_poly}"/>
  <polyline fill="none" stroke="var(--red)" stroke-width="2.1" points="{real_poly}"/>
  {''.join(dots)}
  <line x1="{PL}" y1="{PT + ph}" x2="{W - PR}" y2="{PT + ph}" stroke="var(--ink)" stroke-width="0.8"/>
  {''.join(ticks)}
</svg>
</div>"""


def svg_capital_allocation_bars(
    title: str,
    period_rows: List[Dict[str, Any]],
    fmt_usd: Callable[[Optional[float]], str],
    period_key: str = "qkey",
    period_prefix: str = "",
) -> str:
    """Visual grouped bars (Quarterly or Annual): OCF (azure), CapEx (gold), FCF (crimson), Equity Returns (green), Debt Repaid (grey)."""
    clean = list(reversed(period_rows[:8]))
    if not clean:
        return ""
    all_v = []
    for y in clean:
        for k in ("operating_cash_flow", "ocf", "capex", "fcf", "debt_repaid"):
            if y.get(k) is not None:
                all_v.append(float(y[k]))
        eq = (y.get("dividends_paid") or 0.0) + (y.get("buybacks") or 0.0)
        if eq:
            all_v.append(float(eq))
    if not all_v:
        return ""
    lo = min(0.0, min(all_v) * 1.12)
    hi = max(1.0, max(all_v) * 1.15)

    W, H = 680, 218
    PL, PR, PT, PB = 62, 16, 30, 30
    pw, ph = W - PL - PR, H - PT - PB
    n = len(clean)
    slot = pw / n
    bw = max(4.5, min(13.0, (slot - 10.0) / 5.0))

    def fy(v: float) -> float:
        return PT + (1.0 - (v - lo) / (hi - lo)) * ph

    zy = fy(0.0)
    grid = []
    for k in range(5):
        v = lo + (hi - lo) * k / 4.0
        y = fy(v)
        grid.append(
            f'<line x1="{PL}" y1="{y:.1f}" x2="{W - PR}" y2="{y:.1f}" stroke="var(--hair)" stroke-width="0.6" stroke-dasharray="2 3"/>'
            f'<text x="{PL - 6}" y="{y + 3:.1f}" text-anchor="end" font-size="8.1" fill="var(--soft)">{esc(fmt_usd(v))}</text>'
        )

    bars_svg = []
    for i, y in enumerate(clean):
        cx = PL + (i + 0.5) * slot
        eq_ret = (y.get("dividends_paid") or 0.0) + (y.get("buybacks") or 0.0)
        ocf_v = y.get("operating_cash_flow") if y.get("operating_cash_flow") is not None else y.get("ocf")
        series = [
            (ocf_v, "var(--azure)"),
            (y.get("capex"), "var(--gold)"),
            (y.get("fcf"), "var(--red)"),
            (eq_ret if eq_ret > 0 else None, "var(--up)"),
            (y.get("debt_repaid"), "var(--grey)"),
        ]
        x0 = cx - 2.5 * bw - 2
        for j, (val, col) in enumerate(series):
            if val is None:
                continue
            yv = fy(float(val))
            top = min(yv, zy)
            h = max(1.5, abs(yv - zy))
            bars_svg.append(f'<rect x="{x0 + j * (bw + 1):.1f}" y="{top:.1f}" width="{bw:.1f}" height="{h:.1f}" fill="{col}" opacity="0.86" rx="1"/>')
        plbl = f"{period_prefix}{y.get(period_key) or y.get('year') or ''}"
        bars_svg.append(f'<text x="{cx:.1f}" y="{H - 10}" text-anchor="middle" font-size="8.2" font-weight="600" fill="var(--ink)">{esc(plbl)}</text>')

    return f"""<div class="chart-box">
<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)}">
  <text x="{PL}" y="15" font-family="IM FELL English SC, serif" font-size="10.4" fill="var(--red)">{esc(title)}</text>
  <text x="{W - PR}" y="15" text-anchor="end" font-size="7.9" fill="var(--soft)">Blue: OCF · Gold: CapEx · Crimson: FCF · Green: Equity Ret · Grey: Debt Repaid</text>
  {''.join(grid)}
  {''.join(bars_svg)}
  <line x1="{PL}" y1="{zy:.1f}" x2="{W - PR}" y2="{zy:.1f}" stroke="var(--ink)" stroke-width="0.9"/>
</svg>
</div>"""


def svg_three_col_sankey(
    title: str,
    subtitle: str,
    left_nodes: List[Tuple[str, float, str]],
    center_label: str,
    center_total: float,
    right_nodes: List[Tuple[str, float, str]],
    fmt_usd: Callable[[Optional[float]], str],
) -> str:
    """Comprehensive 3-column inline SVG Sankey diagram:
       LEFT (Where Revenue / Cash Comes From) -> CENTER (Total Pool) -> RIGHT (Where Every Dollar Goes).
    All inflows and outflows scale cleanly to the central pool with zero label overlap."""
    l_valid = [(lbl, abs(float(v)), col) for lbl, v, col in left_nodes if v is not None and abs(float(v)) > 0]
    r_valid = [(lbl, abs(float(v)), col) for lbl, v, col in right_nodes if v is not None and abs(float(v)) > 0]
    if not l_valid or not r_valid or not center_total or center_total <= 0:
        return ""

    sum_l = sum(v for _, v, _ in l_valid)
    sum_r = sum(v for _, v, _ in r_valid)
    pool_denom = max(float(center_total), sum_l, sum_r)

    W = 860
    LX, LW = 228, 14
    CX, CW = 423, 16
    RX, RW = 618, 14
    TOP = 54.0
    gap = 11.0
    n_max = max(len(l_valid), len(r_valid))
    avail_h = max(195.0, n_max * 32.0 + 22.0)
    usable_l = max(80.0, avail_h - gap * max(0, len(l_valid) - 1))
    usable_r = max(80.0, avail_h - gap * max(0, len(r_valid) - 1))

    # Center bar height
    c_h = max(56.0, min(avail_h * 0.86, (float(center_total) / pool_denom) * min(usable_l, usable_r)))
    c_y0 = TOP + (avail_h - c_h) * 0.5

    # Compute left node positions
    l_heights = [max(10.0, (v / sum_l) * usable_l * 0.86) for _, v, _ in l_valid]
    tot_lh = sum(l_heights) + gap * max(0, len(l_valid) - 1)
    cur_ly = TOP + max(0.0, (avail_h - tot_lh) * 0.5)

    # Compute right node positions
    r_heights = [max(10.0, (v / sum_r) * usable_r * 0.86) for _, v, _ in r_valid]
    tot_rh = sum(r_heights) + gap * max(0, len(r_valid) - 1)
    cur_ry = TOP + max(0.0, (avail_h - tot_rh) * 0.5)

    H = int(max(TOP + avail_h + 24, cur_ly + tot_lh + 24, cur_ry + tot_rh + 24))

    ribbons: List[str] = []
    nodes_svg: List[str] = []

    # Left -> Center ribbons & left labels
    cur_cl = c_y0
    mx_l = 0.5 * (LX + LW + CX)
    for (lbl, val, col), lh in zip(l_valid, l_heights):
        ch_seg = max(2.5, (val / sum_l) * c_h)
        y1_t, y1_b = cur_ly, cur_ly + lh
        y2_t, y2_b = cur_cl, cur_cl + ch_seg
        x1, x2 = LX + LW, CX
        d = (
            f"M {x1:.1f} {y1_t:.1f} C {mx_l:.1f} {y1_t:.1f}, {mx_l:.1f} {y2_t:.1f}, {x2:.1f} {y2_t:.1f} "
            f"L {x2:.1f} {y2_b:.1f} C {mx_l:.1f} {y2_b:.1f}, {mx_l:.1f} {y1_b:.1f}, {x1:.1f} {y1_b:.1f} Z"
        )
        ribbons.append(f'<path d="{d}" fill="{col}" fill-opacity="0.28" stroke="{col}" stroke-opacity="0.48" stroke-width="0.6"/>')
        nodes_svg.append(f'<rect x="{LX}" y="{y1_t:.1f}" width="{LW}" height="{lh:.1f}" fill="{col}" rx="1.5"/>')
        pct = (val / sum_l) * 100.0
        mid_y = y1_t + lh * 0.5
        short_lbl = lbl if len(lbl) <= 30 else lbl[:29] + "…"
        nodes_svg.append(
            f'<text x="{LX - 8}" y="{mid_y - 1.5:.1f}" text-anchor="end" font-size="10.0" font-weight="600" fill="var(--ink)">{esc(short_lbl)}</text>'
            f'<text x="{LX - 8}" y="{mid_y + 10.0:.1f}" text-anchor="end" font-size="9.0" fill="var(--soft)">{esc(fmt_usd(val))} ({pct:.1f}%)</text>'
        )
        cur_ly += lh + gap
        cur_cl += ch_seg

    # Center -> Right ribbons & right labels
    cur_cr = c_y0
    mx_r = 0.5 * (CX + CW + RX)
    for (lbl, val, col), rh in zip(r_valid, r_heights):
        ch_seg = max(2.5, (val / sum_r) * c_h)
        y1_t, y1_b = cur_cr, cur_cr + ch_seg
        y2_t, y2_b = cur_ry, cur_ry + rh
        x1, x2 = CX + CW, RX
        d = (
            f"M {x1:.1f} {y1_t:.1f} C {mx_r:.1f} {y1_t:.1f}, {mx_r:.1f} {y2_t:.1f}, {x2:.1f} {y2_t:.1f} "
            f"L {x2:.1f} {y2_b:.1f} C {mx_r:.1f} {y2_b:.1f}, {mx_r:.1f} {y1_b:.1f}, {x1:.1f} {y1_b:.1f} Z"
        )
        ribbons.append(f'<path d="{d}" fill="{col}" fill-opacity="0.28" stroke="{col}" stroke-opacity="0.48" stroke-width="0.6"/>')
        nodes_svg.append(f'<rect x="{RX}" y="{y2_t:.1f}" width="{RW}" height="{rh:.1f}" fill="{col}" rx="1.5"/>')
        pct = (val / sum_r) * 100.0
        mid_y = y2_t + rh * 0.5
        short_lbl = lbl if len(lbl) <= 30 else lbl[:29] + "…"
        nodes_svg.append(
            f'<text x="{RX + RW + 8}" y="{mid_y - 1.5:.1f}" text-anchor="start" font-size="10.0" font-weight="600" fill="var(--ink)">{esc(short_lbl)}</text>'
            f'<text x="{RX + RW + 8}" y="{mid_y + 10.0:.1f}" text-anchor="start" font-size="9.0" fill="var(--soft)">{esc(fmt_usd(val))} ({pct:.1f}%)</text>'
        )
        cur_ry += rh + gap
        cur_cr += ch_seg

    return f"""<div class="chart-box">
<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)}">
  <text x="14" y="19" font-family="IM FELL English SC, serif" font-size="12.2" fill="var(--red)">{esc(title)}</text>
  <text x="{W - 14}" y="19" text-anchor="end" font-size="9.4" fill="var(--soft)">{esc(subtitle)}</text>
  <text x="{LX - 8}" y="38" text-anchor="end" font-family="IM FELL English SC, serif" font-size="9.5" fill="var(--soft)">SOURCES / INFLOWS</text>
  <text x="{CX + CW * 0.5:.1f}" y="38" text-anchor="middle" font-family="IM FELL English SC, serif" font-size="9.8" fill="var(--ink)">{esc(center_label)}: {esc(fmt_usd(center_total))}</text>
  <text x="{RX + RW + 8}" y="38" text-anchor="start" font-family="IM FELL English SC, serif" font-size="9.5" fill="var(--soft)">USES / ALLOCATION</text>
  {''.join(ribbons)}
  <rect x="{CX}" y="{c_y0:.1f}" width="{CW}" height="{c_h:.1f}" fill="var(--ink)" rx="1.8"/>
  {''.join(nodes_svg)}
</svg>
</div>"""


def svg_combo_bars_and_lines(
    title: str,
    rows: List[Dict[str, Any]],
    bar_nom_key: str,
    bar_real_key: str,
    line_nom_key: str,
    line_real_key: str,
    fmt_left: Callable[[Optional[float]], str],
    fmt_right: Callable[[Optional[float]], str],
    bar_nom_lbl: str = "Nom Rev",
    bar_real_lbl: str = "Real Rev (Latest $)",
    line_nom_lbl: str = "Nom EPS",
    line_real_lbl: str = "Real EPS (Latest CPI $)",
    bar_base_a_key: Optional[str] = None,
    line_base_a_key: Optional[str] = None,
    bar_base_a_lbl: str = "Real Rev (1Q18 $)",
    line_base_a_lbl: str = "Real EPS (1Q18 CPI $)",
) -> str:
    """Dual-axis institutional financial combo chart over full Q1 2018+ quarterly history:
      - Left Y-Axis: Grouped vertical BARS for Nominal, 1Q18-Adjusted & Latest-Q-Adjusted Revenue (or OCF)
      - Right Y-Axis: Overlaid LINES with markers for Nominal, 1Q18-Adjusted & Latest-Q-Adjusted EPS (or FCF)
      - Highlights 2020 pandemic PPI artifact zone and prints exact latest figures for all series in legend."""
    bar_keys = [k for k in (bar_nom_key, bar_base_a_key, bar_real_key) if k]
    line_keys = [k for k in (line_nom_key, line_base_a_key, line_real_key) if k]
    pts = [
        r for r in rows
        if any(r.get(k) is not None for k in bar_keys)
        or any(r.get(k) is not None for k in line_keys)
    ]
    if len(pts) < 2:
        return ""
    n = len(pts)

    bar_vals = [float(r[k]) for r in pts for k in bar_keys if r.get(k) is not None]
    line_vals = [float(r[k]) for r in pts for k in line_keys if r.get(k) is not None]
    if not bar_vals:
        return ""

    b_lo = min(0.0, min(bar_vals) * 1.15)
    b_hi = max(1.0, max(bar_vals) * 1.18)

    has_lines = len(line_vals) >= 2
    if has_lines:
        l_lo_raw, l_hi_raw = min(line_vals), max(line_vals)
        l_pad = (l_hi_raw - l_lo_raw) * 0.16 or max(abs(l_hi_raw) * 0.2, 0.5)
        l_lo, l_hi = l_lo_raw - l_pad, l_hi_raw + l_pad
    else:
        l_lo, l_hi = -1.0, 1.0

    has_base_a_bar = bool(bar_base_a_key and any(r.get(bar_base_a_key) is not None for r in pts))
    has_base_a_line = bool(line_base_a_key and any(r.get(line_base_a_key) is not None for r in pts))
    n_bars = 3 if has_base_a_bar else 2

    W, H = 860, 352 if (has_base_a_bar or has_base_a_line) else 326
    PL, PR, PT, PB = 70, 68, 66 if (has_base_a_bar or has_base_a_line) else 52, 38
    pw, ph = W - PL - PR, H - PT - PB
    slot = pw / max(1, n)
    bw = max(2.2, min(10.5 if n_bars == 3 else 13.5, (slot * 0.80) / n_bars))

    def cx_of(i: int) -> float:
        return PL + (i + 0.5) * slot

    def fy_bar(v: float) -> float:
        return PT + (1.0 - (v - b_lo) / (b_hi - b_lo)) * ph

    def fy_line(v: float) -> float:
        return PT + (1.0 - (v - l_lo) / (l_hi - l_lo)) * ph

    b_zero = fy_bar(0.0)

    # 2020 pandemic artifact shading
    art_idx = [i for i, r in enumerate(pts) if r.get("is_2020_artifact")]
    art_band = ""
    if art_idx:
        ax0 = cx_of(art_idx[0]) - slot * 0.5
        ax1 = cx_of(art_idx[-1]) + slot * 0.5
        art_band = (
            f'<rect x="{ax0:.1f}" y="{PT}" width="{max(6.0, ax1 - ax0):.1f}" height="{ph}" fill="var(--gold)" fill-opacity="0.11"/>'
            f'<text x="{(ax0 + ax1) * 0.5:.1f}" y="{PT + 11}" text-anchor="middle" font-size="8.2" fill="var(--gold)">2020 PPI Artifact</text>'
        )

    # Left & right grids
    grid = []
    for k in range(5):
        frac = k / 4.0
        bv = b_lo + (b_hi - b_lo) * frac
        y = fy_bar(bv)
        grid.append(
            f'<line x1="{PL}" y1="{y:.1f}" x2="{W - PR}" y2="{y:.1f}" stroke="var(--hair)" stroke-width="0.6" stroke-dasharray="2 3"/>'
            f'<text x="{PL - 6}" y="{y + 3:.1f}" text-anchor="end" font-size="8.6" fill="var(--soft)">{esc(fmt_left(bv))}</text>'
        )
        if has_lines:
            lv = l_lo + (l_hi - l_lo) * frac
            grid.append(
                f'<text x="{W - PR + 6}" y="{y + 3:.1f}" text-anchor="start" font-size="8.6" fill="var(--up)">{esc(fmt_right(lv))}</text>'
            )

    l_zero_svg = ""
    if has_lines and l_lo < 0 < l_hi:
        ly0 = fy_line(0.0)
        l_zero_svg = f'<line x1="{PL}" y1="{ly0:.1f}" x2="{W - PR}" y2="{ly0:.1f}" stroke="var(--up)" stroke-width="0.7" stroke-dasharray="4 3" opacity="0.5"/>'

    # Grouped vertical bars: Nominal (azure), 1Q18-Adjusted (gold), Latest-Q-Adjusted (crimson)
    bars_svg: List[str] = []
    for i, r in enumerate(pts):
        cx = cx_of(i)
        if has_base_a_bar:
            specs = [
                (r.get(bar_nom_key), -1.5 * bw - 0.6, "var(--azure)", "0.52"),
                (r.get(bar_base_a_key), -0.5 * bw, "var(--gold)", "0.78"),
                (r.get(bar_real_key), 0.5 * bw + 0.6, "var(--red)", "0.82"),
            ]
        else:
            specs = [
                (r.get(bar_nom_key), -bw - 0.5, "var(--azure)", "0.52"),
                (r.get(bar_real_key), 0.5, "var(--red)", "0.82"),
            ]
        for bval, dx, col, op in specs:
            if bval is None:
                continue
            yv = fy_bar(float(bval))
            bars_svg.append(
                f'<rect x="{cx + dx:.1f}" y="{min(yv, b_zero):.1f}" width="{bw:.1f}" '
                f'height="{max(1.2, abs(yv - b_zero)):.1f}" fill="{col}" fill-opacity="{op}" stroke="{col}" stroke-width="0.5" rx="0.7"/>'
            )

    # Overlaid lines with circle markers: Nominal (ink), 1Q18-Adjusted (dotted gold), Latest-Q-Adjusted (dashed green)
    lines_svg: List[str] = []
    if has_lines:
        nom_pts = [(cx_of(i), fy_line(float(r[line_nom_key]))) for i, r in enumerate(pts) if r.get(line_nom_key) is not None]
        ba_pts = [(cx_of(i), fy_line(float(r[line_base_a_key]))) for i, r in enumerate(pts) if has_base_a_line and r.get(line_base_a_key) is not None]
        real_pts = [(cx_of(i), fy_line(float(r[line_real_key]))) for i, r in enumerate(pts) if r.get(line_real_key) is not None]
        if len(nom_pts) >= 2:
            pstr = " ".join(f"{x:.1f},{y:.1f}" for x, y in nom_pts)
            lines_svg.append(f'<polyline fill="none" stroke="var(--ink)" stroke-width="1.9" points="{pstr}"/>')
            for x, y in nom_pts:
                lines_svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.2" fill="var(--ink)"/>')
        if len(ba_pts) >= 2:
            pstr = " ".join(f"{x:.1f},{y:.1f}" for x, y in ba_pts)
            lines_svg.append(f'<polyline fill="none" stroke="var(--gold)" stroke-width="1.95" stroke-dasharray="2 2" points="{pstr}"/>')
            for x, y in ba_pts:
                lines_svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.2" fill="var(--surface)" stroke="var(--gold)" stroke-width="1.2"/>')
        if len(real_pts) >= 2:
            pstr = " ".join(f"{x:.1f},{y:.1f}" for x, y in real_pts)
            lines_svg.append(f'<polyline fill="none" stroke="var(--up)" stroke-width="2.1" stroke-dasharray="5 2" points="{pstr}"/>')
            for x, y in real_pts:
                lines_svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.4" fill="var(--surface)" stroke="var(--up)" stroke-width="1.3"/>')

    # Clean x-axis ticks (every ~4 quarters + latest)
    step = max(1, (n + 7) // 8)
    tick_idxs = sorted(set(list(range(0, n, step)) + [n - 1]))
    ticks = [
        f'<text x="{cx_of(i):.1f}" y="{H - 12}" text-anchor="middle" font-size="9.2" fill="var(--soft)">{esc(pts[i]["qkey"])}</text>'
        for i in tick_idxs
    ]

    # Latest values for clean 2-row top legend (Row 1 = 3 Bars, Row 2 = 3 Lines)
    last_bn = next((fmt_left(r[bar_nom_key]) for r in reversed(pts) if r.get(bar_nom_key) is not None), "—")
    last_ba = next((fmt_left(r[bar_base_a_key]) for r in reversed(pts) if has_base_a_bar and r.get(bar_base_a_key) is not None), "—")
    last_br = next((fmt_left(r[bar_real_key]) for r in reversed(pts) if r.get(bar_real_key) is not None), "—")
    last_ln = next((fmt_right(r[line_nom_key]) for r in reversed(pts) if r.get(line_nom_key) is not None), "—")
    last_la = next((fmt_right(r[line_base_a_key]) for r in reversed(pts) if has_base_a_line and r.get(line_base_a_key) is not None), "—")
    last_lr = next((fmt_right(r[line_real_key]) for r in reversed(pts) if r.get(line_real_key) is not None), "—")

    if has_base_a_bar or has_base_a_line:
        legend_svg = (
            f'  <rect x="{PL}" y="25" width="9" height="9" fill="var(--azure)" fill-opacity="0.55" stroke="var(--azure)" stroke-width="0.6"/>'
            f'  <text x="{PL + 13}" y="33" font-size="9.0" fill="var(--ink)">{esc(bar_nom_lbl)}: {esc(last_bn)}</text>'
            f'  <rect x="{PL + 218}" y="25" width="9" height="9" fill="var(--gold)" fill-opacity="0.82"/>'
            f'  <text x="{PL + 231}" y="33" font-size="9.0" fill="var(--ink)">{esc(bar_base_a_lbl)}: {esc(last_ba)}</text>'
            f'  <rect x="{PL + 478}" y="25" width="9" height="9" fill="var(--red)" fill-opacity="0.84"/>'
            f'  <text x="{PL + 491}" y="33" font-size="9.0" fill="var(--ink)">{esc(bar_real_lbl)}: {esc(last_br)}</text>'
            f'  <line x1="{PL}" y1="47.5" x2="{PL + 16}" y2="47.5" stroke="var(--ink)" stroke-width="2.0"/>'
            f'  <circle cx="{PL + 8}" cy="47.5" r="2.3" fill="var(--ink)"/>'
            f'  <text x="{PL + 20}" y="51" font-size="9.0" fill="var(--ink)">{esc(line_nom_lbl)}: {esc(last_ln)}</text>'
            f'  <line x1="{PL + 218}" y1="47.5" x2="{PL + 234}" y2="47.5" stroke="var(--gold)" stroke-width="2.0" stroke-dasharray="2 2"/>'
            f'  <circle cx="{PL + 226}" cy="47.5" r="2.3" fill="var(--surface)" stroke="var(--gold)" stroke-width="1.2"/>'
            f'  <text x="{PL + 238}" y="51" font-size="9.0" fill="var(--gold)">{esc(line_base_a_lbl)}: {esc(last_la)}</text>'
            f'  <line x1="{PL + 478}" y1="47.5" x2="{PL + 494}" y2="47.5" stroke="var(--up)" stroke-width="2.1" stroke-dasharray="4 2"/>'
            f'  <circle cx="{PL + 486}" cy="47.5" r="2.4" fill="var(--surface)" stroke="var(--up)" stroke-width="1.3"/>'
            f'  <text x="{PL + 498}" y="51" font-size="9.0" fill="var(--up)">{esc(line_real_lbl)}: {esc(last_lr)}</text>'
        )
    else:
        legend_svg = (
            f'  <rect x="{PL}" y="27" width="9" height="9" fill="var(--azure)" fill-opacity="0.55" stroke="var(--azure)" stroke-width="0.6"/>'
            f'  <text x="{PL + 13}" y="35" font-size="9.2" fill="var(--ink)">{esc(bar_nom_lbl)} ({esc(last_bn)})</text>'
            f'  <rect x="{PL + 178}" y="27" width="9" height="9" fill="var(--red)" fill-opacity="0.82"/>'
            f'  <text x="{PL + 191}" y="35" font-size="9.2" fill="var(--ink)">{esc(bar_real_lbl)} ({esc(last_br)})</text>'
            f'  <line x1="{PL + 372}" y1="31.5" x2="{PL + 390}" y2="31.5" stroke="var(--ink)" stroke-width="2.1"/>'
            f'  <circle cx="{PL + 381}" cy="31.5" r="2.5" fill="var(--ink)"/>'
            f'  <text x="{PL + 395}" y="35" font-size="9.2" fill="var(--ink)">{esc(line_nom_lbl)} ({esc(last_ln)})</text>'
            f'  <line x1="{PL + 556}" y1="31.5" x2="{PL + 574}" y2="31.5" stroke="var(--up)" stroke-width="2.2" stroke-dasharray="4 2"/>'
            f'  <circle cx="{PL + 565}" cy="31.5" r="2.6" fill="var(--surface)" stroke="var(--up)" stroke-width="1.3"/>'
            f'  <text x="{PL + 579}" y="35" font-size="9.2" fill="var(--up)">{esc(line_real_lbl)} ({esc(last_lr)})</text>'
        )

    return f"""<div class="chart-box">
<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)}">
  <text x="{PL}" y="17" font-family="IM FELL English SC, serif" font-size="11.8" fill="var(--red)">{esc(title)}</text>
{legend_svg}
  {art_band}
  {''.join(grid)}
  {l_zero_svg}
  {''.join(bars_svg)}
  {''.join(lines_svg)}
  <line x1="{PL}" y1="{b_zero:.1f}" x2="{W - PR}" y2="{b_zero:.1f}" stroke="var(--ink)" stroke-width="0.9"/>
  <line x1="{PL}" y1="{PT}" x2="{PL}" y2="{PT + ph}" stroke="var(--hair)" stroke-width="0.8"/>
  <line x1="{W - PR}" y1="{PT}" x2="{W - PR}" y2="{PT + ph}" stroke="var(--up)" stroke-width="0.8" opacity="0.6"/>
  {''.join(ticks)}
</svg>
</div>"""
