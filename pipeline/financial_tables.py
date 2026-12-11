"""Read financial statement tables out of filing HTML (6-K press releases,
prospectuses, 8-K exhibits) without knowing the issuer's layout in advance.

For each table it works out, per column, which period the column covers
(3, 6, 9 or 12 months ending in a calendar quarter) and pulls the rows we need:
revenue, net income, diluted EPS, operating cash flow and capital expenditure.
Every value keeps its provenance (filing, table index, row label, column header).
Nothing here guesses a number: a row or column that cannot be identified is skipped.
"""
from __future__ import annotations

import io
import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
WORD_Q = {"first": 1, "second": 2, "third": 3, "fourth": 4, "1st": 1, "2nd": 2, "3rd": 3, "4th": 4}

ROWS: Dict[str, List[re.Pattern]] = {
    "revenue": [re.compile(p, re.I) for p in [
        r"^total (operating |net )?revenues?$", r"^(net |operating )?revenues?( from contracts with customers)?$",
        r"^total (operating )?revenues?( and other( operating)?( income)?)?\b",
        r"^total (net )?(sales|income from operations|revenue from contracts)",
        r"^(net )?revenues?( from contracts with customers)?$",
        r"^(operating |voyage |total voyage |contract drilling )?revenues?,? net$",
        r"^(net )?sales( revenues?)?$", r"^total (voyage|charter|shipping) revenues?",
        r"^(voyage|time charter|total|vessel|total vessel|charter|contract|service|shipping) revenues?$", r"^revenues?$", r"^sales and other operating revenues?",
    ]],
    "net_income": [re.compile(p, re.I) for p in [
        r"^net (income|profit|earnings|loss|income \(loss\)|\(loss\) income)( for the (period|quarter))?( attributable to (the )?(company|parent|shareholders|stockholders|owners|equity holders|common|[a-z ]+ ltd|[a-z ]+ inc))?$",
        r"^(profit|loss|profit \(loss\)) for the (period|quarter)( attributable to (owners|shareholders|equity holders)( of the (parent|company))?)?$",
        r"^net (income|profit|loss) attributable to",
    ]],
    "eps_diluted": [re.compile(p, re.I) for p in [
        r"diluted (earnings|income|profit|loss|\(loss\)|net income)[^$]*per (share|unit|ads|common share)",
        r"(earnings|income|profit|loss)[^$]*per (share|unit|ads|common share)[^$]*diluted",
        r"^diluted( eps| earnings per share| \(\$?\))?$", r"^diluted earnings \(loss\)",
    ]],
    "eps_basic_or_unlabelled": [re.compile(p, re.I) for p in [
        r"^(basic )?(earnings|income|profit|loss|\(loss\)|net income)[^$]*per (share|unit|ads|common share)( ?-? ?basic( and diluted)?)?$",
        r"^basic and diluted", r"^(basic|eps)$",
    ]],
    "operating_cash_flow": [re.compile(p, re.I) for p in [
        r"^net cash (provided by|from|generated (by|from)|used in|\(used in\) provided by|provided by \(used in\)) operating activities",
        r"^cash (flows? )?(provided by|from|generated (by|from)) operat",
        r"^net cash (flows? )?from operating activities", r"^cash flow from operations$", r"^cash flows? from operating activities$",
        r"^net cash (inflow|outflow|inflow \(outflow\)|\(outflow\) inflow) (from|used in|from \(used in\)) operating activities",
        r"^net operating cash flows?$", r"^net cash flows? (provided by|from|used in) operating activities",
    ]],
    "capex": [re.compile(p, re.I) for p in [
        r"^(purchases?|acquisitions?|additions?|investments?|payments?)( for| of| to| in) (vessels|newbuildings?|property|plant|ppe|fixed assets|drilling rigs|rigs|oil and gas properties|equipment|capital assets)",
        r"^capital expenditures?( \(.*\))?$", r"^(additions to|investments? in) (property|vessels|fixed)",
        r"^(organic )?capex$", r"^purchase of (property|vessels)",
        r"^intangible assets and property, plant and equipment additions",
        r"^expenditures? for (vessels|property|equipment)",
    ]],
}


def _num(cell: Any) -> Optional[float]:
    if cell is None or (isinstance(cell, float) and pd.isna(cell)):
        return None
    s = str(cell).strip().replace("−", "-").replace("–", "-").replace("—", "-")
    if s in ("", "-", "—", "–", "nm", "n/a", "N/A", "NM"):
        return None
    if re.search(r"[A-Za-z]", s.replace("$", "")):
        return None  # dates, labels and notes are not values
    neg = s.startswith("(") or s.startswith("-")  # "(13,556" with ")" in the next cell is still negative
    s2 = re.sub(r"[^\d.]", "", s)
    if not s2 or s2.count(".") > 1 or "%" in s:
        return None
    try:
        v = float(s2)
    except ValueError:
        return None
    return -v if neg else v


def _qkey(year: int, month: int) -> Optional[str]:
    if month not in (3, 6, 9, 12):
        return None
    return f"{year}Q{month // 3}"


def parse_period(header: str, table_context: str = "") -> Optional[Tuple[int, str]]:
    """Return (months_covered, end_qkey) for a column header, or None."""
    h = re.sub(r"\s+", " ", header).strip().lower()
    ctx = (table_context or "").lower()
    if not h:
        return None
    months = None
    if re.search(r"\b(six|6) months|\bh1\b|first half|1h\b|half[- ]year", h): months = 6
    elif re.search(r"\b(nine|9) months|9m\b", h): months = 9
    elif re.search(r"\b(twelve|12) months|year ended|full[- ]year|\bfy\b|years? ended", h): months = 12
    elif re.search(r"\b(three|3) months|quarter", h): months = 3
    # month ranges: "2019 Jan-Mar", "Jan-Dec 2018", "Apr - Jun 2020"
    m = re.search(r"\b(20\d{2})\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*[-\u2013to ]+\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", h) \
        or re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*[-\u2013to ]+\s*(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s*(20\d{2})\b", h)
    if m:
        g = m.groups()
        y, a, b = (int(g[0]), g[1], g[2]) if g[0].isdigit() else (int(g[2]), g[0], g[1])
        span = (MONTHS[b] - MONTHS[a]) % 12 + 1
        q = _qkey(y, MONTHS[b])
        return (span, q) if q and span in (3, 6, 9, 12) else None
    # explicit quarter labels
    m = re.search(r"\bq([1-4])\s*[-'’]?\s*(20\d{2}|\d{2})\b", h) or re.search(r"\b([1-4])q\s*[-'’]?\s*(20\d{2}|\d{2})\b", h)
    if m:
        y = int(m.group(2)); y = y + 2000 if y < 100 else y
        return (3, f"{y}Q{m.group(1)}")
    m = re.search(r"\b(first|second|third|fourth|1st|2nd|3rd|4th) quarter( of)?,? (20\d{2})", h)
    if m:
        return (3, f"{m.group(3)}Q{WORD_Q[m.group(1)]}")
    m = re.search(r"\b(h1|1h|h2|2h)\s*[-'’]?\s*(20\d{2}|\d{2})\b", h)
    if m:
        y = int(m.group(2)); y = y + 2000 if y < 100 else y
        return (6, f"{y}Q2") if m.group(1) in ("h1", "1h") else None
    m = re.search(r"\bfy\s*[-'’]?\s*(20\d{2}|\d{2})\b", h)
    if m:
        y = int(m.group(1)); y = y + 2000 if y < 100 else y
        return (12, f"{y}Q4")
    # month + year (e.g. "September 30, 2026", "30 Sep 2026", "Sep-26")
    m = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*(\d{1,2},?\s*)?(20\d{2})\b", h) \
        or re.search(r"\b\d{1,2}\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s*()(20\d{2})\b", h)
    if m:
        q = _qkey(int(m.group(3)), MONTHS[m.group(1)])
        if not q:
            return None
        if months is None:
            if re.search(r"\b(six|nine|twelve) months|year ended", ctx) and not re.search(r"three months|quarter", ctx):
                return None  # ambiguous column in a YTD-only table
            if re.search(r"three months|quarter", ctx):
                months = 3
        return (months, q) if months else None
    m = re.search(r"^(20\d{2})$", h)
    if m and re.search(r"year ended|years ended|fiscal year", ctx):
        return (12, f"{m.group(1)}Q4")
    return None


def detect_scale(text: str) -> Tuple[float, str]:
    t = text.lower()
    cur = r"(cop|ars|cad|c\$|eur|€|nok|rmb|cny|brl|r\$|usd|us\$|\$|ps\.?|pesos?|dollars?)"
    m = re.search(cur + r"\s?\$?\s?(billion|bn|million|mm|mn|thousand)s?\b", t) or re.search(r"\b(billion|million|thousand)s? of " + cur, t) \
        or re.search(r"\((billions?|millions?|thousands?)\)", t) \
        or re.search(r"\b(billions?|millions?|thousands?)\s*\(\s*" + cur, t) \
        or re.search(r"\b(billions?|millions?|thousands?) of (colombian |argentine |canadian |u\.?s\.? |norwegian )?(pesos|dollars|kroner|reais)", t)
    if m:
        w = next(g for g in m.groups() if g and re.match(r"(billion|bn|million|mm|mn|thousand)", g))
        if w.startswith(("billion", "bn")): return 1e9, "billions"
        if w.startswith(("million", "mm", "mn")): return 1e6, "millions"
        return 1e3, "thousands"
    if re.search(r"in (u\.?s\.? ?)?\$? ?billions?|\(\$? ?billions?\)|\$ ?bn\b|billions of", t): return 1e9, "billions"
    if re.search(r"in (u\.?s\.? ?)?\$? ?millions?|\(\$? ?millions?\)|\$ ?m(m|n)?\b|millions of|in million", t): return 1e6, "millions"
    if re.search(r"in (u\.?s\.? ?)?\$? ?thousands?|\(\$? ?thousands?\)|\$ ?000|\(000'?s\)|thousands of|in thousand|\$'000", t): return 1e3, "thousands"
    return 1.0, "units"


def detect_currency(text: str) -> str:
    t = text[:20000]
    for cur, pat in [("COP", r"\bCOP\b|colombian pesos?|\bCOP\$"), ("ARS", r"\bARS\b|argentine pesos?|\bPs\.\s?\d"),
                     ("CAD", r"\bCAD\b|canadian dollars?|\bC\$"), ("EUR", r"\bEUR\b|€|euros?\b"),
                     ("NOK", r"\bNOK\b"), ("CNY", r"\bRMB\b|renminbi|\bCNY\b"), ("BRL", r"\bBRL\b|\bR\$")]:
        if re.search(pat, t, re.I):
            return cur
    return "USD"


def classify_row(label: str) -> Optional[str]:
    lab = re.sub(r"\s+", " ", re.sub(r"[\(\)]?\s*(note|notes)\s*\d+.*$", "", str(label))).strip(" :.*").strip()
    lab = re.sub(r"\s*\(\d\)$", "", lab)
    if not lab or len(lab) > 160:
        return None
    if re.search(r"\badjusted\b|non[- ]gaap|non[- ]ifrs|pro forma|\bexcluding\b|before (special|non-recurring)", lab, re.I):
        return None  # reported (GAAP/IFRS) figures only
    for k, pats in ROWS.items():
        for i, p in enumerate(pats):
            if p.search(lab):
                return (k, i)
    return None


def read_tables(html: str) -> List[pd.DataFrame]:
    try:
        return pd.read_html(io.StringIO(html), flavor="lxml", keep_default_na=False)
    except Exception:
        return []


def extract(html: str, source: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Return (facts, meta). Each fact: {field, months, qkey, value, unit_scale, label, header, table, source}."""
    from sec_common import html_text
    text = html_text(html)
    doc_scale, doc_scale_name = detect_scale(text[:6000])
    currency = detect_currency(text)
    facts: List[Dict[str, Any]] = []
    for ti, df in enumerate(read_tables(html)):
        if df.shape[0] < 3 or df.shape[1] < 2:
            continue
        df = df.astype(str)
        texty = [sum(bool(re.search(r"[A-Za-z]{3}", x)) and _num(x) is None and not parse_period(x, "") for x in df.iloc[:, c]) for c in range(df.shape[1])]
        lc = max(range(df.shape[1]), key=lambda c: (texty[c], -c))  # the row-label column
        if lc != 0:
            cols = [lc] + [c for c in range(df.shape[1]) if c != lc]
            df = df.iloc[:, cols]
            df.columns = range(df.shape[1])
        # find header rows: rows above the first row that has 2+ numbers outside column 0
        first_num = None
        for i in range(min(len(df), 12)):
            nums = sum(_num(x) is not None and not re.fullmatch(r"\s*(19|20)\d{2}\s*", str(x)) for x in df.iloc[i, 1:])  # a row of years is a header
            if nums >= 2 and classify_row(df.iloc[i, 0]) is None and not re.search(r"(20\d{2}|\d{2})", df.iloc[i, 0]):
                first_num = i
                break
            if nums >= 2 and classify_row(df.iloc[i, 0]):
                first_num = i
                break
        if first_num is None:
            first_num = 0
        hdr_rows = [list(map(str, df.columns))] + [list(df.iloc[i]) for i in range(first_num)]
        ctx = " ".join(" ".join(map(str, r)) for r in hdr_rows)
        tbl_text = ctx + " " + " ".join(df.iloc[:, 0].tolist()[:60])
        scale, scale_name = detect_scale(tbl_text)
        if scale == 1.0:
            scale, scale_name = doc_scale, doc_scale_name
        # carry multi-row headers left-to-right (merged cells)
        col_hdr = []
        for c in range(df.shape[1]):
            parts = []
            for r in hdr_rows:
                v = str(r[c]) if c < len(r) else ""
                if v and v.lower() != "nan" and not v.startswith("Unnamed") and not re.fullmatch(r"\d+", v):
                    parts.append(v)
                elif v and re.fullmatch(r"20\d{2}", v):
                    parts.append(v)
            col_hdr.append(" ".join(dict.fromkeys(parts)))
        periods = {}
        for c in range(1, df.shape[1]):
            p = parse_period(col_hdr[c], ctx)
            if p:
                periods[c] = p
        if not periods:
            continue
        label_cols = [c for c in range(df.shape[1]) if c not in periods]

        def label_of(i: int) -> str:
            for c in label_cols:  # first text cell outside the value columns (handles indented / merged labels)
                v = str(df.iloc[i, c])
                if re.search(r"[A-Za-z]{3}", v) and _num(v) is None:
                    return v
            return ""

        best_rank: Dict[str, int] = {}
        for i in range(first_num, len(df)):
            cr = classify_row(label_of(i))
            if cr:
                best_rank[cr[0]] = min(best_rank.get(cr[0], 99), cr[1])
        for i in range(first_num, len(df)):
            cr = classify_row(label_of(i))
            if not cr or cr[1] != best_rank.get(cr[0]):
                continue  # keep only the best-matching row per field in each table
            field = cr[0]
            seen_q = set()
            for c, (months, qk) in periods.items():
                v = _num(df.iloc[i, c])
                if v is None or (months, qk) in seen_q:
                    continue
                seen_q.add((months, qk))  # duplicated merged-cell columns repeat the same value
                is_eps = field.startswith("eps")
                if is_eps and (abs(v) > 500 or re.search(r"denominator|weighted|shares outstanding|number of", label_of(i), re.I)):
                    continue  # a share count, not earnings per share
                facts.append({
                    "field": field, "months": months, "qkey": qk,
                    "value": v if is_eps else v * scale, "scale": "per share" if is_eps else scale_name,
                    "label": label_of(i)[:120], "header": col_hdr[c][:120], "table": ti, "source": source,
                })
    return facts, {"currency": currency, "scale": doc_scale_name}
