#!/usr/bin/env python3
"""Mercatus v2: a native OHLC database for energy, metals, indices and FX, 1930 onward.

  python3 mercatus.py update [--prev DIR] [--out DIR]
      Fetch every series' full daily history from Yahoo Finance (from 1930 where Yahoo
      has it), extend it backwards with sourced history where Yahoo stops short (seeded
      once, then kept), merge with the previous database in DIR and write:
        OUT/data/bars/<KEY>.csv  date,open,high,low,close,volume,final,q,src
        OUT/data/cpi.csv         US CPI-U (all items, 1982-84=100), monthly from 1913
        OUT/data/manifest.json   per series: name, unit, rows, span, source segments
        OUT/data/summary.json    last close, day/week/month/quarter change, 52-week range
      --stocks FILE: {"source": {...}, "stocks": [{"ticker", "name", "group": "Coverage"|"Queue"}]}, the
      Energy coverage tracker's current list; each becomes series S_<TICKER> (split-adjusted Yahoo closes).
  python3 mercatus.py page [--out DIR]       build OUT/index.html (the viewer; fetches data/)
  python3 mercatus.py live --stocks stocks.json --json live.json
      Today's running bar for every Yahoo series (the 30-minute market watch writes it to the page's
      live/quotes document; daily rows are registered by the evening update).
  python3 mercatus.py resample KEY {d,w,m,q} [-n N]   print resampled bars

Row quality q: 0 = full daily OHLC; 1 = daily close only; 2 = monthly average (dated the
15th); 3 = annual average repeated monthly. src: Y Yahoo, S Stooq (DJIA), E EIA spot,
F Federal Reserve H.10, W World Bank (gold monthly), G Timothy Green (gold annual).
Stored rows are kept; only the last REVISE days may be overwritten by a new fetch.
WCS needs an OilPriceAPI key in OILPRICEAPI_KEY (close only; untested until set).
"""
import csv, json, os, sys, time, io, datetime as dt, urllib.request, base64, argparse, subprocess, tempfile
from zoneinfo import ZoneInfo

START = "1930-01-01"
P1 = int((dt.datetime(1930, 1, 1, tzinfo=dt.timezone.utc)).timestamp())
SERIES = [  # key, Yahoo symbol, name, group, unit, decimals, seed
    ("WTI", "CL=F", "WTI crude (CL front-month futures)", "Energy", "USD/bbl", 2, "eia_wti"),
    ("BRENT", "BZ=F", "Brent crude", "Energy", "USD/bbl", 2, "eia_brent"),
    ("WCS", None, "Western Canadian Select", "Energy", "USD/bbl", 2, None),
    ("GOLD", "GC=F", "Gold (GC front-month futures)", "Metals", "USD/oz", 1, "gold"),
    ("SILVER", "SI=F", "Silver", "Metals", "USD/oz", 3, None),
    ("PALLADIUM", "PA=F", "Palladium", "Metals", "USD/oz", 1, None),
    ("SPX", "^GSPC", "S&P 500", "Indices", "points", 2, None),
    ("DJI", "^DJI", "Dow Jones Industrial Average", "Indices", "points", 2, "djia"),
    ("RUT", "^RUT", "Russell 2000", "Indices", "points", 2, None),
    ("DXY", "DX-Y.NYB", "US Dollar Index", "FX", "index", 3, None),
    ("EURUSD", "EURUSD=X", "EUR/USD", "FX", "USD per EUR", 5, "fx:Euro:inv"),
    ("USDJPY", "JPY=X", "USD/JPY", "FX", "JPY per USD", 3, "fx:Japan:"),
    ("GBPUSD", "GBPUSD=X", "GBP/USD", "FX", "USD per GBP", 5, "fx:United Kingdom:inv"),
    ("USDCAD", "CAD=X", "USD/CAD", "FX", "CAD per USD", 5, "fx:Canada:"),
]
RATES = [  # key, name, group, (kind, code), seed
    ("US3M", "US Treasury 3-month bill", "US Treasuries", ("yahoo", "^IRX"), None),
    ("US2Y", "US Treasury 2-year", "US Treasuries", ("ust", "2 Yr"), None),
    ("US5Y", "US Treasury 5-year", "US Treasuries", ("yahoo", "^FVX"), None),
    ("US10Y", "US Treasury 10-year", "US Treasuries", ("yahoo", "^TNX"), "us10"),
    ("US30Y", "US Treasury 30-year", "US Treasuries", ("yahoo", "^TYX"), None),
    # the rest of the Treasury par curve, read from data/rates/ust_par.csv (pipeline/rates_curve.py)
    ("US1M", "US Treasury 1-month bill (par curve)", "US Treasuries", ("parcsv", "1M"), None),
    ("US6M", "US Treasury 6-month bill (par curve)", "US Treasuries", ("parcsv", "6M"), None),
    ("US1Y", "US Treasury 1-year (par curve)", "US Treasuries", ("parcsv", "1Y"), None),
    ("US3Y", "US Treasury 3-year (par curve)", "US Treasuries", ("parcsv", "3Y"), None),
    ("US7Y", "US Treasury 7-year (par curve)", "US Treasuries", ("parcsv", "7Y"), None),
    ("US20Y", "US Treasury 20-year (par curve)", "US Treasuries", ("parcsv", "20Y"), None),
    # dollar SOFR swaps rebuilt from DTCC trades, read from data/rates/swaps_history.csv (pipeline/swaps_dtcc.py)
    ("USSW2", "USD SOFR swap 2-year (median DTCC trade)", "USD swaps (DTCC)", ("swapcsv", "2"), None),
    ("USSW5", "USD SOFR swap 5-year (median DTCC trade)", "USD swaps (DTCC)", ("swapcsv", "5"), None),
    ("USSW10", "USD SOFR swap 10-year (median DTCC trade)", "USD swaps (DTCC)", ("swapcsv", "10"), None),
    ("USSW30", "USD SOFR swap 30-year (median DTCC trade)", "USD swaps (DTCC)", ("swapcsv", "30"), None),
    ("UK5Y", "UK gilt 5-year (zero coupon)", "UK gilts", ("boe", "IUDSNZC"), None),
    ("UK10Y", "UK gilt 10-year (zero coupon)", "UK gilts", ("boe", "IUDMNZC"), None),
    ("UK20Y", "UK gilt 20-year (zero coupon)", "UK gilts", ("boe", "IUDLNZC"), None),
    ("JP2Y", "JGB 2-year", "JGBs", ("mof", "2Y"), None),
    ("JP5Y", "JGB 5-year", "JGBs", ("mof", "5Y"), None),
    ("JP10Y", "JGB 10-year", "JGBs", ("mof", "10Y"), None),
    ("JP30Y", "JGB 30-year", "JGBs", ("mof", "30Y"), None),
    ("EA2Y", "Euro area 2-year (ECB AAA curve)", "Euro area (ECB)", ("ecb", "SR_2Y"), None),
    ("EA5Y", "Euro area 5-year (ECB AAA curve)", "Euro area (ECB)", ("ecb", "SR_5Y"), None),
    ("EA10Y", "Euro area 10-year (ECB AAA curve)", "Euro area (ECB)", ("ecb", "SR_10Y"), "ea10"),
    ("EA30Y", "Euro area 30-year (ECB AAA curve)", "Euro area (ECB)", ("ecb", "SR_30Y"), None),
]
SRC = {"Y": "Yahoo Finance {sym}", "S": "Stooq DJIA history (via GitHub jingerzz/historical-index-api)",
       "E": "EIA daily spot price (via datahub core/oil-prices)", "F": "Federal Reserve H.10 daily rates (via datahub core/exchange-rates)",
       "W": "World Bank Pink Sheet monthly average (via datahub core/gold-prices)",
       "G": "Timothy Green annual average (via datahub core/gold-prices)", "O": "OilPriceAPI WCS_USD",
       "T": "US Treasury daily par yield curve (home.treasury.gov)", "B": "Bank of England nominal zero-coupon yield",
       "M": "Japan Ministry of Finance JGB interest rates", "X": "ECB euro area AAA government spot curve",
       "R": "FRED GS10 monthly average (via datahub core/bond-yields-us-10y)", "H": "Shiller long government bond yield, monthly (via datahub core/s-and-p-500)",
       "C": "ECB euro area 10-year long-term interest rate, monthly (IRS)",
       "D": "DTCC swap data repository: median spot-starting USD SOFR OIS trade (pipeline/swaps_dtcc.py)",
       "V": "Cboe index history (cdn.cboe.com, pipeline/vol_factors.py)"}
# Series another pipeline script writes straight into data/bars/; mercatus only lists them (no fetch here).
LOCAL = [  # key, name, group, unit, decimals, writer
    ("VIX", "Cboe VIX (S&P 500 30-day implied volatility)", "Volatility", "index points", 2, "pipeline/vol_factors.py"),
    ("OVX", "Cboe OVX (crude oil 30-day implied volatility)", "Volatility", "index points", 2, "pipeline/vol_factors.py"),
]
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUAL = {0: "daily OHLC", 1: "daily close only", 2: "monthly average", 3: "annual average"}
GH = "https://raw.githubusercontent.com/"
REVISE = 15
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}
FIELDS = ["date", "open", "high", "low", "close", "volume", "final", "q", "src"]


def get(url, headers=None, tries=4, binary=False):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={**UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                return b if binary else b.decode("utf-8", errors="replace")
        except Exception as e:
            last = e
            time.sleep(3 * (i + 1) ** 2)
    raise last


def row(d, o, h, l, c, v=0, final=1, q=0, src="Y"):
    return {"date": d, "open": o, "high": max(h, o, c), "low": min(l, o, c), "close": c, "volume": int(v or 0),
            "final": final, "q": q, "src": src}


def fetch_yahoo(sym, with_meta=False, rng=None):
    q = urllib.request.quote(sym, safe="")
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{q}?range={rng}&interval=1d" if rng else
           f"https://query1.finance.yahoo.com/v8/finance/chart/{q}?period1={P1}&period2=9999999999&interval=1d&events=history")
    res = json.loads(get(url))["chart"]["result"][0]
    meta, ts = res["meta"], res.get("timestamp") or []
    qd = res["indicators"]["quote"][0]
    tz = ZoneInfo(meta.get("exchangeTimezoneName") or "America/New_York")
    now = time.time()
    reg = (meta.get("currentTradingPeriod") or {}).get("regular") or {}
    live_from = reg.get("start", 0) if now < reg.get("end", 0) else None
    vol = qd.get("volume") or [0] * len(ts)
    rows = {}
    for i, t in enumerate(ts):
        o, h, l, c = (qd[k][i] for k in ("open", "high", "low", "close"))
        if c is None or c <= 0:
            continue
        loc = dt.datetime.fromtimestamp(t, tz)
        d = (loc + dt.timedelta(hours=2)).date().isoformat() if sym.endswith("=X") else loc.date().isoformat()
        if d < START:
            continue
        final = 0 if (live_from is not None and t >= live_from - 6 * 3600 and i == len(ts) - 1) else 1
        if d in rows and i == len(ts) - 1:  # evening futures session belongs to the next trading day
            nd = dt.date.fromisoformat(d) + dt.timedelta(days=1)
            while nd.weekday() >= 5:
                nd += dt.timedelta(days=1)
            d, final = nd.isoformat(), 0
        flat = not o or not h or not l or (o == h == l == c)
        if flat:
            o = h = l = c
        rows[d] = row(d, o, h, l, c, vol[i], final, 1 if flat else 0, "Y")
    return (rows, meta) if with_meta else rows


def seed(kind, before):
    """Sourced history for dates >= 1930 and < `before` (the first Yahoo date)."""
    out = {}
    if kind in ("eia_wti", "eia_brent"):
        f = "wti-daily.csv" if kind == "eia_wti" else "brent-daily.csv"
        for r in csv.DictReader(io.StringIO(get(GH + "datasets/oil-prices/main/data/" + f))):
            d = r["Date"]
            if START <= d < before and r["Price"]:
                p = float(r["Price"])
                if p > 0:
                    out[d] = row(d, p, p, p, p, 0, 1, 1, "E")
    elif kind == "gold":
        for r in csv.DictReader(io.StringIO(get(GH + "datasets/gold-prices/main/data/monthly.csv"))):
            d = r["Date"] + "-15"
            if START <= d < before[:8] + "01" and r["Price"]:
                p = float(r["Price"])
                annual = d < "1960-01-01"
                out[d] = row(d, p, p, p, p, 0, 1, 3 if annual else 2, "G" if annual else "W")
    elif kind.startswith("fx:"):
        _, country, inv = kind.split(":")
        txt = get(GH + "datasets/exchange-rates/main/data/daily.csv")
        for r in csv.DictReader(io.StringIO(txt)):
            if r["Country"] != country or not r["Exchange rate"]:
                continue
            d = r["Date"]
            if START <= d < before:
                p = float(r["Exchange rate"])
                if p > 0:
                    p = 1 / p if inv else p
                    out[d] = row(d, p, p, p, p, 0, 1, 1, "F")
    elif kind == "djia":
        import duckdb  # pip install duckdb --break-system-packages
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "djia.duckdb")
            open(p, "wb").write(get(GH + "jingerzz/historical-index-api/HEAD/data/djia/data.duckdb", binary=True))
            con = duckdb.connect(p, read_only=True)
            for d, o, h, l, c, v in con.execute(
                    "select date,open,high,low,close,volume from indicators where date>=? and date<? order by date",
                    [START, before]).fetchall():
                d = d.isoformat()
                if c and c > 0:
                    flat = not o or o == h == l == c
                    out[d] = row(d, c if flat else o, c if flat else h, c if flat else l, c, v or 0, 1, 1 if flat else 0, "S")
            con.close()
    return out


_CACHE = {}
def cget(url, **kw):
    if url not in _CACHE:
        _CACHE[url] = get(url, **kw)
    return _CACHE[url]


def flat(d, p, src):
    return row(d, p, p, p, p, 0, 1, 1, src)


def fetch_rate(kind, code, since):
    """Official daily closing yields (%), close only. `since` = ISO date or None for full history."""
    out = {}
    if kind == "ust":
        y0 = int((since or "1990")[:4])
        for y in range(max(1990, y0), dt.date.today().year + 1):
            txt = cget(f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv")
            for r in csv.DictReader(io.StringIO(txt)):
                v = (r.get(code) or "").strip()
                if v and v != "N/A":
                    m, dd, yy = r["Date"].split("/")
                    d = f"{yy}-{m}-{dd}"
                    out[d] = flat(d, float(v), "T")
    elif kind == "boe":
        frm = dt.date.fromisoformat(since).strftime("%d/%b/%Y") if since else "01/Jan/1970"
        txt = cget("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=" + frm +
                   "&Dateto=now&SeriesCodes=IUDSNZC,IUDMNZC,IUDLNZC&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N")
        for r in csv.DictReader(io.StringIO(txt)):
            v = (r.get(code) or "").strip()
            if v:
                d = dt.datetime.strptime(r["DATE"], "%d %b %Y").date().isoformat()
                out[d] = flat(d, float(v), "B")
    elif kind == "mof":
        base = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
        for u in ([] if since else [base + "historical/jgbcme_all.csv"]) + [base + "jgbcme.csv"]:
            try:
                txt = cget(u)
            except Exception:
                continue
            lines = txt.splitlines()
            hdr = next(i for i, l in enumerate(lines) if l.startswith("Date"))
            for r in csv.DictReader(io.StringIO("\n".join(lines[hdr:]))):
                v = (r.get(code) or "").strip()
                if v and v != "-":
                    y, m, dd = r["Date"].split("/")
                    d = f"{int(y):04d}-{int(m):02d}-{int(dd):02d}"
                    out[d] = flat(d, float(v), "M")
        if since and not out:  # month file missing: fall back to the full file
            return fetch_rate(kind, code, None)
    elif kind == "parcsv":  # the Treasury par curve stored by pipeline/rates_curve.py
        path = os.path.join(HERE, "data", "rates", "ust_par.csv")
        if os.path.exists(path):
            with open(path) as f:
                for r in csv.DictReader(f):
                    if r.get(code) and (not since or r["date"] >= since):
                        out[r["date"]] = flat(r["date"], float(r[code]), "T")
    elif kind == "swapcsv":  # median SOFR swap rates stored by pipeline/swaps_dtcc.py
        path = os.path.join(HERE, "data", "rates", "swaps_history.csv")
        if os.path.exists(path):
            with open(path) as f:
                for r in csv.DictReader(f):
                    if r.get("tenor") == code and r.get("median") and (not since or r["date"] >= since):
                        out[r["date"]] = flat(r["date"], round(float(r["median"]), 4), "D")
    elif kind == "ecb":
        sp = "&startPeriod=" + since if since else ""
        txt = cget(f"https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.{code}?format=csvdata" + sp)
        for r in csv.DictReader(io.StringIO(txt)):
            if r.get("OBS_VALUE"):
                d = r["TIME_PERIOD"]
                out[d] = flat(d, round(float(r["OBS_VALUE"]), 4), "X")
    return out


def seed_rate(kind, before):
    out = {}
    if kind == "us10":
        for r in csv.DictReader(io.StringIO(get(GH + "datasets/bond-yields-us-10y/main/data/monthly.csv"))):
            d = r["Date"][:7] + "-15"
            if START <= d < before[:8] + "01" and r["Rate"]:
                out[d] = row(d, *(float(r["Rate"]),) * 4, 0, 1, 2, "R")
        first = min(out) if out else before
        for r in csv.DictReader(io.StringIO(get(GH + "datasets/s-and-p-500/main/data/data.csv"))):
            d = r["Date"][:7] + "-15"
            v = float(r.get("Long Interest Rate") or 0)
            if START <= d < first and v > 0:
                out[d] = row(d, v, v, v, v, 0, 1, 2, "H")
    elif kind == "ea10":
        txt = get("https://data-api.ecb.europa.eu/service/data/IRS/M.U2.L.L40.CI.0000.EUR.N.Z?format=csvdata")
        for r in csv.DictReader(io.StringIO(txt)):
            d = r["TIME_PERIOD"] + "-15"
            if START <= d < before[:8] + "01" and r.get("OBS_VALUE"):
                v = round(float(r["OBS_VALUE"]), 4)
                out[d] = row(d, v, v, v, v, 0, 1, 2, "C")
    return out


def bp(a, b):
    return round((a - b) * 100, 1)


def fetch_wcs():
    key = os.environ.get("OILPRICEAPI_KEY")
    if not key:
        return None, "no OILPRICEAPI_KEY set"
    try:
        j = json.loads(get("https://api.oilpriceapi.com/v1/prices/past_week?by_code=WCS_USD", {"Authorization": f"Token {key}"}))
    except Exception as e:
        return None, f"OilPriceAPI unreachable: {e}"
    rows = {}
    for p in (j.get("data") or {}).get("prices", []):
        d, px = p["created_at"][:10], float(p["price"])
        r = rows.get(d)
        rows[d] = row(d, r["open"] if r else px, max(px, r["high"]) if r else px, min(px, r["low"]) if r else px, px, 0, 1, 1, "O")
    return rows, None


def read_csv(path):
    if not os.path.exists(path):
        return {}
    out = {}
    with open(path) as f:
        for r in csv.DictReader(f):
            out[r["date"]] = {"date": r["date"], **{k: float(r[k]) for k in ("open", "high", "low", "close")},
                              "volume": int(float(r.get("volume") or 0)), "final": int(r.get("final") or 1),
                              "q": int(r.get("q") or 0), "src": r.get("src") or "Y"}
    return out


def write_csv(path, rows, dec):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for d in sorted(rows):
            r = rows[d]
            w.writerow([d] + [round(r[k], dec + 2) for k in ("open", "high", "low", "close")] + [r["volume"], r["final"], r["q"], r["src"]])


def merge(prev, new):
    if not prev:
        return dict(new)
    cutoff = (dt.date.today() - dt.timedelta(days=REVISE)).isoformat()
    out = dict(prev)
    for d, r in new.items():
        if d not in out or d >= cutoff or not out[d]["final"]:
            out[d] = r
    for d in [d for d, r in out.items() if not r["final"] and d not in new]:
        del out[d]
    return out


def pkey(day, tf):
    if tf == "d":
        return day
    if tf == "w":
        return day.isocalendar()[:2]
    if tf == "m":
        return (day.year, day.month)
    return (day.year, (day.month - 1) // 3)


def resample(rows, tf, daily_only=False):
    bars = [rows[d] for d in sorted(rows) if not (daily_only and rows[d]["q"] >= 2)]
    if tf == "d":
        return bars
    out, cur, k0 = [], None, None
    for b in bars:
        k = pkey(dt.date.fromisoformat(b["date"]), tf)
        if k != k0:
            if cur:
                out.append(cur)
            cur, k0 = dict(b), k
        else:
            cur["high"], cur["low"] = max(cur["high"], b["high"]), min(cur["low"], b["low"])
            cur["close"], cur["volume"], cur["final"] = b["close"], cur["volume"] + b["volume"], b["final"]
            cur["q"], cur["end"] = max(cur["q"], b["q"]), b["date"]
    if cur:
        out.append(cur)
    return out


def force_index(rows, sL=21, lL=63):
    """Daily Force Index as in the ThinkScript: sqrt(ln(RVOL+1) * log10(liquidity+1)) * signed ln(|RS|+1)."""
    import math
    b = [rows[d] for d in sorted(rows) if rows[d]["q"] == 0]
    if len(b) < lL + 2 or not sum(x["volume"] for x in b[-lL:]):
        return None
    sm = lambda a, n, i: sum(a[i - n + 1:i + 1]) / n
    v = [x["volume"] for x in b]; c = [x["close"] for x in b]
    tr = [b[0]["high"] - b[0]["low"]] + [max(b[i]["high"], c[i - 1]) - min(b[i]["low"], c[i - 1]) for i in range(1, len(b))]
    i = len(b) - 1
    vS, vL, aS, aL, pS = sm(v, sL, i), sm(v, lL, i), sm(tr, sL, i), sm(tr, lL, i), sm(c, sL, i)
    if not vL or not aL or not pS:
        return None
    rvol = vS / vL * 100; liq = vS * aS * (aS / pS); rs = (c[i] - c[i - sL]) / sL / aL * 100
    pw = math.sqrt(max(0, math.log(rvol + 1) * math.log10(liq + 1)))
    return round(pw * math.copysign(math.log(abs(rs) + 1), rs), 3)


def summarize(rows, dec):
    fin = {d: r for d, r in rows.items() if r["final"] and r["q"] <= 1}
    ds = sorted(fin)
    if len(ds) < 2:
        return None
    last, prev = fin[ds[-1]], fin[ds[-2]]
    r = lambda x: round(x, dec)
    def period(tf):
        b = resample(fin, tf)[-1]
        return {"start": b["date"], "open": r(b["open"]), "high": r(b["high"]), "low": r(b["low"]), "close": r(b["close"]),
                "chg_pct": round((b["close"] / b["open"] - 1) * 100, 2)}
    y_ago = (dt.date.fromisoformat(last["date"]) - dt.timedelta(days=365)).isoformat()
    yr = [fin[d] for d in ds if d > y_ago]
    return {"date": last["date"], "open": r(last["open"]), "high": r(last["high"]), "low": r(last["low"]),
            "close": r(last["close"]), "prev_close": r(prev["close"]),
            "chg_pct": round((last["close"] / prev["close"] - 1) * 100, 2),
            "wtd": period("w"), "mtd": period("m"), "qtd": period("q"),
            "hi_52w": r(max(x["high"] for x in yr)), "lo_52w": r(min(x["low"] for x in yr))}


def segments(rows, sym):
    segs, cur = [], None
    for d in sorted(rows):
        r = rows[d]
        k = (r["src"], r["q"])
        if not cur or cur["k"] != k:
            if cur:
                segs.append(cur)
            cur = {"k": k, "from": d, "to": d, "rows": 0}
        cur["to"], cur["rows"] = d, cur["rows"] + 1
    if cur:
        segs.append(cur)
    # merge tiny interruptions (a few flat Yahoo bars) into the surrounding run
    out = []
    for s in segs:
        if out and s["rows"] < 30 and out[-1]["k"][0] == s["k"][0]:
            out[-1]["to"], out[-1]["rows"] = s["to"], out[-1]["rows"] + s["rows"]
            continue
        if out and out[-1]["k"] == s["k"]:
            out[-1]["to"], out[-1]["rows"] = s["to"], out[-1]["rows"] + s["rows"]
            continue
        out.append(s)
    return [{"from": s["from"], "to": s["to"], "rows": s["rows"], "quality": QUAL[s["k"][1]],
             "source": SRC[s["k"][0]].format(sym=sym)} for s in out]


def load_stocks(paths, skip_syms=()):
    """One or more lists of [{ticker, symbol?, name?, group}] -> SERIES-shaped tuples. Yahoo symbol: TVK:CA -> TVK.TO.
    group "auto" = grouped by instrument type (Stocks, Crypto, Futures). Symbols in skip_syms (built-ins) are dropped."""
    if isinstance(paths, str):
        paths = [paths]
    allitems = []
    for path in paths or []:
        if path and os.path.exists(path):
            items = json.load(open(path))
            lst = os.path.splitext(os.path.basename(path))[0]
            # data/lists/ also holds lookup files with no "stocks" list (industry_map.json): they are not watchlists.
            allitems += [{**it, "_list": lst} for it in (items.get("stocks", []) if isinstance(items, dict) else items)]
    seen, meta, out = set(), {}, []
    for it in allitems:
        t = str(it["ticker"]).strip().upper()
        if not t or t in seen:
            continue
        seen.add(t)
        sym = it.get("symbol") or (t.split(":")[0] + {"CA": ".TO", "CV": ".V", "L": ".L"}.get(t.split(":")[1], "") if ":" in t else t)
        if sym in skip_syms:
            continue
        key = "S_" + "".join(ch if ch.isalnum() else "_" for ch in t)
        meta[key] = {"ticker": t, "group": it.get("group", "Coverage"), "name": it.get("name"), "list": it.get("_list", "stocks")}
        out.append((key, sym, it.get("name") or t, it.get("group", "Coverage"), "per share", 2, None))
    return out, meta


def cmd_update(a):
    out_bars = os.path.join(a.out, "data", "bars")
    man, summ, errors = [], {}, {}
    base = [] if getattr(a, "only_stocks", False) else SERIES
    stocks, smeta = load_stocks(a.stocks, {x[1] for x in base if x[1]})
    for key, sym, name, group, unit, dec, sd in base + stocks:
        prev = read_csv(os.path.join(a.prev, "data", "bars", f"{key}.csv")) if a.prev else {}
        new = {}
        try:
            if sym and key in smeta:
                new, ymeta = fetch_yahoo(sym, with_meta=True)
                name = smeta[key]["name"] or ymeta.get("longName") or ymeta.get("shortName") or smeta[key]["ticker"]
                itype = (ymeta.get("instrumentType") or "").upper()
                cur = ymeta.get("currency") or "USD"
                unit = cur if itype == "CRYPTOCURRENCY" else f"{cur} (futures)" if itype == "FUTURE" else f"{cur} per share"
                if getattr(a, "group_by_type", False) or smeta[key]["group"] == "auto":
                    group = "Crypto" if itype == "CRYPTOCURRENCY" else "Futures" if itype == "FUTURE" else "Stocks"
                if itype == "CRYPTOCURRENCY":
                    p_last = max((r["close"] for r in new.values()), default=1) if new else 1
                    dec = 2 if p_last >= 10 else 4 if p_last >= 0.1 else 6
            elif sym:
                new = fetch_yahoo(sym)
            else:
                new, err = fetch_wcs()
                if new is None:
                    errors[key], new = err, {}
        except Exception as e:
            errors[key] = f"{type(e).__name__}: {e}"[:160]
        rows = merge(prev, new)
        if sd and new:
            first_y = min(d for d, r in new.items() if r["src"] == "Y")
            if not any(d < first_y for d in rows):
                try:
                    rows.update(seed(sd, first_y))
                except Exception as e:
                    errors[key + "_history"] = f"{type(e).__name__}: {e}"[:160]
        if rows:
            write_csv(os.path.join(out_bars, f"{key}.csv"), rows, dec)
        ds = sorted(rows)
        extra = {"ticker": smeta[key]["ticker"], "stock": True, "list": smeta[key]["list"]} if key in smeta else {}
        man.append({"key": key, "symbol": sym, "name": name, "group": group, "unit": unit, "decimals": dec, **extra,
                    "rows": len(ds), "first": ds[0] if ds else None, "last": ds[-1] if ds else None,
                    "fetched_rows": len(new), "error": errors.get(key), "segments": segments(rows, sym)})
        s = summarize(rows, dec) if rows else None
        if s:
            summ[key] = {"name": name, "unit": unit, **({"ticker": smeta[key]["ticker"], "group": group} if key in smeta else {}), **s}
            fi = force_index(rows)
            if fi is not None:
                summ[key]["fi"] = fi
        time.sleep(0.3)
    for key, name, group, (kind, code), sd in ([] if getattr(a, "only_stocks", False) else RATES):
        prev = read_csv(os.path.join(a.prev, "data", "bars", f"{key}.csv")) if a.prev else {}
        new = {}
        try:
            if kind == "yahoo":
                new = fetch_yahoo(code)
            else:
                last = max(prev) if prev else None
                since = (dt.date.fromisoformat(last) - dt.timedelta(days=25)).isoformat() if last else None
                new = fetch_rate(kind, code, since)
        except Exception as e:
            errors[key] = f"{type(e).__name__}: {e}"[:160]
        rows = merge(prev, new)
        if sd and new:
            first_n = min(new)
            if not any(d < first_n for d in rows):
                try:
                    rows.update(seed_rate(sd, first_n))
                except Exception as e:
                    errors[key + "_history"] = f"{type(e).__name__}: {e}"[:160]
        if rows:
            write_csv(os.path.join(out_bars, f"{key}.csv"), rows, 3)
        ds = sorted(rows)
        man.append({"key": key, "symbol": code if kind == "yahoo" else None, "name": name, "group": group, "unit": "% yield",
                    "decimals": 3, "rate": True, "rows": len(ds), "first": ds[0] if ds else None, "last": ds[-1] if ds else None,
                    "fetched_rows": len(new), "error": errors.get(key), "segments": segments(rows, code)})
        sm = summarize(rows, 3) if rows else None
        if sm:
            sm["chg_bp"] = bp(sm["close"], sm["prev_close"])
            for k in ("wtd", "mtd", "qtd"):
                sm[k]["chg_bp"] = bp(sm[k]["close"], sm[k]["open"])
            summ[key] = {"name": name, "unit": "% yield", "group": group, "rate": True, **sm}
    for key, name, group, unit, dec, writer in ([] if getattr(a, "only_stocks", False) else LOCAL):
        rows = read_csv(os.path.join(out_bars, f"{key}.csv"))
        if not rows and a.prev:
            rows = read_csv(os.path.join(a.prev, "data", "bars", f"{key}.csv"))
        if not rows:
            errors[key] = f"no data/bars/{key}.csv yet (written by {writer})"
        ds = sorted(rows)
        man.append({"key": key, "symbol": None, "name": name, "group": group, "unit": unit, "decimals": dec,
                    "rows": len(ds), "first": ds[0] if ds else None, "last": ds[-1] if ds else None,
                    "fetched_rows": 0, "error": errors.get(key), "segments": segments(rows, key) if rows else []})
        sm = summarize(rows, dec) if rows else None
        if sm:
            summ[key] = {"name": name, "unit": unit, "group": group, **sm}
    # CPI-U for the real-dollar view
    cpi_path = os.path.join(a.out, "data", "cpi.csv")
    cpi = {}
    pp = os.path.join(a.prev or "", "data", "cpi.csv")
    if a.prev and os.path.exists(pp):
        cpi = {r["month"]: r["cpi"] for r in csv.DictReader(open(pp)) if r.get("cpi")}
    try:   # long history (1913 on) from the datahub copy of BLS CUUR0000SA0, kept only where BLS has not answered
        txt = get(GH + "datasets/cpi-us/main/data/cpiai.csv")
        for r in csv.DictReader(io.StringIO(txt)):
            if r["Index"] and r["Date"][:7] not in cpi:
                cpi[r["Date"][:7]] = r["Index"]
    except Exception as e:
        errors["CPI_HISTORY"] = f"{type(e).__name__}: {e}"[:160]
    try:   # the source of record: BLS CPI-U all items, not seasonally adjusted (CUUR0000SA0), last three years
        y = dt.date.today().year
        req = urllib.request.Request("https://api.bls.gov/publicAPI/v1/timeseries/data/",
                                     data=json.dumps({"seriesid": ["CUUR0000SA0"], "startyear": str(y - 2), "endyear": str(y)}).encode(),
                                     headers={"Content-Type": "application/json", "User-Agent": "dmic7995-energy-desk/1.0 (+https://github.com/dmic7995/energy-desk)"})
        body = json.loads(urllib.request.urlopen(req, timeout=40).read())
        n = 0
        for row in ((body.get("Results") or {}).get("series") or [{}])[0].get("data") or []:
            if str(row.get("period", "")).startswith("M") and row["period"] != "M13" and row.get("value") not in (None, "", "-"):
                cpi[f"{row['year']}-{row['period'][1:]}"] = row["value"]
                n += 1
        if not n:
            errors["CPI"] = f"BLS answered without CPI rows: {str(body.get('message'))[:120]}"
    except Exception as e:
        errors["CPI"] = f"BLS {type(e).__name__}: {e}"[:160]
    if cpi:
        with open(cpi_path, "w") as f:
            f.write("month,cpi\n" + "".join(f"{m},{cpi[m]}\n" for m in sorted(cpi)))
    try:
        write_setups(a.out, man)
    except Exception as e:
        errors["SETUPS"] = f"{type(e).__name__}: {e}"[:160]
    try:
        info = write_intraday(a.out, [(m["key"], m["symbol"], m["decimals"]) for m in man if m.get("symbol")])
        for m in man:
            if m["key"] in info:
                m["intraday"] = info[m["key"]]
    except Exception as e:
        errors["INTRADAY"] = f"{type(e).__name__}: {e}"[:160]
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    src_info = {}
    for sp_ in a.stocks or []:
        try:
            d_ = json.load(open(sp_))
            if isinstance(d_, dict) and d_.get("source"):
                src_info[os.path.basename(sp_)] = d_["source"]
        except Exception:
            pass
    json.dump({"updated_at": stamp, "series": man, "stocks_source": src_info, "cpi": "US CPI-U all items, not seasonally adjusted: BLS CUUR0000SA0 (API) for the last three years, datahub core/cpi-us copy of it before"},
              open(os.path.join(a.out, "data", "manifest.json"), "w"), indent=1)
    json.dump({"updated_at": stamp, "series": summ, "errors": errors}, open(os.path.join(a.out, "data", "summary.json"), "w"), indent=1)
    print(json.dumps({"updated_at": stamp, "series": len(man), "rows": sum(m["rows"] for m in man), "errors": errors}))


def cmd_page(a):
    here = os.path.dirname(os.path.abspath(__file__))
    tpl = open(a.template or os.path.join(here, "chart_template.html")).read()
    fonts = a.fonts or os.path.join(here, "fonts")
    faces = ""
    for fam, f in [("UnifrakturMaguntia", "unifrakturmaguntia-latin-400-normal.woff2"),
                   ("IM FELL English SC", "im-fell-english-sc-latin-400-normal.woff2")]:
        p = os.path.join(fonts, f)
        if os.path.exists(p):
            faces += f'@font-face{{font-family:"{fam}";src:url(data:font/woff2;base64,{base64.b64encode(open(p, "rb").read()).decode()}) format("woff2")}}\n'
    html = tpl.replace("/*@FONTS@*/", faces)
    if a.title:
        import re as _re, html as _h
        html = _re.sub(r"<title>.*?</title>", f"<title>{_h.escape(a.title)}</title>", html, count=1)
        html = _re.sub(r"<!--BRAND-->.*?<!--/BRAND-->", f'<span style="font:600 16px -apple-system,Segoe UI,sans-serif;letter-spacing:.02em">{_h.escape(a.title)}</span>', html, count=1)
    open(os.path.join(a.out, "index.html"), "w").write(html)
    print(f"index.html {os.path.getsize(os.path.join(a.out, 'index.html')) // 1024} KB")


# ---------------------------------------------------------------- swing setups
def _sma(a, n):
    out, s = [None] * len(a), 0.0
    for i, x in enumerate(a):
        s += x
        if i >= n:
            s -= a[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def _ema(a, n):
    out, k, e = [None] * len(a), 2 / (n + 1), None
    vals = [(i, x) for i, x in enumerate(a) if x is not None]
    for j, (i, x) in enumerate(vals):
        if j < n - 1:
            continue
        e = sum(v for _, v in vals[j - n + 1:j + 1]) / n if e is None else x * k + e * (1 - k)
        out[i] = e
    return out


def _rsi(c, n):
    out, g, l = [None] * len(c), 0.0, 0.0
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]; up, dn = max(d, 0), max(-d, 0)
        if i <= n:
            g += up; l += dn
            if i == n:
                g /= n; l /= n; out[i] = 100 - 100 / (1 + g / l) if l else 100
        else:
            g = (g * (n - 1) + up) / n; l = (l * (n - 1) + dn) / n
            out[i] = 100 - 100 / (1 + g / l) if l else 100
    return out


def fi_series(b, sL=21, lL=63):
    import math
    v = [x["volume"] for x in b]; c = [x["close"] for x in b]
    tr = [b[0]["high"] - b[0]["low"]] + [max(b[i]["high"], c[i - 1]) - min(b[i]["low"], c[i - 1]) for i in range(1, len(b))]
    vS, vL, aS, aL, pS = _sma(v, sL), _sma(v, lL), _sma(tr, sL), _sma(tr, lL), _sma(c, sL)
    out = [None] * len(b)
    for i in range(len(b)):
        if None in (vS[i], vL[i], aS[i], aL[i], pS[i]) or not vL[i] or not aL[i] or not pS[i] or i < sL:
            continue
        rvol = vS[i] / vL[i] * 100; liq = vS[i] * aS[i] * (aS[i] / pS[i]); rs = (c[i] - c[i - sL]) / sL / aL[i] * 100
        out[i] = math.sqrt(max(0, math.log(rvol + 1) * math.log10(liq + 1))) * math.copysign(math.log(abs(rs) + 1), rs)
    return out


LV_W = {"W": 1, "M": 2, "Y": 3}


def key_levels(b, n):
    """Prior week / month / year open, high, low, close and the current period opens, as of bar n."""
    day = dt.date.fromisoformat(b[n]["date"])
    keys = {"W": lambda d: d.isocalendar()[:2], "M": lambda d: (d.year, d.month), "Y": lambda d: d.year}
    out = []
    for tf, kf in keys.items():
        cur = kf(day)
        idx = [i for i in range(n + 1)]
        ks = [kf(dt.date.fromisoformat(b[i]["date"])) for i in idx]
        cur_i = [i for i in idx if ks[i] == cur]
        prev_keys = sorted({k for k in ks if k < cur})
        if cur_i:
            out.append({"name": {"W": "Week open", "M": "Month open", "Y": "Year open"}[tf], "tf": tf, "p": b[cur_i[0]]["open"], "since": b[cur_i[0]]["date"]})
        if prev_keys:
            pk = prev_keys[-1]; pi = [i for i in idx if ks[i] == pk]
            seg = [b[i] for i in pi]; nm = {"W": "Prev week", "M": "Prev month", "Y": "Prev year"}[tf]
            for lab, val in (("high", max(x["high"] for x in seg)), ("low", min(x["low"] for x in seg)),
                             ("close", seg[-1]["close"]), ("open", seg[0]["open"])):
                out.append({"name": f"{nm} {lab}", "tf": tf, "p": val, "since": seg[0]["date"]})
    return out


def swing_setups(rows, dec):
    """Daniel's swing method: prior W/M/Y OHLC as support and resistance, Force Index as confirmation and add trigger."""
    b = [rows[d] for d in sorted(rows) if rows[d]["q"] == 0 and rows[d]["final"]][-600:]
    if len(b) < 120 or not sum(x["volume"] for x in b[-63:]):
        return []
    n = len(b) - 1
    o = [x["open"] for x in b]; h = [x["high"] for x in b]; l = [x["low"] for x in b]; c = [x["close"] for x in b]
    tr = [h[0] - l[0]] + [max(h[i], c[i - 1]) - min(l[i], c[i - 1]) for i in range(1, len(b))]
    atr = _sma(tr, 14)[n]
    fi = fi_series(b)
    if not atr or fi[n] is None or fi[n - 5] is None:
        return []
    lv = key_levels(b, n)
    r = lambda x: round(x, dec + 1)
    fi_up = fi[n] > 0 and (fi[n] >= fi[n - 3] or any(fi[k - 1] is not None and fi[k - 1] <= 0 < fi[k] for k in range(n - 4, n + 1)))
    fi_dn = fi[n] < 0 and (fi[n] <= fi[n - 3] or any(fi[k - 1] is not None and fi[k - 1] >= 0 > fi[k] for k in range(n - 4, n + 1)))
    fi_cross = lambda d: any(fi[k - 1] is not None and (fi[k - 1] <= 0 < fi[k] if d == 1 else fi[k - 1] >= 0 > fi[k]) for k in range(n - 4, n + 1))
    best = {}
    for L in lv:
        p = L["p"]
        for d in (1, -1):
            if (d == 1 and not fi_up) or (d == -1 and not fi_dn):
                continue
            above = lambda x: (x - p) * d  # positive = on the trade side of the level
            kind = None
            # break and hold: crossed the level in the last 3 sessions and every close since stayed on the trade side
            for k in range(n - 2, n + 1):
                if above(c[k - 1]) < 0 <= above(c[k]) and all(above(c[j]) > -0.1 * atr for j in range(k, n + 1)):
                    kind = "Break & hold" if d == 1 else "Break & fail"
            # bounce / rejection: tested the level in the last 3 sessions and closed back on the trade side
            if not kind:
                ext = l if d == 1 else h
                if any(-0.75 * atr <= above(ext[k]) <= 0.25 * atr for k in range(n - 2, n + 1)) and above(c[n]) > 0.15 * atr                         and all(above(c[k]) > -0.25 * atr for k in range(n - 2, n + 1)):
                    kind = "Bounce" if d == 1 else "Rejection"
            if not kind:
                continue
            cluster = [x for x in lv if x is not L and abs(x["p"] - p) <= 0.5 * atr]
            weight = LV_W[L["tf"]] + sum(LV_W[x["tf"]] for x in cluster)
            score = weight + (2 if fi_cross(d) else 0) + min(3, abs(fi[n]) / 5)
            if d not in best or score > best[d][0]:
                best[d] = (score, L, kind, cluster)
    ideas = []
    for d, (score, L, kind, cluster) in best.items():
        p = L["p"]
        if kind in ("Break & hold", "Break & fail"):
            entry = p + 0.1 * atr * d if abs(c[n] - p) > 0.35 * atr else c[n]
            stop = p - 1.0 * atr * d
            entry_note = f"limit on a retest of {L['name'].lower()}" if abs(c[n] - p) > 0.35 * atr else "at market"
        else:
            entry = (h[n] if d == 1 else l[n]) + 0.05 * atr * d
            swing = min(l[n - 2:n + 1]) if d == 1 else max(h[n - 2:n + 1])
            stop = swing - 0.25 * atr * d
            entry_note = "stop order beyond the signal bar"
        risk = abs(entry - stop)
        if risk < 0.75 * atr:
            stop, risk = entry - 0.75 * atr * d, 0.75 * atr
        if risk > 3.5 * atr:
            stop, risk = entry - 3.5 * atr * d, 3.5 * atr
        beyond = sorted([x for x in lv if (x["p"] - entry) * d >= 1.0 * risk], key=lambda x: (x["p"] - entry) * d)
        if beyond and abs(beyond[0]["p"] - entry) <= 3 * risk:
            target, tname = beyond[0]["p"], beyond[0]["name"]
        elif beyond:
            target, tname = entry + 3 * risk * d, f"3R (next level, {beyond[0]['name'].lower()}, is {abs(beyond[0]['p'] - entry) / risk:.1f}R away)"
        else:
            target, tname = entry + 2 * risk * d, "2R (no level beyond)"
        rr = abs(target - entry) / risk
        if rr < 1.2:
            continue
        adds = [{"p": r(p + 0.1 * atr * d), "text": f"Add on a retest of {L['name'].lower()} that holds while Force Index stays {'above' if d == 1 else 'below'} zero"},
                {"p": None, "text": f"Add when Force Index pulls back toward zero and turns {'up' if d == 1 else 'down'} again with price still {'above' if d == 1 else 'below'} {r(p)}"}]
        if beyond:
            adds.append({"p": r(beyond[0]["p"]), "text": f"Add on a close through {beyond[0]['name'].lower()} with Force Index {'rising' if d == 1 else 'falling'}; trail the stop to {L['name'].lower()}"})
        ideas.append({"dir": "long" if d == 1 else "short", "setups": [f"{kind} · {L['name']}"], "kind": kind,
                      "level": {"name": L["name"], "p": r(p), "tf": L["tf"]}, "cluster": [x["name"] for x in cluster],
                      "fi": round(fi[n], 2), "fi_cross": fi_cross(d), "date": b[n]["date"], "close": r(c[n]),
                      "entry": r(entry), "entry_note": entry_note, "stop": r(stop), "target": r(target), "target_name": tname,
                      "rr": round(rr, 2), "atr": r(atr), "risk_pct": round(risk / entry * 100, 2),
                      "adds": adds, "levels": [{"name": x["name"], "p": r(x["p"]), "tf": x["tf"], "since": x["since"]} for x in lv],
                      "confluence": ([f"levels within ½ ATR: {', '.join(x['name'] for x in cluster)}"] if cluster else []) +
                                    ([f"Force Index crossed zero in the last 5 sessions"] if fi_cross(d) else []),
                      "score": round(score, 2)})
    return ideas


def write_setups(out, man):
    items = []
    for m in man:
        if m.get("rate") or not m.get("rows"):
            continue
        rows = read_csv(os.path.join(out, "data", "bars", f"{m['key']}.csv"))
        for it in swing_setups(rows, m["decimals"]):
            items.append({"key": m["key"], "name": m["name"], "ticker": m.get("ticker"), "group": m["group"], **it})
    items.sort(key=lambda x: (-x["score"], -x["rr"]))
    asof = max((x["date"] for x in items), default=None)
    json.dump({"asof": asof, "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "rules": "Levels: prior week, month and year open/high/low/close and the current week, month and year opens. Long: a close through a level held for up to 3 sessions (break & hold) or a test of a level that closes back above it (bounce), with Force Index above zero and building. Shorts mirror it. Entry: retest limit or at market after a break, stop order beyond the signal bar after a bounce; stop 1 ATR through the level (break) or 0.25 ATR beyond the 3-bar swing (bounce), 0.75 to 3.5 ATR; target the next level at least 1R away, else 2R. Adds: a held retest, a Force Index pullback to zero that turns, a close through the next level. Requires volume.",
               "items": items}, open(os.path.join(out, "data", "setups.json"), "w"), indent=1)
    return len(items)


def cmd_setups(a):
    man = json.load(open(os.path.join(a.out, "data", "manifest.json")))["series"]
    print(write_setups(a.out, man), "ideas")


INTRADAY = {"60m": "730d", "30m": "60d"}


def fetch_intraday(sym, iv, rng):
    q = urllib.request.quote(sym, safe="")
    res = json.loads(get(f"https://query1.finance.yahoo.com/v8/finance/chart/{q}?range={rng}&interval={iv}"))["chart"]["result"][0]
    ts, qd = res.get("timestamp") or [], res["indicators"]["quote"][0]
    vol = qd.get("volume") or [0] * len(ts)
    out = []
    for i, t in enumerate(ts):
        o, h, l, c = (qd[k][i] for k in ("open", "high", "low", "close"))
        if None in (o, h, l, c) or c <= 0:
            continue
        out.append((t, o, max(h, o, c), min(l, o, c), c, int(vol[i] or 0)))
    return out


def write_intraday(out, targets):
    """Rolling hourly (about 2 years) and 30-minute (about 60 trading days) bars for every Yahoo series."""
    from concurrent.futures import ThreadPoolExecutor
    os.makedirs(os.path.join(out, "data", "intraday"), exist_ok=True)
    jobs = [(k, sym, iv, rng, dec) for k, sym, dec in targets for iv, rng in INTRADAY.items()]
    def one(j):
        k, sym, iv, rng, dec = j
        try:
            rows = fetch_intraday(sym, iv, rng)
        except Exception:
            return k, iv, 0
        if not rows:
            return k, iv, 0
        f = lambda x: f"{x:.{dec + 2}f}".rstrip("0").rstrip(".")
        with open(os.path.join(out, "data", "intraday", f"{k}_{iv}.csv"), "w") as fh:
            fh.write("t,open,high,low,close,volume\n")
            fh.writelines(f"{t},{f(o)},{f(h)},{f(l)},{f(c)},{v}\n" for t, o, h, l, c, v in rows)
        return k, iv, len(rows)
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, jobs))
    info = {}
    for k, iv, n in res:
        info.setdefault(k, {})[iv] = n
    return info


def cmd_intraday(a):
    man = json.load(open(os.path.join(a.out, "data", "manifest.json")))
    targets = [(m["key"], m["symbol"], m["decimals"]) for m in man["series"] if m.get("symbol")]
    info = write_intraday(a.out, targets)
    for m in man["series"]:
        if m["key"] in info:
            m["intraday"] = info[m["key"]]
    json.dump(man, open(os.path.join(a.out, "data", "manifest.json"), "w"), indent=1)
    print(sum(sum(v.values()) for v in info.values()), "intraday rows")


def cmd_live(a):
    """Today's running daily bar (open, high, low, last) for every Yahoo series: the 30-minute market watch.
    Writes {"at", "q": {KEY: [date, open, high, low, last, prev_close, final, market_time]}} for the page's live overlay."""
    from concurrent.futures import ThreadPoolExecutor
    base_t = [] if getattr(a, "only_stocks", False) else [(k, sym) for k, sym, *_ in SERIES if sym] + [(k, code) for k, _, _, (kind, code), _ in RATES if kind == "yahoo"]
    stocks, _ = load_stocks(a.stocks, {sym for _, sym in base_t})
    targets = base_t + [(k, sym) for k, sym, *_ in stocks]
    sig = lambda x: float(f"{x:.6g}")
    def one(t):
        k, sym = t
        try:
            rows, meta = fetch_yahoo(sym, with_meta=True, rng="5d")
            ds = sorted(rows)
            if not ds:
                return k, None
            r, pc = rows[ds[-1]], (rows[ds[-2]]["close"] if len(ds) > 1 else None)
            return k, [r["date"], sig(r["open"]), sig(r["high"]), sig(r["low"]), sig(r["close"]), sig(pc) if pc else None, r["final"], int(meta.get("regularMarketTime") or 0)]
        except Exception:
            return k, None
    with ThreadPoolExecutor(8) as ex:
        res = dict(ex.map(one, targets))
    out = {"at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "q": {k: v for k, v in res.items() if v},
           "missing": [k for k, v in res.items() if not v]}
    json.dump(out, open(a.json, "w"), separators=(",", ":"))
    print(f"{len(out['q'])} quotes, {len(out['missing'])} missing, {os.path.getsize(a.json)} bytes")


def cmd_refi(a):
    """Add Force Index to an existing summary.json from the stored bars (no network)."""
    sp = os.path.join(a.out, "data", "summary.json"); sm = json.load(open(sp))
    for k, v in sm["series"].items():
        if v.get("rate"):
            continue
        fi = force_index(read_csv(os.path.join(a.out, "data", "bars", f"{k}.csv")))
        if fi is not None:
            v["fi"] = fi
    json.dump(sm, open(sp, "w"), indent=1)
    print({k: v.get("fi") for k, v in sm["series"].items() if v.get("ticker")})


def cmd_resample(a):
    rows = read_csv(os.path.join(a.out, "data", "bars", f"{a.key}.csv"))
    for b in resample(rows, a.tf, daily_only=a.tf in "dw")[-a.n:]:
        print(b["date"], b.get("end", ""), b["open"], b["high"], b["low"], b["close"], f"q{b['q']}", "" if b["final"] else "provisional")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sp = p.add_subparsers(dest="cmd", required=True)
    u = sp.add_parser("update"); u.add_argument("--prev"); u.add_argument("--out", default="site"); u.add_argument("--stocks", nargs="+", help="one or more list files (e.g. data/stocks.json data/lists/tradify247.json)")
    u.add_argument("--only-stocks", action="store_true", help="skip the built-in markets and yields: a page for one list")
    u.add_argument("--group-by-type", action="store_true", help="group the list into Crypto, Futures and Stocks")
    g = sp.add_parser("page"); g.add_argument("--out", default="site"); g.add_argument("--template"); g.add_argument("--fonts"); g.add_argument("--title")
    f = sp.add_parser("refi"); f.add_argument("--out", default="site")
    it = sp.add_parser("intraday"); it.add_argument("--out", default="site")
    st = sp.add_parser("setups"); st.add_argument("--out", default="site")
    lv = sp.add_parser("live"); lv.add_argument("--stocks", nargs="+"); lv.add_argument("--json", default="live.json"); lv.add_argument("--only-stocks", action="store_true")
    r = sp.add_parser("resample"); r.add_argument("key"); r.add_argument("tf", choices="dwmq")
    r.add_argument("--out", default="site"); r.add_argument("-n", type=int, default=6)
    a = p.parse_args()
    {"update": cmd_update, "page": cmd_page, "resample": cmd_resample, "refi": cmd_refi, "live": cmd_live, "setups": cmd_setups, "intraday": cmd_intraday}[a.cmd](a)
