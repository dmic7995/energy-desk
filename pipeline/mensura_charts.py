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


def svg_ichimoku_price_rsi_macd(
    tk: str,
    bars: List[Dict[str, Any]],
    levels: Optional[List[Tuple[str, float]]] = None,
    window: int = 252,
) -> str:
    """Three-panel technical chart: Price+Ichimoku+50/200-DMA | RSI(14) | MACD(12,26,9)."""
    if len(bars) < 35:
        return ""
    closes = [b["close"] for b in bars]
    sma50_all = _sma(closes, 50)
    sma200_all = _sma(closes, 200)
    rsi_all = _rsi(closes, 14)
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

    start = max(0, len(bars) - window)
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
    sl_macd = macd_all[start:]
    sl_sig = sig_all[start:]

    W = 680
    PL, PR = 54, 18
    pw = W - PL - PR
    # Vertical bands: Price (24..210), RSI (224..282), MACD (296..354), Footer (354..376)
    P_TOP, P_BOT = 26, 208
    R_TOP, R_BOT = 224, 280
    M_TOP, M_BOT = 296, 352
    H = 374

    def fx(i: int) -> float:
        return PL + (i / max(1, n - 1)) * pw

    # Price scale
    p_vals = [b["high"] for b in sl_bars] + [b["low"] for b in sl_bars]
    for arr in (sl_s50, sl_s200, sl_sa, sl_sb):
        p_vals.extend(v for v in arr if v is not None)
    if levels:
        p_vals.extend(v for _, v in levels if v is not None)
    p_lo, p_hi = min(p_vals), max(p_vals)
    pad = (p_hi - p_lo) * 0.08 or 1.0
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
            f'<text x="{PL - 6}" y="{y + 3:.1f}" text-anchor="end" font-size="8.5" fill="var(--soft)">${v:,.2f}</text>'
        )

    # Structural level overlays (max 3 per Pattern Density Rule)
    lvl_svg = []
    for lbl, lv in (levels or [])[:3]:
        if lv is None or not (p_lo <= lv <= p_hi):
            continue
        y = fy_p(lv)
        lvl_svg.append(
            f'<line x1="{PL}" y1="{y:.1f}" x2="{W - PR}" y2="{y:.1f}" stroke="var(--red)" stroke-width="0.9" stroke-dasharray="4 3" opacity="0.72"/>'
            f'<text x="{W - PR - 3}" y="{y - 3:.1f}" text-anchor="end" font-size="8" fill="var(--red)">{esc(lbl)} (${lv:,.2f})</text>'
        )

    # RSI panel
    def fy_r(v: float) -> float:
        return R_TOP + (1.0 - max(0.0, min(100.0, v)) / 100.0) * (R_BOT - R_TOP)

    rsi_pts = poly(sl_rsi, fy_r)
    rsi_last = next((v for v in reversed(sl_rsi) if v is not None), None)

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

    # Date ticks
    ticks = []
    for pos in (0, n // 4, n // 2, (3 * n) // 4, n - 1):
        ticks.append(f'<text x="{fx(pos):.1f}" y="{H - 4}" text-anchor="middle" font-size="8.2" fill="var(--soft)">{esc(sl_bars[pos]["date"][:7])}</text>')

    return f"""<div class="chart-box">
<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(tk)} Ichimoku RSI MACD chart">
  <text x="{PL}" y="15" font-family="IM FELL English SC, serif" font-size="10.8" fill="var(--red)">{esc(tk)} · Daily Price, Ichimoku Cloud (9,26,52,26), 50/200-DMA, RSI &amp; MACD</text>
  <text x="{W - PR}" y="15" text-anchor="end" font-size="8.2" fill="var(--soft)">Close ${sl_close[-1]:,.2f} · Green/Red Kumo · Gold 50-DMA · Azure 200-DMA</text>
  {''.join(grid_p)}
  {''.join(cloud_elems)}
  {''.join(lvl_svg)}
  <polyline fill="none" stroke="var(--gold)" stroke-width="1.15" points="{poly(sl_s50, fy_p)}"/>
  <polyline fill="none" stroke="var(--azure)" stroke-width="1.15" stroke-dasharray="3 2" points="{poly(sl_s200, fy_p)}"/>
  <polyline fill="none" stroke="var(--soft)" stroke-width="0.7" opacity="0.55" points="{poly(sl_tenk, fy_p)}"/>
  <polyline fill="none" stroke="var(--red)" stroke-width="0.75" opacity="0.5" points="{poly(sl_kij, fy_p)}"/>
  <polyline fill="none" stroke="var(--ink)" stroke-width="1.65" points="{poly(sl_close, fy_p)}"/>
  <circle cx="{fx(n-1):.1f}" cy="{fy_p(sl_close[-1]):.1f}" r="3.1" fill="var(--red)"/>

  <!-- RSI(14) Panel -->
  <line x1="{PL}" y1="{R_TOP}" x2="{W - PR}" y2="{R_TOP}" stroke="var(--hair)" stroke-width="0.7"/>
  <rect x="{PL}" y="{fy_r(70):.1f}" width="{pw}" height="{fy_r(30) - fy_r(70):.1f}" fill="var(--tint)" opacity="0.38"/>
  <line x1="{PL}" y1="{fy_r(70):.1f}" x2="{W - PR}" y2="{fy_r(70):.1f}" stroke="var(--down)" stroke-width="0.5" stroke-dasharray="2 3"/>
  <line x1="{PL}" y1="{fy_r(50):.1f}" x2="{W - PR}" y2="{fy_r(50):.1f}" stroke="var(--hair)" stroke-width="0.6"/>
  <line x1="{PL}" y1="{fy_r(30):.1f}" x2="{W - PR}" y2="{fy_r(30):.1f}" stroke="var(--up)" stroke-width="0.5" stroke-dasharray="2 3"/>
  <text x="{PL - 6}" y="{fy_r(70) + 3:.1f}" text-anchor="end" font-size="7.8" fill="var(--soft)">70</text>
  <text x="{PL - 6}" y="{fy_r(30) + 3:.1f}" text-anchor="end" font-size="7.8" fill="var(--soft)">30</text>
  <text x="{PL + 4}" y="{R_TOP + 10}" font-size="8.2" fill="var(--red)">RSI(14){f": {rsi_last:.1f}" if rsi_last is not None else ""}</text>
  <polyline fill="none" stroke="var(--azure)" stroke-width="1.25" points="{rsi_pts}"/>

  <!-- MACD(12,26,9) Panel -->
  <line x1="{PL}" y1="{M_TOP}" x2="{W - PR}" y2="{M_TOP}" stroke="var(--hair)" stroke-width="0.7"/>
  <line x1="{PL}" y1="{m_zero:.1f}" x2="{W - PR}" y2="{m_zero:.1f}" stroke="var(--hair)" stroke-width="0.7"/>
  <text x="{PL + 4}" y="{M_TOP + 10}" font-size="8.2" fill="var(--red)">MACD (12, 26, 9)</text>
  {''.join(macd_bars)}
  <polyline fill="none" stroke="var(--ink)" stroke-width="1.1" points="{poly(sl_macd, fy_m)}"/>
  <polyline fill="none" stroke="var(--red)" stroke-width="0.95" points="{poly(sl_sig, fy_m)}"/>

  <line x1="{PL}" y1="{M_BOT}" x2="{W - PR}" y2="{M_BOT}" stroke="var(--ink)" stroke-width="0.8"/>
  {''.join(ticks)}
</svg>
</div>"""


def svg_ratio_panel(
    title: str,
    pts: List[Tuple[str, float]],
    unit_suffix: str = "",
    floor_val: Optional[float] = None,
    trigger_val: Optional[float] = None,
    log_scale: bool = True,
) -> str:
    """Hard-asset, sector, or peer-pair ratio chart (log-scaled by default per Daniel's mechanics note)."""
    if len(pts) < 15:
        return ""
    sl = pts[-380:]
    vals = [v for _, v in sl if v > 0]
    if len(vals) < 15:
        return ""
    dates = [d for d, v in sl if v > 0]
    med = statistics.median(vals)
    last_v = vals[-1]
    n = len(vals)

    use_log = log_scale and min(vals) > 0
    tr = (lambda x: math.log(x)) if use_log else (lambda x: x)
    all_v = list(vals) + [med]
    if floor_val and floor_val > 0:
        all_v.append(floor_val)
    if trigger_val and trigger_val > 0:
        all_v.append(trigger_val)
    t_lo, t_hi = min(tr(x) for x in all_v), max(tr(x) for x in all_v)
    pad = (t_hi - t_lo) * 0.09 or 0.1
    t_lo, t_hi = t_lo - pad, t_hi + pad

    W, H = 680, 200
    PL, PR, PT, PB = 58, 18, 24, 24
    pw, ph = W - PL - PR, H - PT - PB

    def fx(i: int) -> float:
        return PL + (i / max(1, n - 1)) * pw

    def fy(v: float) -> float:
        return PT + (1.0 - (tr(v) - t_lo) / (t_hi - t_lo)) * ph

    poly = " ".join(f"{fx(i):.1f},{fy(v):.1f}" for i, v in enumerate(vals))
    med_y = fy(med)

    grid = []
    for k in range(4):
        tv = t_lo + (t_hi - t_lo) * k / 3.0
        rv = math.exp(tv) if use_log else tv
        y = fy(rv)
        lbl = f"{rv:.4f}" if rv < 1 else f"{rv:.2f}"
        grid.append(
            f'<line x1="{PL}" y1="{y:.1f}" x2="{W - PR}" y2="{y:.1f}" stroke="var(--hair)" stroke-width="0.6" stroke-dasharray="2 3"/>'
            f'<text x="{PL - 6}" y="{y + 3:.1f}" text-anchor="end" font-size="8.3" fill="var(--soft)">{lbl}</text>'
        )

    extra = []
    if floor_val and floor_val > 0:
        fy_f = fy(floor_val)
        extra.append(
            f'<line x1="{PL}" y1="{fy_f:.1f}" x2="{W - PR}" y2="{fy_f:.1f}" stroke="var(--down)" stroke-width="0.9" stroke-dasharray="4 3"/>'
            f'<text x="{PL + 4}" y="{fy_f - 3:.1f}" font-size="8" fill="var(--down)">Range Floor {floor_val:.4f}</text>'
        )
    if trigger_val and trigger_val > 0:
        fy_t = fy(trigger_val)
        extra.append(
            f'<line x1="{PL}" y1="{fy_t:.1f}" x2="{W - PR}" y2="{fy_t:.1f}" stroke="var(--up)" stroke-width="0.9" stroke-dasharray="4 3"/>'
            f'<text x="{PL + 4}" y="{fy_t + 10:.1f}" font-size="8" fill="var(--up)">Breakout Trigger {trigger_val:.4f}</text>'
        )

    ticks = [
        f'<text x="{fx(pos):.1f}" y="{H - 6}" text-anchor="middle" font-size="8.2" fill="var(--soft)">{esc(dates[pos][:7])}</text>'
        for pos in (0, n // 2, n - 1)
    ]
    fmt_last = f"{last_v:.4f}" if last_v < 1 else f"{last_v:.2f}"
    fmt_med = f"{med:.4f}" if med < 1 else f"{med:.2f}"
    scale_tag = "log scale" if use_log else "linear"

    return f"""<div class="chart-box">
<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(title)}">
  <text x="{PL}" y="15" font-family="IM FELL English SC, serif" font-size="10.5" fill="var(--red)">{esc(title)} ({scale_tag})</text>
  <text x="{W - PR}" y="15" text-anchor="end" font-size="8.4" fill="var(--soft)">Spot {fmt_last}{esc(unit_suffix)} · Median {fmt_med}{esc(unit_suffix)}</text>
  {''.join(grid)}
  <line x1="{PL}" y1="{med_y:.1f}" x2="{W - PR}" y2="{med_y:.1f}" stroke="var(--gold)" stroke-width="1" stroke-dasharray="4 3"/>
  {''.join(extra)}
  <polyline fill="none" stroke="var(--azure)" stroke-width="1.65" points="{poly}"/>
  <circle cx="{fx(n - 1):.1f}" cy="{fy(last_v):.1f}" r="3.1" fill="var(--red)"/>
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

    W, H = 680, 212
    PL, PR, PT, PB = 48, 18, 28, 24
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
