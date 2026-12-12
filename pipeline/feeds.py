#!/usr/bin/env python3
"""T04: Pull energy RSS feeds (EIA, OilPrice, Rigzone, gCaptain) into work/rss_<ts>.json
AND consolidate live RSS + Fincept stock news into data/news/feed.json +
SEC/catalyst highlights into data/news/developments.json so the Energy Desk
News Wire & Developments tab is always populated and up to date."""
from __future__ import annotations

import glob
import json
import os
import re
import sys
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List
from zoneinfo import ZoneInfo
import feedparser
import requests

FEEDS = [
    ("EIA", "https://www.eia.gov/rss/todayinenergy.xml", "Newswire"),
    ("OilPrice", "https://oilprice.com/rss/main", "Specialist"),
    ("Rigzone", "https://www.rigzone.com/news/rss/rigzone_latest.aspx", "Specialist"),
    ("gCaptain", "https://gcaptain.com/feed/", "Specialist"),
]


def _load_json(path: str, default: Any) -> Any:
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def _iso_ts(raw: Any) -> str:
    s = str(raw or "").strip()
    if not s:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if re.match(r"^\d{4}-\d{2}-\d{2}", s):
        return s[:20] + ("Z" if len(s) == 19 else "")
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _strip_html(s: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", txt).strip()


def _load_desk_matchers() -> List[tuple[str, re.Pattern[str]]]:
    stocks = _load_json("data/stocks.json", {}).get("stocks") or []
    out = []
    for st in stocks:
        if not isinstance(st, dict) or not st.get("ticker"):
            continue
        tk = str(st["ticker"]).strip().upper()
        name = str(st.get("name") or "").strip()
        pats = [rf"\b{re.escape(tk)}\b"] if len(tk) >= 3 else []
        if len(name) >= 5:
            first_two = " ".join(name.split()[:2])
            if len(first_two) >= 5:
                pats.append(re.escape(first_two))
        if pats:
            out.append((tk, re.compile("|".join(pats), re.I)))
    return out


def _tag_tickers(blob: str, matchers: List[tuple[str, re.Pattern[str]]]) -> List[str]:
    hits = []
    for tk, rx in matchers:
        if rx.search(blob):
            hits.append(tk)
    return hits[:6]


def build_consolidated_wire(rss_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    matchers = _load_desk_matchers()
    merged: List[Dict[str, Any]] = []
    seen = set()

    def push(entry: Dict[str, Any]) -> None:
        key = (entry.get("url") or entry.get("text", "")[:90]).strip().lower()
        if not entry.get("text") or key in seen:
            return
        seen.add(key)
        merged.append(entry)

    # 1. Fresh RSS items (EIA, OilPrice, Rigzone, gCaptain)
    for it in rss_items:
        title = _strip_html(it.get("title", ""))
        summ = _strip_html(it.get("summary", ""))[:260]
        if not title:
            continue
        tks = _tag_tickers(f"{title} {summ}", matchers)
        push({
            "ts": _iso_ts(it.get("published")),
            "tier": it.get("tier") or "Specialist",
            "source": it.get("source") or "RSS",
            "tickers": tks,
            "text": title,
            "summary": summ,
            "why": f"{it.get('source', 'RSS')} · {summ[:160]}" if summ else str(it.get("source", "RSS")),
            "url": it.get("link") or "",
        })

    # 2. Fincept stock-specific news (data/news/fincept_news.json)
    fin_news = _load_json("data/news/fincept_news.json", {})
    for it in (fin_news.get("items") or []):
        if not isinstance(it, dict):
            continue
        title = _strip_html(it.get("title", ""))
        if not title:
            continue
        tks = [str(x).upper() for x in (it.get("tickers") or []) if x]
        if it.get("ticker") and str(it["ticker"]).upper() not in tks:
            tks.insert(0, str(it["ticker"]).upper())
        src = str(it.get("source") or "Fincept")
        tier = "Reuters" if "reuters" in src.lower() else ("Newswire" if any(k in src.lower() for k in ("pr newswire", "business wire", "globe", "bloomberg", "wsj", "associated press")) else "Fincept")
        push({
            "ts": _iso_ts(it.get("published")),
            "tier": tier,
            "source": src,
            "tickers": tks,
            "text": title,
            "summary": _strip_html(it.get("summary", ""))[:260],
            "why": f"{src} (Fincept)",
            "url": it.get("url") or "",
        })

    # 3. Preserve recent prior feed items (so transient RSS timeouts never blank the wire)
    prev_feed = _load_json("data/news/feed.json", [])
    if isinstance(prev_feed, list):
        for it in prev_feed:
            if isinstance(it, dict):
                push(it)

    merged.sort(key=lambda x: str(x.get("ts") or ""), reverse=True)
    return merged[:250]


def build_developments() -> List[Dict[str, Any]]:
    """Aggregate recent primary SEC filings (10-K/10-Q/8-K) & earnings surprises from brief data JSONs."""
    devs: List[Dict[str, Any]] = []
    seen = set()
    existing = _load_json("data/news/developments.json", [])
    if isinstance(existing, list):
        for d in existing:
            if isinstance(d, dict) and d.get("headline"):
                k = (str(d.get("ticker", "")), str(d.get("date", "")), str(d.get("headline", ""))[:60])
                if k not in seen:
                    seen.add(k)
                    devs.append(d)

    for fp in sorted(glob.glob("data/briefs/data/*.json")):
        doc = _load_json(fp, {})
        fin = doc.get("fincept") if isinstance(doc, dict) else None
        if not isinstance(fin, dict):
            continue
        tk = str(fin.get("ticker") or doc.get("ticker") or "").upper()
        if not tk:
            continue
        # Latest earnings surprise
        earns = ((fin.get("events") or {}).get("earnings") or []) if isinstance(fin.get("events"), dict) else []
        for e in earns[-2:]:
            if not isinstance(e, dict) or e.get("eps_actual") is None:
                continue
            dt = str(e.get("report_date") or "")[:10]
            if not dt:
                continue  # no report date: cannot place it on the timeline
            try:
                actual = float(e["eps_actual"])
                est = None if e.get("eps_estimate") is None else float(e["eps_estimate"])
                surp = None if e.get("surprise_pct") is None else float(e["surprise_pct"])
            except (TypeError, ValueError):
                print(f"developments: {tk} {dt}: non-numeric earnings fields, skipped", file=sys.stderr)
                continue
            read = "Supports" if (surp is not None and surp > 2.0) else ("Challenges" if (surp is not None and surp < -2.0) else "Neutral")
            # no estimate on file: say so rather than printing a made-up 0.00 consensus
            hl = f"Quarterly EPS {actual:.2f}" + (f" vs. {est:.2f} est." if est is not None else " (no consensus estimate on file)") \
                + (f" ({surp:+.1f}% surprise)" if surp is not None else "")
            k = (tk, dt, hl[:60])
            if dt and k not in seen:
                seen.add(k)
                devs.append({"ticker": tk, "date": dt, "read": read, "headline": hl, "context": "Fincept earnings event [F]"})

        # Latest primary SEC filings (10-K, 10-Q, 8-K)
        sec_list = ((fin.get("sec_filings") or {}).get("data") or []) if isinstance(fin.get("sec_filings"), dict) else []
        added_f = 0
        for fl in sec_list:
            if not isinstance(fl, dict):
                continue
            form = str(fl.get("form") or "").upper()
            if form not in ("10-K", "10-Q", "8-K", "20-F", "6-K"):
                continue
            added_f += 1
            dt = str(fl.get("filingDate") or "")[:10]
            desc = str(fl.get("primaryDocDescription") or fl.get("primaryDocument") or fl.get("accessionNumber") or "")
            hl = f"SEC Form {form} filed (period {str(fl.get('reportDate') or '')[:10]})"
            k = (tk, dt, hl[:60])
            if dt and k not in seen:
                seen.add(k)
                devs.append({"ticker": tk, "date": dt, "read": "Neutral", "headline": hl, "context": f"Primary EDGAR filing: {desc[:90]} [V]"})
            if added_f >= 3:
                break

    devs.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
    return devs[:120]


def main() -> None:
    cutoff = sys.argv[1] if len(sys.argv) > 1 else ""
    items: List[Dict[str, Any]] = []
    unreachable: List[str] = []
    for name, url, tier in FEEDS:
        try:
            resp = requests.get(url, headers={"User-Agent": "EnergyDeskResearch/1.0"}, timeout=15)
            resp.raise_for_status()
            d = feedparser.parse(resp.content)
            if d.bozo and not d.entries:
                unreachable.append(f"{name}: parse error")
                continue
            for e in d.entries[:25]:
                pub = e.get("published", e.get("updated", ""))
                items.append({
                    "source": name,
                    "tier": tier,
                    "title": e.get("title", "").strip(),
                    "link": e.get("link", "").strip(),
                    "published": pub,
                    "summary": e.get("summary", "")[:600],
                })
        except Exception as exc:
            unreachable.append(f"{name}: {exc}")

    now_utc = datetime.now(timezone.utc)
    ts = now_utc.strftime("%Y%m%dT%H%M%SZ")
    today = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    os.makedirs("work", exist_ok=True)
    out_path = f"work/rss_{ts}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"cutoff": cutoff, "fetched_at": now_utc.isoformat(), "items": items}, f, indent=2, ensure_ascii=False)

    os.makedirs("data/news", exist_ok=True)
    wire = build_consolidated_wire(items)
    with open("data/news/feed.json", "w", encoding="utf-8") as f:
        json.dump(wire, f, indent=2, ensure_ascii=False)
        f.write("\n")

    devs = build_developments()
    with open("data/news/developments.json", "w", encoding="utf-8") as f:
        json.dump(devs, f, indent=2, ensure_ascii=False)
        f.write("\n")

    os.makedirs("data/_ready/rss", exist_ok=True)
    flag = {
        "stage": "rss",
        "date": today,
        "tz": "America/New_York",
        "produced_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "produced_by": "actions",
        "files": [out_path, "data/news/feed.json", "data/news/developments.json"],
        "rows": {"rss_items": len(items), "wire_items": len(wire), "developments": len(devs)},
        "unreachable": unreachable,
        "notes": "",
    }
    with open(f"data/_ready/rss/{today}.json", "w", encoding="utf-8") as f:
        json.dump(flag, f, indent=2)
        f.write("\n")
    print(f"Fetched {len(items)} RSS items -> {out_path}; consolidated {len(wire)} wire items & {len(devs)} developments")


if __name__ == "__main__":
    main()
