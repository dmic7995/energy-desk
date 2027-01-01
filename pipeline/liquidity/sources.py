#!/usr/bin/env python3
"""Fetchers for the liquidity desk, each from the source of record.

  Treasury Fiscal Data API   auctions (results and announced), Daily Treasury Statement (TGA, cash flows)
  NY Fed Markets API         SOFR, EFFR, ON RRP, repo operations (standing repo facility), SOMA holdings
  FRED (St. Louis Fed)       reserves (H.4.1), IORB, target range, TGA weekly (cross-check)
  Federal Reserve Board      FOMC meeting calendar pages
  Yahoo Finance chart API    ES, NQ, CL, GC, ZN, 6J daily bars (front-month futures; see swing_study for rolls)
  SEC EDGAR                  via pipeline/sec_common.py (needs SEC_USER_AGENT)

    python -m pipeline.liquidity.sources --probe      # one small request per source; prints what answered

Every fetch returns plain rows (dicts) plus a provenance record; nothing here writes files.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))

# EIA's CDN refused a bare user agent; a contact URL in it is what public data servers expect (napkin 7).
UA = "dmic7995-energy-desk/1.0 (+https://github.com/dmic7995/energy-desk)"
FD = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"
NYF = "https://markets.newyorkfed.org/api"
FRED_API = "https://api.stlouisfed.org/fred/series/observations"
FED = "https://www.federalreserve.gov/monetarypolicy"

HISTORY_START = "2017-10-01"   # one quarter before Q1 2018, so trailing windows exist on the first test day


class SourceError(RuntimeError):
    pass


def _clean(msg: str) -> str:
    """Error text without query strings (a FRED key travels in the URL)."""
    return re.sub(r"\?[^\s'\"]*", "?…", str(msg))


def http_get(url: str, params: Optional[Dict[str, Any]] = None, *, accept: str = "application/json",
             tries: int = 4, timeout: int = 45) -> requests.Response:
    last: Optional[Exception] = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, headers={"User-Agent": UA, "Accept": accept}, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                raise SourceError(f"HTTP {r.status_code}")
            if r.status_code != 200:
                raise SourceError(f"HTTP {r.status_code} from {url.split('?')[0]}: {r.text[:160]!r}")
            return r
        except (requests.RequestException, SourceError) as e:
            last = e
            if isinstance(e, SourceError) and "HTTP 4" in str(e) and "429" not in str(e):
                break
            time.sleep(2 * (i + 1))
    raise SourceError(_clean(f"{url.split('?')[0]}: {last}"))


def prov(source: str, url: str, rows: int, **extra) -> Dict[str, Any]:
    return {"source": source, "url": url.split("?")[0], "rows": rows,
            "retrieved_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), **extra}


def num(v: Any) -> Optional[float]:
    if v in (None, "", "null", "NaN", "."):
        return None
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


# ---------------------------------------------------------------- Treasury Fiscal Data
def fd_rows(endpoint: str, *, filters: Optional[List[str]] = None, sort: str = "record_date",
            fields: Optional[List[str]] = None, page_size: int = 10000, max_pages: int = 80,
            strict: bool = True) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    url = f"{FD}/{endpoint.strip('/')}"
    out: List[Dict[str, Any]] = []
    page, total = 1, 1
    while page <= min(total, max_pages):
        params: Dict[str, Any] = {"page[size]": page_size, "page[number]": page, "sort": sort, "format": "json"}
        if filters:
            params["filter"] = ",".join(filters)
        if fields:
            params["fields"] = ",".join(fields)
        js = http_get(url, params).json()
        out.extend(js.get("data") or [])
        total = int((js.get("meta") or {}).get("total-pages") or 1)
        page += 1
    if total > max_pages and strict:
        raise SourceError(f"{endpoint}: {total} pages, more than the limit {max_pages}")
    return out, prov("U.S. Treasury Fiscal Data API", url, len(out), filters=filters or [])


AUCTION_FIELDS = ["record_date", "cusip", "security_type", "security_term", "reopening", "announcemt_date",
                  "auction_date", "issue_date", "maturity_date", "offering_amt", "total_accepted", "soma_accepted",
                  "soma_holdings", "est_pub_held_mat_by_type_amt", "high_yield", "high_discnt_rate", "bid_to_cover_ratio",
                  "cash_management_bill_cmb", "floating_rate", "inflation_index_security"]


def auctions(since: str = HISTORY_START) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Auction announcements and results (one row per auction; results fields are empty until it is held)."""
    # every security still outstanding on the first study day, so its maturity can be counted
    rows, p = fd_rows("v1/accounting/od/auctions_query", filters=[f"maturity_date:gte:{since}"], sort="issue_date")
    return [norm_auction(r) for r in rows], p


TD = "https://www.treasurydirect.gov/TA_WS/securities"


def norm_td(r: Dict[str, Any]) -> Dict[str, Any]:
    """TreasuryDirect auction record (TA_WS) in the same shape as norm_auction. The service names the auction
    date competitiveAuctionCloseDate, splits awards inside and outside the offering (the Fed's add-ons are
    outside), and does not carry Treasury's publicly held maturing amount (Fiscal Data does); key case varies."""
    low = {k.lower(): v for k, v in r.items()}
    g = lambda k: low.get(k.lower())  # noqa: E731
    d = lambda k: (str(g(k) or "")[:10] or None)  # noqa: E731
    yes = lambda k: str(g(k) or "").lower() in ("yes", "y", "true")  # noqa: E731
    inside, outside = num(g("totalParAwardedInsideOfOfferingAmount")), num(g("totalParAwardedOutsideOfOfferingAmount"))
    accepted = None if inside is None else inside + (outside or 0.0)
    rate = next((num(g(k)) for k in ("highYield", "highDiscountRate", "highRate", "highDiscountMargin") if num(g(k)) is not None), None)
    return {"cusip": g("cusip"), "type": g("securityType"), "term": g("securityTerm"), "reopening": yes("reopening"),
            "cmb": yes("cashManagementBill") or yes("cashManagementBillCMB"), "frn": yes("floatingRate"),
            "tips": yes("inflationProtected") or yes("tips"),
            "announced": d("announcementDate"), "auction_date": d("competitiveAuctionCloseDate") or d("auctionDate"),
            "issue_date": d("issueDate"), "maturity_date": d("maturityDate"), "offering": num(g("offeringAmount")), "accepted": accepted,
            "soma_accepted": num(g("somaNoncompetitiveParAwarded")) if accepted is not None else None,
            "public_maturing_by_type": num(g("estimatedAmountOfPubliclyHeldMaturingSecuritiesByType")),
            "high_rate": rate, "bid_to_cover": num(g("bidToCoverRatio")), "src": "TreasuryDirect"}


def treasurydirect(start: str, end: str, field: str = "issueDate") -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """TreasuryDirect's auction web service: announced and auctioned securities (the source of record;
    Fiscal Data's auctions dataset is a copy that can lag)."""
    out: List[Dict[str, Any]] = []
    keys: List[str] = []
    for a, b in _chunks(start, end, 180):
        js = http_get(f"{TD}/search", {"startDate": a, "endDate": b, "dateFieldName": field, "format": "json"}).json()
        if isinstance(js, list) and js and not keys:
            keys = sorted(js[0].keys())
        out.extend(norm_td(r) for r in (js if isinstance(js, list) else []))
    ann = http_get(f"{TD}/announced", {"format": "json", "pagesize": 250}).json()
    out.extend(norm_td(r) for r in (ann if isinstance(ann, list) else []))
    return out, prov("TreasuryDirect Auction Data web service (TA_WS)", f"{TD}/search", len(out), date_field=field, record_keys=keys)


def upcoming_auctions(since: Optional[str] = None) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    since = since or (dt.date.today() - dt.timedelta(days=10)).isoformat()
    rows, p = fd_rows("v1/accounting/od/upcoming_auctions", filters=[f"issue_date:gte:{since}"], sort="auction_date")
    return [norm_auction(r) for r in rows], p


def norm_auction(r: Dict[str, Any]) -> Dict[str, Any]:
    g = lambda k: r.get(k)  # noqa: E731
    return {
        "cusip": g("cusip"), "type": g("security_type"), "term": g("security_term"),
        "reopening": str(g("reopening") or "").lower() in ("yes", "y", "true"),
        "cmb": str(g("cash_management_bill_cmb") or "").lower() in ("yes", "y", "true"),
        "frn": str(g("floating_rate") or "").lower() in ("yes", "y", "true"),
        "tips": str(g("inflation_index_security") or "").lower() in ("yes", "y", "true"),
        "announced": g("announcemt_date"), "auction_date": g("auction_date"), "issue_date": g("issue_date"),
        "maturity_date": g("maturity_date"), "offering": num(g("offering_amt")), "accepted": num(g("total_accepted")),
        "soma_accepted": num(g("soma_accepted")), "public_maturing_by_type": num(g("est_pub_held_mat_by_type_amt")),
        "high_rate": num(g("high_yield")) if num(g("high_yield")) is not None else num(g("high_discnt_rate")),
        "bid_to_cover": num(g("bid_to_cover_ratio")),
    }


def dts_tga(since: str = HISTORY_START) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """TGA closing balance by day ($ millions). The DTS changed its layout on 2021-10-01: before it, the
    closing balance is the 'Federal Reserve Account' row's close_today_bal; after it, the 'Treasury General
    Account (TGA) Closing Balance' row carries the figure in open_today_bal."""
    rows, p = fd_rows("v1/accounting/dts/operating_cash_balance", filters=[f"record_date:gte:{since}"])
    out: Dict[str, float] = {}
    for r in rows:
        acct = str(r.get("account_type") or "")
        if "Closing Balance" in acct and "Treasury General Account" in acct:
            v = num(r.get("open_today_bal")) if num(r.get("open_today_bal")) is not None else num(r.get("close_today_bal"))
        elif acct.strip() == "Federal Reserve Account":
            v = num(r.get("close_today_bal"))
        else:
            continue
        if v is not None:
            out[r["record_date"]] = v
    res = [{"date": d, "tga_mn": out[d]} for d in sorted(out)]
    p["rows"] = len(res)
    return res, p


# First match wins, so "Not Withheld" is caught before "Withheld". Names changed with the 2022 DTS layout:
# 2018 "Public Debt Cash Issues (Table III-B)", "Corporation Income Taxes", "Individual Income and Employment
# Taxes, Not Withheld"; 2026 "Public Debt Cash Issues (Table IIIB)", "Taxes - Corporate Income",
# "Taxes - Non Withheld Ind/SECA Electronic", "Taxes - Withheld Individual/FICA".
FLOW_PATTERNS = {
    "debt_issues": re.compile(r"^Public Debt Cash Issues", re.I),
    "debt_redemptions": re.compile(r"^Public Debt Cash Redemp", re.I),
    "tax_corporate": re.compile(r"Corporat\w* Income", re.I),
    "tax_nonwithheld": re.compile(r"Non\s*Withheld|Not\s*Withheld", re.I),
    "tax_withheld": re.compile(r"Withheld", re.I),
}


def dts_flows(since: str = HISTORY_START) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Daily cash flows through the TGA that move reserves: public debt issues and redemptions (DTS
    Table IIIB totals) and tax receipts. $ millions, one row per day."""
    rows, p = fd_rows("v1/accounting/dts/deposits_withdrawals_operating_cash", filters=[f"record_date:gte:{since}"])
    days: Dict[str, Dict[str, float]] = {}
    for r in rows:
        cat = str(r.get("transaction_catg") or "")
        if "refund" in cat.lower() or r.get("transaction_type") not in ("Deposits", "Withdrawals"):
            continue
        for key, pat in FLOW_PATTERNS.items():
            if pat.search(cat):
                if key.startswith("tax") and r.get("transaction_type") != "Deposits":
                    break
                v = num(r.get("transaction_today_amt"))
                if v is not None:
                    d = days.setdefault(r["record_date"], {})
                    d[key] = d.get(key, 0.0) + v
                break
    res = [{"date": d, **days[d]} for d in sorted(days)]
    p["rows"] = len(res)
    return res, p


# ---------------------------------------------------------------- NY Fed
def nyfed(path: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return http_get(f"{NYF}/{path.lstrip('/')}", params).json()


def _chunks(start: str, end: str, days: int = 360) -> Iterable[Tuple[str, str]]:
    a, b = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    while a <= b:
        c = min(b, a + dt.timedelta(days=days))
        yield a.isoformat(), c.isoformat()
        a = c + dt.timedelta(days=1)


def nyfed_rate(kind: str, start: str, end: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """kind: sofr (secured) or effr (unsecured). percentRate plus the 1st/25th/75th/99th percentiles and volume."""
    group = "secured" if kind == "sofr" else "unsecured"
    out: Dict[str, Dict[str, Any]] = {}
    for a, b in _chunks(start, end):
        js = nyfed(f"rates/{group}/{kind}/search.json", {"startDate": a, "endDate": b})
        for r in js.get("refRates") or []:
            out[r["effectiveDate"]] = {"date": r["effectiveDate"], "rate": num(r.get("percentRate")),
                                       "p1": num(r.get("percentPercentile1")), "p25": num(r.get("percentPercentile25")),
                                       "p75": num(r.get("percentPercentile75")), "p99": num(r.get("percentPercentile99")),
                                       "volume_bn": num(r.get("volumeInBillions")),
                                       "target_low": num(r.get("targetRateFrom")), "target_high": num(r.get("targetRateTo"))}
    res = [out[d] for d in sorted(out)]
    return res, prov("Federal Reserve Bank of New York, Markets Data API", f"{NYF}/rates/{group}/{kind}/search.json", len(res))


def nyfed_repo_ops(kind: str, start: str, end: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """kind: reverserepo (ON RRP) or repo (standing repo facility and other repo operations).
    One row per operation date: accepted totals in $ billions."""
    out: Dict[str, Dict[str, Any]] = {}
    path = f"rp/{kind}/propositions/search.json" if kind == "reverserepo" else "rp/repo/all/results/search.json"
    for a, b in _chunks(start, end, 120):
        js = nyfed(path, {"startDate": a, "endDate": b})
        for op in ((js.get("repo") or {}).get("operations") or []):
            d = op.get("operationDate")
            if not d:
                continue
            amt = num(op.get("totalAmtAccepted"))
            row = out.setdefault(d, {"date": d, "accepted_bn": 0.0, "operations": 0, "counterparties": 0})
            row["accepted_bn"] += (amt or 0.0) / 1e9
            row["operations"] += 1
            row["counterparties"] += int(num(op.get("acceptedCpty") or op.get("participatingCpty")) or 0)
    res = [out[d] for d in sorted(out)]
    return res, prov("Federal Reserve Bank of New York, Markets Data API", f"{NYF}/{path}", len(res))


def nyfed_soma_bills_notes() -> Tuple[Dict[str, float], Dict[str, Any]]:
    """SOMA Treasury holdings by CUSIP (par, $) as of the latest weekly date."""
    asof = nyfed("soma/asofdates/latest.json")
    d = ((asof.get("soma") or {}).get("asOfDates") or [None])[0] or (asof.get("soma") or {}).get("asOfDate")
    if not d:
        raise SourceError("SOMA as-of date missing")
    js = nyfed(f"soma/tsy/get/asof/{d}.json")
    hold = {}
    for h in ((js.get("soma") or {}).get("holdings") or []):
        par = num(h.get("parValue"))
        if h.get("cusip") and par is not None:
            hold[h["cusip"]] = par
    return hold, prov("Federal Reserve Bank of New York, SOMA holdings", f"{NYF}/soma/tsy/get/asof/{d}.json", len(hold), as_of=d)


def nyfed_last_two_weeks() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Optional[float], Dict[str, Any]]:
    """Repo operations (standing repo facility) and Treasury bill purchases from the last two weeks.
    Returns (repo rows by date, bill purchase rows by date, the latest standing repo minimum bid rate, provenance).
    The repo search endpoint answers HTTP 400, so history comes from FRED RPONTSYD instead."""
    rp = nyfed("rp/repo/all/results/lastTwoWeeks.json")
    repo: Dict[str, Dict[str, Any]] = {}
    rate = None
    for op in sorted(((rp.get("repo") or {}).get("operations") or []), key=lambda o: (o.get("operationDate") or "", o.get("releaseTime") or "")):
        d = op.get("operationDate")
        if not d or op.get("operationType") != "Repo":
            continue
        row = repo.setdefault(d, {"date": d, "accepted_bn": 0.0, "operations": 0})
        row["accepted_bn"] += (num(op.get("totalAmtAccepted")) or 0.0) / 1e9
        row["operations"] += 1
        for det in op.get("details") or []:
            if det.get("securityType") == "Treasury" and num(det.get("percentOfferingRate")) is not None:
                rate = num(det.get("percentOfferingRate"))
    ts = nyfed("tsy/all/results/details/lastTwoWeeks.json")
    bills: Dict[str, Dict[str, Any]] = {}
    for op in ((ts.get("treasury") or {}).get("auctions") or []):
        if "Bill Purchase" not in str(op.get("operationType")) or op.get("auctionStatus") != "Results":
            continue
        d = op.get("operationDate")
        row = bills.setdefault(d, {"date": d, "accepted_bn": 0.0})
        row["accepted_bn"] += (num(op.get("totalParAmtAccepted")) or 0.0) / 1e9
    return ([repo[d] for d in sorted(repo)], [bills[d] for d in sorted(bills)], rate,
            prov("Federal Reserve Bank of New York, Markets Data API", f"{NYF}/rp/repo/all/results/lastTwoWeeks.json", len(repo),
                 bill_purchase_days=len(bills)))


def nyfed_soma_history(since: str) -> Tuple[Dict[str, Dict[str, float]], Dict[str, Any]]:
    """SOMA holdings by CUSIP for every weekly as-of date since `since` (to net maturities on dates Treasury's
    own maturing figure does not cover, with what the Fed held at the time)."""
    js = nyfed("soma/asofdates/list.json")
    dates = sorted(d for d in ((js.get("soma") or {}).get("asOfDates") or []) if d >= since)
    out: Dict[str, Dict[str, float]] = {}
    for d in dates:
        h = nyfed(f"soma/tsy/get/asof/{d}.json")
        out[d] = {x["cusip"]: num(x.get("parValue")) for x in ((h.get("soma") or {}).get("holdings") or []) if x.get("cusip") and num(x.get("parValue")) is not None}
    return out, prov("Federal Reserve Bank of New York, SOMA holdings", f"{NYF}/soma/tsy/get/asof/", len(out), as_of_dates=dates)


# ---------------------------------------------------------------- FRED
FRED_SERIES = {
    "WRESBAL": "Reserve balances with Federal Reserve Banks, week average ($ millions, H.4.1)",
    "WRBWFRBL": "Reserve balances with Federal Reserve Banks, Wednesday level ($ millions, H.4.1)",
    "WTREGEN": "Treasury General Account, week average ($ millions, H.4.1)",
    "WDTGAL": "Treasury General Account, Wednesday level ($ millions, H.4.1)",
    "RRPONTSYD": "Overnight reverse repurchase agreements, Treasury securities sold by the Fed ($ billions, daily)",
    "IORB": "Interest rate on reserve balances (%)",
    "DFEDTARU": "Federal funds target range, upper limit (%)",
    "DFEDTARL": "Federal funds target range, lower limit (%)",
    "RPONTSYD": "Overnight repurchase agreements, Treasury securities purchased by the Fed ($ billions, daily)",
    "WALCL": "Total assets of the Federal Reserve, Wednesday level ($ millions)",
    "DCPF3M": "3-month AA financial commercial paper rate (%, Federal Reserve Board CP release)",
    "DTB3": "3-month Treasury bill, secondary market rate (%, H.15)",
}


def fred(series: str, start: str = HISTORY_START) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    key = (os.environ.get("FRED_API_KEY") or os.environ.get("FRED_USER_AGENT") or "").strip()
    if not key:
        raise SourceError("FRED key missing (FRED_API_KEY or FRED_USER_AGENT)")
    js = http_get(FRED_API, {"series_id": series, "api_key": key, "file_type": "json", "observation_start": start}).json()
    res = [{"date": o["date"], "value": num(o.get("value"))} for o in js.get("observations") or [] if num(o.get("value")) is not None]
    return res, prov("FRED, Federal Reserve Bank of St. Louis", f"{FRED_API}?series_id={series}", len(res),
                     series=series, title=FRED_SERIES.get(series, series))


# ---------------------------------------------------------------- FOMC calendar
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                       "september", "october", "november", "december"], 1)}


def parse_fomc_page(text: str, year_hint: Optional[int] = None) -> List[Dict[str, Any]]:
    """Meetings from a Fed calendar page. The decision is announced on the last day of a meeting.

    Year pages (fomchistoricalYYYY.htm) head each entry 'January 28-29 Meeting - 2020', 'March 15 (unscheduled)
    Meeting - 2020', 'March 19 (notation vote) - 2020'. The calendars page (fomccalendars.htm) has one panel per
    year, 'YYYY FOMC Meetings', with 'January | 27-28' and a '*' for meetings with projections. Minutes
    release dates ('Released February 18, 2026') are not meetings and are removed first."""
    t = html.unescape(re.sub(r"<[^>]+>", " ", text))
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"Released [A-Z][a-z]+ \d{1,2}, \d{4}", " ", t)
    month = (r"January|February|March|April|May|June|July|August|September|October|November|December|"
             r"Jan/Feb|Feb/Mar|Mar/Apr|Apr/May|May/Jun|Jun/Jul|Jul/Aug|Aug/Sep|Sep/Oct|Oct/Nov|Nov/Dec")
    out: List[Dict[str, Any]] = []

    def add(year: int, mon: str, d1: str, d2: Optional[str], star: bool, note: str) -> None:
        last = mon.split("/")[-1].lower()
        mnum = MONTHS.get(last) or next(v for k, v in MONTHS.items() if k.startswith(last[:3]))
        try:
            date = dt.date(year, mnum, int(d2 or d1))
        except ValueError:
            return
        note = (note or "").lower()
        kind = ("notation vote" if "notation" in note else "unscheduled" if "unscheduled" in note
                else "cancelled" if "cancel" in note else "scheduled")
        out.append({"date": date.isoformat(), "sep": star, "kind": kind})

    hist = re.compile(rf"\b({month})\s+(\d{{1,2}})(?:\s*-\s*(\d{{1,2}}))?\s*(\((?:unscheduled|cancelled|notation vote)\))?\s*(?:Meeting\s*)?-\s*(\d{{4}})\b", re.I)
    for m in hist.finditer(t):
        add(int(m.group(5)), m.group(1), m.group(2), m.group(3), False, m.group(4))
    if not out:
        panels = re.split(r"(\d{4}) FOMC Meetings", t)
        blocks = [(int(panels[i]), panels[i + 1]) for i in range(1, len(panels) - 1, 2)] or ([(year_hint, t)] if year_hint else [])
        cur = re.compile(rf"\b({month})\s*\|?\s*(\d{{1,2}})(?:\s*-\s*(\d{{1,2}}))?(?![\d-])(?!\s*,\s*\d{{4}})(\*)?\s*\|?\s*(\((?:unscheduled|cancelled|notation vote)\))?", re.I)
        for year, body in blocks:
            for m in cur.finditer(body):
                add(year, m.group(1), m.group(2), m.group(3), bool(m.group(4)), m.group(5))
    seen, res = set(), []
    for r in sorted(out, key=lambda r: r["date"]):
        if r["date"] not in seen:
            seen.add(r["date"])
            res.append(r)
    return res


def fomc_calendar(first_year: int = 2018) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    meets: Dict[str, Dict[str, Any]] = {}
    urls = []
    cur = http_get(f"{FED}/fomccalendars.htm", accept="text/html").text
    urls.append(f"{FED}/fomccalendars.htm")
    for r in parse_fomc_page(cur):
        meets[r["date"]] = r
    years_on_page = {int(r["date"][:4]) for r in meets.values()}
    for y in range(first_year, (min(years_on_page) if years_on_page else dt.date.today().year)):
        u = f"{FED}/fomchistorical{y}.htm"
        try:
            txt = http_get(u, accept="text/html").text
        except SourceError:
            continue
        urls.append(u)
        for r in parse_fomc_page(txt, year_hint=y):
            if r["date"][:4] == str(y):
                meets.setdefault(r["date"], r)
    res = [meets[d] for d in sorted(meets) if int(d[:4]) >= first_year]
    return res, prov("Board of Governors of the Federal Reserve System, FOMC calendars", urls[0], len(res), pages=urls)


# ---------------------------------------------------------------- futures bars
CONTRACTS = {  # desk code: (Yahoo symbol, name, unit)
    "ES": ("ES=F", "E-mini S&P 500", "index points"),
    "NQ": ("NQ=F", "E-mini Nasdaq-100", "index points"),
    "CL": ("CL=F", "WTI crude oil", "USD/bbl"),
    "GC": ("GC=F", "Gold", "USD/oz"),
    "ZN": ("ZN=F", "10-year Treasury note", "points"),
    "6J": ("6J=F", "Japanese yen", "USD per JPY"),
}


def futures_bars(code: str, rng: str = "10y") -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    import mercatus  # noqa: E402  (pipeline/ is on sys.path)
    sym = CONTRACTS[code][0]
    rows = mercatus.fetch_yahoo(sym, rng=rng)
    res = []
    for d in sorted(rows):
        r = rows[d]
        g = (lambda k: r[k]) if isinstance(r, dict) else (lambda k: r[mercatus.FIELDS.index(k)])
        if int(g("final")) != 1 or int(g("q")) != 0:   # partial session or a flat placeholder row
            continue
        res.append({"date": d, "open": float(g("open")), "high": float(g("high")), "low": float(g("low")),
                    "close": float(g("close")), "volume": float(g("volume") or 0)})
    return res, prov(f"Yahoo Finance chart API ({sym}, front-month continuous)", f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", len(res))


# ---------------------------------------------------------------- probe
def _fed_text(url: str) -> str:
    t = http_get(url, accept="text/html").text
    t = html.unescape(re.sub(r"<[^>]+>", " | ", re.sub(r"(?s)<(script|style).*?</\1>", " ", t)))
    t = re.sub(r"(\s*\|\s*)+", " | ", re.sub(r"\s+", " ", t))
    i = t.find("FOMC Meetings")
    return t[max(0, i - 200): i + 9000]


def _yahoo_raw(sym: str) -> Dict[str, Any]:
    import mercatus
    rows = mercatus.fetch_yahoo(sym, rng="1mo")
    vals = list(rows.values())
    return {"n": len(rows), "last": vals[-3:] if vals else []}


def _nasdaq_screener() -> Dict[str, Any]:
    r = requests.get("https://api.nasdaq.com/api/screener/stocks", params={"tableonly": "true", "limit": 25, "offset": 0, "download": "true"},
                     headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
                              "Accept": "application/json, text/plain, */*", "Origin": "https://www.nasdaq.com", "Referer": "https://www.nasdaq.com/"}, timeout=40)
    js = r.json()
    rows = ((js.get("data") or {}).get("rows") or [])
    return {"status": r.status_code, "n": len(rows), "sample": rows[:3]}


def probe() -> int:
    today = dt.date.today()
    wk = (today - dt.timedelta(days=10)).isoformat()
    checks = {
        "fd.auctions_query": lambda: fd_rows("v1/accounting/od/auctions_query", sort="-issue_date", page_size=3, max_pages=1, strict=False),
        "fd.upcoming_auctions": lambda: fd_rows("v1/accounting/od/upcoming_auctions", page_size=50, max_pages=1, strict=False),
        "fd.dts.operating_cash_balance": lambda: fd_rows("v1/accounting/dts/operating_cash_balance", sort="-record_date", page_size=6, max_pages=1, strict=False),
        "fd.dts.operating_cash_balance.2018": lambda: fd_rows("v1/accounting/dts/operating_cash_balance", filters=["record_date:eq:2018-01-02"], page_size=10, max_pages=1),
        "fd.dts.deposits_withdrawals": lambda: fd_rows("v1/accounting/dts/deposits_withdrawals_operating_cash", filters=[f"record_date:gte:{wk}"], page_size=400, max_pages=1, strict=False),
        "fd.dts.deposits_withdrawals.2018": lambda: fd_rows("v1/accounting/dts/deposits_withdrawals_operating_cash", filters=["record_date:eq:2018-01-16"], page_size=400, max_pages=1),
        "nyfed.sofr": lambda: nyfed("rates/secured/sofr/search.json", {"startDate": wk, "endDate": today.isoformat()}),
        "nyfed.effr": lambda: nyfed("rates/unsecured/effr/search.json", {"startDate": wk, "endDate": today.isoformat()}),
        "nyfed.rrp": lambda: nyfed("rp/reverserepo/propositions/search.json", {"startDate": wk, "endDate": today.isoformat()}),
        "nyfed.repo.results": lambda: nyfed("rp/repo/all/results/search.json", {"startDate": wk, "endDate": today.isoformat()}),
        "nyfed.repo.last2w": lambda: nyfed("rp/repo/all/results/lastTwoWeeks.json"),
        "nyfed.all.last2w": lambda: nyfed("rp/all/all/results/lastTwoWeeks.json"),
        "nyfed.soma.asof": lambda: nyfed("soma/asofdates/latest.json"),
        "nyfed.tsy.ops": lambda: nyfed("tsy/all/results/details/lastTwoWeeks.json"),
        "fred.WRESBAL": lambda: fred("WRESBAL", (today - dt.timedelta(days=30)).isoformat()),
        "fred.IORB": lambda: fred("IORB", (today - dt.timedelta(days=30)).isoformat()),
        "fred.DFEDTARU": lambda: fred("DFEDTARU", (today - dt.timedelta(days=30)).isoformat()),
        "fed.fomc": lambda: fomc_calendar(2018),
        "yahoo.ZN": lambda: futures_bars("ZN", "1mo"),
        "yahoo.6J": lambda: futures_bars("6J", "1mo"),
        "yahoo.ZN.raw": lambda: _yahoo_raw("ZN=F"),
        "fd.auctions.maturing_2026_12_31": lambda: fd_rows("v1/accounting/od/auctions_query", filters=["issue_date:eq:2026-12-31"], page_size=50, max_pages=1, strict=False),
        "fd.mspd.table3": lambda: fd_rows("v1/debt/mspd/mspd_table_3_market", sort="-record_date", page_size=3, max_pages=1, strict=False),
        "nasdaq.screener": lambda: _nasdaq_screener(),
        "fed.fomc.text": lambda: {"current": _fed_text(f"{FED}/fomccalendars.htm"), "h2018": _fed_text(f"{FED}/fomchistorical2018.htm")},
    }
    report: Dict[str, Any] = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "checks": {}}
    for name, fn in checks.items():
        try:
            res = fn()
            if isinstance(res, tuple):
                data, p = res
            else:
                data, p = res, {}
            if isinstance(data, list):
                sample = data[:3] if name.startswith(("fd.dts.deposits",)) is False else [r for r in data if "Tax" in str(r.get("transaction_catg")) or "Public Debt" in str(r.get("transaction_catg"))][:12]
                info = {"ok": True, "rows": len(data), "keys": sorted(data[0].keys()) if data and isinstance(data[0], dict) else [], "sample": sample}
            else:
                info = {"ok": True, "top_keys": sorted(data.keys()), "sample": json.dumps(data)[:1500]}
            if name == "fd.dts.deposits_withdrawals" and isinstance(data, list):
                info["categories"] = sorted({str(r.get("transaction_type")) + " | " + str(r.get("transaction_catg")) for r in data})[:200]
            if name == "fed.fomc":
                info["sample"] = data
        except Exception as e:  # noqa: BLE001
            info = {"ok": False, "error": _clean(str(e))[:300]}
        report["checks"][name] = info
        print(f"{'ok ' if info['ok'] else 'ERR'} {name}: {info.get('rows', info.get('top_keys', info.get('error')))}")
    out = ROOT / "data" / "liquidity" / "probe.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    try:
        # SEC last: needs SEC_USER_AGENT
        import sec_common
        sub = sec_common.submissions("0000320193")
        report["checks"]["sec.submissions.AAPL"] = {"ok": bool(sub), "keys": sorted(sub.keys())[:30] if isinstance(sub, dict) else str(type(sub))}
        facts = sec_common.get("https://data.sec.gov/api/xbrl/companyfacts/CIK0000320193.json", as_json=True, ttl_hours=24)
        dei = ((facts or {}).get("facts") or {}).get("dei", {}).get("EntityCommonStockSharesOutstanding", {})
        buy = ((facts or {}).get("facts") or {}).get("us-gaap", {}).get("PaymentsForRepurchaseOfCommonStock", {})
        report["checks"]["sec.companyfacts.AAPL"] = {"ok": bool(facts), "dei_shares_last": (dei.get("units", {}).get("shares") or [])[-3:],
                                                     "buyback_last": (buy.get("units", {}).get("USD") or [])[-3:]}
        for name, cik in (("GOOGL", "0001652044"), ("BRK", "0001067983"), ("META", "0001326801"), ("V", "0001403161")):
            fx = sec_common.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json", as_json=True, ttl_hours=24) or {}
            de = (fx.get("facts") or {}).get("dei", {}).get("EntityCommonStockSharesOutstanding", {})
            report["checks"][f"sec.dei.{name}"] = {"ok": bool(de), "last": (de.get("units", {}).get("shares") or [])[-6:]}
        sb = sec_common.submissions("0001652044")
        report["checks"]["sec.submissions.GOOGL.meta"] = {"ok": True, "tickers": sb.get("tickers"), "exchanges": sb.get("exchanges"),
                                                         "addresses": sb.get("addresses"), "fiscalYearEnd": sb.get("fiscalYearEnd"),
                                                         "n_filings": len(sb.get("_all") or []), "sample": (sb.get("_all") or [])[:2]}
    except Exception as e:  # noqa: BLE001
        report["checks"]["sec"] = {"ok": False, "error": _clean(str(e))[:300]}
    out.write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    bad = [k for k, v in report["checks"].items() if not v.get("ok")]
    print("probe written to", out.relative_to(ROOT), "| failed:", ", ".join(bad) or "none")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--probe", action="store_true")
    a = ap.parse_args()
    sys.exit(probe() if a.probe else 0)
