#!/usr/bin/env python3
"""Collect public Nuntii wire intelligence, deep news-source article excerpts, and
official corporate website operational/project/IR facts for each brief ticker.

Outputs: data/briefs/corp_intel/<SAFE_TK>.json

Privacy rule:
  Strictly excludes private Proton Mail / Memoria Litterarum items (tier == "Letter",
  id starting with "L", or links to Memoria artifacts) so all collected intelligence
  is safe for public Energy Desk briefs.
"""
from __future__ import annotations

import argparse
import glob
import html as html_lib
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests

ROOT = Path(__file__).resolve().parent.parent
BREVE_ROOT = Path(os.environ.get("BREVE_MATUTINUM_ROOT", "/Users/danielmichael/breve-matutinum"))

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

SKIP_NEWS_DOMAINS = {
    "wsj.com", "ft.com", "bloomberg.com", "barrons.com", "seekingalpha.com",
    "economist.com", "nytimes.com", "washingtonpost.com", "claude.ai",
    "twitter.com", "x.com", "youtube.com", "youtu.be", "linkedin.com",
}

NOISE_PATTERNS = re.compile(
    r"(cookie|privacy policy|terms of use|subscribe|sign in|log in|create an account|"
    r"all rights reserved|javascript is required|enable javascript|accept all|"
    r"manage preferences|skip to content|skip to main|newsletter signup|"
    r"follow us on|share this article|copyright\s*©?\s*20\d\d|browser is not supported|"
    r"we value your privacy|captcha|access denied|403 forbidden|page not found)",
    re.I,
)

OPS_SIGNAL_RE = re.compile(
    r"\b(production|barrel|bpd|bopd|boe|boed|mboe|mcf|mmcf|bcf|acre|acres|basin|"
    r"permian|bakken|marcellus|utica|haynesville|eagle ford|montney|cardium|clearwater|"
    r"offshore|gulf|alaska|california|louisiana|texas|wyoming|canada|alberta|saskatchewan|"
    r"refiner|refining|throughput|crack|terminal|pipeline|midstream|gathering|processing|"
    r"tanker|vessel|fleet|vlcc|suezmax|aframax|charter|lng|liquefaction|export|"
    r"drilling|completion|rig|well|wells|reservoir|reserve|reserves|proved|2p|"
    r"carbon|ccs|ccus|sequestration|geothermal|power|megawatt|solar|biofuel|ethanol|renewable|"
    r"oilfield|service|equipment|backlog|contract|award|acquisition|divestiture|merger|"
    r"joint venture|expansion|project|facility|plant|capacity|capex|capital|guidance|"
    r"dividend|repurchase|buyback|debt|liquidity|credit facility|2024|2025|2026|2027)\b",
    re.I,
)

DATE_RE = re.compile(
    r"\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+202[3-7]|"
    r"202[3-7]-\d{2}-\d{2}|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+202[3-7])\b",
    re.I,
)

LINK_PRIORITY_RULES: List[Tuple[str, int, re.Pattern]] = [
    ("operations", 10, re.compile(r"/(operations?|assets?|projects?|properties|basins?|portfolio|facilities|refiner|fleet|business|segments?)(/|$|\?|-)", re.I)),
    ("investors", 9, re.compile(r"(investor|ir\.|/ir(/|$)|shareholder|financial)", re.I)),
    ("news", 8, re.compile(r"/(news|press|releases?|media|announcements?|newsroom)(/|$|\?|-)", re.I)),
    ("about", 6, re.compile(r"/(about|company|overview|who-we-are|what-we-do|profile|strategy)(/|$|\?|-)", re.I)),
    ("products", 5, re.compile(r"/(products?|services?|solutions?|technology|capabilities)(/|$|\?|-)", re.I)),
]

SUBSECTOR_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "refining": ("refiner", "refining", "crack", "diesel", "gasoline", "distillate", "products", "fuel", "ethanol", "biofuel", "downstream"),
    "integrated": ("integrated", "major", "crude", "oil", "lng", "refining", "upstream", "opec", "hormuz", "production"),
    "upstream": ("crude", "oil", "upstream", "drilling", "rig", "opec", "hormuz", "permian", "shale", "production", "barrel", "wti", "brent"),
    "gas": ("natural gas", "gas", "lng", "henry hub", "appalachia", "marcellus", "haynesville", "winter", "storage", "export"),
    "midstream": ("pipeline", "midstream", "lng", "export", "terminal", "gathering", "permitting", "infrastructure", "trans mountain"),
    "tankers": ("tanker", "shipping", "hormuz", "maritime", "vessel", "vlcc", "freight", "canal", "mine", "imo"),
    "ofs": ("rig count", "baker hughes", "oilfield", "drilling", "completion", "offshore", "service", "exploration"),
    "royalty": ("crude", "oil", "natural gas", "royalty", "mineral", "upstream", "production", "rig", "permian"),
    "coal": ("coal", "power", "electricity", "utility", "metallurgical", "thermal"),
    "renewables": ("renewable", "biofuel", "ethanol", "solar", "power", "carbon", "ccs", "grid", "lithium", "battery"),
}


class CleanHTMLParser(HTMLParser):
    """Lightweight stdlib HTML extractor for title, text blocks, and links."""

    SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "template", "form", "button"}
    BLOCK_TAGS = {"p", "li", "h1", "h2", "h3", "h4", "article", "section", "blockquote", "td", "dd"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.in_title = False
        self.title_parts: List[str] = []
        self.blocks: List[Tuple[str, str]] = []
        self._cur_tag: Optional[str] = None
        self._cur_buf: List[str] = []
        self.links: List[Tuple[str, str]] = []
        self._cur_href: Optional[str] = None
        self._cur_link_txt: List[str] = []
        self.meta_desc: str = ""

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        ad = {k.lower(): (v or "") for k, v in attrs}
        if t == "meta":
            nm = ad.get("name", "").lower() or ad.get("property", "").lower()
            if nm in ("description", "og:description") and ad.get("content") and not self.meta_desc:
                self.meta_desc = _clean_ws(ad["content"])
        if t in self.SKIP_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth > 0:
            return
        if t == "title":
            self.in_title = True
        elif t == "a" and ad.get("href"):
            self._cur_href = ad["href"].strip()
            self._cur_link_txt = []
        elif t in self.BLOCK_TAGS:
            self._flush_block()
            self._cur_tag = t
            self._cur_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS and self.skip_depth > 0:
            self.skip_depth -= 1
            return
        if self.skip_depth > 0:
            return
        if t == "title":
            self.in_title = False
        elif t == "a" and self._cur_href is not None:
            ltxt = _clean_ws(" ".join(self._cur_link_txt))
            self.links.append((self._cur_href, ltxt))
            self._cur_href = None
            self._cur_link_txt = []
        elif t in self.BLOCK_TAGS and self._cur_tag == t:
            self._flush_block()

    def handle_data(self, data: str) -> None:
        if self.skip_depth > 0:
            return
        if self.in_title:
            self.title_parts.append(data)
        if self._cur_href is not None:
            self._cur_link_txt.append(data)
        if self._cur_tag is not None:
            self._cur_buf.append(data)

    def _flush_block(self) -> None:
        if self._cur_tag and self._cur_buf:
            txt = _clean_ws(" ".join(self._cur_buf))
            if len(txt) >= 30:
                self.blocks.append((self._cur_tag, txt))
        self._cur_tag = None
        self._cur_buf = []


def _clean_ws(s: str) -> str:
    s = html_lib.unescape(s or "")
    return re.sub(r"\s+", " ", s).strip()


def _is_private_nuntii(item: dict) -> bool:
    if not isinstance(item, dict):
        return True
    tier = str(item.get("tier") or "").strip().lower()
    iid = str(item.get("id") or "").strip()
    url = str(item.get("url") or "").strip().lower()
    src = str(item.get("src") or item.get("source") or "").strip().lower()
    if tier == "letter" or iid.startswith("L") or "r6zkqpzuinjrz6xk8xvsvt" in url or "letter" in src:
        return True
    return False


def load_public_nuntii_pool() -> List[dict]:
    """Load strictly PUBLIC Nuntii wire items from breve-matutinum & energy-desk."""
    pool: List[dict] = []
    seen = set()

    def add_item(d: str, src: str, tier: str, title: str, summary: str, why: str, url: str, tickers: List[str], topic: str, origin: str) -> None:
        title_c = _clean_ws(title)
        if not title_c:
            return
        key = (title_c[:72].lower(), (url or "").split("?")[0].lower())
        if key in seen:
            return
        seen.add(key)
        pool.append({
            "date": str(d or "")[:10],
            "source": _clean_ws(src),
            "tier": tier or "Wire",
            "title": title_c,
            "summary": _clean_ws(summary)[:420],
            "why": _clean_ws(why)[:320],
            "url": url or "",
            "tickers": [str(x).strip().upper() for x in (tickers or []) if x],
            "topic": (topic or "").lower(),
            "origin": origin,
        })

    # 1. Breve Matutinum curated Nuntii feed (public wire items ONLY)
    bm_feed = BREVE_ROOT / "data" / "feed.json"
    if bm_feed.exists():
        try:
            doc = json.loads(bm_feed.read_text(encoding="utf-8"))
            for it in (doc.get("items") or []):
                if _is_private_nuntii(it):
                    continue
                add_item(
                    it.get("d", ""),
                    it.get("src", "Nuntii"),
                    it.get("tier", "Wire"),
                    it.get("h", ""),
                    it.get("s", ""),
                    it.get("why", ""),
                    it.get("url", ""),
                    it.get("tk") or it.get("tickers") or [],
                    it.get("topic", ""),
                    "Nuntii",
                )
        except Exception:
            pass

    # 2. Breve Matutinum daily wire_news.json (latest 4 days, public RSS/wire ONLY)
    daily_dirs = sorted(glob.glob(str(BREVE_ROOT / "data" / "daily" / "20*")), reverse=True)[:4]
    for dd in daily_dirs:
        wp = Path(dd) / "wire_news.json"
        if not wp.exists():
            continue
        try:
            items = json.loads(wp.read_text(encoding="utf-8"))
            if isinstance(items, dict):
                items = items.get("items") or []
            for it in items:
                if _is_private_nuntii(it):
                    continue
                add_item(
                    str(it.get("ts") or it.get("d") or "")[:10],
                    it.get("source") or it.get("src") or "Nuntii Wire",
                    it.get("tier") or "Wire",
                    it.get("text") or it.get("h") or it.get("title") or "",
                    it.get("summary") or it.get("s") or "",
                    it.get("why") or "",
                    it.get("url") or "",
                    it.get("tickers") or it.get("tk") or [],
                    it.get("topic") or "",
                    "Nuntii Wire",
                )
        except Exception:
            pass

    # 3. Energy Desk public RSS/wire feed.json & fincept_news.json
    ed_feed = ROOT / "data" / "news" / "feed.json"
    if ed_feed.exists():
        try:
            items = json.loads(ed_feed.read_text(encoding="utf-8"))
            if isinstance(items, list):
                for it in items:
                    if _is_private_nuntii(it):
                        continue
                    add_item(
                        str(it.get("ts") or "")[:10],
                        it.get("source") or it.get("handle") or "Energy Desk Wire",
                        it.get("tier") or "Wire",
                        it.get("text") or "",
                        it.get("summary") or "",
                        it.get("why") or "",
                        it.get("url") or "",
                        it.get("tickers") or [],
                        "",
                        "Desk Wire",
                    )
        except Exception:
            pass

    ed_fn = ROOT / "data" / "news" / "fincept_news.json"
    if ed_fn.exists():
        try:
            doc = json.loads(ed_fn.read_text(encoding="utf-8"))
            for it in (doc.get("items") or []):
                tks = list(it.get("tickers") or [])
                if it.get("ticker") and it["ticker"] not in tks:
                    tks.append(it["ticker"])
                add_item(
                    str(it.get("published") or "")[:10],
                    it.get("source") or "Fincept News",
                    "Fincept",
                    it.get("title") or "",
                    it.get("summary") or "",
                    "",
                    it.get("url") or "",
                    tks,
                    "",
                    "Fincept Wire",
                )
        except Exception:
            pass

    pool.sort(key=lambda x: (x["date"], 1 if x["origin"] == "Nuntii" else 0), reverse=True)
    return pool


def _company_stems(company_name: str) -> List[str]:
    nm = re.sub(
        r"\b(inc\.?|corp\.?|corporation|company|co\.?|ltd\.?|limited|llc|l\.?p\.?|plc|"
        r"holdings?|group|resources?|energy|oil|gas|petroleum|partners?|trust|royalty|"
        r"enterprises?|international|services?|technologies|solutions?|industries)\b",
        "",
        company_name or "",
        flags=re.I,
    )
    nm = re.sub(r"[^A-Za-z0-9\s&-]", " ", nm)
    nm = re.sub(r"\s+", " ", nm).strip()
    stems = []
    full_clean = re.sub(r"\b(inc\.?|corp\.?|ltd\.?|llc|l\.?p\.?|plc)\b", "", company_name or "", flags=re.I).strip(" ,.")
    if len(full_clean) >= 5:
        stems.append(full_clean)
    if len(nm) >= 5 and nm.lower() != full_clean.lower():
        stems.append(nm)
    return stems


def match_nuntii_for_ticker(
    tk: str,
    company_name: str,
    subsector_key: str,
    pool: List[dict],
) -> Tuple[List[dict], List[dict]]:
    tk_u = tk.upper()
    tk_base = tk_u.split(":")[0]
    stems = _company_stems(company_name)
    # Strict ticker regex for short tickers (<=3 chars must be uppercase or in explicit tickers list)
    short_tk = len(tk_base) <= 3
    tk_re = re.compile(rf"(?:\b|\$|\(){re.escape(tk_base)}(?:\b|\))") if short_tk else re.compile(rf"\b{re.escape(tk_base)}\b", re.I)
    stem_res = [re.compile(rf"\b{re.escape(s)}\b", re.I) for s in stems if len(s) >= 5]

    sec_kws = SUBSECTOR_KEYWORDS.get(subsector_key, SUBSECTOR_KEYWORDS["upstream"])

    ticker_hits: List[dict] = []
    sector_hits: List[Tuple[int, dict]] = []

    for it in pool:
        blob = f"{it['title']} {it['summary']} {it['why']}"
        in_tks = tk_u in it["tickers"] or tk_base in it["tickers"]
        in_txt = bool(tk_re.search(blob)) if not short_tk else bool(re.search(rf"(\${re.escape(tk_base)}\b|\({re.escape(tk_base)}\)|\b{re.escape(tk_base)}\b)", it["title"]))
        in_name = any(rx.search(blob) for rx in stem_res)

        if in_tks or in_txt or in_name:
            ticker_hits.append(it)
            continue

        # Score macro/subsector relevance for Nuntii items (prefer curated Nuntii first!)
        if it["origin"] in ("Nuntii", "Nuntii Wire"):
            low = blob.lower()
            hits = sum(1 for kw in sec_kws if kw in low)
            if hits > 0:
                score = hits * 3 + (4 if it["origin"] == "Nuntii" else 1) + (2 if it["tier"] in ("Reuters", "Newswire") else 0)
                sector_hits.append((score, it))

    sector_hits.sort(key=lambda x: (x[0], x[1]["date"]), reverse=True)
    return ticker_hits[:12], [x[1] for x in sector_hits[:8]]


def _fetch_html(session: requests.Session, url: str, timeout: int = 10) -> Optional[Tuple[str, str]]:
    """Fetch HTML text politely; returns (final_url, html_text) or None."""
    if not url or not url.startswith(("http://", "https://")):
        return None
    try:
        resp = session.get(url, timeout=timeout, allow_redirects=True, headers=HEADERS)
        if resp.status_code >= 400:
            return None
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if "html" not in ctype and "xml" not in ctype and "text" not in ctype:
            return None
        text = resp.text
        if not text or len(text) < 200:
            return None
        return resp.url, text[:450_000]
    except Exception:
        return None


def _parse_html(raw_html: str) -> CleanHTMLParser:
    p = CleanHTMLParser()
    try:
        p.feed(raw_html)
    except Exception:
        pass
    p._flush_block()
    return p


def _same_org_domain(base_host: str, target_host: str) -> bool:
    b = base_host.lower().lstrip("www.")
    t = target_host.lower().lstrip("www.")
    if not b or not t:
        return False
    if b == t or t.endswith("." + b) or b.endswith("." + t):
        return True
    # Allow investor-relations hosts like ir.company.com, investors.company.com, company.q4ir.com
    b_root = ".".join(b.split(".")[-2:])
    t_root = ".".join(t.split(".")[-2:])
    return b_root == t_root


def _classify_link(url: str, link_text: str) -> Tuple[str, int]:
    u_low = url.lower()
    t_low = (link_text or "").lower()
    if any(u_low.endswith(ext) for ext in (".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".zip", ".mp4", ".docx", ".xlsx")):
        return "", 0
    if any(bad in u_low for bad in ("mailto:", "tel:", "javascript:", "careers", "jobs", "login", "privacy", "cookie", "terms", "contact", "search", "facebook", "linkedin", "twitter", "instagram", "youtube")):
        return "", 0
    for cat, prio, rx in LINK_PRIORITY_RULES:
        if rx.search(u_low):
            return cat, prio
    if any(w in t_low for w in ("operations", "assets", "projects", "properties", "fleet", "refineries", "basins", "portfolio")):
        return "operations", 9
    if any(w in t_low for w in ("investors", "investor relations")):
        return "investors", 8
    if any(w in t_low for w in ("news", "press releases", "newsroom", "media")):
        return "news", 7
    if any(w in t_low for w in ("about us", "our company", "overview", "strategy", "what we do")):
        return "about", 5
    return "", 0


def crawl_corporate_website(website: str) -> dict:
    """Politely crawl homepage + up to 5 high-value operations/IR/news pages."""
    out = {
        "website": website,
        "status": "no_website" if not website else "ok",
        "pages_fetched": [],
        "meta_description": "",
        "operations_facts": [],
        "press_releases": [],
    }
    if not website:
        return out
    if not website.startswith(("http://", "https://")):
        website = "https://" + website

    sess = requests.Session()
    home = _fetch_html(sess, website, timeout=11)
    if not home:
        # Try https/www toggle once
        parsed = urlparse(website)
        alt_host = parsed.netloc[4:] if parsed.netloc.startswith("www.") else "www." + parsed.netloc
        alt_url = f"https://{alt_host}{parsed.path or '/'}"
        home = _fetch_html(sess, alt_url, timeout=10)
    if not home:
        out["status"] = "unreachable"
        return out

    home_url, home_html = home
    base_host = urlparse(home_url).netloc
    hp = _parse_html(home_html)
    home_title = _clean_ws(" ".join(hp.title_parts))
    out["meta_description"] = hp.meta_desc[:320]

    pages: List[Tuple[str, str, str, CleanHTMLParser]] = [("homepage", home_url, home_title, hp)]
    visited = {home_url.rstrip("/").lower()}

    # Discover high-priority subpages across categories (operations, investors, news, about)
    candidates: List[Tuple[int, str, str]] = []
    seen_cand = set()
    for href, ltxt in hp.links:
        full = urljoin(home_url, href).split("#")[0]
        pu = urlparse(full)
        if pu.scheme not in ("http", "https"):
            continue
        if not _same_org_domain(base_host, pu.netloc):
            # Allow known IR hosts if link text explicitly says Investor Relations
            if not (any(k in (ltxt or "").lower() for k in ("investor", "press release", "newsroom")) and any(h in pu.netloc.lower() for h in ("q4ir", "gcs-web", "q4inc", "businesswire", "globenewswire", "investor"))):
                continue
        norm = full.rstrip("/").lower()
        if norm in visited or norm in seen_cand:
            continue
        cat, prio = _classify_link(full, ltxt)
        if prio > 0:
            seen_cand.add(norm)
            candidates.append((prio, cat, full))

    # Pick top diverse links (max 2 per category, total max 5 subpages)
    candidates.sort(key=lambda x: (-x[0], len(x[2])))
    chosen: List[Tuple[str, str]] = []
    cat_counts: Dict[str, int] = {}
    for _prio, cat, u in candidates:
        if cat_counts.get(cat, 0) >= 2:
            continue
        chosen.append((cat, u))
        cat_counts[cat] = cat_counts.get(cat, 0) + 1
        if len(chosen) >= 5:
            break

    # If no investor/news link found on homepage, probe standard /investors and /operations
    if not any(c in ("investors", "news") for c, _ in chosen):
        root_origin = f"{urlparse(home_url).scheme}://{base_host}"
        for cat, path in (("investors", "/investors"), ("operations", "/operations"), ("news", "/news")):
            u = root_origin + path
            if u.rstrip("/").lower() not in visited and len(chosen) < 5:
                chosen.append((cat, u))

    for cat, u in chosen:
        if u.rstrip("/").lower() in visited:
            continue
        res = _fetch_html(sess, u, timeout=9)
        if not res:
            continue
        f_url, f_html = res
        visited.add(f_url.rstrip("/").lower())
        pp = _parse_html(f_html)
        pt = _clean_ws(" ".join(pp.title_parts))
        pages.append((cat, f_url, pt, pp))

    # Extract clean operational facts and press releases
    fact_candidates: List[Tuple[int, str, str, str]] = []
    seen_facts = set()
    pr_items: List[dict] = []
    seen_pr = set()

    for cat, p_url, p_title, parser in pages:
        total_chars = sum(len(b[1]) for b in parser.blocks)
        out["pages_fetched"].append({
            "category": cat,
            "url": p_url,
            "title": p_title[:120],
            "text_blocks": len(parser.blocks),
            "chars": total_chars,
        })

        # Press releases / IR news links on investors/news/homepage
        if cat in ("news", "investors", "homepage"):
            for href, ltxt in parser.links:
                if len(ltxt) < 28 or len(ltxt) > 220:
                    continue
                if NOISE_PATTERNS.search(ltxt):
                    continue
                full = urljoin(p_url, href).split("#")[0]
                has_date = DATE_RE.search(ltxt)
                is_news_url = bool(re.search(r"/(news|press|release|announcement|news-details|newsroom)/", full, re.I))
                if has_date or (is_news_url and len(ltxt) >= 35):
                    key = ltxt[:65].lower()
                    if key in seen_pr:
                        continue
                    seen_pr.add(key)
                    pr_items.append({
                        "date": has_date.group(1) if has_date else "",
                        "title": ltxt[:190],
                        "url": full,
                        "page": cat,
                    })

        # Operational/project facts from paragraphs & list items
        for tag, txt in parser.blocks:
            if len(txt) < 65 or len(txt) > 650:
                continue
            if NOISE_PATTERNS.search(txt):
                continue
            # Split very long paragraphs cleanly if needed
            sig_hits = len(OPS_SIGNAL_RE.findall(txt))
            has_num = bool(re.search(r"\b\d[\d,\.]*\s*(%|million|billion|mboe|boe|bpd|bopd|mcf|mmcf|bcf|acres|wells|rigs|vessels|mw|gw|miles|km|years?|\$)", txt, re.I)) or ("$" in txt)
            if sig_hits == 0 and not has_num:
                continue
            norm = re.sub(r"[^a-z0-9]+", " ", txt.lower())[:90]
            if norm in seen_facts:
                continue
            seen_facts.add(norm)
            score = sig_hits * 3 + (4 if has_num else 0) + (3 if cat == "operations" else 2 if cat in ("about", "products") else 1)
            fact_candidates.append((score, txt[:360], p_url, cat))

    fact_candidates.sort(key=lambda x: x[0], reverse=True)
    out["operations_facts"] = [
        {"text": t, "url": u, "category": c}
        for _sc, t, u, c in fact_candidates[:10]
    ]
    out["press_releases"] = pr_items[:8]
    if not out["operations_facts"] and not out["press_releases"] and out["meta_description"]:
        out["operations_facts"] = [{"text": out["meta_description"], "url": home_url, "category": "homepage"}]
    return out


def fetch_news_source_excerpts(news_items: List[dict], max_articles: int = 4) -> List[dict]:
    """Follow high-signal public news article URLs to extract fuller context beyond headlines."""
    sess = requests.Session()
    excerpts: List[dict] = []
    seen_urls = set()

    for it in news_items:
        if len(excerpts) >= max_articles:
            break
        url = str(it.get("url") or "").strip()
        if not url or not url.startswith(("http://", "https://")):
            continue
        host = urlparse(url).netloc.lower()
        if any(host == d or host.endswith("." + d) for d in SKIP_NEWS_DOMAINS):
            continue
        norm = url.split("?")[0].rstrip("/").lower()
        if norm in seen_urls:
            continue
        seen_urls.add(norm)

        res = _fetch_html(sess, url, timeout=8)
        if not res:
            continue
        f_url, raw_html = res
        p = _parse_html(raw_html)
        paras = []
        for tag, txt in p.blocks:
            if tag not in ("p", "blockquote"):
                continue
            if len(txt) < 85 or len(txt) > 900:
                continue
            if NOISE_PATTERNS.search(txt):
                continue
            paras.append(txt)
            if len(paras) >= 3:
                break
        excerpt = " ".join(paras)[:560] if paras else p.meta_desc[:320]
        if len(excerpt) < 70:
            continue
        excerpts.append({
            "date": str(it.get("date") or it.get("published") or "")[:10],
            "source": str(it.get("source") or ""),
            "title": str(it.get("title") or "")[:180],
            "url": f_url,
            "excerpt": excerpt,
        })
    return excerpts


def collect_for_ticker(tk: str, nuntii_pool: List[dict]) -> dict:
    tk_u = tk.strip().upper()
    safe_tk = tk_u.replace(":", "_")
    bdoc_path = ROOT / "data" / "briefs" / "data" / f"{safe_tk}.json"
    bdoc = json.loads(bdoc_path.read_text(encoding="utf-8")) if bdoc_path.exists() else {}
    fincept = bdoc.get("fincept") or {}
    profile = fincept.get("profile") or {}
    company_name = str(profile.get("companyName") or profile.get("shortName") or tk_u)
    website = str(profile.get("website") or "").strip()

    # Determine subsector key from existing summary or profile
    sum_path = ROOT / "data" / "briefs" / "summaries" / f"{safe_tk}.json"
    sub_key = "upstream"
    if sum_path.exists():
        try:
            sd = json.loads(sum_path.read_text(encoding="utf-8"))
            sl = str(sd.get("subsector") or "").lower()
            if "refin" in sl:
                sub_key = "refining"
            elif "integrat" in sl:
                sub_key = "integrated"
            elif "gas" in sl or "lng" in sl:
                sub_key = "gas"
            elif "midstream" in sl or "pipeline" in sl:
                sub_key = "midstream"
            elif "tanker" in sl or "ship" in sl or "maritime" in sl:
                sub_key = "tankers"
            elif "service" in sl or "drilling" in sl or "equipment" in sl:
                sub_key = "ofs"
            elif "royalty" in sl or "mineral" in sl:
                sub_key = "royalty"
            elif "coal" in sl:
                sub_key = "coal"
            elif "renew" in sl or "biofuel" in sl or "ethanol" in sl:
                sub_key = "renewables"
        except Exception:
            pass

    # 1. Nuntii & Desk Wire matching
    nuntii_ticker_hits, nuntii_sector_ctx = match_nuntii_for_ticker(tk_u, company_name, sub_key, nuntii_pool)

    # 2. News source deep fetch (combine Fincept per-ticker news + Nuntii ticker hits)
    fincept_news = []
    for n in (fincept.get("news") or []):
        if isinstance(n, dict) and n.get("url"):
            fincept_news.append({
                "date": str(n.get("published") or "")[:10],
                "source": str(n.get("source") or "Fincept"),
                "title": str(n.get("title") or ""),
                "url": str(n.get("url") or ""),
            })
    combined_article_queue = nuntii_ticker_hits + fincept_news
    news_excerpts = fetch_news_source_excerpts(combined_article_queue, max_articles=4)

    # 3. Official corporate website crawl
    corp_site = crawl_corporate_website(website)

    payload = {
        "ticker": tk_u,
        "safe_ticker": safe_tk,
        "company_name": company_name,
        "subsector_key": sub_key,
        "collected_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "corporate_website": corp_site,
        "news_source_excerpts": news_excerpts,
        "nuntii_ticker_hits": nuntii_ticker_hits,
        "nuntii_sector_context": nuntii_sector_ctx,
    }

    out_dir = ROOT / "data" / "briefs" / "corp_intel"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{safe_tk}.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "ticker": tk_u,
        "site_status": corp_site["status"],
        "pages": len(corp_site["pages_fetched"]),
        "ops_facts": len(corp_site["operations_facts"]),
        "press_releases": len(corp_site["press_releases"]),
        "news_excerpts": len(news_excerpts),
        "nuntii_hits": len(nuntii_ticker_hits),
        "nuntii_sector": len(nuntii_sector_ctx),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Collect corporate website, news-source, and public Nuntii intel")
    ap.add_argument("--tickers", nargs="*", help="Specific tickers (default: all generated briefs)")
    ap.add_argument("--all", action="store_true", help="Collect for all generated briefs")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    if args.tickers:
        tks = [t.strip().upper() for t in args.tickers]
    else:
        tks = sorted({
            p.stem.replace("_", ":").upper()
            for p in (ROOT / "data" / "briefs" / "html").glob("*.html")
        })

    pool = load_public_nuntii_pool()
    print(f"Loaded {len(pool)} public Nuntii & Desk wire items; collecting for {len(tks)} ticker(s)...", flush=True)

    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for res in ex.map(lambda tk: collect_for_ticker(tk, pool), tks):
            results.append(res)
            print(
                f"  {res['ticker']:8s} site={res['site_status']:11s} pages={res['pages']} "
                f"ops={res['ops_facts']:2d} pr={res['press_releases']} news={res['news_excerpts']} "
                f"nuntii={res['nuntii_hits']}+{res['nuntii_sector']}",
                flush=True,
            )

    ok_sites = sum(1 for r in results if r["site_status"] == "ok" and (r["ops_facts"] > 0 or r["press_releases"] > 0))
    total_facts = sum(r["ops_facts"] for r in results)
    total_prs = sum(r["press_releases"] for r in results)
    total_ex = sum(r["news_excerpts"] for r in results)
    print(json.dumps({
        "tickers": len(results),
        "corp_sites_extracted": ok_sites,
        "total_ops_facts": total_facts,
        "total_press_releases": total_prs,
        "total_news_excerpts": total_ex,
        "public_nuntii_pool": len(pool),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
