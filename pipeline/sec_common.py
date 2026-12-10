"""Shared SEC EDGAR access for the energy-desk pipeline.

- User-Agent comes from the SEC_USER_AGENT environment variable (a GitHub
  secret in Actions). Nothing identifying is stored in this file.
- Requests are throttled to stay under SEC's 10 requests/second limit and
  cached on disk under work/sec_cache/ (gitignored) so reruns are cheap.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import requests

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "work" / "sec_cache"


def _user_agent() -> str:
    ua = os.environ.get("SEC_USER_AGENT", "").strip()
    if ua:
        return ua
    try:  # fall back to the value the existing history builder already uses
        from quarterly_history_2018 import SEC_HEADERS  # type: ignore
        return SEC_HEADERS["User-Agent"]
    except Exception:
        raise SystemExit("Set SEC_USER_AGENT (\"Name contact-email\") before calling SEC EDGAR.")


_LOCK = threading.Lock()
_LAST = [0.0]
MIN_GAP = float(os.environ.get("SEC_MIN_GAP", "0.13"))  # seconds between requests (~7.5/s); lower the rate when running jobs in parallel


def get(url: str, *, as_json: bool = False, ttl_hours: float = 24 * 30, binary: bool = False):
    """GET with throttle + disk cache. Archived filings never change, so the
    default cache lifetime is long; pass a small ttl for index/submission feeds."""
    CACHE.mkdir(parents=True, exist_ok=True)
    key = CACHE / hashlib.sha1(url.encode()).hexdigest()
    if key.exists() and (time.time() - key.stat().st_mtime) < ttl_hours * 3600:
        data = key.read_bytes()
    else:
        with _LOCK:
            wait = MIN_GAP - (time.time() - _LAST[0])
            if wait > 0:
                time.sleep(wait)
            _LAST[0] = time.time()
        for attempt in range(5):
            r = requests.get(url, headers={"User-Agent": _user_agent(), "Accept-Encoding": "gzip, deflate"}, timeout=40)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(2 + attempt * 4)
                continue
            break
        if r.status_code == 404 or r.status_code >= 500:
            return None  # missing, or SEC still failing after retries: caller skips this document
        r.raise_for_status()
        data = r.content
        key.write_bytes(data)
    if as_json:
        return json.loads(data)
    return data if binary else data.decode("utf-8", "replace")


def cik_map() -> Dict[str, str]:
    d = get("https://www.sec.gov/files/company_tickers.json", as_json=True, ttl_hours=24 * 7) or {}
    return {v["ticker"].upper(): str(v["cik_str"]).zfill(10) for v in d.values()}


def submissions(cik: str) -> Dict[str, Any]:
    """Submissions feed with every filing, including the older pages."""
    cik = str(cik).zfill(10)
    d = get(f"https://data.sec.gov/submissions/CIK{cik}.json", as_json=True, ttl_hours=12)
    if not d:
        return {}
    cols = ["accessionNumber", "filingDate", "reportDate", "form", "primaryDocument", "primaryDocDescription", "items"]
    rows: List[Dict[str, Any]] = []

    def add(block: Dict[str, Any]):
        n = len(block.get("accessionNumber", []))
        for i in range(n):
            rows.append({c: (block.get(c) or [None] * n)[i] if c in block else None for c in cols})

    add(d.get("filings", {}).get("recent", {}))
    for f in d.get("filings", {}).get("files", []):
        older = get("https://data.sec.gov/submissions/" + f["name"], as_json=True, ttl_hours=24 * 30)
        if older:
            add(older)
    d["_all"] = rows
    return d


def filing_url(cik: str, accession: str, doc: str = "") -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{doc}"


def filing_docs(cik: str, accession: str) -> List[Dict[str, Any]]:
    idx = get(filing_url(cik, accession, "index.json"), as_json=True)
    return (idx or {}).get("directory", {}).get("item", []) if idx else []


def html_text(html: str) -> str:
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    t = re.sub(r"&nbsp;|&#160;|&#xa0;", " ", t)
    t = re.sub(r"&amp;", "&", t)
    t = re.sub(r"&#8217;|&rsquo;", "'", t)
    return re.sub(r"\s+", " ", t).strip()


def forms(sub: Dict[str, Any], wanted: Iterable[str], since: str = "2017-01-01") -> List[Dict[str, Any]]:
    w = set(wanted)
    return [r for r in sub.get("_all", []) if r.get("form") in w and (r.get("filingDate") or "") >= since]
