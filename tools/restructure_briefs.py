#!/usr/bin/env python3
"""Bring each topic of an already-rendered brief into one section, without re-rendering it.

Briefs rendered before 25 December 2026 carry the analytical essay's Corporate, Financials, Technical
Analysis and Conclusions sections inside §I, apart from the sections holding the charts and tables for
the same topics, and split financials across §III and §IV. pipeline/render_mensura_brief.py now
renders the joined layout; this script applies the same layout to existing pages so their data, prices
and dates stay exactly as rendered (re-rendering would pull in newer prices and put the essays out of
step with their figures).

  §I    headline, standfirst and thesis (or the executive scorecard when there is no essay)
  §II   Corporate Overview: the essay's company section, then the profile, table and projects
  §III  Financials: the essay's financials, then A. revenue & cash flow and B. the deflated record
  §IV   Technical Analysis: the essay's technicals, then the returns table, readout and charts
  §V    Valuation · §VI Sources · §VII Conclusions & Outlook (the essay's conclusions first)

The data-feed narrative in each section is labelled "Data-feed readout" when an essay is present.
Nothing is deleted: every paragraph, chart and table is kept and only moved. A page already in the new
layout is left alone.

    python3 tools/restructure_briefs.py [data/briefs/html/*.html]
"""
from __future__ import annotations

import html as H
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOPIC = (("financials", re.compile(r"^financ", re.I)), ("technicals", re.compile(r"^technical", re.I)),
         ("outlook", re.compile(r"^conclusion|^outlook", re.I)))
KICKER_TAIL = ("its Corporate, Financials, Technical Analysis and Conclusions sections open "
               "§II, §III, §IV and §VII</div>")
CSS = ('.sa-essay.sa-part{background:none;border:0;border-left:2px solid var(--red);padding:.15rem 0 .15rem 1rem;margin:.6rem 0 1.1rem}\n'
       '.readout{margin:.8rem 0}\n'
       '.readout-k{display:block;font:400 .74rem/1.2 "IM FELL English SC",serif;letter-spacing:.08em;color:var(--muted,var(--ink));text-transform:lowercase;margin-bottom:.15rem}\n')

H2 = {
    "II": ('<h2>II. Corporate Overview — Profile, Revenue Footprint &amp; 2024–2026 Operational Projects<em>The company, its record '
           'since 2024, operating assets and reporting structure, SEC project execution, and corporate website disclosures, in one place.</em></h2>'),
    "III": ('<h2>III. Financials — Revenue, Cash Flow &amp; the Q1 2018+ Deflated Record<em>Where revenue and cash come from and '
            'where they go, then the same record in constant dollars with an industry-matched deflator.</em></h2>'),
    "IV": ('<h2>IV. Technical Analysis — Nominal Candlesticks, Patterns &amp; Hard-Asset / Sector / Peer Ratios<em>The reading of '
           'the tape, then the candlestick frame, Ichimoku/RSI/MACD, classical &amp; Tri-Peak patterns and log-scaled ratio '
           'candlesticks behind it.</em></h2>'),
    "VII": ('<h2>VII. Conclusions &amp; Outlook — Falsification Triggers &amp; Source Provenance<em>The integrated outlook, '
            'checkable invalidation triggers, highest-ROI follow-up ratios, and full data provenance.</em></h2>'),
}


def plain(x: str) -> str:
    return H.unescape(re.sub(r"<[^>]+>", "", x)).strip()


def one(pattern: str, s: str, flags: int = re.S) -> re.Match:
    ms = list(re.finditer(pattern, s, flags))
    if len(ms) != 1:
        raise ValueError(f"expected one match for {pattern[:60]!r}, found {len(ms)}")
    return ms[0]


def split_essay(sec_html: str) -> dict:
    inner = re.sub(r'^<section class="sa-essay">|</section>$', "", sec_html)
    chunks = re.split(r"(?=<h3>)", inner)
    out = {"head": chunks[0], "thesis": "", "corporate": "", "financials": "", "technicals": "", "outlook": "", "other": ""}
    for ch in chunks[1:]:
        m = re.match(r"<h3>(.*?)</h3>", ch, re.S)
        title, body = plain(m.group(1)), ch[m.end():]
        key = next((k for k, rx in TOPIC if rx.search(title)), None)
        if key is None:
            key = "corporate" if not out["corporate"] else "other"
        out[key] += ch if key == "other" else body
    paras = list(re.finditer(r"<p[^>]*>.*?</p>", out["corporate"], re.S))
    if paras and re.match(r"^(The|Our)\s+thesis\b", plain(paras[-1].group(0)), re.I):
        out["thesis"] = paras[-1].group(0)
        out["corporate"] = out["corporate"][:paras[-1].start()] + out["corporate"][paras[-1].end():]
    return out


def part(body: str) -> str:
    return f'<section class="sa-essay sa-part">{body.strip()}</section>' if body.strip() else ""


def readout(block: str) -> str:
    return f'<div class="readout"><span class="readout-k">Data-feed readout</span>{block}</div>'


def after_part(s: str, i: int) -> int:
    """Where the essay part placed right after the heading at i ends (or i, if none follows it)."""
    nxt = s.find("<section", i)
    if nxt >= 0 and nxt == s.find('<section class="sa-essay sa-part"', i) and nxt < s.find("<h3", i + 4) % (len(s) + 1):
        return s.find("</section>", nxt)
    return i


def wrap_first(s: str, start_at: int, pattern: str) -> str:
    """Wrap the first block matching pattern after start_at (and before the next <h2>) in a readout."""
    end = s.find("<h2>", start_at + 4)
    m = re.compile(pattern, re.S).search(s, start_at, end if end > 0 else len(s))
    if not m:
        return s
    block = m.group(0).replace('<p class="lead">', "<p>", 1)   # one drop cap per section: the essay's
    return s[:m.start()] + readout(block) + s[m.end():]


def restructure(s: str) -> str:
    if "<h2>III. Financials" in s:
        return s
    m = re.search(r'<section class="sa-essay">.*?</section>', s, re.S)
    parts = split_essay(m.group(0)) if m else None
    if parts:
        head = re.sub(r" \(Supporting Charts &amp; Tables in §III–§VI Below\)</div>", " · " + KICKER_TAIL, parts["head"])
        s = s[:m.start()] + f'<section class="sa-essay">{head}{parts["thesis"]}{parts["other"]}</section>' + s[m.end():]
    # headings
    s = s.replace(one(r"<h2>II\. Corporate Profile.*?</h2>", s).group(0), H2["II"] + (part(parts["corporate"]) if parts else ""))
    m3 = one(r"<h2>III\. Comprehensive Revenue &amp; Cash-Flow Analytics \((.*?)\)<em>.*?</em></h2>", s)
    s = s[:m3.start()] + H2["III"] + (part(parts["financials"]) if parts else "") + \
        f"\n  <h3>A. Revenue &amp; Cash-Flow Analytics ({m3.group(1)})</h3>" + s[m3.end():]
    m4 = one(r"<h2>IV\. Q1 2018\+ Dual-Deflator Financial &amp; Cash-Flow Audit<em>Business-model deflator selection \((.*?)\).*?</em></h2>", s)
    s = s[:m4.start()] + f"<h3>B. Q1 2018+ Dual-Deflator Audit — {m4.group(1)}</h3>" + s[m4.end():]
    m5 = one(r"<h2>V\. Unified Technical Analysis.*?</h2>", s)
    s = s[:m5.start()] + H2["IV"] + (part(parts["technicals"]) if parts else "") + s[m5.end():]
    s = s.replace("<h2>VI. Valuation, Forensic Quality", "<h2>V. Valuation, Forensic Quality", 1)
    s = s.replace("<h2>VII. Sources, Citations", "<h2>VI. Sources, Citations", 1)
    m8 = one(r"<h2>VIII\. Conclusions, Falsification Triggers.*?</h2>", s)
    s = s[:m8.start()] + H2["VII"] + (part(parts["outlook"]) if parts else "") + s[m8.end():]
    s = s.replace("<strong>§I–§VI</strong> and <strong>§VIII</strong>", "<strong>§I–§V</strong> and <strong>§VII</strong>")
    if parts:   # label the data-feed narratives as the essay's companions
        i = s.index("<h2>II. Corporate Overview")
        j = after_part(s, i)
        s = wrap_first(s, j, r'<p class="lead">.*?</p>')     # the profile paragraph, after the essay part
        s = wrap_first(s, s.index("<h3>A. Revenue &amp; Cash-Flow"), r'<div class="exemplum"><p><strong>Where Revenue Comes From.*?</div>')
        s = wrap_first(s, s.index("<h2>IV. Technical Analysis"), r'<div class="exemplum"><p><strong>Nominal Candlestick.*?</div>')
        i = s.index("<h2>VII. Conclusions")
        j = after_part(s, i)
        s = wrap_first(s, j, r"<p>Synthesizing .*?</p>")
    if ".sa-essay.sa-part{" not in s:
        k = s.find(".sa-kicker{")
        s = s[:k] + CSS + s[k:] if k > 0 else s
    return s


def main(argv: list[str]) -> int:
    files = [Path(x) for x in argv] or sorted((ROOT / "data" / "briefs" / "html").glob("*.html"))
    for f in files:
        old = f.read_text(encoding="utf-8")
        new = restructure(old)
        if new != old:
            f.write_text(new, encoding="utf-8")
        print(f"{f.name}: {'restructured' if new != old else 'already joined'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
