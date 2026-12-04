#!/usr/bin/env python3
"""Render comprehensive, stock-specific Mensura-styled HTML dossiers for energy-desk.

Combines every data facet across dmic7995's GitHub repo dashboard + Fincept Terminal:
  1. Fincept Terminal scripts (data/briefs/data/<TK>.json & data/fincept/corporate_snapshot.json):
     - Corporate profile, 5Y + quarterly + TTM financial statements, full ratio matrix,
       earnings surprise history, dividends & upcoming catalysts, 6-peer valuation comps,
       SEC EDGAR filings, Form 4 insider activity, and Fincept ticker news.
  2. Tabula Mercatuum & Energy Desk (data/bars/, data/summary.json, data/setups.json,
     data/stocks.json, data/cpi.csv, data/coverage/coverage.json, data/news/):
     - Multi-year price bars, moving averages, Force Index, 52W levels, CPI-deflated real
       returns, <TK> / Gold and <TK> / WTI hard-asset ratios, swing setups.
  3. Technical & Fractal Engines (pipeline/basic_ta.py, pipeline/tri_peak_fractals.py,
     pipeline/pattern_charts.py):
     - RSI(14), ATR%, MACD, Bollinger/MA regime, classical patterns, Tri-Peak Fractals SVG.
  4. Breve Matutinum Memoria Letters (~/breve-matutinum/data/daily/*/inbox_letters.json):
     - Cross-references unread newsletter/analyst letters mentioning <TK> or its sector.

Output: data/briefs/html/<SAFE_TK>.html (self-contained Mensura + Marian Nocturne HTML,
US Letter print/PDF ready, with inline SVG charts and strict booktabs tables).
"""
from __future__ import annotations

import argparse
import csv
import glob
import html
import json
import math
import os
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import basic_ta, pattern_charts, tri_peak_fractals

BREVE_ROOT = Path(os.environ.get("BREVE_REPO_DIR", str(Path.home() / "breve-matutinum")))

# ── Formatting helpers ───────────────────────────────────────────────────────

def esc(v: Any) -> str:
    return html.escape("" if v is None else str(v), quote=True)


def num(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except Exception:
        return None


def fmt_money(v: Any, dec: int = 2) -> str:
    x = num(v)
    return "—" if x is None else f"${x:,.{dec}f}"


def fmt_big_usd(v: Any) -> str:
    x = num(v)
    if x is None:
        return "—"
    neg = "-" if x < 0 else ""
    ax = abs(x)
    if ax >= 1e12:
        return f"{neg}${ax / 1e12:,.2f}T"
    if ax >= 1e9:
        return f"{neg}${ax / 1e9:,.2f}B"
    if ax >= 1e6:
        return f"{neg}${ax / 1e6:,.1f}M"
    return f"{neg}${ax:,.0f}"


def fmt_pct(v: Any, is_ratio: bool = False, signed: bool = True, dec: int = 1) -> str:
    x = num(v)
    if x is None:
        return "—"
    if is_ratio:
        x *= 100.0
    s = f"{x:+.{dec}f}%" if signed else f"{x:.{dec}f}%"
    cls = "pos" if x > 0 else ("neg" if x < 0 else "")
    return f'<span class="{cls}">{s}</span>' if signed and cls else s


def fmt_x(v: Any, dec: int = 1) -> str:
    x = num(v)
    return "—" if x is None else f"{x:,.{dec}f}x"


def fmt_num(v: Any, dec: int = 2) -> str:
    x = num(v)
    return "—" if x is None else f"{x:,.{dec}f}"


def fmt_date(raw: Any) -> str:
    s = str(raw or "").strip()
    if not s:
        return "—"
    return s[:10]


def load_json_safe(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def load_bars_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    try:
        with path.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                d = (r.get("date") or r.get("Date") or "").strip()[:10]
                c = num(r.get("close") or r.get("Close"))
                if not d or c is None:
                    continue
                rows.append({
                    "date": d,
                    "open": num(r.get("open") or r.get("Open")) or c,
                    "high": num(r.get("high") or r.get("High")) or c,
                    "low": num(r.get("low") or r.get("Low")) or c,
                    "close": c,
                    "volume": num(r.get("volume") or r.get("Volume")) or 0.0,
                })
    except Exception:
        return []
    rows.sort(key=lambda x: x["date"])
    return rows


def load_cpi_map() -> Dict[str, float]:
    p = REPO_ROOT / "data" / "cpi.csv"
    out: Dict[str, float] = {}
    if not p.exists():
        return out
    try:
        with p.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                d = (r.get("date") or r.get("DATE") or "").strip()[:7]
                v = num(r.get("cpi") or r.get("CPIAUCSL") or r.get("value") or r.get("close"))
                if d and v:
                    out[d] = v
    except Exception:
        pass
    return out


def load_memoria_mentions(tk: str, company_name: str, sector: str) -> List[Dict[str, Any]]:
    """Scan latest Breve Matutinum inbox_letters.json files for ticker or company mentions."""
    if not BREVE_ROOT.exists():
        return []
    daily_files = sorted(glob.glob(str(BREVE_ROOT / "data" / "daily" / "*" / "inbox_letters.json")), reverse=True)
    if not daily_files:
        return []
    tk_u = tk.upper()
    name_words = [w for w in re.split(r"[^A-Za-z0-9]+", company_name or "") if len(w) >= 4 and w.lower() not in {"corp", "corporation", "energy", "resources", "holdings", "partners", "company", "limited", "group"}]
    tk_re = re.compile(rf"\b{re.escape(tk_u)}\b")
    name_re = re.compile(rf"\b{re.escape(name_words[0])}\b", re.I) if name_words else None

    hits: List[Dict[str, Any]] = []
    seen = set()
    for fn in daily_files[:4]:
        doc = load_json_safe(Path(fn), {})
        facts = (doc.get("facts") or []) + (doc.get("facts_since_last_brief") or [])
        for it in facts:
            if not isinstance(it, dict):
                continue
            tickers = [str(x).upper() for x in (it.get("tickers") or []) + (it.get("covered_tickers") or [])]
            blob = f"{it.get('subj', '')} {it.get('text', '')}"
            direct = (tk_u in tickers) or bool(tk_re.search(blob)) or (name_re and bool(name_re.search(blob)))
            if not direct:
                continue
            key = (it.get("date"), it.get("src"), it.get("text", "")[:80])
            if key in seen:
                continue
            seen.add(key)
            hits.append(it)
    hits.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
    return hits[:15]


# ── Inline SVG Chart Builders (Mensura Crimson/Ink/Gold Palette) ─────────────

def svg_price_chart(tk: str, bars: List[Dict[str, Any]], levels: List[Tuple[str, float]] = None) -> str:
    if len(bars) < 10:
        return ""
    sl = bars[-180:]
    closes = [b["close"] for b in sl]
    highs = [b["high"] for b in sl]
    lows = [b["low"] for b in sl]
    sma50 = basic_ta.sma([b["close"] for b in bars], 50)[-len(sl):]
    sma200 = basic_ta.sma([b["close"] for b in bars], 200)[-len(sl):]

    W, H = 640, 220
    pad_l, pad_r, pad_t, pad_b = 52, 16, 18, 28
    vals = [x for x in highs + lows + [v for v in sma50 + sma200 if v is not None]]
    lo, hi = min(vals), max(vals)
    if hi <= lo:
        hi = lo + 1.0
    span = hi - lo
    lo -= span * 0.05
    hi += span * 0.05

    def sx(i: int) -> float:
        return pad_l + (W - pad_l - pad_r) * i / max(1, len(sl) - 1)

    def sy(v: float) -> float:
        return pad_t + (H - pad_t - pad_b) * (1.0 - (v - lo) / (hi - lo))

    def poly(arr: List[Optional[float]]) -> str:
        pts = [f"{sx(i):.1f},{sy(v):.1f}" for i, v in enumerate(arr) if v is not None]
        return " ".join(pts)

    grid_lines = []
    for k in range(5):
        gv = lo + (hi - lo) * k / 4
        gy = sy(gv)
        grid_lines.append(
            f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{W - pad_r}" y2="{gy:.1f}" stroke="var(--hair)" stroke-width="0.7" stroke-dasharray="2,3"/>'
            f'<text x="{pad_l - 6}" y="{gy + 3:.1f}" text-anchor="end" font-size="9" fill="var(--soft)">${gv:,.1f}</text>'
        )

    level_lines = []
    for lbl, lv in (levels or [])[:4]:
        if lo <= lv <= hi:
            ly = sy(lv)
            level_lines.append(
                f'<line x1="{pad_l}" y1="{ly:.1f}" x2="{W - pad_r}" y2="{ly:.1f}" stroke="var(--gold)" stroke-width="0.9" stroke-dasharray="4,3"/>'
                f'<text x="{W - pad_r - 2}" y="{ly - 3:.1f}" text-anchor="end" font-size="8.5" fill="var(--gold)">{esc(lbl)} ${lv:,.2f}</text>'
            )

    # Area fill under price
    area_pts = f"{sx(0):.1f},{H - pad_b} " + poly(closes) + f" {sx(len(sl) - 1):.1f},{H - pad_b}"
    s50_pts = poly(sma50)
    s200_pts = poly(sma200)
    d_start, d_mid, d_end = sl[0]["date"], sl[len(sl) // 2]["date"], sl[-1]["date"]

    return f"""
<figure class="chart-box">
  <svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(tk)} price chart">
    {''.join(grid_lines)}
    {''.join(level_lines)}
    <polygon points="{area_pts}" fill="var(--red)" fill-opacity="0.08"/>
    {f'<polyline fill="none" stroke="var(--azure)" stroke-width="1.2" stroke-dasharray="4,2" points="{s200_pts}"/>' if s200_pts else ''}
    {f'<polyline fill="none" stroke="var(--gold)" stroke-width="1.3" points="{s50_pts}"/>' if s50_pts else ''}
    <polyline fill="none" stroke="var(--red)" stroke-width="1.9" points="{poly(closes)}"/>
    <circle cx="{sx(len(sl) - 1):.1f}" cy="{sy(closes[-1]):.1f}" r="3.2" fill="var(--red)"/>
    <text x="{pad_l}" y="{H - 8}" font-size="9" fill="var(--soft)">{esc(d_start)}</text>
    <text x="{(pad_l + W - pad_r)/2:.1f}" y="{H - 8}" text-anchor="middle" font-size="9" fill="var(--soft)">{esc(d_mid)}</text>
    <text x="{W - pad_r}" y="{H - 8}" text-anchor="end" font-size="9" fill="var(--soft)">{esc(d_end)}</text>
  </svg>
  <figcaption class="cap"><b>{esc(tk)} Daily Close ({len(sl)} sessions)</b> — Crimson: close (${closes[-1]:,.2f}) · Gold: 50-DMA · Azure dashed: 200-DMA.</figcaption>
</figure>"""


def svg_ratio_chart(tk: str, ratio_pts: List[Tuple[str, float]], denom_label: str, unit: str) -> str:
    if len(ratio_pts) < 10:
        return ""
    sl = ratio_pts[-260:]
    vals = [v for _, v in sl]
    lo, hi = min(vals), max(vals)
    if hi <= lo:
        hi = lo + 1e-6
    W, H = 640, 145
    pad_l, pad_r, pad_t, pad_b = 56, 16, 14, 24

    def sx(i: int) -> float:
        return pad_l + (W - pad_l - pad_r) * i / max(1, len(sl) - 1)

    def sy(v: float) -> float:
        return pad_t + (H - pad_t - pad_b) * (1.0 - (v - lo) / (hi - lo))

    pts = " ".join(f"{sx(i):.1f},{sy(v):.1f}" for i, (_, v) in enumerate(sl))
    med = statistics.median(vals)
    my = sy(med)
    chg = ((vals[-1] / vals[0]) - 1.0) * 100.0 if vals[0] else 0.0
    return f"""
<figure class="chart-box">
  <svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(tk)} divided by {esc(denom_label)}">
    <line x1="{pad_l}" y1="{my:.1f}" x2="{W - pad_r}" y2="{my:.1f}" stroke="var(--hair)" stroke-width="0.9" stroke-dasharray="3,3"/>
    <text x="{pad_l - 6}" y="{sy(hi) + 4:.1f}" text-anchor="end" font-size="8.5" fill="var(--soft)">{hi:.4f}</text>
    <text x="{pad_l - 6}" y="{my + 3:.1f}" text-anchor="end" font-size="8.5" fill="var(--grey)">med {med:.4f}</text>
    <text x="{pad_l - 6}" y="{sy(lo) + 3:.1f}" text-anchor="end" font-size="8.5" fill="var(--soft)">{lo:.4f}</text>
    <polyline fill="none" stroke="var(--gold)" stroke-width="1.8" points="{pts}"/>
    <circle cx="{sx(len(sl) - 1):.1f}" cy="{sy(vals[-1]):.1f}" r="3" fill="var(--gold)"/>
    <text x="{pad_l}" y="{H - 6}" font-size="8.5" fill="var(--soft)">{esc(sl[0][0])}</text>
    <text x="{W - pad_r}" y="{H - 6}" text-anchor="end" font-size="8.5" fill="var(--soft)">{esc(sl[-1][0])} ({chg:+.1f}% over window)</text>
  </svg>
  <figcaption class="cap"><b>Hard-Asset Ratio: {esc(tk)} ÷ {esc(denom_label)} ({esc(unit)})</b> — Latest {vals[-1]:.4f} {esc(unit)} vs. window median {med:.4f}.</figcaption>
</figure>"""


def svg_hbars(title: str, rows: List[Tuple[str, float, bool]], fmt_fn, median_val: Optional[float] = None) -> str:
    clean = [(lbl, float(val), hi) for lbl, val, hi in rows if num(val) is not None]
    if not clean:
        return ""
    mx = max(abs(v) for _, v, _ in clean) or 1.0
    row_h = 22
    pad_l, pad_r, pad_t = 110, 68, 12
    W = 640
    H = pad_t + len(clean) * row_h + 16
    bar_w = W - pad_l - pad_r
    elems = []
    if median_val is not None and median_val > 0 and median_val <= mx:
        mx_x = pad_l + bar_w * (median_val / mx)
        elems.append(f'<line x1="{mx_x:.1f}" y1="4" x2="{mx_x:.1f}" y2="{H - 12}" stroke="var(--azure)" stroke-width="1.1" stroke-dasharray="3,2"/>')
    for i, (lbl, val, is_subject) in enumerate(clean):
        y = pad_t + i * row_h
        w = max(2.0, bar_w * (abs(val) / mx))
        fill = "var(--red)" if is_subject else "var(--grey)"
        fw = "700" if is_subject else "400"
        elems.append(
            f'<text x="{pad_l - 8}" y="{y + 13}" text-anchor="end" font-size="9.5" font-weight="{fw}" fill="var(--ink)">{esc(lbl)}</text>'
            f'<rect x="{pad_l}" y="{y + 3}" width="{w:.1f}" height="12" rx="1.5" fill="{fill}" fill-opacity="{0.92 if is_subject else 0.55}"/>'
            f'<text x="{pad_l + w + 6:.1f}" y="{y + 13}" font-size="9.5" font-weight="{fw}" fill="var(--ink)">{esc(fmt_fn(val))}</text>'
        )
    return f"""
<figure class="chart-box">
  <svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(title)}">{''.join(elems)}</svg>
  <figcaption class="cap"><b>{esc(title)}</b>{f" · Azure dashed line: peer median ({fmt_fn(median_val)})" if median_val is not None else ""}</figcaption>
</figure>"""


def svg_eps_surprise(earnings: List[Dict[str, Any]]) -> str:
    pts = [e for e in earnings if num(e.get("surprise_pct")) is not None][-12:]
    if len(pts) < 2:
        return ""
    vals = [float(e["surprise_pct"]) for e in pts]
    mx = max(max(abs(v) for v in vals), 10.0)
    W, H = 640, 145
    pad_l, pad_r, pad_t, pad_b = 42, 16, 18, 28
    mid_y = pad_t + (H - pad_t - pad_b) / 2
    half_h = (H - pad_t - pad_b) / 2 - 4
    step = (W - pad_l - pad_r) / len(pts)
    bw = max(10.0, step * 0.62)
    elems = [f'<line x1="{pad_l}" y1="{mid_y:.1f}" x2="{W - pad_r}" y2="{mid_y:.1f}" stroke="var(--ink)" stroke-width="0.8"/>']
    for i, e in enumerate(pts):
        v = float(e["surprise_pct"])
        x = pad_l + i * step + (step - bw) / 2
        bh = abs(v) / mx * half_h
        y = mid_y - bh if v >= 0 else mid_y
        fill = "var(--up)" if v >= 0 else "var(--down)"
        lbl = str(e.get("report_date") or "")[:7]
        ty = y - 3 if v >= 0 else y + bh + 9
        elems.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{max(1.5, bh):.1f}" fill="{fill}" fill-opacity="0.82"/>'
            f'<text x="{x + bw/2:.1f}" y="{ty:.1f}" text-anchor="middle" font-size="8.2" fill="var(--ink)">{v:+.1f}%</text>'
            f'<text x="{x + bw/2:.1f}" y="{H - 8}" text-anchor="middle" font-size="8" fill="var(--soft)">{esc(lbl)}</text>'
        )
    return f"""
<figure class="chart-box">
  <svg viewBox="0 0 {W} {H}" role="img" aria-label="EPS Surprise History">{''.join(elems)}</svg>
  <figcaption class="cap"><b>Quarterly EPS Surprise vs. Consensus (last {len(pts)} reports)</b> — Green: beat · Crimson: miss.</figcaption>
</figure>"""


# ── Statement extraction helpers ─────────────────────────────────────────────

def stmt_pick(period_dict: Dict[str, Any], candidates: List[str]) -> Optional[float]:
    if not isinstance(period_dict, dict):
        return None
    for c in candidates:
        if c in period_dict and num(period_dict[c]) is not None:
            return num(period_dict[c])
    lower_map = {k.lower(): v for k, v in period_dict.items()}
    for c in candidates:
        if c.lower() in lower_map and num(lower_map[c.lower()]) is not None:
            return num(lower_map[c.lower()])
    return None


def compute_returns(bars: List[Dict[str, Any]], cpi_map: Dict[str, float]) -> Dict[str, Optional[float]]:
    if not bars:
        return {}
    last = bars[-1]
    last_c = last["close"]
    last_d = last["date"]
    out: Dict[str, Optional[float]] = {"close": last_c, "date": last_d}

    def back(n_days: int) -> Optional[float]:
        if len(bars) <= n_days:
            return None
        prev = bars[-(n_days + 1)]["close"]
        return ((last_c / prev) - 1.0) * 100.0 if prev else None

    out["1d"] = back(1)
    out["1w"] = back(5)
    out["1m"] = back(21)
    out["3m"] = back(63)
    out["6m"] = back(126)
    out["1y"] = back(252)
    out["5y"] = back(min(len(bars) - 1, 1260)) if len(bars) > 500 else None

    # YTD
    yr = last_d[:4]
    ytd_bars = [b for b in bars if b["date"].startswith(yr)]
    if ytd_bars and ytd_bars[0]["close"]:
        out["ytd"] = ((last_c / ytd_bars[0]["close"]) - 1.0) * 100.0

    # 52W hi/lo
    yr_slice = bars[-252:]
    out["hi52"] = max(b["high"] for b in yr_slice)
    out["lo52"] = min(b["low"] for b in yr_slice)

    # Real 1Y & 5Y return via CPI
    if cpi_map:
        cpi_dates = sorted(cpi_map.keys())
        cur_cpi = cpi_map.get(last_d[:7]) or (cpi_map[cpi_dates[-1]] if cpi_dates else None)
        if cur_cpi and len(bars) > 252:
            d1y = bars[-253]["date"][:7]
            c1y = cpi_map.get(d1y)
            if c1y and out.get("1y") is not None:
                infl_1y = cur_cpi / c1y
                out["1y_real_cpi"] = (((1.0 + out["1y"] / 100.0) / infl_1y) - 1.0) * 100.0
    return out


# ── Main Mensura HTML Renderer ───────────────────────────────────────────────

def render_brief_html(tk: str) -> Tuple[str, Dict[str, Any]]:
    tk_u = tk.strip().upper()
    safe_tk = tk_u.replace(":", "_")
    now_et = datetime.now(ZoneInfo("America/New_York"))
    today_str = now_et.strftime("%Y-%m-%d")
    today_pretty = now_et.strftime("%-d %B %Y")
    month_pretty = now_et.strftime("%B %Y")

    # 1. Load ALL data facets across energy-desk + Fincept + Breve
    brief_doc = load_json_safe(REPO_ROOT / "data" / "briefs" / "data" / f"{safe_tk}.json", {})
    fincept = brief_doc.get("fincept") if isinstance(brief_doc, dict) else {}
    if not isinstance(fincept, dict):
        fincept = {}

    profile = fincept.get("profile") if isinstance(fincept.get("profile"), dict) else {}
    ratios = fincept.get("ratios") if isinstance(fincept.get("ratios"), dict) else {}
    financials = fincept.get("financials") if isinstance(fincept.get("financials"), dict) else {}
    events = fincept.get("events") if isinstance(fincept.get("events"), dict) else {}
    peers_wrap = fincept.get("peers") if isinstance(fincept.get("peers"), dict) else {}
    peers_list = ((peers_wrap.get("comparison") or {}).get("peers") or []) if isinstance(peers_wrap.get("comparison"), dict) else []
    sec_raw = fincept.get("sec_filings") if isinstance(fincept.get("sec_filings"), dict) else {}
    sec_filings = sec_raw.get("data") if isinstance(sec_raw.get("data"), list) else []
    ins_raw = fincept.get("insider_trading") if isinstance(fincept.get("insider_trading"), dict) else {}
    insiders = ins_raw.get("data") if isinstance(ins_raw.get("data"), list) else []
    fincept_ticker_news = fincept.get("news") if isinstance(fincept.get("news"), list) else []

    summary_doc = load_json_safe(REPO_ROOT / "data" / "summary.json", {})
    series_map = (summary_doc.get("series") or {}) if isinstance(summary_doc, dict) else {}
    s_key = f"S_{safe_tk}"
    tabula_s = series_map.get(s_key) if isinstance(series_map.get(s_key), dict) else {}

    stocks_doc = load_json_safe(REPO_ROOT / "data" / "stocks.json", {})
    stock_meta = next((x for x in (stocks_doc.get("stocks") or []) if str(x.get("ticker", "")).upper() == tk_u), {})
    corp_snap_doc = load_json_safe(REPO_ROOT / "data" / "fincept" / "corporate_snapshot.json", {})
    corp_snap = (corp_snap_doc.get("stocks") or {}).get(tk_u, {}) if isinstance(corp_snap_doc, dict) else {}

    setups_doc = load_json_safe(REPO_ROOT / "data" / "setups.json", {})
    ticker_setups = [
        it for it in (setups_doc.get("items") or [])
        if isinstance(it, dict) and str(it.get("ticker") or it.get("key") or "").upper().replace("S_", "") == safe_tk
    ]

    fincept_global_news = (load_json_safe(REPO_ROOT / "data" / "news" / "fincept_news.json", {}).get("items") or [])
    feed_news = load_json_safe(REPO_ROOT / "data" / "news" / "feed.json", [])
    cpi_map = load_cpi_map()

    # Load daily bars (Tabula S_<TK>.csv) + Gold & WTI bars
    bars_dir = REPO_ROOT / "data" / "bars"
    bars = load_bars_csv(bars_dir / f"{s_key}.csv")
    if not bars:
        bars = load_bars_csv(bars_dir / f"{safe_tk}.csv")
    gold_bars = load_bars_csv(bars_dir / "GOLD.csv")
    wti_bars = load_bars_csv(bars_dir / "WTI.csv")

    # Run live TA & Tri-Peak Fractals & Pattern Charts if bars exist
    ta_info = basic_ta.analyze_series(tk_u, s_key, bars, universe=stock_meta.get("group") or "Desk", name=profile.get("companyName") or stock_meta.get("name") or tk_u) if len(bars) >= 30 else None
    tp_result = tri_peak_fractals.detect_tri_peaks(bars, window=180, span=3) if len(bars) >= 40 else None
    tp_svg = tri_peak_fractals.render_tri_peak_svg(tk_u, tp_result) if tp_result and (tp_result.get("tops") or tp_result.get("bottoms")) else ""

    # Pattern chart (Mercatuum color-coded synthesizer)
    pat_chart_meta = None
    pat_svg_inline = ""
    if bars:
        pat_out_dir = REPO_ROOT / "data" / "briefs" / "charts"
        pat_out_dir.mkdir(parents=True, exist_ok=True)
        try:
            pat_chart_meta = pattern_charts.build_pattern_chart(tk_u, str(bars_dir), str(pat_out_dir), window=120)
            if pat_chart_meta and pat_chart_meta.get("svg_path") and Path(pat_chart_meta["svg_path"]).exists():
                pat_svg_inline = Path(pat_chart_meta["svg_path"]).read_text(encoding="utf-8")
        except Exception:
            pat_chart_meta = None

    company_name = str(profile.get("companyName") or stock_meta.get("name") or corp_snap.get("name") or tk_u)
    sector = str(profile.get("sector") or "Energy")
    industry = str(profile.get("industry") or "")
    exchange = str(events.get("full_exchange_name") or profile.get("exchange") or "")
    group_lbl = str(stock_meta.get("group") or "Energy Desk")

    # Price & returns
    rets = compute_returns(bars, cpi_map)
    px = num(rets.get("close")) or num(profile.get("price")) or num(tabula_s.get("close"))
    px_date = rets.get("date") or tabula_s.get("date") or today_str
    chg_1d = num(rets.get("1d")) if rets.get("1d") is not None else num(tabula_s.get("chg_pct"))
    if chg_1d is None and peers_list:
        subj_peer = next((p for p in peers_list if str(p.get("symbol", "")).upper() == tk_u), None)
        if subj_peer:
            chg_1d = num(subj_peer.get("change_pct"))

    # Hard-asset ratios (TK / Gold and TK / WTI)
    gold_by_d = {b["date"]: b["close"] for b in gold_bars}
    wti_by_d = {b["date"]: b["close"] for b in wti_bars}
    gold_ratio_pts = [(b["date"], b["close"] / gold_by_d[b["date"]]) for b in bars if b["date"] in gold_by_d and gold_by_d[b["date"]] > 0]
    wti_ratio_pts = [(b["date"], b["close"] / wti_by_d[b["date"]]) for b in bars if b["date"] in wti_by_d and wti_by_d[b["date"]] > 0]
    gold_close = num((series_map.get("GOLD") or {}).get("close")) or (gold_bars[-1]["close"] if gold_bars else None)
    wti_close = num((series_map.get("WTI") or {}).get("close")) or (wti_bars[-1]["close"] if wti_bars else None)
    px_div_gold = (px / gold_close) if (px and gold_close) else None
    px_div_wti = (px / wti_close) if (px and wti_close) else None

    # Memoria letters mentioning TK
    memoria_hits = load_memoria_mentions(tk_u, company_name, sector)

    # Key ratios (with safe fallbacks)
    mcap = num(profile.get("marketCap")) or num(corp_snap.get("market_cap"))
    pe_ttm = num(ratios.get("peRatio")) or num(corp_snap.get("pe_trailing"))
    pe_fwd = num(ratios.get("forwardPE")) or num(corp_snap.get("pe_forward"))
    ev_ebitda = num(ratios.get("enterpriseToEbitda")) or num(corp_snap.get("ev_ebitda"))
    pb = num(ratios.get("priceToBook")) or num(corp_snap.get("pb"))
    ps = num(ratios.get("priceToSales"))
    div_yld = num(ratios.get("dividendYield")) or num(events.get("dividend_yield_pct")) or num(corp_snap.get("dividend_yield"))
    fcf_ps = num(ratios.get("freeCashFlowPerShare"))
    fcf_yield = (fcf_ps / px * 100.0) if (fcf_ps and px and px > 0) else None
    roe = num(ratios.get("returnOnEquity"))
    roa = num(ratios.get("returnOnAssets"))
    gross_m = num(ratios.get("grossMargin"))
    op_m = num(ratios.get("operatingMargin"))
    net_m = num(ratios.get("profitMargin"))
    d_to_e = num(ratios.get("debtToEquity"))
    beta = num(profile.get("beta"))
    next_earn = events.get("next_earnings") or corp_snap.get("next_earnings")

    # Peer medians (excluding subject)
    other_peers = [p for p in peers_list if str(p.get("symbol", "")).upper() != tk_u]
    def peer_med(field: str) -> Optional[float]:
        vs = [num(p.get(field)) for p in other_peers]
        vs = [v for v in vs if v is not None and v > 0]
        return statistics.median(vs) if vs else None

    med_pe = peer_med("pe")
    med_ev = peer_med("ev_ebitda")
    med_pb = peer_med("pb")
    med_om = peer_med("operating_margin")
    med_roe = peer_med("roe")

    # Earnings stats
    earn_hist = [e for e in (events.get("earnings") or []) if isinstance(e, dict) and (num(e.get("eps_actual")) is not None or num(e.get("eps_estimate")) is not None)]
    recent_earn = earn_hist[-8:]
    beats = sum(1 for e in recent_earn if (num(e.get("surprise_pct")) or 0) > 0)
    surps = [num(e.get("surprise_pct")) for e in recent_earn if num(e.get("surprise_pct")) is not None]
    avg_surp = statistics.mean(surps) if surps else None
    last_e = earn_hist[-1] if earn_hist else None

    # Build Executive Callout lines (§I)
    short_bullets = []
    if px is not None:
        line = f"Latest price: <strong>{fmt_money(px)}</strong> as of {esc(px_date)}"
        if chg_1d is not None:
            line += f" ({fmt_pct(chg_1d)} 1D)"
        if rets.get("ytd") is not None:
            line += f", {fmt_pct(rets['ytd'])} YTD"
        if rets.get("1y") is not None:
            line += f", {fmt_pct(rets['1y'])} 1Y"
        if mcap:
            line += f"; market cap <strong>{fmt_big_usd(mcap)}</strong>"
        if px_div_gold is not None:
            line += f"; hard-asset ratio <strong>{px_div_gold:.4f} oz gold</strong>"
        short_bullets.append(line + ". <em>[T/F]</em>")

    val_parts = []
    if pe_ttm is not None:
        val_parts.append(f"P/E {fmt_x(pe_ttm)}" + (f" vs. peer median {fmt_x(med_pe)}" if med_pe else ""))
    if pe_fwd is not None:
        val_parts.append(f"Fwd P/E {fmt_x(pe_fwd)}")
    if ev_ebitda is not None:
        val_parts.append(f"EV/EBITDA {fmt_x(ev_ebitda)}" + (f" vs. peer median {fmt_x(med_ev)}" if med_ev else ""))
    if pb is not None:
        val_parts.append(f"P/B {fmt_x(pb, 2)}")
    if fcf_yield is not None:
        val_parts.append(f"FCF yield {fcf_yield:.2f}%")
    if div_yld is not None:
        val_parts.append(f"dividend yield {div_yld:.2f}%")
    if val_parts:
        short_bullets.append("Valuation & cash yield: " + "; ".join(val_parts) + ". <em>[F]</em>")

    if op_m is not None or roe is not None:
        prof = []
        if gross_m is not None: prof.append(f"gross margin {fmt_pct(gross_m, is_ratio=True, signed=False)}")
        if op_m is not None: prof.append(f"operating margin {fmt_pct(op_m, is_ratio=True, signed=False)}")
        if net_m is not None: prof.append(f"net margin {fmt_pct(net_m, is_ratio=True, signed=False)}")
        if roe is not None: prof.append(f"ROE {fmt_pct(roe, is_ratio=True, signed=False)}")
        if d_to_e is not None: prof.append(f"D/E {d_to_e:.1f}%")
        short_bullets.append("Profitability & balance sheet: " + ", ".join(prof) + ". <em>[F]</em>")

    if last_e:
        short_bullets.append(
            f"Earnings track record: last reported EPS {fmt_money(last_e.get('eps_actual'))} vs. {fmt_money(last_e.get('eps_estimate'))} expected "
            f"({fmt_pct(last_e.get('surprise_pct'))} on {esc(fmt_date(last_e.get('report_date')))}); beat consensus in <strong>{beats} of last {len(recent_earn)}</strong> quarters"
            + (f" (avg surprise {avg_surp:+.1f}%)" if avg_surp is not None else "")
            + (f". Next earnings: <strong>{esc(fmt_date(next_earn))}</strong>" if next_earn else "")
            + ". <em>[F]</em>"
        )

    if ta_info:
        regime = ta_info.get("trend") or ta_info.get("regime") or ""
        rsi_v = num(ta_info.get("rsi14") or ta_info.get("rsi"))
        sigs = ta_info.get("signals") or []
        short_bullets.append(
            f"Technical & fractal posture: {esc(regime or 'computed from Tabula daily bars')}"
            + (f", RSI(14) {rsi_v:.0f}" if rsi_v is not None else "")
            + (f"; signals: {', '.join(esc(s) for s in sigs[:4])}" if sigs else "")
            + (f"; Tri-Peak Fractals: {len(tp_result.get('tops', []))} top / {len(tp_result.get('bottoms', []))} bottom" if tp_result else "")
            + ". <em>[T]</em>"
        )

    if ticker_setups:
        s_names = [str(x.get("setup") or x.get("pattern") or x.get("signal") or "setup") for x in ticker_setups[:3]]
        short_bullets.append(f"Active Tabula swing setups: {', '.join(esc(s) for s in s_names)}. <em>[T]</em>")

    if memoria_hits:
        short_bullets.append(f"Memoria inbox coverage: <strong>{len(memoria_hits)}</strong> recent newsletter/analyst mention(s) in Proton Mail (latest {esc(fmt_date(memoria_hits[0].get('date')))} from {esc(memoria_hits[0].get('src'))}). <em>[M]</em>")

    # ── Build Financial Statement Tables (§III) ──────────────────────────────
    inc_stmt = financials.get("income_statement") if isinstance(financials.get("income_statement"), dict) else {}
    bs_stmt = financials.get("balance_sheet") if isinstance(financials.get("balance_sheet"), dict) else {}
    cf_stmt = financials.get("cash_flow") if isinstance(financials.get("cash_flow"), dict) else {}
    periods = sorted(inc_stmt.keys(), reverse=True)[:5]

    fin_table_html = ""
    rev_bars_svg = ""
    if periods:
        hdrs = "".join(f'<th class="num">{esc(p[:4])}</th>' for p in periods)
        fin_rows_spec = [
            ("Total Revenue", inc_stmt, ["Total Revenue", "Operating Revenue"]),
            ("Gross Profit", inc_stmt, ["Gross Profit"]),
            ("EBITDA", inc_stmt, ["EBITDA", "Normalized EBITDA"]),
            ("Operating Income (EBIT)", inc_stmt, ["Operating Income", "EBIT"]),
            ("Net Income", inc_stmt, ["Net Income", "Net Income Common Stockholders", "Net Income From Continuing Operation Net Minority Interest"]),
            ("Operating Cash Flow", cf_stmt, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"]),
            ("Capital Expenditure", cf_stmt, ["Capital Expenditure", "Purchase Of PPE"]),
            ("Free Cash Flow", cf_stmt, ["Free Cash Flow"]),
            ("Dividends Paid", cf_stmt, ["Cash Dividends Paid", "Common Stock Dividend Paid"]),
            ("Share Buybacks", cf_stmt, ["Repurchase Of Capital Stock", "Common Stock Payments"]),
            ("Total Debt", bs_stmt, ["Total Debt"]),
            ("Net Debt", bs_stmt, ["Net Debt"]),
            ("Stockholders' Equity", bs_stmt, ["Stockholders Equity", "Common Stock Equity"]),
        ]
        body_rows = []
        fcf_chart_rows = []
        for label, src_stmt, keys in fin_rows_spec:
            vals = [stmt_pick(src_stmt.get(p, {}), keys) for p in periods]
            if not any(v is not None for v in vals):
                continue
            yoy = None
            if len(vals) >= 2 and vals[0] is not None and vals[1] not in (None, 0):
                yoy = ((vals[0] - vals[1]) / abs(vals[1])) * 100.0
            cells = "".join(f'<td class="num">{fmt_big_usd(v)}</td>' for v in vals)
            body_rows.append(f'<tr><td>{esc(label)}</td>{cells}<td class="num">{fmt_pct(yoy)}</td></tr>')
            if label == "Free Cash Flow":
                fcf_chart_rows = [(p[:4], vals[i], i == 0) for i, p in enumerate(periods) if vals[i] is not None]
        fin_table_html = f"""
<div class="bm-table-wrap"><table>
  <thead><tr><th>Line Item ($ Reported)</th>{hdrs}<th class="num">YoY</th></tr></thead>
  <tbody>{''.join(body_rows)}</tbody>
</table></div>
<p class="cap"><b>Source:</b> Fincept Terminal <code>yfinance_data.py financials</code> (fiscal years {esc(periods[-1][:4])}–{esc(periods[0][:4])}). [F]</p>"""
        if fcf_chart_rows:
            rev_bars_svg = svg_hbars(f"{tk_u} Annual Free Cash Flow by Fiscal Year", list(reversed(fcf_chart_rows)), fmt_big_usd)

    # ── Build Peer Comparison Table (§VI) ────────────────────────────────────
    peer_html = ""
    peer_ev_svg = ""
    if peers_list:
        p_rows = []
        ev_chart_rows = []
        for pr in peers_list:
            sym = str(pr.get("symbol") or "").upper()
            is_subj = sym == tk_u
            tr_cls = ' class="subject-row"' if is_subj else ""
            p_rows.append(
                f'<tr{tr_cls}>'
                f'<td><strong>{esc(sym)}</strong><br><span class="muted">{esc(str(pr.get("name") or "")[:28])}</span></td>'
                f'<td class="num">{fmt_money(pr.get("price"))}</td>'
                f'<td class="num">{fmt_big_usd(pr.get("market_cap_usd") or pr.get("market_cap"))}</td>'
                f'<td class="num">{fmt_x(pr.get("pe"))}</td>'
                f'<td class="num">{fmt_x(pr.get("forward_pe"))}</td>'
                f'<td class="num">{fmt_x(pr.get("ev_ebitda"))}</td>'
                f'<td class="num">{fmt_x(pr.get("pb"), 2)}</td>'
                f'<td class="num">{fmt_pct(pr.get("operating_margin"), is_ratio=True, signed=False)}</td>'
                f'<td class="num">{fmt_pct(pr.get("roe"), is_ratio=True, signed=False)}</td>'
                f'<td class="num">{fmt_pct(pr.get("dividend_yield_pct"), signed=False)}</td>'
                f'</tr>'
            )
            if num(pr.get("ev_ebitda")) is not None:
                ev_chart_rows.append((sym, float(pr["ev_ebitda"]), is_subj))
        p_rows.append(
            f'<tr class="median-row"><td><em>Peer Median (ex-{esc(tk_u)})</em></td>'
            f'<td class="num">—</td><td class="num">—</td>'
            f'<td class="num">{fmt_x(med_pe)}</td><td class="num">{fmt_x(peer_med("forward_pe"))}</td>'
            f'<td class="num">{fmt_x(med_ev)}</td><td class="num">{fmt_x(med_pb, 2)}</td>'
            f'<td class="num">{fmt_pct(med_om, is_ratio=True, signed=False)}</td>'
            f'<td class="num">{fmt_pct(med_roe, is_ratio=True, signed=False)}</td>'
            f'<td class="num">{fmt_pct(peer_med("dividend_yield_pct"), signed=False)}</td></tr>'
        )
        peer_html = f"""
<div class="bm-table-wrap"><table>
  <thead><tr><th>Peer</th><th class="num">Price</th><th class="num">Mkt Cap</th><th class="num">P/E</th><th class="num">Fwd P/E</th><th class="num">EV/EBITDA</th><th class="num">P/B</th><th class="num">Op Mgn</th><th class="num">ROE</th><th class="num">Div Yld</th></tr></thead>
  <tbody>{''.join(p_rows)}</tbody>
</table></div>"""
        if ev_chart_rows:
            peer_ev_svg = svg_hbars(f"EV/EBITDA Multiple: {tk_u} vs. Auto-Matched Peers", ev_chart_rows, lambda v: f"{v:.1f}x", median_val=med_ev)

    # ── Earnings & Dividend History (§VII) ───────────────────────────────────
    earn_rows_html = ""
    if earn_hist:
        rows_e = []
        for e in reversed(earn_hist[-12:]):
            rows_e.append(
                f'<tr><td>{esc(fmt_date(e.get("report_date")))}</td>'
                f'<td class="num">{fmt_money(e.get("eps_estimate"))}</td>'
                f'<td class="num">{fmt_money(e.get("eps_actual"))}</td>'
                f'<td class="num">{fmt_pct(e.get("surprise_pct"))}</td>'
                f'<td>{esc(e.get("date_source") or "reported")}</td></tr>'
            )
        earn_rows_html = f"""
<div class="bm-table-wrap"><table>
  <thead><tr><th>Report Date</th><th class="num">EPS Est.</th><th class="num">EPS Actual</th><th class="num">Surprise</th><th>Source</th></tr></thead>
  <tbody>{''.join(rows_e)}</tbody>
</table></div>"""

    # ── SEC Filings & Insiders (§IX) ─────────────────────────────────────────
    key_forms = [f for f in sec_filings if isinstance(f, dict) and str(f.get("form") or "").upper() in {"10-K", "10-Q", "8-K", "20-F", "6-K", "DEF 14A", "S-3", "SC 13G", "SC 13D"}][:15]
    if not key_forms:
        key_forms = [f for f in sec_filings if isinstance(f, dict)][:12]
    sec_rows_html = ""
    if key_forms:
        srows = []
        for fl in key_forms:
            url = fl.get("url") or fl.get("filingUrl") or fl.get("document_url") or ""
            acc = str(fl.get("accessionNumber") or "")
            doc_desc = str(fl.get("primaryDocDescription") or fl.get("primaryDocument") or acc)
            link = f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(doc_desc[:56])}</a>' if url else esc(doc_desc[:56])
            srows.append(f'<tr><td>{esc(fmt_date(fl.get("filingDate")))}</td><td><strong>{esc(fl.get("form"))}</strong></td><td>{esc(fmt_date(fl.get("reportDate")))}</td><td>{link}</td></tr>')
        sec_rows_html = f"""
<div class="bm-table-wrap"><table>
  <thead><tr><th>Filed</th><th>Form</th><th>Period</th><th>Document [V]</th></tr></thead>
  <tbody>{''.join(srows)}</tbody>
</table></div>"""

    ins_rows_html = ""
    if insiders:
        irows = []
        for ins in insiders[:10]:
            if not isinstance(ins, dict):
                continue
            u = ins.get("filing_detail_url") or ins.get("document_url") or ""
            acc = str(ins.get("accession_number") or ins.get("accessionNumber") or "Form 4")
            lnk = f'<a href="{esc(u)}" target="_blank" rel="noopener">{esc(acc)}</a>' if u else esc(acc)
            irows.append(f'<tr><td>{esc(fmt_date(ins.get("filing_date")))}</td><td>{esc(fmt_date(ins.get("report_date")))}</td><td>{esc(ins.get("form") or "4")}</td><td>{lnk}</td></tr>')
        ins_rows_html = f"""
<h3>Recent SEC Form 4 Insider Filings</h3>
<div class="bm-table-wrap"><table>
  <thead><tr><th>Filed</th><th>Report Date</th><th>Form</th><th>EDGAR Filing [V]</th></tr></thead>
  <tbody>{''.join(irows)}</tbody>
</table></div>"""

    # ── Consolidated News: Fincept + Wire + Memoria (§X) ─────────────────────
    unified_news: List[Dict[str, Any]] = []
    seen_n = set()

    def push_news(date_s: str, title: str, src: str, url: str, tag: str, summary: str = "") -> None:
        key = url or title[:70].lower()
        if not title or key in seen_n:
            return
        seen_n.add(key)
        unified_news.append({"date": fmt_date(date_s), "title": title, "src": src, "url": url, "tag": tag, "summary": summary})

    for m in memoria_hits:
        push_news(m.get("date", ""), f"{m.get('subj', '')}: {m.get('text', '')[:160]}", m.get("src", "Memoria"), "", "[M]")
    for n in fincept_ticker_news:
        push_news(n.get("published", ""), n.get("title", ""), n.get("source", "Fincept"), n.get("url", ""), "[F]", n.get("summary", ""))
    for n in fincept_global_news:
        if isinstance(n, dict) and (str(n.get("ticker") or "").upper() == tk_u or tk_u in [str(x).upper() for x in (n.get("tickers") or [])]):
            push_news(n.get("published", ""), n.get("title", ""), n.get("source", "Fincept"), n.get("url", ""), "[F]", n.get("summary", ""))
    for n in (feed_news if isinstance(feed_news, list) else []):
        if isinstance(n, dict) and tk_u in [str(x).upper() for x in (n.get("tickers") or [])]:
            push_news(n.get("ts", ""), n.get("summary") or n.get("text", ""), n.get("tier") or n.get("handle") or "Wire", n.get("url", ""), "[S]")

    unified_news.sort(key=lambda x: x["date"], reverse=True)
    news_rows_html = ""
    if unified_news:
        nrows = []
        for it in unified_news[:22]:
            ttl = f'<a href="{esc(it["url"])}" target="_blank" rel="noopener">{esc(it["title"])}</a>' if it["url"] else esc(it["title"])
            nrows.append(f'<tr><td>{esc(it["date"])}</td><td>{ttl}</td><td>{esc(it["src"])} <span class="tk">{esc(it["tag"])}</span></td></tr>')
        news_rows_html = f"""
<div class="bm-table-wrap"><table>
  <thead><tr><th>Date</th><th>Headline / Read-Through</th><th>Source</th></tr></thead>
  <tbody>{''.join(nrows)}</tbody>
</table></div>"""

    # ── Technical & TA Table (§V) ────────────────────────────────────────────
    ta_rows_html = ""
    if ta_info or pat_chart_meta or tp_result:
        trows = []
        if ta_info:
            for lbl, val in [
                ("Trend / Regime", ta_info.get("trend") or ta_info.get("regime")),
                ("RSI (14)", fmt_num(ta_info.get("rsi14") or ta_info.get("rsi"), 1)),
                ("ATR (14) % of Price", fmt_pct(ta_info.get("atr_pct"), signed=False)),
                ("50-Day SMA", fmt_money(ta_info.get("sma50"))),
                ("200-Day SMA", fmt_money(ta_info.get("sma200"))),
                ("Distance vs. 200-DMA", fmt_pct(ta_info.get("dist_sma200_pct") or ta_info.get("vs_sma200_pct"))),
                ("Signals Detected", ", ".join(ta_info.get("signals") or []) or "None"),
            ]:
                if val not in (None, "", "—"):
                    trows.append(f"<tr><td>{esc(lbl)}</td><td>{val}</td></tr>")
        if tabula_s.get("fi") is not None:
            trows.append(f'<tr><td>Tabula Force Index</td><td>{fmt_num(tabula_s.get("fi"), 2)}</td></tr>')
        if tp_result:
            tops = tp_result.get("tops") or []
            bots = tp_result.get("bottoms") or []
            trows.append(f"<tr><td>Tri-Peak Fractals (180d)</td><td>{len(tops)} top pattern(s), {len(bots)} bottom pattern(s)</td></tr>")
        if trows:
            ta_rows_html = f"""
<div class="bm-table-wrap"><table>
  <thead><tr><th>Technical Metric</th><th>Reading [T]</th></tr></thead>
  <tbody>{''.join(trows)}</tbody>
</table></div>"""

    # ── Caveats & Watchlist (§XI) ────────────────────────────────────────────
    caveats = []
    if beta is not None and beta < 0.35:
        caveats.append(f"Low reported beta ({beta:.2f}) artificially depresses CAPM cost of equity in default DCF models — cross-check intrinsic value with a 0.6–0.9 energy-sector beta and +100–200 bps discount-rate sensitivity.")
    if pe_ttm is not None and med_pe is not None and pe_ttm > med_pe * 1.1:
        caveats.append(f"Valuation premium: {tk_u} trades at {pe_ttm:.1f}x trailing P/E ({((pe_ttm/med_pe)-1)*100:+.1f}% vs. peer median {med_pe:.1f}x); multiple compression is a key downside vector if earnings growth stalls.")
    if ev_ebitda is not None and med_ev is not None and ev_ebitda > med_ev * 1.1:
        caveats.append(f"EV/EBITDA sits at {ev_ebitda:.1f}x vs. peer median {med_ev:.1f}x ({((ev_ebitda/med_ev)-1)*100:+.1f}%).")
    caveats.append("2020 artifact warning: collapsed pandemic commodity/PPI readings distort multi-year real-terms comparisons; flag rather than smooth.")
    caveats.append("Output-price deflators partly remove the commodity cycle itself; quote real-terms direction with greater confidence than exact magnitude.")

    watch_items = []
    if next_earn:
        watch_items.append(f"Next earnings catalyst: <strong>{esc(fmt_date(next_earn))}</strong>" + (f" (last surprise {fmt_pct(last_e.get('surprise_pct'))})." if last_e else "."))
    if events.get("ex_dividend_date"):
        watch_items.append(f"Dividend calendar: ex-dividend {esc(fmt_date(events.get('ex_dividend_date')))}, annual rate {fmt_money(events.get('dividend_rate'))} (yield {fmt_pct(div_yld, signed=False)}).")
    if rets.get("hi52") and rets.get("lo52") and px:
        watch_items.append(f"52-week price frame: {fmt_money(rets['lo52'])} low to {fmt_money(rets['hi52'])} high (current close {((px/rets['hi52'])-1)*100:+.1f}% from 52W high).")
    if px_div_gold is not None:
        watch_items.append(f"Hard-asset benchmark: {tk_u} / Gold at {px_div_gold:.4f} oz" + (f", {tk_u} / WTI at {px_div_wti:.2f} bbl" if px_div_wti else "") + ".")
    if sec_filings:
        watch_items.append(f"Latest SEC filing on record: Form {esc(sec_filings[0].get('form'))} filed {esc(fmt_date(sec_filings[0].get('filingDate')))}.")

    # ── Assemble full Mensura HTML document ──────────────────────────────────
    price_levels = []
    if rets.get("hi52"): price_levels.append(("52W Hi", rets["hi52"]))
    if rets.get("lo52"): price_levels.append(("52W Lo", rets["lo52"]))

    title_initial = esc(company_name[:1])
    title_rest = esc(company_name[1:])

    html_doc = f"""<!DOCTYPE html>
<html lang="en" data-theme="mensura">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(company_name)} ({esc(tk_u)}) — Mensura Stock Brief ({esc(month_pretty)})</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,500;0,600;0,700;1,400&family=IM+FELL+English+SC&family=UnifrakturMaguntia&display=swap" rel="stylesheet">
<style>
:root{{
  --paper:#F7F0DE; --surface:#FDFAF2; --ink:#22190F; --soft:#5A4E3E; --grey:#9C9077;
  --hair:#D9CBAE; --red:#A11A1E; --red-hover:#7F1418; --tint:#F1E3CF; --azure:#1E4E8C;
  --gold:#A97C36; --up:#1B6E41; --down:#A11A1E;
  --bm-font-size:11.3pt; --bm-line-height:1.45; --bm-max-width:6.6in;
}}
:root[data-theme="nocturne"]{{
  --paper:#0B1528; --surface:#12213D; --ink:#EEF4FC; --soft:#A8C0DC; --grey:#7F9BBF;
  --hair:#274470; --red:#DFB668; --red-hover:#C89C4B; --tint:#12213D; --azure:#56A8DC;
  --gold:#DFB668; --up:#5FD394; --down:#F08277; color-scheme:dark;
}}
@page{{size:Letter;margin:.45in}}
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;background:var(--paper);color:var(--ink);overflow-x:clip}}
:root[data-theme="nocturne"] body{{background:radial-gradient(ellipse 82% 42% at 50% 0%,#182D52 0%,#0B1528 68%) fixed;background-color:#0B1528}}
body{{font:var(--bm-font-size)/var(--bm-line-height) "EB Garamond",Garamond,Georgia,serif;font-variant-numeric:oldstyle-nums;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.frame{{position:fixed;inset:.28in;border:2.4px solid var(--red);pointer-events:none;z-index:0}}
.frame::after{{content:"";position:absolute;inset:5px;border:.8px solid var(--red)}}
.frame i{{position:absolute;width:9px;height:9px;background:var(--red);transform:rotate(45deg)}}
.frame i:nth-child(1){{top:-6px;left:-6px}}.frame i:nth-child(2){{top:-6px;right:-6px}}.frame i:nth-child(3){{bottom:-6px;left:-6px}}.frame i:nth-child(4){{bottom:-6px;right:-6px}}
:root[data-theme="nocturne"] .frame::after{{border-color:var(--azure)}}
main{{position:relative;z-index:1;max-width:var(--bm-max-width);margin:0 auto;padding:.78in .22in .85in}}
.rh{{display:flex;justify-content:space-between;align-items:baseline;gap:12px;font:9pt/1.2 "IM FELL English SC",serif;letter-spacing:.06em;text-transform:lowercase;color:var(--soft);margin-bottom:.28in}}
.toolbar{{display:flex;justify-content:flex-end;gap:8px;margin-bottom:.12in}}
.btn{{font:400 8.8pt/1.2 "IM FELL English SC",serif;letter-spacing:.05em;padding:4px 10px;border:1px solid var(--red);background:transparent;color:var(--red);cursor:pointer;border-radius:2px;text-decoration:none}}
.btn:hover{{background:var(--red);color:var(--paper)}}
.mast{{text-align:center;margin-bottom:.26in}}
.mast h1{{font:400 34pt/1.08 "UnifrakturMaguntia",serif;color:var(--ink);margin:.08in 0 .04in}}
.mast h1 .ini{{color:var(--red)}}
.mast .sub{{font:400 11.5pt/1.3 "IM FELL English SC",serif;color:var(--soft);letter-spacing:.05em}}
.mast .date{{color:var(--red);font-size:10pt;margin-top:.05in}}
.epi{{font-style:italic;text-align:center;font-size:10.3pt;line-height:1.38;margin:.12in auto 0;max-width:5.4in}}
.epi span{{display:block;font:normal 8.8pt/1.3 "IM FELL English SC",serif;color:var(--red);margin-top:2px}}
h2{{font:500 15pt/1.22 "EB Garamond",serif;color:var(--red);margin:.32in 0 .06in;border-bottom:.7px solid var(--hair);padding-bottom:3px;break-after:avoid}}
h2 em{{display:block;font:italic 10.5pt/1.3 "EB Garamond",serif;color:var(--soft);margin-top:1px}}
h3{{font:400 11pt/1.28 "IM FELL English SC",serif;color:var(--red);letter-spacing:.04em;margin:.2in 0 .05in;break-after:avoid}}
.lead{{text-align:justify;hyphens:auto}}
.lead::first-letter{{float:left;font:400 38pt/.82 "UnifrakturMaguntia",serif;color:var(--red);padding:.04in .07in 0 0}}
p{{margin:.07in 0;text-align:justify;hyphens:auto}}
a{{color:inherit;text-decoration:underline;text-decoration-color:var(--hair);text-underline-offset:2px}}
a:hover{{text-decoration-color:var(--red)}}
.kpi-grid{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:.16in 0}}
.kpi{{background:var(--surface);border:1px solid var(--hair);padding:7px 9px}}
.kpi .kl{{display:block;font:400 8.2pt/1.2 "IM FELL English SC",serif;color:var(--soft);letter-spacing:.04em}}
.kpi .kv{{display:block;font:600 12.5pt/1.25 "EB Garamond",serif;color:var(--ink);font-variant-numeric:tabular-nums lining-nums;margin-top:2px}}
.kpi .ks{{display:block;font-size:8.6pt;color:var(--grey);margin-top:1px}}
.optio{{border:3.2px double var(--red);padding:.13in .16in;margin:.15in 0;break-inside:avoid;background:var(--surface)}}
:root[data-theme="nocturne"] .optio{{border-color:var(--gold)}}
.optio h3{{margin:0 0 .05in;font-size:10.5pt}}
.exemplum{{background:var(--tint);padding:.11in .15in;margin:.12in 0;border-left:2.5px solid var(--red)}}
.bm-table-wrap{{width:100%;overflow-x:auto}}
table{{width:100%;border-collapse:collapse;margin:.1in 0 .05in;font-size:9.6pt;line-height:1.32;font-variant-numeric:tabular-nums lining-nums}}
thead th{{font:400 8.6pt/1.25 "IM FELL English SC",serif;text-align:left;vertical-align:bottom;border-top:1.3px solid var(--ink);border-bottom:.6px solid var(--ink);padding:5px 5px;letter-spacing:.03em}}
td{{padding:4.5px 5px;vertical-align:top;border-bottom:.4px solid var(--hair)}}
td:first-child{{color:var(--red)}}
th.num,td.num{{text-align:right;white-space:nowrap}}
tbody tr:last-child td{{border-bottom:1.3px solid var(--ink)}}
tr.subject-row td{{background:var(--tint);font-weight:600}}
tr.median-row td{{border-top:1px solid var(--ink);color:var(--soft)}}
.pos{{color:var(--up);font-weight:600}}.neg{{color:var(--down);font-weight:600}}
.muted{{color:var(--soft);font-size:8.6pt}}
.tk{{display:inline-block;font:400 8.2pt/1.2 "IM FELL English SC",serif;color:var(--red);letter-spacing:.04em;margin-left:3px}}
.cap{{font-size:9.2pt;line-height:1.35;margin:.04in 0 .12in;color:var(--soft);text-align:left}}.cap b{{font:400 9.2pt "IM FELL English SC",serif;color:var(--red)}}
.chart-box{{margin:.14in 0;padding:8px 8px 2px;background:var(--surface);border:1px solid var(--hair);break-inside:avoid}}
.chart-box svg{{display:block;width:100%;height:auto}}
ul.clean{{margin:.06in 0;padding-left:.22in}} ul.clean li{{margin:.05in 0;text-align:justify}}
ol.items{{list-style:none;padding:0;margin:.06in 0;counter-reset:n}}
ol.items li{{counter-increment:n;position:relative;padding-left:.32in;margin:.08in 0;break-inside:avoid;text-align:justify}}
ol.items li::before{{content:counter(n,lower-roman)".";position:absolute;left:0;top:.03em;width:.26in;text-align:right;color:var(--grey);font-size:9.5pt}}
.fin{{text-align:center;margin-top:.34in;font-size:16pt;color:var(--red)}}
@media (max-width:640px){{.frame{{inset:.12in}}.kpi-grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}main{{padding:.48in .24in .6in}}.mast h1{{font-size:24pt}}}}
@media print{{.toolbar{{display:none}}.frame{{position:fixed}}}}
</style>
</head>
<body>
<div class="frame" aria-hidden="true"><i></i><i></i><i></i><i></i></div>
<main data-ticker="{esc(tk_u)}" data-date="{esc(today_str)}">
  <div class="toolbar">
    <button type="button" class="btn" id="theme-btn">Nocturne</button>
    <button type="button" class="btn" onclick="window.print()">Print / PDF</button>
    <a class="btn" href="../../">Energy Desk</a>
  </div>
  <div class="rh">
    <span>dmic7995 · energy desk — mensura stock dossier</span>
    <span>{esc(tk_u)} · {esc(today_pretty)}</span>
  </div>
  <header class="mast">
    <svg width="88" height="14" viewBox="0 0 88 14"><line x1="0" y1="7" x2="36" y2="7"/><circle cx="44" cy="7" r="3"/><line x1="52" y1="7" x2="88" y2="7"/></svg>
    <h1><span class="ini">{title_initial}</span>{title_rest}</h1>
    <div class="sub">{esc(tk_u)}{f" · {esc(exchange)}" if exchange else ""} · {esc(sector)}{f" — {esc(industry)}" if industry else ""} · {esc(group_lbl)}</div>
    <div class="date">Compiled {esc(today_pretty)} · Price as of {esc(px_date)} · Sources: Tabula Mercatuum, Fincept Terminal, SEC EDGAR, Memoria</div>
    <p class="epi" id="epi-q">Sed omnia in mensura, et numero, et pondere disposuisti.<span id="epi-r">Sap. xi. 21</span></p>
  </header>

  <section class="kpi-grid">
    <div class="kpi"><span class="kl">Share Price</span><span class="kv">{fmt_money(px)}</span><span class="ks">{fmt_pct(chg_1d)} 1D · {esc(px_date)}</span></div>
    <div class="kpi"><span class="kl">Market Cap</span><span class="kv">{fmt_big_usd(mcap)}</span><span class="ks">Beta {fmt_num(beta, 2)} · Div {fmt_pct(div_yld, signed=False)}</span></div>
    <div class="kpi"><span class="kl">P/E · EV/EBITDA</span><span class="kv">{fmt_x(pe_ttm)} · {fmt_x(ev_ebitda)}</span><span class="ks">Fwd P/E {fmt_x(pe_fwd)} · P/B {fmt_x(pb, 2)}</span></div>
    <div class="kpi"><span class="kl">Hard-Asset &amp; Cash</span><span class="kv">{f"{px_div_gold:.4f} oz Au" if px_div_gold else "—"}</span><span class="ks">{f"{px_div_wti:.2f} bbl WTI" if px_div_wti else "—"} · FCF/sh {fmt_money(fcf_ps)}</span></div>
  </section>

  <h2>I. The Short Version<em>Executive synthesis across Tabula prices, Fincept fundamentals, technicals, SEC filings, and Memoria letters.</em></h2>
  <div class="optio">
    <h3>Dossier Summary — {esc(tk_u)}</h3>
    <ol class="items">
      {''.join(f'<li>{b}</li>' for b in short_bullets)}
    </ol>
  </div>
  <p class="cap"><b>Provenance Tags:</b> <code>[V]</code> SEC EDGAR / primary filing · <code>[F]</code> Fincept Terminal scripts · <code>[T]</code> Tabula Mercatuum / TA engine · <code>[M]</code> Memoria Proton Mail letter · <code>[S]</code> secondary news/wire.</p>

  <h2>II. Corporate Profile &amp; Operating Footprint<em>Business description and structural metadata from Fincept Terminal.</em></h2>
  <p class="lead">{esc(profile.get("description") or f"{company_name} ({tk_u}) is tracked in the Energy Desk {group_lbl} universe.")}</p>
  <div class="bm-table-wrap"><table>
    <thead><tr><th>Attribute</th><th>Detail</th><th>Attribute</th><th>Detail</th></tr></thead>
    <tbody>
      <tr><td>Headquarters</td><td>{esc(', '.join(x for x in [profile.get('city'), profile.get('country')] if x) or '—')}</td><td>Exchange / Currency</td><td>{esc(exchange or '—')} / {esc(profile.get('currency') or events.get('currency') or 'USD')}</td></tr>
      <tr><td>Sector / Industry</td><td>{esc(sector)} · {esc(industry or '—')}</td><td>Employees</td><td>{f"{int(profile['employees']):,}" if num(profile.get('employees')) else '—'}</td></tr>
      <tr><td>Website</td><td>{f'<a href="{esc(profile["website"])}" target="_blank" rel="noopener">{esc(profile["website"])}</a>' if profile.get('website') else '—'}</td><td>Next Earnings</td><td><strong>{esc(fmt_date(next_earn))}</strong></td></tr>
    </tbody>
  </table></div>

  <h2>III. Financial Statements, Cash Flows &amp; Ratio Matrix<em>Multi-year reported income statement, cash generation, balance sheet, and Fincept quality ratios.</em></h2>
  {fin_table_html or '<p>No multi-year Fincept financial statements on file yet; run <code>fincept_brief_prep.py --tickers ' + esc(tk_u) + '</code>.</p>'}
  {rev_bars_svg}
  <h3>Profitability, Valuation &amp; Balance-Sheet Ratios</h3>
  <div class="bm-table-wrap"><table>
    <thead><tr><th>Valuation</th><th class="num">Value</th><th>Profitability</th><th class="num">Value</th><th>Balance Sheet &amp; Cash</th><th class="num">Value</th></tr></thead>
    <tbody>
      <tr><td>Trailing P/E</td><td class="num">{fmt_x(pe_ttm)}</td><td>Gross Margin</td><td class="num">{fmt_pct(gross_m, is_ratio=True, signed=False)}</td><td>Debt / Equity</td><td class="num">{fmt_num(d_to_e, 1)}%</td></tr>
      <tr><td>Forward P/E</td><td class="num">{fmt_x(pe_fwd)}</td><td>Operating Margin</td><td class="num">{fmt_pct(op_m, is_ratio=True, signed=False)}</td><td>Current / Quick</td><td class="num">{fmt_x(ratios.get("currentRatio"), 2)} / {fmt_x(ratios.get("quickRatio"), 2)}</td></tr>
      <tr><td>EV / EBITDA</td><td class="num">{fmt_x(ev_ebitda)}</td><td>Net Margin</td><td class="num">{fmt_pct(net_m, is_ratio=True, signed=False)}</td><td>FCF / Share</td><td class="num">{fmt_money(fcf_ps)}</td></tr>
      <tr><td>Price / Book</td><td class="num">{fmt_x(pb, 2)}</td><td>Return on Equity</td><td class="num">{fmt_pct(roe, is_ratio=True, signed=False)}</td><td>FCF Yield</td><td class="num">{fmt_pct(fcf_yield, signed=False)}</td></tr>
      <tr><td>Price / Sales · PEG</td><td class="num">{fmt_x(ps, 2)} · {fmt_num(ratios.get("pegRatio"), 2)}</td><td>Return on Assets</td><td class="num">{fmt_pct(roa, is_ratio=True, signed=False)}</td><td>Rev / Earn Growth</td><td class="num">{fmt_pct(ratios.get("revenueGrowth"), is_ratio=True)} / {fmt_pct(ratios.get("earningsGrowth"), is_ratio=True)}</td></tr>
    </tbody>
  </table></div>

  <h2>IV. Price Action, Tabula Mercatuum &amp; Hard-Asset Yardsticks<em>Nominal performance, CPI-deflated real return, and {esc(tk_u)} priced in Gold and WTI crude.</em></h2>
  <div class="bm-table-wrap"><table>
    <thead><tr><th>1D</th><th class="num">1W</th><th class="num">1M</th><th class="num">3M</th><th class="num">YTD</th><th class="num">1Y Nom.</th><th class="num">1Y Real (CPI)</th><th class="num">5Y Nom.</th><th class="num">52W Range</th></tr></thead>
    <tbody><tr>
      <td>{fmt_pct(rets.get("1d") if rets.get("1d") is not None else chg_1d)}</td>
      <td class="num">{fmt_pct(rets.get("1w"))}</td>
      <td class="num">{fmt_pct(rets.get("1m"))}</td>
      <td class="num">{fmt_pct(rets.get("3m"))}</td>
      <td class="num">{fmt_pct(rets.get("ytd"))}</td>
      <td class="num">{fmt_pct(rets.get("1y"))}</td>
      <td class="num">{fmt_pct(rets.get("1y_real_cpi"))}</td>
      <td class="num">{fmt_pct(rets.get("5y"))}</td>
      <td class="num">{fmt_money(rets.get("lo52"))} – {fmt_money(rets.get("hi52"))}</td>
    </tr></tbody>
  </table></div>
  {svg_price_chart(tk_u, bars, levels=price_levels) or '<p>No daily bars in <code>data/bars/' + esc(s_key) + '.csv</code> yet — run <code>mercatus.py update</code> to populate multi-year Tabula history for ' + esc(tk_u) + '.</p>'}
  {svg_ratio_chart(tk_u, gold_ratio_pts, "Gold", "oz Au")}
  {svg_ratio_chart(tk_u, wti_ratio_pts, "WTI Crude", "bbl WTI")}

  <h2>V. Technical Analysis, Mercatuum Pattern Scan &amp; Tri-Peak Fractals<em>Computed directly from Tabula daily bars via basic_ta.py, pattern_charts.py, and tri_peak_fractals.py.</em></h2>
  {ta_rows_html or '<p>Technical scan activates automatically once daily bars for ' + esc(tk_u) + ' are present in <code>data/bars/</code>.</p>'}
  {f'<figure class="chart-box">{pat_svg_inline}<figcaption class="cap"><b>Color-Coded Mercatuum Pattern Chart ({esc(tk_u)})</b> — synthesized from Tabula daily bars via <code>pattern_charts.py</code>. [T]</figcaption></figure>' if pat_svg_inline else ''}
  {f'<figure class="chart-box">{tp_svg}<figcaption class="cap"><b>Tri-Peak Fractal Scan ({esc(tk_u)}, 180-session window)</b> — via <code>tri_peak_fractals.py</code>. [T]</figcaption></figure>' if tp_svg else ''}

  <h2>VI. Peer Valuation &amp; Industry Positioning<em>Auto-matched industry peer comparison from Fincept equity_research_data.py.</em></h2>
  {peer_html or '<p>No peer comparison table on file yet.</p>'}
  {peer_ev_svg}

  <h2>VII. Earnings History, Dividends &amp; Upcoming Catalysts<em>Consensus EPS vs. reported actuals, surprise consistency, and capital-return schedule.</em></h2>
  {svg_eps_surprise(earn_hist)}
  {earn_rows_html or '<p>No quarterly earnings surprise history returned.</p>'}
  <div class="exemplum">
    <h3>Dividend &amp; Capital-Return Profile</h3>
    <p>Annual dividend rate: <strong>{fmt_money(events.get("dividend_rate"))}</strong> · Current yield: <strong>{fmt_pct(div_yld, signed=False)}</strong> · 5Y avg yield: <strong>{fmt_pct(events.get("five_year_avg_yield_pct"), signed=False)}</strong> · Payout ratio: <strong>{fmt_pct(events.get("payout_ratio"), is_ratio=True, signed=False)}</strong> · Ex-dividend: <strong>{esc(fmt_date(events.get("ex_dividend_date")))}</strong> · Pay date: <strong>{esc(fmt_date(events.get("dividend_pay_date")))}</strong>.</p>
  </div>

  <h2>VIII. Inflation-Adjusted &amp; Deflator Framework<em>Matching the right inflation yardstick to each analytical claim for {esc(tk_u)}.</em></h2>
  <div class="bm-table-wrap"><table>
    <thead><tr><th>Measure</th><th>What It Answers</th><th>When to Use for {esc(tk_u)}</th></tr></thead>
    <tbody>
      <tr><td>CPI (CPIAUCSL)</td><td>Purchasing power for shareholders</td><td>Dividends, buybacks, and real share-price returns</td></tr>
      <tr><td>Industry Output PPI</td><td>What the company's own output sells for</td><td>Separating volume/margin execution from commodity price swings</td></tr>
      <tr><td>Oilfield / Capex PPI</td><td>Drilling, steel, and equipment cost inflation</td><td>Testing whether CapEx buys real barrels/capacity or just inflation</td></tr>
      <tr><td>Gold / WTI Ratio</td><td>Hard-asset value in oz Au or bbl crude</td><td>Tabula Mercatuum's core hard-money cross-check ({f'{px_div_gold:.4f} oz Au' if px_div_gold else 'add GOLD bars'})</td></tr>
      <tr><td>FCF Yield vs. 10Y TIPS</td><td>Inflation-neutral real yield spread</td><td>Comparing {fmt_pct(fcf_yield, signed=False)} FCF yield directly to real Treasury yields</td></tr>
    </tbody>
  </table></div>

  <h2>IX. SEC EDGAR Filings &amp; Form 4 Insider Activity<em>Primary regulatory filings retrieved via Fincept sec_data.py.</em></h2>
  {sec_rows_html or '<p>No SEC EDGAR filings retrieved (foreign issuers file 20-F / 6-K or non-US exchange disclosures).</p>'}
  {ins_rows_html}

  <h2>X. Everything That Happened — News, Wire &amp; Memoria Letters<em>Unified timeline combining Fincept ticker news [F], Memoria Proton Mail letters [M], and Energy Desk wire [S].</em></h2>
  {news_rows_html or '<p>No recent news items logged for ' + esc(tk_u) + '.</p>'}

  <h2>XI. Corrections, What to Watch &amp; Falsification Criteria<em>Data-integrity checks and testable conditions that strengthen or weaken the thesis.</em></h2>
  <h3>Data-Integrity &amp; Model Caveats</h3>
  <ul class="clean">{''.join(f'<li>{esc(c)}</li>' for c in caveats)}</ul>
  <h3>Key Catalysts &amp; Levels to Watch</h3>
  <ol class="items">{''.join(f'<li>{w}</li>' for w in watch_items)}</ol>
  <div class="optio">
    <h3>Falsification (Stated So It Can Be Checked Later)</h3>
    <p>The constructive case for <strong>{esc(tk_u)}</strong> weakens if operating margins ({fmt_pct(op_m, is_ratio=True, signed=False)}) or FCF generation ({fmt_money(fcf_ps)}/sh) deteriorate in real terms, if {esc(tk_u)} loses relative ground in Gold/WTI terms, or if upcoming earnings ({esc(fmt_date(next_earn))}) break the beat streak ({beats}/{len(recent_earn)}). It strengthens if real-terms cash flow expands alongside multiple discipline relative to the peer median ({fmt_x(med_ev)} EV/EBITDA). <em>Research dossier for the author — not investment advice.</em></p>
  </div>

  <p class="fin">✠</p>
</main>
<script>
(() => {{
  const btn = document.getElementById('theme-btn');
  const eq = document.getElementById('epi-q');
  const apply = (mode) => {{
    document.documentElement.dataset.theme = mode;
    btn.textContent = mode === 'nocturne' ? 'Mensura' : 'Nocturne';
    eq.innerHTML = mode === 'nocturne'
      ? 'Signum magnum apparuit in caelo: mulier amicta sole, et luna sub pedibus eius.<span>Apoc. xii. 1</span>'
      : 'Sed omnia in mensura, et numero, et pondere disposuisti.<span>Sap. xi. 21</span>';
    try {{ localStorage.setItem('energy_desk_theme', mode); }} catch (_) {{}}
  }};
  try {{ apply(localStorage.getItem('energy_desk_theme') || 'mensura'); }} catch (_) {{}}
  btn.addEventListener('click', () => apply(document.documentElement.dataset.theme === 'nocturne' ? 'mensura' : 'nocturne'));
}})();
</script>
</body>
</html>
"""
    meta = {
        "ticker": tk_u,
        "name": company_name,
        "date": today_str,
        "price": px,
        "bars_count": len(bars),
        "peers_count": len(peers_list),
        "sec_count": len(sec_filings),
        "news_count": len(unified_news),
        "memoria_count": len(memoria_hits),
        "has_pattern_chart": bool(pat_svg_inline),
        "has_tri_peak": bool(tp_svg),
    }
    return html_doc, meta


def main() -> int:
    p = argparse.ArgumentParser(description="Render Mensura-styled comprehensive stock briefs.")
    p.add_argument("--tickers", nargs="+", required=True, help="Ticker(s), space or comma separated")
    p.add_argument("--out-dir", default="data/briefs/html", help="Output directory relative to repo root")
    args = p.parse_args()

    tickers: List[str] = []
    for chunk in args.tickers:
        for tk in chunk.split(","):
            if tk.strip():
                tickers.append(tk.strip().upper())

    out_dir = REPO_ROOT / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    total = len(tickers)
    for idx, tk in enumerate(tickers, 1):
        html_doc, meta = render_brief_html(tk)
        safe_tk = tk.replace(":", "_")
        out_path = out_dir / f"{safe_tk}.html"
        out_path.write_text(html_doc, encoding="utf-8")
        filled = int(20 * idx / max(1, total))
        bar = "█" * filled + "░" * (20 - filled)
        print(
            f"[{bar}] {idx}/{total} {tk:<6s} -> {out_path.relative_to(REPO_ROOT)} "
            f"(bars={meta['bars_count']} peers={meta['peers_count']} sec={meta['sec_count']} news={meta['news_count']} memoria={meta['memoria_count']})",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
