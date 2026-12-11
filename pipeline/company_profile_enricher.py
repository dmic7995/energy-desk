#!/usr/bin/env python3
"""Multi-source corporate profile collector & Section II introduction synthesizer.

Draws from:
  1. Official Corporate Website (About / Operations / Overview / meta description)
  2. Fincept (data/briefs/data/<TK>.json + data/fincept/corporate_snapshot.json)
  3. Live Yahoo Finance (yfinance: updated summary, officers/CEO, scale, HQ, exchange)
  4. StockAnalysis.com (free mass-market profile: updated description, CEO, founded/IPO, HQ)
  5. Wikipedia REST & Search API (free public encyclopedia: founding & corporate lineage)
  6. SEC EDGAR Submissions API + data/briefs/projects/<TK>.json (SIC, filings, 2024–2026 projects)

Outputs cached per-ticker JSON to: data/briefs/profiles/<SAFE_TK>.json
Also exports `build_corporate_profile_intro(...)` for pipeline/render_mensura_brief.py.
"""
from __future__ import annotations

import argparse
import html as html_lib
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
PROFILES_DIR = ROOT / "data" / "briefs" / "profiles"

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

SEC_HEADERS = {
    "User-Agent": os.environ.get("SEC_USER_AGENT", "").strip() or "EnergyDeskResearch/1.0 (set SEC_USER_AGENT)",
    "Accept": "application/json",
}

WIKI_HEADERS = {
    "User-Agent": "EnergyDeskResearch/1.0 (https://dmic7995.github.io/energy-desk/)",
    "Accept": "application/json",
}

# Fallback / authoritative About & Operations URLs for sites whose homepage blocks bots or lacks text
WEBSITE_FALLBACKS: Dict[str, List[str]] = {
    "AMPY": ["https://www.amplifyenergy.com/operations/", "https://www.amplifyenergy.com/about-us/"],
    "CRC": ["https://www.crc.com/about-us/", "https://www.crc.com/operations/", "https://www.crc.com/"],
    "PCCYF": ["https://www.petrochina.com.cn/ptr/gsjj/gsjs_common.shtml", "https://en.wikipedia.org/wiki/PetroChina"],
    "WBI": ["https://www.wbinfra.com/about/", "https://www.wbinfra.com/operations/", "https://www.wbinfra.com/"],
    "XOM": ["https://corporate.exxonmobil.com/who-we-are", "https://corporate.exxonmobil.com/what-we-do"],
    "EROK": ["https://www.erok.com/", "https://www.erok.com/about", "https://www.erok.com/assets"],
    "EOG": ["https://www.eogresources.com/company/", "https://www.eogresources.com/operations/"],
    "TBN": ["https://www.tamboran.com/about-us/", "https://www.tamboran.com/operations/"],
    "VLERF": ["https://www.valeuraenergy.com/about/", "https://www.valeuraenergy.com/operations/"],
    "JRNGF": ["https://www.journeyenergy.ca/company/", "https://www.journeyenergy.ca/operations/"],
    "TWMIF": ["https://www.tidewatermidstream.com/about/", "https://www.tidewatermidstream.com/operations/"],
    "ESOA": ["https://energyservicesofamerica.com/about-us/", "https://energyservicesofamerica.com/"],
    "BDCO": ["https://www.blue-dolphin-energy.com/about-us/", "https://www.blue-dolphin-energy.com/operations/"],
    "TGS": ["https://www.tgs.com.ar/en/nosotros", "https://www.tgs.com.ar/en/negocios"],
}

# Explicit Wikipedia page titles for tickers where search might be ambiguous
WIKI_TITLE_OVERRIDES: Dict[str, str] = {
    "PSX": "Phillips 66",
    "XOM": "ExxonMobil",
    "VLO": "Valero Energy",
    "EOG": "EOG Resources",
    "RRC": "Range Resources",
    "CNX": "CNX Resources",
    "CRC": "California Resources Corporation",
    "NBR": "Nabors Industries",
    "CLB": "Core Laboratories",
    "TK": "Teekay",
    "VTOL": "Bristow Group",
    "PCCYF": "PetroChina",
    "TGS": "Transportadora de Gas del Sur",
    "GEI:CA": "Gibson Energy",
    "REX": "REX American Resources",
    "PBT": "Permian Basin Royalty Trust",
    "TTI": "Tetra Technologies",
    "XPRO": "Expro Group",
    "BKV": "BKV Corporation",
    "AMPY": "Amplify Energy",
    "INVX": "Innovex International",
    "SOIL:CA": "Saturn Oil & Gas",
    "SGY:CA": "Surge Energy",
    "TBN": "Tamboran Resources",
    "VLERF": "Valeura Energy",
}

PROMO_RE = re.compile(
    r"(learn more|read more|click here|discover the advantages|explore our|watch video|"
    r"cookie|privacy policy|terms of use|subscribe|sign in|log in|all rights reserved|"
    r"javascript|accept all|manage preferences|skip to|careers|contact us|investor presentation|"
    r"delayed market data|cost depletion calculator|tax calculator|download pdf|follow us|"
    r"copyright\s*©?|forward-looking statements|safe harbor|403 forbidden|page not found|"
    r"access denied|we value your privacy|enable cookies|best-in-class|world-class energy solutions|"
    r"powering the future|modern life|essential to modern|rewarding careers|sustainable future|"
    r"visionary full-cycle|award-winning safety|safe and profitable|ancient seafloor|treasure trove)",
    re.I,
)

ENERGY_VERIFY_RE = re.compile(
    r"\b(oil|gas|petroleum|energy|refin|pipeline|midstream|upstream|downstream|drilling|"
    r"oilfield|tanker|shipping|lng|ethanol|biofuel|royalty|mineral|shale|permian|marcellus|"
    r"offshore|helicopter|aviation|reservoir|well|water|carbon|hydrocarbon|natural gas|crude|fuel)\b",
    re.I,
)

STOPWORDS = {
    "the", "and", "for", "with", "that", "from", "this", "into", "across", "through",
    "its", "their", "which", "also", "other", "such", "more", "most", "about", "company",
    "corporation", "corp", "inc", "llc", "ltd", "limited", "energy", "operates", "engages",
    "provides", "offers", "based", "headquartered", "united", "states", "canada", "segments",
    "segment", "operations", "products", "services", "business", "including", "together",
    "subsidiaries", "primarily", "well", "into", "over", "under", "between",
}


def load_json(path: Path, default: Any = None) -> Any:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def clean_space(txt: str) -> str:
    txt = html_lib.unescape(str(txt or ""))
    # Repair occasional Latin-1 decoded UTF-8 mojibake (e.g., "JosÃ©" -> "José")
    if "Ã" in txt or "Â" in txt:
        try:
            fixed = txt.encode("latin-1").decode("utf-8")
            txt = fixed
        except Exception:
            pass
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def clean_ceo_name(name: str) -> str:
    s = clean_space(name)
    if not s:
        return ""
    s = re.sub(r"^(Mr\.|Ms\.|Mrs\.|Dr\.)\s+", "", s).strip()
    # Strip trailing academic/professional credentials
    s = re.sub(r"(?:,?\s*\b(?:B\.?Sc\.?|M\.?Sc\.?|Ph\.?D\.?|M\.?B\.?A\.?|C\.?P\.?A\.?|C\.?F\.?A\.?|J\.?D\.?|P\.?Eng\.?|LL\.?B\.?|C\.?A\.?|Jr\.?|Sr\.?)\b\.?)+$", "", s, flags=re.I).strip(" ,")
    return s if 3 <= len(s) <= 42 else ""


def fix_known_typos(txt: str) -> str:
    txt = clean_space(txt)
    replacements = [
        (r"\bacross in the heart of\b", "across the heart of"),
        (r"\bLLC,\s+water infrastructure company,\s+provides\b", "LLC, a water infrastructure company, provides"),
        (r"\bcalifornia refineries\b", "California refineries"),
        (r"\$\s+(\d)", r"$\1"),
        (r"\s+([,.;:])", r"\1"),
        (r"\.\.+", "."),
    ]
    for pat, rep in replacements:
        txt = re.sub(pat, rep, txt)
    return txt.strip()


def split_sentences(txt: str) -> List[str]:
    txt = fix_known_typos(txt)
    if not txt:
        return []
    # Protect common abbreviations
    protected = re.sub(
        r"\b(Inc|Corp|Ltd|Co|U\.S|U\.K|St|Dr|Mr|Ms|No|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|Approx|etc)\.",
        lambda m: m.group(1) + "<DOT>",
        txt,
    )
    # Protect decimals like 1.5
    protected = re.sub(r"(\d)\.(\d)", r"\1<DEC>\2", protected)
    raw = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", protected)
    out = []
    for s in raw:
        s = s.replace("<DOT>", ".").replace("<DEC>", ".").strip()
        if len(s) >= 24:
            if not s.endswith((".", "!", "?")):
                s += "."
            out.append(s)
    return out


def content_tokens(txt: str) -> set:
    toks = set(re.findall(r"[a-z0-9]{3,}", txt.lower()))
    return toks - STOPWORDS


def sentence_overlap(a: str, b: str) -> float:
    ta, tb = content_tokens(a), content_tokens(b)
    if not ta or not tb:
        return 0.0
    inter = len(ta & tb)
    denom = min(len(ta), len(tb))
    return inter / max(1, denom)


def fmt_money_compact(v: Optional[float], currency: str = "USD") -> str:
    if v is None:
        return ""
    try:
        x = float(v)
    except Exception:
        return ""
    if not (x == x) or abs(x) < 1e3:
        return ""
    sign = "-" if x < 0 else ""
    ax = abs(x)
    cur = str(currency or "USD").strip().upper()
    if cur == "USD":
        sym = "$"
    elif cur == "CAD":
        sym = "C$"
    else:
        sym = f"{cur} "
    if ax >= 1e12:
        return f"{sign}{sym}{ax / 1e12:.2f} trillion"
    if ax >= 1e9:
        return f"{sign}{sym}{ax / 1e9:.2f} billion"
    if ax >= 1e6:
        return f"{sign}{sym}{ax / 1e6:.1f} million"
    return f"{sign}{sym}{ax:,.0f}"


def normalize_exchange(exch: str, tk_u: str) -> str:
    e = str(exch or "").strip().upper()
    mapping = {
        "NYQ": "NYSE", "NYSE": "NYSE", "NEW YORK STOCK EXCHANGE": "NYSE",
        "NMS": "NASDAQ", "NGM": "NASDAQ", "NCM": "NASDAQ", "NASDAQ": "NASDAQ", "NASDAQGS": "NASDAQ", "NASDAQGM": "NASDAQ", "NASDAQCM": "NASDAQ",
        "ASE": "NYSE American", "NYSE AMERICAN": "NYSE American", "AMEX": "NYSE American",
        "TOR": "TSX", "TSX": "TSX", "TORONTO": "TSX", "TORONTO STOCK EXCHANGE": "TSX",
        "PNK": "OTC Markets", "OTC": "OTC Markets", "OTCQX": "OTCQX", "OTCQB": "OTCQB", "OTHER OTC": "OTC Markets",
    }
    for k, v in mapping.items():
        if k == e or (len(k) >= 4 and k in e):
            return v
    if tk_u.endswith(":CA"):
        return "TSX"
    return exch.strip() if exch and len(exch.strip()) <= 20 else ""


# ---------------------------------------------------------------------------
# Source 1: StockAnalysis.com (free mass-market profile)
# ---------------------------------------------------------------------------
def stockanalysis_urls(tk_u: str) -> List[str]:
    if tk_u.endswith(":CA"):
        sym = tk_u.split(":")[0].lower()
        return [f"https://stockanalysis.com/quote/tsx/{sym}/company/"]
    sym = tk_u.lower().replace(":", ".").replace("_", ".")
    return [
        f"https://stockanalysis.com/stocks/{sym}/company/",
        f"https://stockanalysis.com/quote/otc/{sym}/company/",
    ]


def fetch_stockanalysis(tk_u: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for url in stockanalysis_urls(tk_u):
        try:
            r = requests.get(url, headers=BROWSER_HEADERS, timeout=12, allow_redirects=True)
            if r.status_code != 200 or len(r.text) < 2000:
                continue
            r.encoding = "utf-8"
            soup = BeautifulSoup(r.text, "lxml")
            # Company Description section
            desc_parts: List[str] = []
            for h in soup.find_all(["h2", "h3"]):
                if "company description" in h.get_text(" ", strip=True).lower():
                    sib = h.find_next_sibling()
                    while sib and sib.name in ("p", "div"):
                        for p in (sib.find_all("p") if sib.name == "div" else [sib]):
                            t = clean_space(p.get_text(" ", strip=True))
                            if len(t) >= 40 and not PROMO_RE.search(t):
                                desc_parts.append(t)
                        if desc_parts:
                            break
                        sib = sib.find_next_sibling()
                    break
            if not desc_parts:
                # Fallback: look for longest main-area paragraph mentioning company/operates/engages
                for p in soup.find_all("p"):
                    t = clean_space(p.get_text(" ", strip=True))
                    if len(t) >= 120 and re.search(r"\b(operates|engages|provides|explores|produces|refines|owns|headquartered|founded)\b", t, re.I) and not PROMO_RE.search(t):
                        desc_parts.append(t)
                        break

            # Key-value profile table (CEO, Founded, IPO Date, Employees, Sector, Industry, Headquarters, Exchange)
            kv: Dict[str, str] = {}
            for tr in soup.find_all("tr"):
                cells = [clean_space(c.get_text(" ", strip=True)) for c in tr.find_all(["th", "td"])]
                if len(cells) == 2 and cells[0] and cells[1]:
                    kv[cells[0].lower()] = cells[1]

            if desc_parts or kv:
                out = {
                    "url": r.url,
                    "description": " ".join(desc_parts[:2]).strip(),
                    "ceo": kv.get("ceo", ""),
                    "founded": kv.get("founded", ""),
                    "ipo_date": kv.get("ipo date", ""),
                    "employees": kv.get("employees", ""),
                    "sector": kv.get("sector", ""),
                    "industry": kv.get("industry", ""),
                    "exchange": kv.get("exchange", ""),
                    "headquarters": kv.get("headquarters", "") or kv.get("country", ""),
                    "website": kv.get("website", ""),
                }
                return out
        except Exception:
            continue
    return out


# ---------------------------------------------------------------------------
# Source 2: Live Yahoo Finance (yfinance)
# ---------------------------------------------------------------------------
def fetch_yahoo_live(tk_u: str, yahoo_sym: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    try:
        import yfinance as yf
        sym = yahoo_sym or (tk_u.replace(":CA", ".TO") if tk_u.endswith(":CA") else tk_u)
        info = yf.Ticker(sym).info or {}
        if not isinstance(info, dict) or not info:
            return out
        ceo_name, ceo_title = "", ""
        for off in (info.get("companyOfficers") or []):
            if not isinstance(off, dict):
                continue
            title = str(off.get("title") or "")
            if re.search(r"\b(chief executive|ceo|president\s*&\s*ceo)\b", title, re.I):
                ceo_name = str(off.get("name") or "").strip()
                ceo_title = title.strip()
                break
        if not ceo_name:
            for off in (info.get("companyOfficers") or [])[:2]:
                if isinstance(off, dict) and re.search(r"\bpresident\b", str(off.get("title") or ""), re.I):
                    ceo_name = str(off.get("name") or "").strip()
                    ceo_title = str(off.get("title") or "").strip()
                    break
        # Clean prefixes like "Mr. " / "Ms. " / "Dr. "
        ceo_name = re.sub(r"^(Mr\.|Ms\.|Mrs\.|Dr\.)\s+", "", ceo_name).strip()
        out = {
            "symbol": sym,
            "description": fix_known_typos(info.get("longBusinessSummary") or ""),
            "ceo": ceo_name,
            "ceo_title": ceo_title,
            "employees": info.get("fullTimeEmployees"),
            "exchange": str(info.get("fullExchangeName") or info.get("exchange") or ""),
            "market_cap": info.get("marketCap"),
            "enterprise_value": info.get("enterpriseValue"),
            "total_revenue": info.get("totalRevenue"),
            "city": str(info.get("city") or ""),
            "state": str(info.get("state") or ""),
            "country": str(info.get("country") or ""),
            "website": str(info.get("website") or ""),
            "sector": str(info.get("sector") or ""),
            "industry": str(info.get("industry") or ""),
        }
    except Exception:
        pass
    return out


# ---------------------------------------------------------------------------
# Source 3: Wikipedia REST & Search API (strictly verified for energy relevance)
# ---------------------------------------------------------------------------
def _wiki_fetch_summary(title: str) -> Optional[Dict[str, Any]]:
    try:
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(title.replace(' ', '_'))}"
        r = requests.get(url, headers=WIKI_HEADERS, timeout=10)
        if r.status_code != 200:
            return None
        d = r.json()
        if d.get("type") == "disambiguation":
            return None
        extract = clean_space(d.get("extract") or "")
        if len(extract) < 80:
            return None
        if not ENERGY_VERIFY_RE.search(extract):
            return None
        return {
            "title": d.get("title") or title,
            "url": (d.get("content_urls") or {}).get("desktop", {}).get("page") or f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}",
            "extract": extract,
        }
    except Exception:
        return None


def fetch_wikipedia(tk_u: str, company_name: str) -> Dict[str, Any]:
    # 1. Override title first
    if tk_u in WIKI_TITLE_OVERRIDES:
        res = _wiki_fetch_summary(WIKI_TITLE_OVERRIDES[tk_u])
        if res:
            return res

    # 2. Try cleaned company name directly
    clean_name = re.sub(
        r",?\s*\b(Inc\.?|Corp\.?|Corporation|Company|Co\.?|LLC|L\.L\.C\.?|Ltd\.?|Limited|Holdings|Group|Trust|PLC|S\.A\.?)\b\.?",
        "",
        company_name,
        flags=re.I,
    ).strip(" ,.-")
    for cand in dict.fromkeys([company_name.strip(), clean_name]):
        if len(cand) >= 4:
            res = _wiki_fetch_summary(cand)
            if res:
                return res

    # 3. Search Wikipedia API with energy verification + name token match
    try:
        q = f'"{clean_name}" energy OR oil OR gas OR pipeline OR drilling OR refining'
        r = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": q, "srlimit": 3, "format": "json"},
            headers=WIKI_HEADERS,
            timeout=10,
        )
        if r.status_code == 200:
            hits = (r.json().get("query") or {}).get("search") or []
            name_toks = {t for t in re.findall(r"[a-z]{3,}", clean_name.lower()) if t not in {"energy", "oil", "gas", "resources", "corp", "inc"}}
            for h in hits:
                title = str(h.get("title") or "")
                t_low = title.lower()
                if name_toks and not any(tok in t_low for tok in name_toks):
                    continue
                res = _wiki_fetch_summary(title)
                if res:
                    return res
    except Exception:
        pass
    return {}


# ---------------------------------------------------------------------------
# Source 4: SEC EDGAR Submissions API (free, authoritative)
# ---------------------------------------------------------------------------
def fetch_sec_edgar(cik: str) -> Dict[str, Any]:
    digits = re.sub(r"\D", "", str(cik or ""))
    if not digits:
        return {}
    cik10 = digits.zfill(10)
    try:
        r = requests.get(f"https://data.sec.gov/submissions/CIK{cik10}.json", headers=SEC_HEADERS, timeout=12)
        if r.status_code != 200:
            return {}
        d = r.json()
        rec = (d.get("filings") or {}).get("recent") or {}
        forms = rec.get("form") or []
        dates = rec.get("filingDate") or []
        rpts = rec.get("reportDate") or []
        latest_10k = latest_10q = latest_20f = ""
        for fm, fd, rd in zip(forms, dates, rpts):
            if fm in ("10-K", "10-K/A") and not latest_10k:
                latest_10k = f"{fd} (FY period {rd})" if rd else fd
            elif fm in ("10-Q", "10-Q/A") and not latest_10q:
                latest_10q = f"{fd} (period {rd})" if rd else fd
            elif fm in ("20-F", "40-F") and not latest_20f:
                latest_20f = f"{fd} (FY period {rd})" if rd else fd
            if latest_10k and latest_10q:
                break
        return {
            "cik": cik10,
            "legal_name": clean_space(d.get("name") or ""),
            "sic": str(d.get("sic") or ""),
            "sic_description": clean_space(d.get("sicDescription") or ""),
            "state_of_inc": str(d.get("stateOfIncorporation") or ""),
            "exchanges": [x for x in (d.get("exchanges") or []) if x],
            "latest_10k": latest_10k,
            "latest_10q": latest_10q,
            "latest_20f": latest_20f,
        }
    except Exception:
        return {}


# ---------------------------------------------------------------------------
# Source 5: Official Corporate Website About / Operations Scraper
# ---------------------------------------------------------------------------
def _extract_about_paragraphs(html_text: str) -> Tuple[str, List[str]]:
    soup = BeautifulSoup(html_text, "lxml")
    meta_desc = ""
    for m in soup.find_all("meta"):
        nm = (m.get("name") or m.get("property") or "").lower()
        if nm in ("description", "og:description"):
            val = clean_space(m.get("content") or "")
            if len(val) > len(meta_desc):
                meta_desc = val
    for bad in soup(["script", "style", "noscript", "svg", "nav", "footer", "header", "form", "iframe"]):
        bad.decompose()
    paras: List[str] = []
    seen: set = set()
    for p in soup.find_all("p"):
        txt = clean_space(p.get_text(" ", strip=True))
        if len(txt) < 65 or len(txt) > 550:
            continue
        if PROMO_RE.search(txt):
            continue
        if not ENERGY_VERIFY_RE.search(txt):
            continue
        # Must look like a proper prose sentence (has period, not a Title-Case menu list)
        if "." not in txt or txt.count("|") >= 2 or txt.count("•") >= 3:
            continue
        words = txt.split()
        if len(words) < 10:
            continue
        title_ratio = sum(1 for w in words if w[:1].isupper()) / len(words)
        if title_ratio > 0.45:
            continue
        key = txt[:70].lower()
        if key in seen:
            continue
        seen.add(key)
        paras.append(txt)
        if len(paras) >= 8:
            break
    return meta_desc, paras


def fetch_corporate_website_profile(tk_u: str, safe_tk: str, base_url: str, existing_corp_intel: Dict[str, Any]) -> Dict[str, Any]:
    cw = (existing_corp_intel.get("corporate_website") or {}) if isinstance(existing_corp_intel, dict) else {}
    existing_meta = clean_space(cw.get("meta_description") or "")
    existing_facts = [
        clean_space(x.get("text") or "")
        for x in (cw.get("operations_facts") or [])
        if isinstance(x, dict) and x.get("text")
    ]
    out: Dict[str, Any] = {
        "url": base_url or cw.get("website") or "",
        "about_url": "",
        "meta_description": existing_meta,
        "about_paragraphs": [],
        "existing_ops_facts": existing_facts[:8],
    }

    cand_urls: List[str] = list(WEBSITE_FALLBACKS.get(tk_u, []))
    if base_url:
        root = base_url.rstrip("/")
        for suffix in ("/about", "/about-us", "/who-we-are", "/company", "/operations", ""):
            u = root + suffix
            if u not in cand_urls:
                cand_urls.append(u)

    best_paras: List[str] = []
    best_meta = existing_meta
    about_url = ""
    for u in cand_urls[:5]:
        if "wikipedia.org" in u:
            continue
        try:
            r = requests.get(u, headers=BROWSER_HEADERS, timeout=10, allow_redirects=True)
            if r.status_code != 200 or len(r.text) < 500:
                continue
            m, ps = _extract_about_paragraphs(r.text)
            if m and len(m) > len(best_meta) and not PROMO_RE.search(m):
                best_meta = m
            if ps:
                for p in ps:
                    if p not in best_paras:
                        best_paras.append(p)
                if not about_url:
                    about_url = r.url
            if len(best_paras) >= 4:
                break
        except Exception:
            continue

    out["about_url"] = about_url or out["url"]
    out["meta_description"] = best_meta
    out["about_paragraphs"] = best_paras[:6]
    return out


# ---------------------------------------------------------------------------
# Full per-ticker collector
# ---------------------------------------------------------------------------
def collect_ticker_profile(tk_u: str) -> Dict[str, Any]:
    safe_tk = tk_u.replace(":", "_").replace("/", "_")
    brief_data = load_json(ROOT / "data" / "briefs" / "data" / f"{safe_tk}.json", {})
    fc = (brief_data.get("fincept") or {}) if isinstance(brief_data, dict) else {}
    fc_prof = (fc.get("profile") or {}) if isinstance(fc, dict) else {}
    fc_info = (fc.get("info") or {}) if isinstance(fc, dict) else {}
    corp_intel = load_json(ROOT / "data" / "briefs" / "corp_intel" / f"{safe_tk}.json", {})
    projects = load_json(ROOT / "data" / "briefs" / "projects" / f"{safe_tk}.json", {})
    corp_snap_all = load_json(ROOT / "data" / "fincept" / "corporate_snapshot.json", {})
    corp_snap = (corp_snap_all.get("stocks") or {}).get(tk_u, {}) if isinstance(corp_snap_all, dict) else {}

    company_name = clean_space(
        fc_prof.get("companyName") or fc_info.get("company_name") or corp_snap.get("name") or corp_intel.get("company_name") or tk_u
    )
    yahoo_sym = str(fc.get("yahoo_symbol") or corp_snap.get("yahoo_symbol") or (tk_u.replace(":CA", ".TO") if tk_u.endswith(":CA") else tk_u))
    base_web = str(fc_prof.get("website") or fc_info.get("website") or (corp_intel.get("corporate_website") or {}).get("website") or "")
    cik = str(projects.get("cik") or "")

    # Fetch external sources
    sa = fetch_stockanalysis(tk_u)
    yf_live = fetch_yahoo_live(tk_u, yahoo_sym)
    wiki = fetch_wikipedia(tk_u, company_name)
    sec = fetch_sec_edgar(cik) if cik else {}
    web = fetch_corporate_website_profile(tk_u, safe_tk, base_web or yf_live.get("website") or sa.get("website") or "", corp_intel)

    sources_used: List[str] = []
    if web.get("about_paragraphs") or web.get("existing_ops_facts") or web.get("meta_description"):
        sources_used.append("Official Corporate Website")
    if fc_prof or fc_info or corp_snap:
        sources_used.append("Fincept")
    if yf_live.get("description") or yf_live.get("ceo"):
        sources_used.append("Yahoo Finance")
    if sa.get("description") or sa.get("ceo") or sa.get("founded"):
        sources_used.append("StockAnalysis")
    if wiki.get("extract"):
        sources_used.append("Wikipedia")
    if sec.get("legal_name") or projects.get("filings_read"):
        sources_used.append("SEC EDGAR")

    doc = {
        "ticker": tk_u,
        "safe_ticker": safe_tk,
        "company_name": company_name,
        "collected_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources_used": sources_used,
        "fincept": {
            "description": fix_known_typos(fc_prof.get("description") or fc_info.get("description") or ""),
            "city": clean_space(fc_prof.get("city") or fc_info.get("city") or ""),
            "state": clean_space(fc_prof.get("state") or fc_info.get("state") or ""),
            "country": clean_space(fc_prof.get("country") or fc_info.get("country") or ""),
            "employees": fc_prof.get("employees") or fc_info.get("employees"),
            "website": base_web,
            "sector": clean_space(fc_prof.get("sector") or fc_info.get("sector") or ""),
            "industry": clean_space(fc_prof.get("industry") or fc_info.get("industry") or ""),
            "exchange": clean_space(fc_prof.get("exchange") or fc_info.get("exchange") or ""),
        },
        "yahoo_live": yf_live,
        "stockanalysis": sa,
        "wikipedia": wiki,
        "sec_edgar": sec,
        "corporate_website": web,
    }
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    (PROFILES_DIR / f"{safe_tk}.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")
    return doc


# ---------------------------------------------------------------------------
# Third-person website sentence polisher
# ---------------------------------------------------------------------------
def _polish_website_sentence(raw: str, company_name: str) -> str:
    s = clean_space(raw)
    if not s or PROMO_RE.search(s):
        return ""
    if "." not in s:
        return ""
    # Reject repeated consecutive nav tokens like "Operations Operations"
    if re.search(r"\b([A-Za-z]{4,})\s+\1\b", s, re.I):
        return ""
    sents = split_sentences(s)
    if not sents:
        return ""
    cand = ""
    for st in sents:
        if len(st) < 55 or len(st) > 260:
            continue
        if PROMO_RE.search(st):
            continue
        if not ENERGY_VERIFY_RE.search(st):
            continue
        words = st.split()
        if len(words) < 10:
            continue
        # Reject headline/menu fragments with excessive Title-Case or ALL-CAPS words
        if sum(1 for c in st if c.isupper()) / max(1, len(st)) > 0.30:
            continue
        if sum(1 for w in words if w[:1].isupper()) / len(words) > 0.45:
            continue
        if re.search(r"^\s*(Home|About|Operations|Investors|News|Press|Business Operations|Q[1-4]\s+202\d|Third Quarter|Second Quarter|First Quarter|Fourth Quarter)", st, re.I):
            continue
        cand = st
        break
    if not cand:
        return ""
    # Convert first-person corporate voice cleanly to third person
    short_co = re.sub(r",?\s*(Inc\.?|Corp\.?|Corporation|LLC|Ltd\.?|Limited|Company)\.?$", "", company_name, flags=re.I).strip()
    if re.match(r"^(We|Our|At\s+[A-Z])", cand):
        cand = re.sub(r"^We are\b", f"On its corporate website, {short_co} describes itself as", cand)
        cand = re.sub(
            r"^We\s+(operate|own|provide|deliver|combine|focus|develop|produce|manage|specialize|supply|offer|connect|hold)\b",
            lambda m: f"On its corporate website, {short_co} notes that it {m.group(1)}s"
            if not m.group(1).endswith(("s", "ch", "sh", "x"))
            else f"On its corporate website, {short_co} notes that it {m.group(1)}es",
            cand,
        )
        cand = re.sub(r"^Our\s+", f"On its corporate website, {short_co} highlights that its ", cand)
        cand = re.sub(r"^At\s+[^,]+,\s*we\s+", f"On its corporate website, {short_co} states that it ", cand)
    cand = re.sub(r"\bour\b", "its", cand)
    cand = re.sub(r"\bOur\b", "Its", cand)
    cand = re.sub(r"\bwe are\b", "the company is", cand, flags=re.I)
    cand = re.sub(r"\bwe have\b", "the company has", cand, flags=re.I)
    cand = re.sub(
        r"\bwe\s+(touch|reach|watch|match|push|operate|own|provide|deliver|combine|focus|develop|produce|manage|specialize|supply|offer|connect|hold|serve|control|generate|maintain|process|transport|handle|store)\b",
        lambda m: f"the company {m.group(1)}es"
        if m.group(1).lower().endswith(("ch", "sh", "s", "x", "z"))
        else f"the company {m.group(1)}s",
        cand,
        flags=re.I,
    )
    cand = re.sub(r"\bwe\b", "the company", cand)
    if re.search(r"\b(we|our|us)\b", cand, re.I):
        return ""
    return cand


# ---------------------------------------------------------------------------
# Comprehensive Section II Corporate Profile Introduction Synthesizer
# ---------------------------------------------------------------------------
def build_corporate_profile_intro(
    *,
    tk_u: str,
    company_name: str,
    sub: Dict[str, Any],
    profile: Dict[str, Any],
    info: Dict[str, Any],
    corp_snap: Dict[str, Any],
    corp_intel: Dict[str, Any],
    projects: Dict[str, Any],
    sec_xbrl: Dict[str, Any],
    enriched: Optional[Dict[str, Any]] = None,
    latest_rev_ttm: Optional[float] = None,
    latest_q_label: str = "",
    exchange: str = "",
) -> Dict[str, Any]:
    """Synthesize a comprehensive, single cohesive good-sized paragraph (~165–240 words)
    drawing from the official corporate website, Fincept, Yahoo Finance, StockAnalysis,
    Wikipedia, and SEC EDGAR. Also returns enriched metadata to backfill missing profile table cells.
    """
    en = enriched if isinstance(enriched, dict) else {}
    sa = (en.get("stockanalysis") or {}) if isinstance(en.get("stockanalysis"), dict) else {}
    yf_live = (en.get("yahoo_live") or {}) if isinstance(en.get("yahoo_live"), dict) else {}
    wiki = (en.get("wikipedia") or {}) if isinstance(en.get("wikipedia"), dict) else {}
    sec = (en.get("sec_edgar") or {}) if isinstance(en.get("sec_edgar"), dict) else {}
    web = (en.get("corporate_website") or {}) if isinstance(en.get("corporate_website"), dict) else {}
    fc_en = (en.get("fincept") or {}) if isinstance(en.get("fincept"), dict) else {}

    # Backfill structured attributes from best available source
    city = clean_space(profile.get("city") or yf_live.get("city") or fc_en.get("city") or "")
    state = clean_space(profile.get("state") or yf_live.get("state") or fc_en.get("state") or "")
    country = clean_space(profile.get("country") or yf_live.get("country") or fc_en.get("country") or "")
    hq_parts = [x for x in (city, state, country) if x]
    # Avoid duplicate city == country (e.g. Singapore, Singapore)
    dedup_hq: List[str] = []
    for p in hq_parts:
        if not any(p.lower() == x.lower() for x in dedup_hq):
            dedup_hq.append(p)
    hq_str = ", ".join(dedup_hq) or clean_space(sa.get("headquarters") or "")

    employees_val = profile.get("employees") or yf_live.get("employees") or fc_en.get("employees")
    if not employees_val and sa.get("employees"):
        m_emp = re.search(r"[\d,]+", str(sa.get("employees")))
        if m_emp:
            try:
                employees_val = int(m_emp.group(0).replace(",", ""))
            except Exception:
                pass

    website = clean_space(profile.get("website") or yf_live.get("website") or web.get("url") or sa.get("website") or "")
    ceo = clean_ceo_name(sa.get("ceo") or yf_live.get("ceo") or "")
    founded = clean_space(sa.get("founded") or "")
    ipo_date = clean_space(sa.get("ipo_date") or "")
    exch_norm = normalize_exchange(exchange or sa.get("exchange") or yf_live.get("exchange") or (sec.get("exchanges")[0] if sec.get("exchanges") else ""), tk_u)

    # Pick richest core business description across StockAnalysis, Yahoo live, Fincept
    desc_cands = [
        ("StockAnalysis", fix_known_typos(sa.get("description") or "")),
        ("Yahoo Finance", fix_known_typos(yf_live.get("description") or "")),
        ("Fincept", fix_known_typos(profile.get("description") or info.get("description") or fc_en.get("description") or "")),
    ]
    desc_cands = [(src, d) for src, d in desc_cands if len(d) >= 80]
    desc_cands.sort(key=lambda x: len(x[1]), reverse=True)

    primary_desc = desc_cands[0][1] if desc_cands else f"{company_name} ({tk_u}) operates within the {sub.get('label', 'energy')} subsector."
    primary_sents = split_sentences(primary_desc)

    chosen: List[str] = []
    sources_cited: List[str] = []

    def add_src(label: str) -> None:
        if label not in sources_cited:
            sources_cited.append(label)

    def try_add(sent: str, max_overlap: float = 0.50) -> bool:
        sent = fix_known_typos(sent)
        if len(sent) < 28:
            return False
        for ex in chosen:
            if sentence_overlap(sent, ex) >= max_overlap:
                return False
        chosen.append(sent)
        return True

    # 1. Opening sentence: anchor company name, ticker/exchange, subsector, HQ, and core business
    listing_tag = f"{exch_norm}: {tk_u}" if exch_norm else tk_u
    if primary_sents:
        s0 = primary_sents[0]
        # Inject ticker/exchange cleanly right after the legal company name if not already present
        if tk_u not in s0 and "(" not in s0[:55]:
            m_legal = re.match(
                r"^([^,]{4,64}?\b(?:Holdings\s+Corporation|Resources\s+Corporation|Energy\s+Company|Inc\.?|Corp\.?|Corporation|Company|Co\.?|LLC|L\.L\.C\.?|Ltd\.?|Limited|S\.A\.?|Trust|PLC|Group|Holdings))(?=\s|,)",
                s0,
            )
            if m_legal:
                s0 = f"{m_legal.group(1)} ({listing_tag}){s0[m_legal.end():]}"
            else:
                m_verb = re.search(
                    r"\b(operates|engages|is|provides|explores|produces|owns|designs|manufactures|develops|acquires|focuses|together with)\b",
                    s0,
                )
                if m_verb and 6 <= m_verb.start() <= 68:
                    prefix = s0[: m_verb.start()].rstrip(" ,")
                    rest = s0[m_verb.start():]
                    sep = ", " if s0[m_verb.start() - 2:m_verb.start()] == ", " else " "
                    s0 = f"{prefix} ({listing_tag}){sep}{rest}"
        chosen.append(s0)
        add_src("Fincept")
        if desc_cands and desc_cands[0][0] != "Fincept":
            add_src(desc_cands[0][0])

    # Add up to 3 core operational/segment sentences from the primary description (skip generic trailing HQ/founded line so we can synthesize a richer one)
    founded_from_desc = ""
    for s in primary_sents[1:]:
        if re.search(r"\b(was founded|was incorporated|is headquartered|is based in)\b", s, re.I) and len(s) < 130:
            mf = re.search(r"\b(18\d\d|19\d\d|20[0-2]\d)\b", s)
            if mf and not founded:
                founded_from_desc = mf.group(1)
            continue
        if len(" ".join(chosen).split()) < 115:
            try_add(s, max_overlap=0.55)

    # Pull any additional non-redundant detail from secondary description source (e.g. StockAnalysis vs Fincept)
    for src_name, d_txt in desc_cands[1:]:
        for s in split_sentences(d_txt):
            if re.search(r"\b(was founded|was incorporated|is headquartered|is based in)\b", s, re.I) and len(s) < 130:
                continue
            if len(" ".join(chosen).split()) < 135:
                if try_add(s, max_overlap=0.44):
                    add_src(src_name)

    # 2. Corporate lineage / historical context from Wikipedia (if verified & adds new context)
    if wiki.get("extract"):
        wiki_sents = split_sentences(wiki["extract"])
        # Prefer a sentence mentioning spin-off, merger, founded, acquired, largest, Fortune, or history
        wiki_ranked = sorted(
            wiki_sents,
            key=lambda s: (
                1 if re.search(r"\b(spun off|spin-off|merger|merged|acquired|founded|formed|largest|headquartered|formerly|history|created)\b", s, re.I) else 0,
                -abs(len(s) - 150),
            ),
            reverse=True,
        )
        for ws in wiki_ranked:
            # Skip stale Wikipedia valuation/headcount figures (live Fincept/SEC numbers are appended below)
            if re.search(r"\b(market capitalization|US\s*\$|\$\s*\d|ranked\s+\d|as of 201\d|as of 202[0-3]|employees as of)\b", ws, re.I):
                continue
            # Avoid malformed Wikipedia grammar
            if re.search(r"\bthe headquartered is\b", ws, re.I):
                continue
            if len(ws) <= 260 and len(" ".join(chosen).split()) < 175:
                if try_add(ws, max_overlap=0.42):
                    add_src("Wikipedia")
                    break

    # 3. Official corporate website operational disclosure (clean third-person, non-promotional)
    web_cands: List[str] = []
    web_cands.extend(web.get("about_paragraphs") or [])
    web_cands.extend(web.get("existing_ops_facts") or [])
    if web.get("meta_description"):
        web_cands.append(web["meta_description"])
    web_added = 0
    for wc in web_cands:
        polished = _polish_website_sentence(wc, company_name)
        cur_wc = len(" ".join(chosen).split())
        max_web_sents = 2 if cur_wc < 105 else 1
        if polished and cur_wc < 205 and web_added < max_web_sents:
            if try_add(polished, max_overlap=0.40):
                add_src("Official Corporate Website")
                web_added += 1
                if web_added >= max_web_sents:
                    break

    # If profile is still concise (<115w), enrich with a factual recent operational highlight from SEC 2024-2026 projects or Nuntii/IR
    if len(" ".join(chosen).split()) < 115:
        proj_by_yr = (projects.get("by_year") or {}) if isinstance(projects, dict) else {}
        extra_cands: List[Tuple[str, str]] = []
        for yr_k in ("2026", "2025"):
            for it in (proj_by_yr.get(yr_k) or [])[:3]:
                if isinstance(it, dict) and it.get("text"):
                    extra_cands.append(("SEC EDGAR", str(it["text"])))
        cw_ci = (corp_intel.get("corporate_website") or {}) if isinstance(corp_intel, dict) else {}
        for pr in (cw_ci.get("press_releases") or [])[:3]:
            if isinstance(pr, dict) and pr.get("title"):
                t_pr = clean_space(pr["title"])
                d_pr = clean_space(pr.get("date") or "")
                if len(t_pr) >= 35 and not PROMO_RE.search(t_pr):
                    extra_cands.append((
                        "Official Corporate Website",
                        f"Recent corporate disclosures{f' ({d_pr})' if d_pr else ''} highlight {t_pr[0].lower() + t_pr[1:] if not t_pr[:3].isupper() else t_pr}.",
                    ))
        for nh in (corp_intel.get("nuntii_ticker_hits") or [])[:3]:
            if isinstance(nh, dict) and nh.get("summary"):
                extra_cands.append(("Public Market Wire", clean_space(nh["summary"])))
        for src_lbl, txt_c in extra_cands:
            for st in split_sentences(txt_c):
                if 45 <= len(st) <= 230 and not PROMO_RE.search(st):
                    st = re.sub(r"\bwe\b", "the company", st)
                    st = re.sub(r"\bWe\b", "The company", st)
                    st = re.sub(r"\bour\b", "its", st)
                    st = re.sub(r"\bOur\b", "Its", st)
                    if not re.search(r"\b(we|our)\b", st, re.I) and try_add(st, max_overlap=0.42):
                        add_src(src_lbl)
                        break
            if len(" ".join(chosen).split()) >= 120:
                break

    # 4. Leadership, HQ, founding/IPO, and SEC industry/workforce sentence
    yr = founded or founded_from_desc
    already_txt = " ".join(chosen)
    meta_bits: List[str] = []
    if hq_str and (not city or city.lower() not in already_txt.lower()):
        meta_bits.append(f"headquartered in {hq_str}")
    elif hq_str:
        meta_bits.append(f"based in {hq_str}")
    if yr and yr not in already_txt:
        meta_bits.append(f"founded in {yr}")
    if ipo_date and re.search(r"20\d\d", ipo_date):
        m_ipo = re.search(r"(19\d\d|20\d\d)", ipo_date)
        if m_ipo and m_ipo.group(1) != yr and m_ipo.group(1) not in already_txt:
            meta_bits.append(f"publicly listed since {m_ipo.group(1)}")
    if ceo:
        meta_bits.append(f"led by CEO {ceo}")
        if sa.get("ceo"):
            add_src("StockAnalysis")
        elif yf_live.get("ceo"):
            add_src("Yahoo Finance")

    short_co = re.sub(r",?\s*(Inc\.?|Corp\.?|Corporation|LLC|Ltd\.?|Limited|Company)\.?$", "", company_name, flags=re.I).strip()
    if meta_bits or employees_val:
        lead_clause = ""
        if meta_bits:
            if len(meta_bits) == 1:
                lead_clause = f"The company is {meta_bits[0]}"
            else:
                lead_clause = f"The company is {', '.join(meta_bits[:-1])}, and {meta_bits[-1]}"
        emp_clause = f"employing approximately {int(employees_val):,} full-time personnel" if employees_val and int(employees_val) > 0 else ""
        sic_desc = clean_space(sec.get("sic_description") or "")
        if lead_clause and emp_clause:
            s_org = f"{lead_clause}, {emp_clause}."
        elif lead_clause:
            s_org = f"{lead_clause}."
        else:
            s_org = f"{short_co} employs approximately {int(employees_val):,} full-time personnel."
        if sic_desc and len(s_org) < 165:
            s_org = s_org[:-1] + f", and reports under the SEC {sic_desc.title()} classification."
            add_src("SEC EDGAR")
        try_add(s_org, max_overlap=0.60)

    # 5. Current Fincept / market scale + latest 2025–2026 SEC / operational update (currency-aware!)
    mkt_curr = str(profile.get("currency") or info.get("currency") or ("CAD" if tk_u.endswith(":CA") else "USD")).upper()
    fin_curr = str(info.get("financial_currency") or info.get("financialCurrency") or mkt_curr).upper()
    mcap = corp_snap.get("market_cap") or info.get("market_cap") or yf_live.get("market_cap")
    ev = info.get("enterprise_value") or yf_live.get("enterprise_value")
    rev_scale = latest_rev_ttm or yf_live.get("total_revenue")
    scale_bits: List[str] = []
    if fmt_money_compact(mcap, mkt_curr):
        scale_bits.append(f"a market capitalization of roughly {fmt_money_compact(mcap, mkt_curr)}")
    if fmt_money_compact(ev, mkt_curr) and mcap and abs(float(ev) - float(mcap)) / max(1.0, float(mcap)) > 0.08:
        scale_bits.append(f"an enterprise value of {fmt_money_compact(ev, mkt_curr)}")
    if fmt_money_compact(rev_scale, fin_curr):
        scale_bits.append(f"annualized/TTM revenue near {fmt_money_compact(rev_scale, fin_curr)}")

    # Latest 2026/2025 filing or project note
    latest_note = ""
    if sec.get("latest_10q"):
        latest_note = f"most recently reporting via its Form 10-Q filed {sec['latest_10q']}"
        add_src("SEC EDGAR")
    elif sec.get("latest_20f"):
        latest_note = f"reporting internationally via its Form 20-F/40-F filed {sec['latest_20f']}"
        add_src("SEC EDGAR")
    elif sec.get("latest_10k"):
        latest_note = f"with its latest Form 10-K filed {sec['latest_10k']}"
        add_src("SEC EDGAR")
    elif projects.get("filings_read"):
        latest_note = f"anchored by its latest filing ({projects['filings_read'][0]})"
        add_src("SEC EDGAR")
    elif latest_q_label:
        latest_note = f"with quarterly financials tracked through {latest_q_label}"

    if scale_bits:
        scale_str = ", ".join(scale_bits[:-1]) + f", and {scale_bits[-1]}" if len(scale_bits) > 1 else scale_bits[0]
        if latest_note:
            s_scale = f"Within Energy Desk's {sub.get('label', 'energy')} coverage universe, {short_co} carries {scale_str}, {latest_note}."
        else:
            s_scale = f"Within Energy Desk's {sub.get('label', 'energy')} coverage universe, {short_co} carries {scale_str}."
        try_add(s_scale, max_overlap=0.70)
        add_src("Fincept")

    # Ensure sources_cited always reflects all active sources present in enriched doc
    for s_lbl in (en.get("sources_used") or []):
        if s_lbl not in sources_cited and s_lbl in ("Fincept", "Official Corporate Website", "Yahoo Finance", "StockAnalysis", "Wikipedia", "SEC EDGAR"):
            # Only add if we actually have data from it
            if s_lbl == "Official Corporate Website" and not (web.get("about_paragraphs") or web.get("meta_description") or web.get("existing_ops_facts")):
                continue
            add_src(s_lbl)

    paragraph = fix_known_typos(" ".join(chosen))
    return {
        "paragraph": paragraph,
        "word_count": len(paragraph.split()),
        "sources": sources_cited or ["Fincept"],
        "hq": hq_str,
        "employees": employees_val,
        "website": website,
        "ceo": ceo,
        "founded": yr,
        "exchange": exch_norm,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Collect multi-source public corporate profiles for Energy Desk briefs.")
    ap.add_argument("--all", action="store_true", help="Collect profiles for all active Energy Desk briefs.")
    ap.add_argument("--tickers", nargs="*", help="Specific tickers (e.g. PSX XOM GEI:CA).")
    ap.add_argument("--workers", type=int, default=6, help="Parallel worker threads (default 6).")
    args = ap.parse_args()

    tickers: List[str] = []
    if args.tickers:
        tickers = [t.strip().upper() for t in args.tickers if t.strip()]
    elif args.all:
        idx = load_json(ROOT / "data" / "briefs" / "index.json", {})
        tickers = [str(b.get("ticker", "")).upper() for b in (idx.get("briefs") or []) if b.get("ticker")]
    else:
        print("Pass --all or --tickers ...", file=sys.stderr)
        return 1

    print(f"Collecting multi-source corporate profiles for {len(tickers)} tickers ({args.workers} workers)...")
    done = 0
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as ex:
        futs = {ex.submit(collect_ticker_profile, tk): tk for tk in tickers}
        for fut in as_completed(futs):
            tk = futs[fut]
            done += 1
            try:
                doc = fut.result()
                srcs = ", ".join(doc.get("sources_used") or [])
                sa_len = len((doc.get("stockanalysis") or {}).get("description") or "")
                yf_len = len((doc.get("yahoo_live") or {}).get("description") or "")
                wk_len = len((doc.get("wikipedia") or {}).get("extract") or "")
                wb_n = len((doc.get("corporate_website") or {}).get("about_paragraphs") or [])
                ceo = (doc.get("stockanalysis") or {}).get("ceo") or (doc.get("yahoo_live") or {}).get("ceo") or "—"
                print(f"  [{done:2d}/{len(tickers)}] {tk:7s} | SA={sa_len:4d}c YF={yf_len:4d}c Wiki={wk_len:4d}c WebP={wb_n} CEO={ceo:22s} | {srcs}")
            except Exception as e:
                print(f"  [{done:2d}/{len(tickers)}] {tk:7s} | ERROR: {e}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
