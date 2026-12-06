#!/usr/bin/env python3
"""Coherent Public News, Developments & Corporate-Intel Synthesis Engine.

Instead of dumping disconnected bullet lists of news articles and development
posts at the end of a stock brief, this module:
  1. Collects all PUBLIC news excerpts, Nuntii wire summaries & desk 'why'
     commentary, developments.json entries, Fincept ticker news, and official
     corporate website / IR disclosures (strictly excluding private emails).
  2. Strips journalist bios and web boilerplate from scraped excerpts so only
     clean, factual public article sentences enter the brief.
  3. Assigns stable numbered inline citations ([1], [2], ...) anchored to a
     unified Sources & References Register in §VII.
  4. Classifies every item by analytical theme and produces coherent narrative
     paragraphs tailored to each section of the brief (§I Executive Summary,
     §II Operations & Projects, §III Revenue & Cash Flows, §IV Macro &
     Deflator Regime, §V Technical Catalysts, §VI Valuation & Consensus,
     §VII Development Arc & Citation Register, §VIII Outlook & Risks) —
     explicitly explaining HOW each news piece fits into the stock's thesis.
"""
from __future__ import annotations

import html
import re
from typing import Any, Dict, List, Optional, Tuple


def _esc(s: Any) -> str:
    return html.escape("" if s is None else str(s), quote=True)


# Patterns that indicate scraped web boilerplate or author bio rather than article substance
_BOILERPLATE_RE = re.compile(
    r"(?i)(what do you think\?|we['’]d love to hear from you|join the conversation|"
    r"rigzone energy network|what i cover|is an? (?:\w+\s+){0,3}journalist|"
    r"has contributed to oilprice|subscribe to our newsletter|sign up for|cookie policy|"
    r"all rights reserved|follow us on|click here to read|read the full article|"
    r"this article originally appeared|seeking alpha['’]s|simply wall st|"
    r"view original content|about the author|editorial disclaimer|powered by|"
    r"skip to main content|accept all cookies|privacy notice|connect with us|"
    r"primary edgar filing:\s*form\s*(?:10-q|10-k|8-k))"
)

_CLICKBAIT_RE = re.compile(
    r"(?i)(71-year-old|retiree|every dollar she has|is in cds|how many shares of|pay \$1,000 a month|millionaire maker|forget \w+, buy)"
)

_PRIVATE_RE = re.compile(
    r"(?i)(memoria litterarum|proton\s*mail|inbox_letters|private letter|tradify247)"
)


def clean_public_text(raw: str, max_chars: int = 300) -> str:
    """Strip web boilerplate, journalist bios, and broken mid-word prefixes;
    return clean, complete factual sentence(s) suitable for coherent prose."""
    if not raw:
        return ""
    s = re.sub(r"\s+", " ", str(raw)).strip()
    if not s or _PRIVATE_RE.search(s):
        return ""

    # Fix missing space after mashed headers like 'Key TakeawaysAt today's'
    s = re.sub(r"^Key Takeaways(?=[A-Z])", "", s).strip()
    s = re.sub(r"^(?:DALLAS|HOUSTON|CALGARY|NEW YORK|LONDON|PERTH|SYDNEY|SINGAPORE),\s+[A-Z][a-z]+\.?\s+\d{1,2},\s+20\d{2}\s*(?:/[A-Z\s]+/\s*)?[-–—]?\s*", "", s).strip()

    # Drop fragments that start mid-sentence (lowercase or bare digit fragment like "5 million for...")
    if re.match(r"^[0-9.,]+\s+(?:million|billion|thousand|%)\b", s):
        return ""

    # Split into sentences and reject any boilerplate/bio sentence
    sents = re.split(r"(?<=[.!?])\s+", s)
    good: List[str] = []
    for sent in sents:
        t = sent.strip()
        if len(t) < 28:
            continue
        if _BOILERPLATE_RE.search(t):
            continue
        # Reject pure navigation / promo lines
        if t.count("|") >= 2 or t.count("•") >= 3:
            continue
        good.append(t)

    if not good:
        return ""

    out = ""
    for sent in good:
        cand = f"{out} {sent}".strip() if out else sent
        if len(cand) <= max_chars:
            out = cand
        elif not out:
            # Trim gracefully at last word boundary + period
            cut = sent[: max_chars - 1].rsplit(" ", 1)[0].rstrip(",;:–—-")
            out = cut + ("." if not cut.endswith((".", "!", "?")) else "")
            break
        else:
            break

    if out and not out.endswith((".", "!", "?")):
        out = out.rsplit(" ", 1)[0].rstrip(",;:–—-") + "."
    return out


def _norm_key(title: str, url: str = "") -> str:
    t = re.sub(r"[^a-z0-9]+", "", (title or "").lower())[:56]
    if t:
        return t
    return re.sub(r"[^a-z0-9]+", "", (url or "").lower())[:64]


def _classify_theme(title: str, body: str, kind: str) -> str:
    """Route each item into its primary analytical home in the brief."""
    blob = f"{title} {body} {kind}".lower()
    if kind in ("corporate_website", "project") or any(
        k in blob
        for k in (
            "utilization", "refinery", "terminal", "pipeline", "drilling", "production",
            "barrels per day", "boepd", "mmcf", "well", "permian", "beetaloo", "gulf coast",
            "offshore", "rig", "capacity", "expansion", "acquisition", "divestiture",
            "facility", "throughput", "contract", "vessel", "tanker", "plant", "project",
            "helicopter", "fleet", "ethanol", "water", "disposal", "acreage", "basin",
        )
    ):
        # Distinguish macro refinery/production news vs company operational news
        if kind == "nuntii_sector":
            return "macro"
        return "operations"

    if any(
        k in blob
        for k in (
            "earnings", "eps", "revenue", "quarter", "q1", "q2", "q3", "q4", "results",
            "dividend", "buyback", "repurchase", "cash flow", "fcf", "margin", "ebitda",
            "guidance", "profit", "net income", "turnaround", "debt", "balance sheet",
            "payout", "yield", "10-q", "10-k", "8-k",
        )
    ):
        return "financials"

    if any(
        k in blob
        for k in (
            "valuation", "target", "analyst", "upgrade", "downgrade", "rating",
            "undervalued", "overvalued", "multiple", "p/e", "ev/ebitda", "peer",
            "which one should you buy", "buy or sell", "compare", "vs.", "versus",
        )
    ):
        return "valuation"

    if kind == "nuntii_sector" or any(
        k in blob
        for k in (
            "opec", "surplus", "hormuz", "wti", "brent", "crude", "henry hub",
            "natural gas", "lng", "sanction", "russia", "iraq", "iran", "middle east",
            "rig count", "inflation", "tariff", "inventory", "eia", "crack spread",
            "fuel queue", "macro", "oil ends week", "oil prices", "market selloff",
        )
    ):
        return "macro"

    return "market"


def build_news_and_developments_synthesis(
    tk_u: str,
    company_name: str,
    sub: Dict[str, Any],
    corp_intel: Dict[str, Any],
    developments: List[Dict[str, Any]],
    fincept_ticker_news: List[Dict[str, Any]],
    fincept_global_news: List[Dict[str, Any]],
    feed_news: List[Dict[str, Any]],
    sec_filings: List[Dict[str, Any]],
    *,
    px: Optional[float] = None,
    rets: Optional[Dict[str, Any]] = None,
    dstats: Optional[Dict[str, Any]] = None,
    ppi_sid: str = "",
    pe_ttm: Optional[float] = None,
    med_pe: Optional[float] = None,
    ev_ebitda: Optional[float] = None,
    med_ev: Optional[float] = None,
    fcf_latest: Optional[float] = None,
    ocf_latest: Optional[float] = None,
    rev_latest: Optional[float] = None,
) -> Dict[str, Any]:
    """Build coherent, citation-anchored narrative blocks for every section of the brief
    plus a unified numbered Sources & References Register."""
    rets = rets or {}
    dstats = dstats or {}
    sub_label = sub.get("label") or "Energy"
    prim_comm = sub.get("primary_commodity") or "energy"
    dom_cost = sub.get("dominant_cost_hint") or "operating costs"

    corp_site = (corp_intel.get("corporate_website") or {}) if isinstance(corp_intel, dict) else {}
    corp_ops_facts = [x for x in (corp_site.get("operations_facts") or []) if isinstance(x, dict) and x.get("text")]
    corp_prs = [x for x in (corp_site.get("press_releases") or []) if isinstance(x, dict) and x.get("title")]
    news_excerpts = [x for x in (corp_intel.get("news_source_excerpts") or []) if isinstance(x, dict)]
    nuntii_hits = [x for x in (corp_intel.get("nuntii_ticker_hits") or []) if isinstance(x, dict) and x.get("title")]
    nuntii_sector = [x for x in (corp_intel.get("nuntii_sector_context") or []) if isinstance(x, dict) and x.get("title")]

    # Build lookup of cleaned scraped excerpts by normalized title/url
    excerpt_by_key: Dict[str, str] = {}
    for ex in news_excerpts:
        cleaned = clean_public_text(ex.get("excerpt") or "", max_chars=280)
        if cleaned:
            k = _norm_key(ex.get("title") or "", ex.get("url") or "")
            if k and (k not in excerpt_by_key or len(cleaned) > len(excerpt_by_key[k])):
                excerpt_by_key[k] = cleaned

    # Unified source registry (deduplicated, numbered [1], [2], ...)
    registry: List[Dict[str, Any]] = []
    reg_by_key: Dict[str, Dict[str, Any]] = {}

    def register_item(
        date: str,
        title: str,
        source: str,
        tag: str,
        kind: str,
        url: str = "",
        body: str = "",
        why: str = "",
        read: str = "",
    ) -> Optional[Dict[str, Any]]:
        title_c = re.sub(r"\s+", " ", str(title or "")).strip()
        if not title_c or _PRIVATE_RE.search(title_c) or _PRIVATE_RE.search(body or ""):
            return None
        if _CLICKBAIT_RE.search(title_c):
            return None
        # Skip bare filing-stub development entries (already in SEC EDGAR chronology); keep earnings/substantive developments!
        if kind == "development" and re.match(r"^SEC Form (?:8-K|10-Q|10-K) filed\b", title_c, re.I):
            return None
        k = _norm_key(title_c, url)
        # Prefer richer body if already registered
        body_c = clean_public_text(body, max_chars=280)
        why_c = clean_public_text(why, max_chars=240)
        if not body_c and k in excerpt_by_key:
            body_c = excerpt_by_key[k]
        if k in reg_by_key:
            ex_it = reg_by_key[k]
            if len(body_c) > len(ex_it["body"]):
                ex_it["body"] = body_c
            if len(why_c) > len(ex_it["why"]):
                ex_it["why"] = why_c
            if url and not ex_it["url"]:
                ex_it["url"] = url
            if read and not ex_it["read"]:
                ex_it["read"] = read
            return ex_it

        item = {
            "cid": 0,  # assigned lazily ONLY when cited in-text, or sequentially for register
            "date": str(date or "")[:10] or "Recent",
            "title": title_c,
            "source": str(source or "Public Wire").strip(),
            "tag": tag,
            "kind": kind,
            "url": str(url or "").strip(),
            "body": body_c,
            "why": why_c,
            "read": str(read or "").strip(),
            "theme": _classify_theme(title_c, f"{body_c} {why_c}", kind),
        }
        reg_by_key[k] = item
        registry.append(item)
        return item

    # 1. Developments posts (data/news/developments.json) for this ticker
    dev_items: List[Dict[str, Any]] = []
    for d in (developments or []):
        if not isinstance(d, dict):
            continue
        if str(d.get("ticker") or "").upper() != tk_u:
            continue
        it = register_item(
            date=d.get("date", ""),
            title=d.get("headline", ""),
            source="Energy Desk Developments",
            tag="[F]" if "Fincept" in str(d.get("context", "")) else "[V]",
            kind="development",
            body=d.get("context", ""),
            read=d.get("read", "Neutral"),
        )
        if it:
            dev_items.append(it)

    # 2. Corporate website operational disclosures & IR press releases
    corp_items: List[Dict[str, Any]] = []
    for f in corp_ops_facts[:6]:
        txt = clean_public_text(f.get("text") or "", max_chars=280)
        if not txt:
            continue
        cat = str(f.get("category") or "operations").title()
        it = register_item(
            date="2026",
            title=f"{company_name} ({cat}): {txt[:88]}",
            source="Official Corporate Website",
            tag="[IR]",
            kind="corporate_website",
            url=f.get("url") or corp_site.get("website") or "",
            body=txt,
        )
        if it:
            corp_items.append(it)

    for pr in corp_prs[:4]:
        ttl = str(pr.get("title") or "").strip()
        if not ttl or any(bad in ttl.lower() for bad in ("stem talent", "scholarship", "community", "diversity", "charity", "earth day")):
            continue
        it = register_item(
            date=pr.get("date") or "2026",
            title=ttl,
            source="Corporate IR Press Release",
            tag="[IR]",
            kind="corporate_website",
            url=pr.get("url") or "",
            body=ttl,
        )
        if it:
            corp_items.append(it)

    # 3. Nuntii ticker-specific hits & scraped news excerpts
    ticker_news_items: List[Dict[str, Any]] = []
    for nh in nuntii_hits[:10]:
        it = register_item(
            date=nh.get("date", ""),
            title=nh.get("title", ""),
            source=nh.get("source") or "Nuntii Wire",
            tag="[N]",
            kind="nuntii_ticker",
            url=nh.get("url", ""),
            body=nh.get("summary") or "",
            why=nh.get("why") or "",
        )
        if it:
            ticker_news_items.append(it)

    for ex in news_excerpts[:8]:
        it = register_item(
            date=ex.get("date", ""),
            title=ex.get("title", ""),
            source=ex.get("source") or "News Source",
            tag="[N]",
            kind="news_excerpt",
            url=ex.get("url", ""),
            body=ex.get("excerpt") or "",
        )
        if it and it not in ticker_news_items:
            ticker_news_items.append(it)

    for n in (fincept_ticker_news or [])[:8]:
        if not isinstance(n, dict):
            continue
        it = register_item(
            date=str(n.get("published") or "")[:10],
            title=n.get("title", ""),
            source=n.get("source") or "Fincept News",
            tag="[F]",
            kind="fincept_news",
            url=n.get("url", ""),
            body=n.get("summary") or "",
        )
        if it and it not in ticker_news_items:
            ticker_news_items.append(it)

    for n in (fincept_global_news or []):
        if not isinstance(n, dict):
            continue
        tks = [str(x).upper() for x in (n.get("tickers") or [])]
        if str(n.get("ticker") or "").upper() == tk_u or tk_u in tks:
            it = register_item(
                date=str(n.get("published") or "")[:10],
                title=n.get("title", ""),
                source=n.get("source") or "Fincept Wire",
                tag="[F]",
                kind="fincept_news",
                url=n.get("url", ""),
                body=n.get("summary") or "",
            )
            if it and it not in ticker_news_items:
                ticker_news_items.append(it)

    for n in (feed_news if isinstance(feed_news, list) else []):
        if not isinstance(n, dict):
            continue
        tks = [str(x).upper() for x in (n.get("tickers") or [])]
        if tk_u in tks:
            it = register_item(
                date=str(n.get("ts") or "")[:10],
                title=n.get("text") or n.get("title") or "",
                source=n.get("source") or n.get("tier") or "Desk Wire",
                tag="[N]",
                kind="feed_news",
                url=n.get("url", ""),
                body=n.get("summary") or "",
            )
            if it and it not in ticker_news_items:
                ticker_news_items.append(it)

    # 4. Nuntii subsector & commodity macro backdrop
    macro_items: List[Dict[str, Any]] = []
    for ns in nuntii_sector[:8]:
        it = register_item(
            date=ns.get("date", ""),
            title=ns.get("title", ""),
            source=ns.get("source") or "Nuntii Macro",
            tag="[N]",
            kind="nuntii_sector",
            url=ns.get("url", ""),
            body=ns.get("summary") or "",
            why=ns.get("why") or "",
        )
        if it:
            macro_items.append(it)

    # Fallback: if a Canadian/OTC ticker had few macro items, pull top relevant feed_news items
    if len(macro_items) < 3 and isinstance(feed_news, list):
        sub_kws = {
            "refining": ("refin", "crack", "gasoline", "diesel", "gulf coast"),
            "natural_gas_ep": ("natural gas", "henry hub", "lng", "appalach", "shale gas"),
            "gas_ngl_ep": ("natural gas", "ngl", "lng", "henry hub"),
            "tankers": ("tanker", "hormuz", "shipping", "vlcc", "freight"),
        }.get(sub.get("key", ""), ("crude", "oil", "opec", "wti", "brent", "rig", "permian"))
        for fn in feed_news[:80]:
            if not isinstance(fn, dict):
                continue
            txt_l = f"{fn.get('text', '')} {fn.get('summary', '')}".lower()
            if any(kw in txt_l for kw in sub_kws):
                it = register_item(
                    date=str(fn.get("ts") or "")[:10],
                    title=fn.get("text") or "",
                    source=fn.get("source") or "Energy Wire",
                    tag="[N]",
                    kind="nuntii_sector",
                    url=fn.get("url", ""),
                    body=fn.get("summary") or "",
                )
                if it and it not in macro_items:
                    macro_items.append(it)
                    if len(macro_items) >= 4:
                        break

    # Citation numbering helper (assigns [1], [2], ... in exact order of first appearance in the brief!)
    cited_list: List[Dict[str, Any]] = []

    def cite(it: Dict[str, Any]) -> str:
        if it["cid"] == 0:
            it["cid"] = len(cited_list) + 1
            cited_list.append(it)
        cid = it["cid"]
        tip = _esc(f"{it['source']} ({it['date']}): {it['title']}")
        return f'<a class="cite" href="#src-{cid}" title="{tip}">[{cid}]</a>'

    def _clean_source_name(src: str) -> str:
        # Strip trailing date fragments like "Rigzone, 4 Dec" -> "Rigzone"
        return re.sub(r",\s*\d{1,2}\s+[A-Za-z]{3,9}$", "", src or "").strip() or "Public Wire"

    def _quote_or_synth(it: Dict[str, Any], include_why: bool = True) -> str:
        """Render clean factual text from an article/post with inline source attribution and [n] link."""
        src = _clean_source_name(it["source"])
        dt = it["date"]
        c_tag = cite(it)
        body = it["body"]
        why = it["why"] if include_why else ""
        ttl = it["title"]

        # Avoid repeating identical title & body
        if body and body.lower()[:45] != ttl.lower()[:45]:
            # Ensure clean sentence capitalization & smooth punctuation
            sent = body.rstrip(".!?")
            s_esc = _esc(sent[0].lower() + sent[1:] if (len(sent) > 1 and not sent[:2].isupper() and not sent.startswith(company_name.split()[0])) else sent)
            if why:
                why_s = why[0].lower() + why[1:] if len(why) > 1 and not why[:2].isupper() else why
                if not why_s.endswith((".", "!", "?")):
                    why_s += "."
                return f"<em>{_esc(src)}</em> ({_esc(dt)}) reports that {s_esc} {c_tag}; analytically, this matters because {_esc(why_s)}"
            return f"Per <em>{_esc(src)}</em> ({_esc(dt)}), {_esc(sent)} {c_tag}."
        elif why:
            why_s = why if why.endswith((".", "!", "?")) else why + "."
            return f"<em>{_esc(src)}</em> ({_esc(dt)}) highlighted &ldquo;{_esc(ttl)}&rdquo; {c_tag}: {_esc(why_s)}"
        else:
            return f"<em>{_esc(src)}</em> ({_esc(dt)}) covered &ldquo;{_esc(ttl)}&rdquo; {c_tag}."

    # Partition ticker-specific news by theme (deduplicated)
    all_company = dev_items + ticker_news_items + corp_items
    seen_ids = set()
    uniq_company: List[Dict[str, Any]] = []
    for it in all_company:
        oid = id(it)
        if oid not in seen_ids:
            seen_ids.add(oid)
            uniq_company.append(it)

    # Sort company items: prioritize items with rich public body/why text, then newest date
    uniq_company.sort(key=lambda x: (1 if (x["body"] or x["why"]) else 0, x["date"]), reverse=True)
    macro_items.sort(key=lambda x: (1 if (x["body"] or x["why"]) else 0, x["date"]), reverse=True)

    ops_pool = [x for x in uniq_company if x["kind"] == "corporate_website" or x["theme"] == "operations"]
    fin_pool = [x for x in uniq_company if x["theme"] == "financials" or x["kind"] == "development"]
    val_pool = [x for x in uniq_company if x["theme"] == "valuation" or (x["kind"] == "development" and "EPS" in x["title"])]
    mkt_pool = [x for x in uniq_company if x["theme"] in ("market", "macro")]

    # Track which items were already highlighted in earlier sections so we don't repeat verbatim
    used_in_prose = set()

    def pick_fresh(pool: List[Dict[str, Any]], limit: int = 2, allow_reuse: bool = False) -> List[Dict[str, Any]]:
        out = []
        for it in pool:
            if not allow_reuse and id(it) in used_in_prose:
                continue
            out.append(it)
            used_in_prose.add(id(it))
            if len(out) >= limit:
                break
        if len(out) < limit and allow_reuse:
            for it in pool:
                if it not in out:
                    out.append(it)
                    if len(out) >= limit:
                        break
        return out

    # ── 1. §I EXECUTIVE SUMMARY — CATALYST & NEWS INTEGRATION ────────────────
    exec_bits: List[str] = []
    sup_devs = [d for d in dev_items if d["read"] == "Supports"]
    test_devs = [d for d in dev_items if d["read"] == "Tests"]
    top_co = pick_fresh(fin_pool + ops_pool + uniq_company, limit=2)
    top_mac = pick_fresh(macro_items, limit=1)

    if sup_devs or top_co or top_mac:
        lead_s = f"<strong>Recent News, Developments &amp; Thesis Fit:</strong> "
        parts_i: List[str] = []
        if sup_devs:
            sd = sup_devs[0]
            used_in_prose.add(id(sd))
            parts_i.append(
                f"Recent Energy Desk development tracking records a thesis-supportive milestone on {_esc(sd['date'])}: "
                f"<strong>{_esc(sd['title'])}</strong> {cite(sd)}, reinforcing near-term earnings visibility."
            )
        elif test_devs:
            td = test_devs[0]
            used_in_prose.add(id(td))
            parts_i.append(
                f"Recent Energy Desk development tracking flags a thesis-testing event on {_esc(td['date'])}: "
                f"<strong>{_esc(td['title'])}</strong> {cite(td)}, placing near-term execution under scrutiny."
            )
        for it in top_co[:2]:
            if it in sup_devs or it in test_devs:
                continue
            parts_i.append(_quote_or_synth(it, include_why=True))
        if top_mac:
            m0 = top_mac[0]
            parts_i.append(
                f"At the sector level, {_quote_or_synth(m0, include_why=True)}"
            )
        if parts_i:
            exec_bits.append(f'<div class="exemplum"><p>{lead_s}{" ".join(parts_i)}</p></div>')
    exec_intel_html = "".join(exec_bits)

    # ── 2. §II CORPORATE PROFILE & OPERATIONAL PROJECTS — PUBLIC WEB & NEWS ──
    ops_paras: List[str] = []
    web_ops = [x for x in corp_items if x["body"]][:3]
    news_ops = [x for x in pick_fresh(ops_pool, limit=2) if x not in web_ops]
    if web_ops:
        w_sents = []
        for wi in web_ops:
            used_in_prose.add(id(wi))
            s_txt = wi["body"] if wi["body"].endswith((".", "!", "?")) else wi["body"] + "."
            w_sents.append(f"{_esc(s_txt)} {cite(wi)}")
        ops_paras.append(
            f"<p><strong>Direct Corporate Disclosures &amp; Operating Footprint:</strong> "
            f"Primary disclosures published on {_esc(company_name)}&rsquo;s official website confirm the company&rsquo;s core physical assets and operating posture: "
            + " ".join(w_sents)
            + f" Together, these asset-level disclosures anchor the physical basis behind {_esc(tk_u)}&rsquo;s { _esc(sub_label) } revenue stream.</p>"
        )
    if news_ops:
        n_sents = [_quote_or_synth(ni, include_why=True) for ni in news_ops]
        ops_paras.append(
            f"<p><strong>Operational News &amp; Project Execution Context:</strong> "
            + " ".join(n_sents)
            + f" In the context of {_esc(tk_u)}&rsquo;s 2024–2026 capital program, these operational updates directly govern throughput, utilization, and unit-cost leverage across the cycle.</p>"
        )
    ops_intel_html = f'<div class="exemplum">{"".join(ops_paras)}</div>' if ops_paras else ""

    # ── 3. §III REVENUE & CASH-FLOW ANALYTICS — EARNINGS & MARGIN NEWS ───────
    fin_picks = pick_fresh(fin_pool, limit=2, allow_reuse=False)
    if not fin_picks:
        fin_picks = pick_fresh(uniq_company, limit=1, allow_reuse=False)
    financial_intel_html = ""
    if fin_picks:
        f_sents = [_quote_or_synth(fi, include_why=True) for fi in fin_picks]
        cf_link = (
            f"Connecting the news tape directly to the cash-flow Sankeys above, "
            + (
                f"the company&rsquo;s positive standalone cash generation directly funds capital reinvestment and equity returns without forcing balance-sheet dilution."
                if (fcf_latest is not None and fcf_latest > 0)
                else f"elevated capital intensity and negative standalone free cash flow make margin realization and balance-sheet discipline critical watchpoints."
                if (fcf_latest is not None and fcf_latest < 0)
                else f"these reported financial developments frame how realized pricing translates through the income waterfall into operating cash flow."
            )
        )
        financial_intel_html = (
            f"<p><strong>How Recent Earnings &amp; Financial Coverage Fits the Cash-Flow Picture:</strong> "
            + " ".join(f_sents)
            + f" {cf_link}</p>"
        )

    # ── 4. §IV DUAL-DEFLATOR AUDIT — MACRO & INPUT-COST NEWS INTEGRATION ─────
    mac_picks = pick_fresh(macro_items, limit=2, allow_reuse=True)
    macro_defl_intel_html = ""
    if mac_picks:
        m_sents = [_quote_or_synth(mi, include_why=True) for mi in mac_picks]
        cv_note = (
            f"Because deflating revenue by <strong>{_esc(ppi_sid)}</strong> compresses quarterly dispersion by <strong>{dstats['cv_ratio']:.2f}×</strong>, "
            if dstats.get("cv_ratio")
            else f"Using <strong>{_esc(ppi_sid)}</strong> to strip industry price noise, "
        )
        macro_defl_intel_html = (
            f'<div class="exemplum"><p><strong>Macro Tape &amp; Inflation-Regime Fit ({_esc(sub_label)}):</strong> '
            + " ".join(m_sents)
            + f" {cv_note}these macro supply-and-demand catalysts explain whether nominal revenue swings reflect genuine volume/utilization expansion or pure {_esc(prim_comm)} and {_esc(dom_cost)} repricing.</p></div>"
        )

    # ── 5. §V UNIFIED TECHNICAL ANALYSIS — TAPE & CATALYST CONTEXT ───────────
    ta_picks = pick_fresh(mkt_pool + macro_items, limit=1, allow_reuse=True)
    ta_catalyst_intel_html = ""
    if ta_picks:
        tp = ta_picks[0]
        r1m = rets.get("1m")
        r1y = rets.get("1y")
        tape_ctx = (
            f"over the past month ({r1m:+.1f}%) and year ({r1y:+.1f}%)"
            if (r1m is not None and r1y is not None)
            else "across recent trading sessions"
        )
        ta_catalyst_intel_html = (
            f"<p><strong>Market-Tape &amp; Catalyst Backdrop Behind the Price Action:</strong> "
            f"{_quote_or_synth(tp, include_why=True)} "
            f"Evaluating the candlestick structure {tape_ctx} alongside this wire backdrop clarifies whether technical breakouts or pullbacks are idiosyncratic to {_esc(tk_u)} or driven by broader {_esc(prim_comm)} beta.</p>"
        )

    # ── 6. §VI VALUATION & CONSENSUS — PEER / ANALYST / EARNINGS NEWS ────────
    val_picks = pick_fresh(val_pool + fin_pool, limit=2, allow_reuse=True)
    val_catalyst_intel_html = ""
    if val_picks:
        v_sents = [_quote_or_synth(vi, include_why=True) for vi in val_picks]
        mult_link = ""
        if pe_ttm and med_pe:
            rel_s = "a premium" if pe_ttm > med_pe * 1.05 else ("a discount" if pe_ttm < med_pe * 0.95 else "inline")
            mult_link = f"Against peer median multiples ({med_pe:.1f}× P/E vs. {_esc(tk_u)} at {pe_ttm:.1f}× — {rel_s}), these earnings and market-positioning developments help explain why the market assigns the current valuation spread."
        elif ev_ebitda and med_ev:
            rel_s = "a premium" if ev_ebitda > med_ev * 1.05 else ("a discount" if ev_ebitda < med_ev * 0.95 else "inline")
            mult_link = f"Measured on EV/EBITDA ({ev_ebitda:.1f}× vs. {med_ev:.1f}× peer median — {rel_s}), this news flow contextualizes how consensus weighs capital discipline and forward cash-flow durability."
        else:
            mult_link = f"These reported developments anchor how Street expectations and peer comparisons reconcile against {_esc(tk_u)}&rsquo;s standalone cash-flow valuation."
        val_catalyst_intel_html = (
            f"<p><strong>News Flow, Consensus Framing &amp; Multiple Implications:</strong> "
            + " ".join(v_sents)
            + f" {mult_link}</p>"
        )

    # ── 7. §VIII CONCLUSIONS & OUTLOOK — INTEGRATED CATALYST SYNTHESIS ───────
    outlook_intel_html = ""
    if cited_list:
        n_co_cited = sum(1 for x in cited_list if x["kind"] != "nuntii_sector")
        n_mac_cited = sum(1 for x in cited_list if x["kind"] == "nuntii_sector")
        c_refs = ", ".join(cite(x) for x in cited_list[:4])
        outlook_intel_html = (
            f"<p><strong>Synthesizing the Public Record Into the Investment Thesis:</strong> "
            f"Integrating {n_co_cited} company-specific public disclosures/articles and {n_mac_cited} subsector macro wire reports ({c_refs}) "
            f"confirms that {_esc(tk_u)}&rsquo;s forward trajectory hinges on two verifiable transmission channels: "
            f"(i) operational execution and cash conversion within {_esc(sub_label)}, and "
            f"(ii) whether realized {_esc(prim_comm)} pricing outpaces {_esc(dom_cost)} inflation on a {_esc(ppi_sid)}-deflated basis. "
            f"Any divergence between subsequent public filings/press releases and the real cash-flow or technical levels documented above should trigger an immediate reassessment under the falsification rules below.</p>"
        )

    # ── 8. §VII SOURCES & REFERENCES REGISTER + NARRATIVE ARC ────────────────
    # Include remaining high-value uncited items (up to 14 total references) so nothing material is lost
    for extra in (uniq_company + macro_items):
        if len(cited_list) >= 14:
            break
        if extra["cid"] == 0 and (extra["body"] or extra["why"] or extra["kind"] in ("development", "corporate_website")):
            extra["cid"] = len(cited_list) + 1
            cited_list.append(extra)

    dev_arc_html = ""
    if cited_list:
        dev_arc_html = (
            f'<div class="exemplum"><p><strong>Narrative Arc of Recent Filings, News &amp; Developments:</strong> '
            f'All material public news excerpts, Energy Desk development posts, Nuntii wire analyses, and official corporate website disclosures '
            f'have been integrated inline across <strong>§I–§VI</strong> and <strong>§VIII</strong> with clickable numbered citations. '
            f'Use the numbered <strong>Sources &amp; References Register</strong> below to jump directly to any primary filing, press release, or public news source cited in the text.</p></div>'
        )

    ref_rows = []
    for it in cited_list:
        cid = it["cid"]
        ttl_html = (
            f'<a href="{_esc(it["url"])}" target="_blank" rel="noopener">{_esc(it["title"])}</a>'
            if it["url"]
            else _esc(it["title"])
        )
        read_badge = ""
        if it["read"] == "Supports":
            read_badge = ' <span class="badge-ok">SUPPORTS</span>'
        elif it["read"] == "Tests":
            read_badge = ' <span class="badge-warn">TESTS</span>'
        note_txt = it["why"] or (it["body"][:165] + ("…" if len(it["body"]) > 165 else "") if it["body"] else "")
        note_html = f'<br><span class="muted">{_esc(note_txt)}</span>' if note_txt else ""
        ref_rows.append(
            f'<tr id="src-{cid}">'
            f'<td class="num"><strong>[{cid}]</strong></td>'
            f'<td>{_esc(it["date"])}</td>'
            f'<td>{ttl_html}{read_badge}{note_html}</td>'
            f'<td>{_esc(_clean_source_name(it["source"]))} <span class="tk">{_esc(it["tag"])}</span></td>'
            f'</tr>'
        )

    sources_register_html = (
        '<h3>Numbered Sources &amp; Public References Register (Linked to In-Text Citations)</h3>'
        '<div class="bm-table-wrap"><table class="tbl-refs">'
        '<thead><tr><th class="num">Ref</th><th>Date</th><th>Public Source, Development Post &amp; Key Takeaway</th><th>Origin</th></tr></thead>'
        f'<tbody>{"".join(ref_rows)}</tbody></table></div>'
    ) if ref_rows else ""

    return {
        "exec_intel_html": exec_intel_html,
        "ops_intel_html": ops_intel_html,
        "financial_intel_html": financial_intel_html,
        "macro_defl_intel_html": macro_defl_intel_html,
        "ta_catalyst_intel_html": ta_catalyst_intel_html,
        "val_catalyst_intel_html": val_catalyst_intel_html,
        "outlook_intel_html": outlook_intel_html,
        "dev_arc_html": dev_arc_html,
        "sources_register_html": sources_register_html,
        "cited_count": len(cited_list),
        "cited_sources": [
            {"cid": x["cid"], "date": x["date"], "title": x["title"], "source": _clean_source_name(x["source"]), "tag": x["tag"], "url": x["url"]}
            for x in cited_list
        ],
    }
