#!/usr/bin/env python3
"""Track the American Petroleum Institute (API) weekly inventory numbers as reported in public news
headlines and posts, for free, as a stand-in until a licensed feed is in place (see data/api/README.md).

Sources (headlines/post text only; no article pages are fetched):
  - GDELT DOC 2.0 API (free, no key; article lists cover roughly the last 3 months)
  - RSS feeds the desk already follows (pipeline/feeds.py list)
  - X recent search, only if the X_USER_AGENT secret (an X bearer token) is set and the account has credits;
    any refusal (no credits, rate limit) is logged and skipped. Capped by X_MAX_READS (default 50) per run.

A number is accepted for a week only when at least two different outlets agree (within 0.15 million bbl);
X counts as one outlet however many posts match. Disagreements go to "conflicts" for a person to check.
Nothing is guessed: headlines without a number, or about forecasts or EIA, are ignored.

Output (no article text is stored, only the parsed number, outlet, link and time):
  data/api/news/readings.json   every parsed reading
  data/api/news/accepted.json   agreed weekly changes (thousand barrels) + conflicts

  python3 pipeline/api_news_tracker.py                 # look back 4 days (weekly run)
  python3 pipeline/api_news_tracker.py --days 90       # backfill what GDELT still has
  python3 pipeline/api_news_tracker.py --dry-run       # print, write nothing
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from statistics import median
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "data" / "api" / "news"
CONFIG = REPO_ROOT / "data" / "api" / "config.json"
ET_TZ = ZoneInfo("America/New_York")
UA = "energy-desk research (github.com/dmic7995/energy-desk)"
TOLERANCE_MBBL = 0.15
RSS_FEEDS = [
    ("oilprice.com", "https://oilprice.com/rss/main"),
    ("rigzone.com", "https://www.rigzone.com/news/rss/rigzone_latest.aspx"),
]

# ---------------------------------------------------------------- release calendar
def _nth_weekday(y: int, m: int, wd: int, n: int) -> date:
    d = date(y, m, 1)
    d += timedelta(days=(wd - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def _last_weekday(y: int, m: int, wd: int) -> date:
    d = date(y, m + 1, 1) - timedelta(days=1) if m < 12 else date(y, 12, 31)
    return d - timedelta(days=(d.weekday() - wd) % 7)


def federal_holidays(y: int) -> set:
    fixed = [date(y, 1, 1), date(y, 6, 19), date(y, 7, 4), date(y, 11, 11), date(y, 12, 25)]
    observed = set()
    for d in fixed:
        observed.add(d + timedelta(days=1) if d.weekday() == 6 else d - timedelta(days=1) if d.weekday() == 5 else d)
    observed |= {_nth_weekday(y, 1, 0, 3), _nth_weekday(y, 2, 0, 3), _last_weekday(y, 5, 0), _nth_weekday(y, 9, 0, 1),
                 _nth_weekday(y, 10, 0, 2), _nth_weekday(y, 11, 3, 4)}
    return observed


def release_for_week(tuesday: date, overrides: Dict[str, str]) -> date:
    """API publishes Tuesday ~4:30 pm ET; Wednesday if Monday is a federal holiday. Config overrides win."""
    if tuesday.isoformat() in overrides:
        return date.fromisoformat(overrides[tuesday.isoformat()])
    monday = tuesday - timedelta(days=1)
    return tuesday + timedelta(days=1) if monday in federal_holidays(monday.year) else tuesday


def release_for_publish_time(ts: datetime, overrides: Dict[str, str]) -> Optional[date]:
    """The latest API release at or before this publish time (release taken as 16:30 ET)."""
    local = ts.astimezone(ET_TZ)
    d = local.date()
    for back in range(0, 10):
        day = d - timedelta(days=back)
        tue = day - timedelta(days=(day.weekday() - 1) % 7)
        rel = release_for_week(tue, overrides)
        if rel > d:
            continue
        rel_time = datetime(rel.year, rel.month, rel.day, 16, 30, tzinfo=ET_TZ)
        if local >= rel_time:
            return rel
    return None


def week_ending(release: date) -> date:
    return release - timedelta(days=(release.weekday() - 4) % 7)


# ---------------------------------------------------------------- parsing
NUM = r"(\d{1,3}(?:\.\d{1,3})?)\s*(?:million|mln|mn|mm|m)\b\s*(?:barrels?|bbls?)?"
NEG = r"(draw|drew|fell|fall|falls|fallen|declin\w*|decreas\w*|drop\w*|slid|slump\w*|plung\w*|shed|lower)"
POS = r"(build|built|rose|rise|rises|risen|increas\w*|gain\w*|climb\w*|jump\w*|add\w*|swell\w*|grew|higher)"
SERIES_WORDS = [("crude_cushing", r"cushing"), ("gasoline_total", r"gasoline"), ("distillate_total", r"distillate|diesel|heating oil")]
SKIP = re.compile(r"expect|forecast|analyst|estimat|consensus|poll|survey of|predict|\beia\b|energy information|\bspr\b|strategic|export|import|refin\w* (?:run|util)|production|output|per day|bpd", re.I)
API_MENTION = re.compile(r"\bAPI\b")  # upper-case only, so "api" in URLs and words does not match


def parse_text(text: str) -> List[Dict[str, Any]]:
    """Return [{series, mbbl}] found in a headline or post. Conservative: unclear clauses are skipped."""
    if not API_MENTION.search(text) and not re.search(r"american petroleum institute", text, re.I):
        return []
    found: Dict[str, float] = {}
    has_other_product = any(re.search(p, text, re.I) for _, p in SERIES_WORDS)
    for clause in re.split(r"[;,|]|\band\b|\bwhile\b|\bbut\b|\s[-–—]\s", text):
        m = re.search(NUM, clause, re.I)
        if not m or SKIP.search(clause):
            continue
        series = next((k for k, p in SERIES_WORDS if re.search(p, clause, re.I)), None)
        if series is None:
            if re.search(r"crude|oil (?:stock|inventor)|inventor|stockpile|stocks", clause, re.I) or not has_other_product:
                series = "crude_commercial"
            else:
                continue
        before, after = clause[: m.start()], clause[m.end():]
        neg = re.search(NEG, before + " " + after[:30], re.I)
        pos = re.search(POS, before + " " + after[:30], re.I)
        if bool(neg) == bool(pos):  # no direction, or both: skip
            continue
        val = float(m.group(1)) * (-1 if neg else 1)
        if abs(val) > 25:  # weekly moves beyond 25 million bbl are not plausible for these series
            continue
        found.setdefault(series, val)
    return [{"series": k, "mbbl": v} for k, v in found.items()]


# ---------------------------------------------------------------- sources
def _get(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 40) -> str:
    req = Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urlopen(req, timeout=timeout) as r:  # nosec: fixed public endpoints
        return r.read().decode("utf-8", "replace")


def from_gdelt(start: datetime, end: datetime) -> List[Dict[str, Any]]:
    items = []
    queries = ['("American Petroleum Institute" OR "API data" OR "API report" OR "API reported") crude']
    for i, q in enumerate(queries):
        if i:
            time.sleep(20)  # GDELT asks for at most one request every 5 seconds; shared runners need more
        params = {"query": q + " sourcelang:english", "mode": "artlist", "format": "json", "maxrecords": "250",
                  "startdatetime": start.strftime("%Y%m%d%H%M%S"), "enddatetime": end.strftime("%Y%m%d%H%M%S"), "sort": "datedesc"}
        arts, url = [], "https://api.gdeltproject.org/api/v2/doc/doc?" + urlencode(params)
        for attempt in range(4):  # back off on rate limits (HTTP 429) and brief outages
            try:
                body = _get(url)
                if body.strip().startswith("{"):
                    arts = json.loads(body).get("articles", [])
                else:
                    print(f"gdelt: query {i + 1} returned a message instead of JSON: {body.strip()[:120]!r}", file=sys.stderr)
                break
            except Exception as e:
                code = getattr(e, "code", None)
                print(f"gdelt: query {i + 1} attempt {attempt + 1} failed (HTTP {code or type(e).__name__})", file=sys.stderr)
                if code not in (429, 500, 502, 503, 504, None):
                    break
                time.sleep(45 * (attempt + 1))
        print(f"gdelt: query {i + 1}: {len(arts)} articles")
        for a in arts:
            try:
                ts = datetime.strptime(a["seendate"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            except Exception:
                continue
            items.append({"origin": "gdelt", "outlet": a.get("domain") or urlparse(a.get("url", "")).netloc,
                          "url": a.get("url"), "published": ts, "text": a.get("title", "")})
    return items


def from_rss() -> List[Dict[str, Any]]:
    items = []
    for outlet, url in RSS_FEEDS:
        try:
            root = ET.fromstring(_get(url))
        except Exception as e:
            print(f"rss {outlet}: failed: {type(e).__name__}", file=sys.stderr)
            continue
        for it in root.iter("item"):
            title, link, pub = it.findtext("title") or "", it.findtext("link") or "", it.findtext("pubDate")
            try:
                ts = parsedate_to_datetime(pub).astimezone(timezone.utc)
            except Exception:
                continue
            items.append({"origin": "rss", "outlet": outlet, "url": link, "published": ts, "text": title})
    return items


def from_x(start: datetime, end: datetime) -> List[Dict[str, Any]]:
    token = os.environ.get("X_USER_AGENT", "").strip()
    if not token:
        print("x: no X_USER_AGENT secret; skipped")
        return []
    max_reads = max(10, min(100, int(os.environ.get("X_MAX_READS", "50"))))
    start = max(start, datetime.now(timezone.utc) - timedelta(days=6, hours=23))  # recent search covers 7 days
    params = {"query": '("American Petroleum Institute" OR API) crude (barrels OR bbl) -is:retweet lang:en',
              "max_results": str(max_reads), "tweet.fields": "created_at,author_id",
              "start_time": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "end_time": (min(end, datetime.now(timezone.utc) - timedelta(seconds=30))).strftime("%Y-%m-%dT%H:%M:%SZ")}
    try:
        body = json.loads(_get("https://api.x.com/2/tweets/search/recent?" + urlencode(params), {"Authorization": "Bearer " + token}))
    except Exception as e:  # 402/403 without credits, 429 rate limit: skip quietly, never print the token
        code = getattr(e, "code", None)
        print(f"x: request refused or failed (HTTP {code or type(e).__name__}); skipped. Credits may not be loaded yet.")
        return []
    out = []
    for t in body.get("data", []) or []:
        ts = datetime.strptime(t["created_at"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
        out.append({"origin": "x", "outlet": "x.com", "url": f"https://x.com/i/status/{t['id']}", "published": ts, "text": t.get("text", "")})
    print(f"x: {len(out)} posts read (cap {max_reads})")
    return out


# ---------------------------------------------------------------- combine
def to_readings(items: Iterable[Dict[str, Any]], overrides: Dict[str, str]) -> List[Dict[str, Any]]:
    out, seen = [], set()
    for it in items:
        rel = release_for_publish_time(it["published"], overrides)
        if rel is None or (it["published"].astimezone(ET_TZ).date() - rel).days > 2:
            continue  # only items within two days of a release are trusted to be about that release
        for p in parse_text(it["text"]):
            key = (it["url"], p["series"])
            if key in seen:
                continue
            seen.add(key)
            out.append({"period": week_ending(rel).isoformat(), "release_date": rel.isoformat(), "series": p["series"],
                        "mbbl": p["mbbl"], "origin": it["origin"], "outlet": it["outlet"].lower().removeprefix("www."),
                        "url": it["url"], "published": it["published"].strftime("%Y-%m-%dT%H:%M:%SZ")})
    return out


def decide(readings: List[Dict[str, Any]]) -> Dict[str, Any]:
    groups: Dict[tuple, List[Dict[str, Any]]] = {}
    for r in readings:
        groups.setdefault((r["period"], r["series"]), []).append(r)
    accepted, conflicts, unconfirmed = [], [], []
    for (period, series), rs in sorted(groups.items()):
        clusters: List[List[Dict[str, Any]]] = []
        for r in sorted(rs, key=lambda r: r["mbbl"]):
            if clusters and abs(r["mbbl"] - clusters[-1][0]["mbbl"]) <= TOLERANCE_MBBL:
                clusters[-1].append(r)
            else:
                clusters.append([r])
        strong = [c for c in clusters if len({x["outlet"] for x in c}) >= 2]
        if len(strong) == 1:
            c = strong[0]
            accepted.append({"period": period, "release_date": c[0]["release_date"], "series": series,
                             "change": round(median(x["mbbl"] for x in c) * 1000, 3),
                             "outlets": sorted({x["outlet"] for x in c}), "n": len(c)})
        else:
            (conflicts if strong else unconfirmed).append({"period": period, "series": series,
                "values_mbbl": sorted({x["mbbl"] for x in rs}), "outlets": sorted({x["outlet"] for x in rs})})
    return {"accepted": accepted, "conflicts": conflicts, "unconfirmed": unconfirmed}


def merge_readings(old: List[Dict[str, Any]], new: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by = {(r["url"], r["series"]): r for r in old}
    for r in new:
        by.setdefault((r["url"], r["series"]), r)
    return sorted(by.values(), key=lambda r: (r["period"], r["series"], r["published"]))


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=4, help="look-back window (GDELT keeps about 90 days)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-x", action="store_true", help="skip X even if the secret is set")
    ap.add_argument("--debug", action="store_true", help="print headlines and what was parsed")
    a = ap.parse_args(argv)
    cfg = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    overrides = cfg.get("release_overrides", {})
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=a.days)
    items = from_gdelt(start, end) + from_rss() + ([] if a.no_x else from_x(start, end))
    new = to_readings(items, overrides)
    if a.debug:  # headline diagnostics for tuning the parser (titles only, truncated)
        for it in [i for i in sorted(items, key=lambda i: i["published"]) if API_MENTION.search(i["text"]) or "petroleum institute" in i["text"].lower()][-80:]:
            rel = release_for_publish_time(it["published"], overrides)
            print(f"  [{it['origin']}] {it['published']:%Y-%m-%d %H:%M} rel={rel} parsed={parse_text(it['text'])} :: {it['text'][:110]}")
    print(f"items {len(items)} (gdelt {sum(i['origin'] == 'gdelt' for i in items)}, rss {sum(i['origin'] == 'rss' for i in items)}, "
          f"x {sum(i['origin'] == 'x' for i in items)}); parsed readings {len(new)}")
    rpath, apath = OUT_DIR / "readings.json", OUT_DIR / "accepted.json"
    old = json.loads(rpath.read_text())["readings"] if rpath.exists() else []
    readings = merge_readings(old, new)
    result = decide(readings)
    for r in result["accepted"][-6:]:
        print(f"  accepted {r['period']} {r['series']}: {r['change'] / 1000:+.2f} million bbl ({', '.join(r['outlets'])})")
    for c in result["conflicts"][-6:]:
        print(f"  CONFLICT {c['period']} {c['series']}: {c['values_mbbl']}")
    if a.dry_run:
        return 0
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = end.strftime("%Y-%m-%dT%H:%M:%SZ")
    rpath.write_text(json.dumps({"generated_at": stamp, "note": "Parsed numbers from public headlines/posts; no article text stored.",
                                 "readings": readings}, indent=1))
    apath.write_text(json.dumps({"generated_at": stamp, "source": "API figures as reported by news outlets (two-outlet agreement)",
                                 "units": "thousand barrels", **result}, indent=1))
    print(f"wrote {len(readings)} readings, {len(result['accepted'])} accepted weeks, {len(result['conflicts'])} conflicts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
