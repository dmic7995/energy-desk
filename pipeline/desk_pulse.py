#!/usr/bin/env python3
"""The Today tab's desk pulse: one question — what is unusual right now, and compared to what?

Joins files the desk already commits (no new fetches) into ``data/desk/pulse.json``: funding and the ON RRP
buffer, the next large cash drain, oil and equity implied volatility, the Treasury curve, last week's crude and
gas storage surprise, the 3-2-1 crack, energy breadth, whether energy is trading with oil, and the unusual
moves from ``data/markets/stats.json``. Each tile carries its value, its baseline (a percentile against its own
history, a normal, or a threshold fixed in a method file), a tone, its as-of date, its source file and the tab
that holds the detail. A missing input makes its tile say so; nothing is estimated.

tone: ``alert`` (outside a stated band), ``watch`` (near one), ``calm``, or ``none`` (no baseline).
Run: ``python3 pipeline/desk_pulse.py`` (site/build.py runs it after market_stats.py).
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "desk" / "pulse.json"
STALE_DAYS = 8          # a tile whose input is older than this (weekly series included) is marked stale


def _load(rel: str):
    p = ROOT / rel
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _ord(p: float) -> str:
    n = int(round(p * 100))
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def _pctl(history: list, value: float) -> float | None:
    xs = [x for x in history if isinstance(x, (int, float))]
    if len(xs) < 20 or value is None:
        return None
    return sum(1 for x in xs if x <= value) / len(xs)


def _tile(id_, label, value, sub, tone, as_of, source, jump, **extra):
    t = {"id": id_, "label": label, "value": value, "sub": sub, "tone": tone, "as_of": as_of, "source": source, "jump": jump}
    t.update({k: v for k, v in extra.items() if v is not None})
    return t


def _missing(id_, label, source, jump, why):
    return _tile(id_, label, "—", f"Not available: {why}", "none", None, source, jump, missing=True)


def funding_tiles() -> list[dict]:
    r = _load("data/liquidity/regime.json")
    src, jump = "data/liquidity/regime.json", "macro/liquidity"
    if not r:
        return [_missing("funding", "Funding", src, jump, "regime file missing"), _missing("buffer", "ON RRP buffer", src, jump, "regime file missing")]
    items = {i.get("key"): i for i in r.get("items", [])}
    st, th = r.get("state") or {}, r.get("thresholds") or {}
    sofr, iorb, gap = (items.get(k, {}).get("value") for k in ("sofr", "iorb", "sofr_iorb"))
    funding = str(st.get("funding") or "—")
    tone = "alert" if st.get("at_ceiling") else "watch" if "pressure" in funding else "calm"
    sub = (f"SOFR {sofr:.2f}% vs IORB {iorb:.2f}%: {'+' if gap >= 0 else '−'}{abs(gap):.0f} bp; pressure band from +{th.get('pressure_bp', 2):g} bp"
           if all(isinstance(x, (int, float)) for x in (sofr, iorb, gap)) else "; ".join(r.get("summary", [])[:1]))
    out = [_tile("funding", "Funding", funding[:1].upper() + funding[1:], sub, tone, r.get("as_of"), src, jump)]
    rrp = items.get("rrp", {}).get("value")
    thin, ample = th.get("rrp_thin_bn", 50), th.get("rrp_ample_bn", 200)
    if isinstance(rrp, (int, float)):
        tone = "alert" if rrp < thin else "watch" if rrp < ample else "calm"
        out.append(_tile("buffer", "ON RRP buffer", f"${rrp:,.1f} bn", f"{st.get('buffer', '')}: thin below ${thin:g} bn, ample above ${ample:g} bn (METHOD.md §3)".strip(": "),
                         tone, items["rrp"].get("as_of") or r.get("as_of"), src, jump))
    else:
        out.append(_missing("buffer", "ON RRP buffer", src, jump, "no ON RRP reading"))
    return out


def next_drain_tile() -> dict:
    c = _load("data/liquidity/calendar.json")
    src, jump = "data/liquidity/calendar.json", "macro/liquidity"
    if not c:
        return _missing("drain", "Largest cash drain ahead", src, jump, "calendar file missing")
    best = None
    for d in c.get("days", []):
        if d.get("past"):
            continue
        net = sum(e.get("net_bn") or 0 for e in d.get("events", []) if isinstance(e.get("net_bn"), (int, float)))
        labels = sorted({e.get("label") for e in d.get("events", []) if e.get("label")})
        if best is None or net > best[1]:
            best = (d, net, labels)
    if not best or best[1] <= 0:
        return _tile("drain", "Largest cash drain ahead", "None", "No net cash into the TGA in the sessions on the calendar", "calm", c.get("as_of"), src, jump)
    d, net, labels = best
    tone = "watch" if net >= 100 else "calm"
    return _tile("drain", "Largest cash drain ahead", f"+${net:,.0f} bn", f"{d.get('weekday', '')} {d.get('date')}: net into the TGA ({', '.join(labels) or 'unlabelled'}); above the line drains reserves",
                 tone, c.get("as_of"), src, jump)


def vol_tiles() -> list[dict]:
    v = _load("data/risk/volatility.json")
    src, jump = "data/risk/volatility.json", "macro/risk/volatility"
    if not v or not v.get("latest"):
        return [_missing("ovx", "Oil volatility (OVX)", src, jump, "volatility file missing"), _missing("vix", "Equity volatility (VIX)", src, jump, "volatility file missing")]
    L, out = v["latest"], []
    for key, label in (("ovx", "Oil volatility (OVX)"), ("vix", "Equity volatility (VIX)")):
        val, p, reg = L.get(key), L.get(f"{key}_pctl"), L.get(f"{key}_regime")
        if not isinstance(val, (int, float)):
            out.append(_missing(key, label, src, jump, "no reading"))
            continue
        tone = "none" if p is None else "alert" if p >= 0.9 else "watch" if p >= 0.75 else "calm"
        sub = f"{_ord(p)} percentile of the previous 5 years; regime {reg}" if p is not None else f"regime {reg}"
        out.append(_tile(key, label, f"{val:.1f}", sub, tone, v.get("as_of"), src, jump, pctl=round(p, 4) if p is not None else None))
    return out


def curve_tile() -> dict:
    c = _load("data/rates/curve.json")
    src, jump = "data/rates/curve.json", "macro/risk"
    h = (c or {}).get("history") or {}
    a, b = h.get("10Y") or [], h.get("2Y") or []
    # the same arithmetic as the Rates tab's curve-shape table (10-year less 2-year par), so the two agree
    s = [(x - y) if isinstance(x, (int, float)) and isinstance(y, (int, float)) else None for x, y in zip(a, b)] if a and len(a) == len(b) else (h.get("s10_2") or [])
    if not s or not isinstance(s[-1], (int, float)):
        return _missing("curve", "Curve: 10-year less 2-year", src, jump, "no curve history")
    now = s[-1] * 100.0
    dates = h.get("date") or []
    # ranked among the daily readings since 2018 (weekly before that), as the Rates tab ranks it
    since = [x for d, x in zip(dates, s) if d >= "2018-01-01"] if len(dates) == len(s) else s
    p = _pctl(since, s[-1])
    ago = None
    if len(dates) == len(s):   # the reading closest to four weeks before the last one
        cut = date.fromisoformat(dates[-1][:10]).toordinal() - 28
        back = [i for i, d in enumerate(dates) if date.fromisoformat(d[:10]).toordinal() <= cut]
        if back and isinstance(s[back[-1]], (int, float)):
            ago = s[back[-1]] * 100.0
    tone = "watch" if now < 0 else "calm"
    chg = f"; {'+' if now - ago >= 0 else '−'}{abs(now - ago):.0f} bp in four weeks" if ago is not None else ""
    sub = f"{_ord(p)} percentile of {len(since):,} daily readings since 2018{chg}" if p is not None else chg.strip("; ")
    return _tile("curve", "Curve: 10-year less 2-year", f"{'+' if now >= 0 else '−'}{abs(now):.0f} bp", sub + ("; inverted" if now < 0 else ""), tone, c.get("as_of"), src, jump,
                 pctl=round(p, 4) if p is not None else None)


def storage_tiles() -> list[dict]:
    e = _load("data/eia/analytics.json")
    src, jump = "data/eia/analytics.json", "energy/inventories"
    out = []
    for key, label, unit_div, unit in (("crude_commercial", "Crude stocks, last week", 1000.0, "MMbbl"), ("natural_gas_working", "Gas storage, last week", 1.0, "Bcf")):
        s = ((e or {}).get("surprise") or {}).get(key)
        if not s or not isinstance(s.get("change"), (int, float)):
            out.append(_missing(key, label, src, jump, "no EIA surprise for this series"))
            continue
        ch, nm, rk = s["change"] / unit_div, (s.get("norm_5y") or 0) / unit_div, s.get("rank_pct_same_week")
        sign = lambda x: ("+" if x >= 0 else "−") + f"{abs(x):,.1f}"
        tone = "none" if rk is None else "watch" if (rk >= 90 or rk <= 10) else "calm"
        kind = "build" if ch >= 0 else "draw"
        sub = f"{kind}; 5-year normal for the week {sign(nm)} {unit}"
        if rk is not None:
            sub += f"; percentile {rk:.0f} of the same week in {s.get('same_week_n')} years"
        out.append(_tile(key, label, f"{sign(ch)} {unit}", sub, tone, s.get("period"), src, jump, pctl=round(rk / 100.0, 4) if rk is not None else None))
    return out


def universe_tiles() -> list[dict]:
    u = _load("data/universe/analytics.json")
    src = "data/universe/analytics.json"
    if not u:
        return [_missing("breadth", "Energy breadth", src, "energy/universe/breadth", "analytics file missing")]
    out = []
    lat = ((u.get("breadth") or {}).get("latest") or {}).get("All")
    hist = (((u.get("breadth") or {}).get("sectors") or {}).get("All") or {}).get("pct_above_200d") or []
    if lat and isinstance(lat.get("pct_above_200d"), (int, float)):
        v = lat["pct_above_200d"]
        p = _pctl(hist, v)
        tone = "none" if p is None else "watch" if (p <= 0.1 or p >= 0.9) else "calm"
        sub = f"of {lat.get('members')} names above their 200-day; {_ord(p)} percentile of weeks since 2019; {lat.get('new_highs')} new highs, {lat.get('new_lows')} new lows" if p is not None else f"of {lat.get('members')} names above their 200-day"
        out.append(_tile("breadth", "Energy breadth", f"{v * 100:.0f}%", sub, tone, lat.get("date"), src, "energy/universe/breadth", pctl=round(p, 4) if p is not None else None))
    else:
        out.append(_missing("breadth", "Energy breadth", src, "energy/universe/breadth", "no breadth reading"))
    cr = (u.get("crack") or {}).get("latest") or {}
    if isinstance(cr.get("crack_321"), (int, float)):
        p = cr.get("pctile_5y")
        tone = "none" if p is None else "watch" if (p <= 0.1 or p >= 0.9) else "calm"
        sub = f"{_ord(p)} percentile of 5 years (range ${cr.get('min_5y')}–${cr.get('max_5y')})" if p is not None else "3-2-1, Gulf Coast"
        out.append(_tile("crack", "Refining margin (3-2-1)", f"${cr['crack_321']:.2f}/bbl", sub, tone, cr.get("date"), src, "energy/universe/refining", pctl=round(p, 4) if p is not None else None))
    reg = ((u.get("correlation") or {}).get("regimes") or {}).get("All") or {}
    segs = reg.get("segments") or []
    if reg.get("current") and segs:
        since = segs[-1].get("from")
        share = reg.get("oil_led_share")
        sub = f"led by {reg['current']} since {since}; oil-led in {share * 100:.0f}% of weeks since 2019" if isinstance(share, (int, float)) else f"since {since}"
        out.append(_tile("lead", "Energy trades with", "Oil" if reg["current"] == "oil" else "Equities", sub, "none", u.get("as_of"), src, "energy/universe/correlation"))
    return out


def unusual_tile() -> dict:
    m = _load("data/markets/stats.json")
    src, jump = "data/markets/stats.json", "markets/board"
    if not m:
        return _missing("unusual", "Unusual moves", src, jump, "market stats missing")
    u = m.get("unusual") or []
    z = m.get("unusual_z", 2.5)
    tone = "watch" if u else "calm"
    sub = f"series moved {z:g}σ or more against their own last 60 moves; listed below" if u else f"No series moved {z:g}σ or more on its last bar"
    return _tile("unusual", "Unusual moves", str(len(u)), sub,
                 tone, m.get("as_of"), src, jump, items=[{"key": x["key"], "z": x["z_1d"], "move": x["move_1d"], "unit": x["move_unit"]} for x in u[:12]])


def build(today: date | None = None) -> dict:
    today = today or datetime.now(timezone.utc).date()
    tiles = funding_tiles() + [next_drain_tile()] + vol_tiles() + [curve_tile()] + storage_tiles() + universe_tiles() + [unusual_tile()]
    for t in tiles:
        a = t.get("as_of")
        try:
            t["stale"] = bool(a) and (today - date.fromisoformat(str(a)[:10])).days > STALE_DAYS
        except ValueError:
            t["stale"] = False
    rank = {"alert": 0, "watch": 1, "calm": 2, "none": 3}
    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "question": "What is unusual right now, and compared to what?",
        "stale_days": STALE_DAYS,
        "counts": {k: sum(1 for t in tiles if t["tone"] == k) for k in rank},
        "tiles": tiles,
        "attention": [t["id"] for t in sorted(tiles, key=lambda t: rank.get(t["tone"], 9)) if t["tone"] in ("alert", "watch")],
    }


GROUPS = [   # three lists of four, side by side on a wide screen (site/src/tracker/desk_pulse.js binds the clicks)
    ("Money & rates", ["funding", "buffer", "drain", "curve"]),
    ("Risk & cross-asset", ["ovx", "vix", "unusual", "lead"]),
    ("Energy", ["crude_commercial", "natural_gas_working", "crack", "breadth"]),
]
TONE_WORD = {"alert": "Outside its band", "watch": "Near a band", "calm": "Inside its band", "none": ""}


NUMBER = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")


def headline(pulse: dict) -> tuple[str, str]:
    """(sentence, names) that open the Today page, said from the tiles' tones alone: no new reading, no advice."""
    tiles = pulse.get("tiles", [])
    out, near = ([t["label"] for t in tiles if t.get("tone") == k] for k in ("alert", "watch"))
    missing = sum(1 for t in tiles if t.get("missing"))
    word = lambda n: NUMBER[n] if n < len(NUMBER) else str(n)
    def count(n, of):
        return f"{word(n)} {'reading is' if n == 1 else 'readings are'} {of}"
    if out and near:
        s = f"{count(len(out), 'outside its band' if len(out) == 1 else 'outside their band')}, and {word(len(near))} {'is' if len(near) == 1 else 'are'} near one."
    elif out:
        s = f"{count(len(out), 'outside its band' if len(out) == 1 else 'outside their band')}."
    elif near:
        s = f"{count(len(near), 'near the edge of its band' if len(near) == 1 else 'near the edge of their band')}; none is outside."
    elif missing == len(tiles):
        s = "No readings are available."
    else:
        s = "Every reading that has a band is inside it."
    if missing and missing < len(tiles):
        s += f" {word(missing).capitalize()} {'is' if missing == 1 else 'are'} missing."
    names = [f"{k}: {' · '.join(v)}" for k, v in (("Outside", out), ("Near", near)) if v]
    return s[0].upper() + s[1:], "\n".join(names)


def render_html(pulse: dict) -> tuple[str, str]:
    """The pulse as HTML for site/build.py to write into the page, so it paints with the page (no layout shift).
    Returns (meta, body). Every value is escaped; the row's visible text is its accessible name."""
    from html import escape as e
    by = {t["id"]: t for t in pulse.get("tiles", [])}
    meta = (f'<span class="muted">Built {e(str(pulse.get("generated_at", ""))[:16].replace("T", " "))} UTC</span>')

    def tile(t):
        word = TONE_WORD.get(t.get("tone"), "")
        p = t.get("pctl")
        bar = (f'<span class="pl-bar" aria-hidden="true"><i style="left:{p * 100:.1f}%"></i></span>' if isinstance(p, (int, float)) else "")
        val = str(t.get("value", "—"))
        word_cls = "" if any(ch.isdigit() for ch in val) else " is-word"
        if len(val) > 14:   # a phrase, not a figure: it takes its own line under the label
            word_cls += " is-long"
        stale = '<span class="pl-stale">stale</span>' if t.get("stale") else ""
        asof = f"as of {e(str(t['as_of'])[:10])}" if t.get("as_of") else "no date"
        return (f'<button type="button" class="pulse-tile tone-{e(t.get("tone", "none"))}{" is-missing" if t.get("missing") else ""}" data-jump-path="{e(t.get("jump", ""))}">'
                f'<span class="pl-head"><span class="pl-label">{e(t["label"])}</span>{f"<span class=pl-tone>{word}</span>" if word else ""}</span>'
                f'<span class="pl-val{word_cls}">{e(val)}</span><span class="pl-sub">{e(t.get("sub", ""))}</span>{bar}'
                f'<span class="pl-foot"><span>{asof}</span>{stale}</span></button>')

    parts = []
    for name, ids in GROUPS:
        ts = [by[i] for i in ids if i in by]
        if ts:
            parts.append(f'<section class="pl-group" aria-label="{e(name)}"><h3 class="pl-gname">{e(name)}</h3><div class="pl-grid">{"".join(tile(t) for t in ts)}</div></section>')
    items = (by.get("unusual") or {}).get("items") or []
    if items:
        lis = "".join(
            f'<li><button type="button" class="tk-btn" data-open-tabula="{e(x["key"])}">{e(x["key"].replace("S_", "", 1))}</button>'
            f'<span class="mb-z hot">{"▲" if x["z"] > 0 else "▼"}{abs(x["z"]):.1f}σ</span>'
            f'<span class="num">{"+" if x["move"] > 0 else "−" if x["move"] < 0 else ""}{abs(x["move"]):.{1 if x["unit"] == "bp" else 2}f}{" bp" if x["unit"] == "bp" else "%"}</span></li>'
            for x in items)
        parts.append(f'<div class="pl-unusual"><h3>Unusual moves on the last bar</h3><ul>{lis}</ul>'
                     f'<button type="button" class="btn-link" data-jump-path="markets/board">All series on the Board →</button></div>')
    return meta, "".join(parts)


def main() -> int:
    out = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"desk_pulse: {len(out['tiles'])} tiles, {out['counts']['alert']} alert, {out['counts']['watch']} watch -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
