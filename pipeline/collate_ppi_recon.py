#!/usr/bin/env python3
"""Autonomously collate nominal & PPI/CPI-deflatable quarterly EPS/Revenue/OCF/FCF
for all database stocks in data/stocks.json from acquired quarterly filings and
matched BLS/FRED deflator series."""
from __future__ import annotations

import json
import os
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def _num(v: Any) -> Optional[float]:
    try:
        if v is None or isinstance(v, bool):
            return None
        f = float(v)
        return f if (f == f and abs(f) != float("inf")) else None
    except (TypeError, ValueError):
        return None


def _ym_to_qkey(ym: str) -> Optional[str]:
    if not ym or len(ym) < 7 or ym[4] != "-":
        return None
    try:
        y = int(ym[:4])
        m = int(ym[5:7])
        if 1 <= m <= 12:
            return f"{y}Q{(m - 1) // 3 + 1}"
    except ValueError:
        return None
    return None


def _quarterly_means(monthly: Dict[str, Any]) -> Dict[str, float]:
    buckets: Dict[str, List[float]] = defaultdict(list)
    for ym, val in (monthly or {}).items():
        qk = _ym_to_qkey(str(ym))
        f = _num(val)
        if qk and f is not None and f > 0:
            buckets[qk].append(f)
    return {qk: round(sum(vals) / len(vals), 4) for qk, vals in buckets.items() if vals}


def _load_json(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _classify_chain(ppi_sid: str, subsector: str) -> tuple[int, str]:
    s = (ppi_sid or "").upper()
    sub = (subsector or "").lower()
    if "213111" in s or "213112" in s or "services" in sub or "drilling" in sub:
        return 1, "1. Oilfield & Drilling Services"
    if "integrated" in sub or "INTEGRATED" in s:
        return 2, "2. Upstream & Integrated O&G"
    if "211" in s or "WPU0561" in s or "GAS_NGL" in s or "e&p" in sub:
        return 2, "2. Upstream & Integrated O&G"
    if "486" in s or "483" in s or "221210" in s or "PIPE" in s or "CPK" in s or "WMB" in s or "midstream" in sub or "lng" in sub:
        return 3, "3. Midstream, LNG & Marine"
    if "324110" in s or "refining" in sub:
        return 4, "4. Refining & Marketing"
    return 5, "5. Power, Coal & Adjacent"


def collate_ppi_reconciliation(root: Path) -> Dict[str, Any]:
    stocks_doc = _load_json(root / "data" / "stocks.json") or {}
    stock_rows = stocks_doc.get("stocks") or []

    macro_doc = _load_json(root / "data" / "fincept" / "macro_deflators.json") or {}
    macro_series = macro_doc.get("series") or {}
    cpi_entry = macro_series.get("CPIAUCSL") or {}
    cpi_q = _quarterly_means(cpi_entry.get("monthly") or {})

    q_cache: Dict[str, Dict[str, float]] = {}

    def get_q_index(series_id: str, inline_monthly: Optional[Dict[str, Any]] = None) -> Dict[str, float]:
        if inline_monthly:
            return _quarterly_means(inline_monthly)
        if series_id not in q_cache:
            entry = macro_series.get(series_id) or {}
            q_cache[series_id] = _quarterly_means(entry.get("monthly") or {})
        return q_cache[series_id]

    records: Dict[str, Any] = {}
    missing_quarterly: List[str] = []

    for st in stock_rows:
        tk = str(st.get("ticker") or "").strip().upper()
        if not tk:
            continue
        safe = tk.replace(":", "_")
        q_doc = _load_json(root / "data" / "briefs" / "quarterly" / f"{safe}.json")
        if not q_doc or not q_doc.get("quarterly"):
            missing_quarterly.append(tk)
            continue

        defl_doc = _load_json(root / "data" / "briefs" / "deflators" / f"{safe}.json") or {}
        brief_doc = _load_json(root / "data" / "briefs" / "data" / f"{safe}.json") or {}
        sub = ((brief_doc.get("fincept") or {}).get("subsector")) or {}

        ppi_sid = defl_doc.get("series_id") or sub.get("ppi_series") or "CPIAUCSL"
        macro_meta = macro_series.get(ppi_sid) or {}
        ppi_name = sub.get("ppi_name") or macro_meta.get("title") or ppi_sid
        ppi_q = get_q_index(ppi_sid, defl_doc.get("monthly"))

        quarters_out = []
        for row in q_doc.get("quarterly") or []:
            qk = row.get("qkey")
            if not qk:
                continue
            rev = _num(row.get("revenue"))
            eps = _num(row.get("eps_diluted"))
            ocf = _num(row.get("operating_cash_flow"))
            fcf = _num(row.get("fcf"))
            if rev is None and eps is None and ocf is None and fcf is None:
                continue
            quarters_out.append(
                {
                    "qkey": qk,
                    "end": row.get("end") or "",
                    "rev_nom": round(rev / 1e6, 2) if rev is not None else None,  # $mm
                    "eps_nom": round(eps, 4) if eps is not None else None,
                    "ocf_nom": round(ocf / 1e6, 2) if ocf is not None else None,  # $mm
                    "fcf_nom": round(fcf / 1e6, 2) if fcf is not None else None,  # $mm
                    "ppi_idx": ppi_q.get(qk),
                    "cpi_idx": cpi_q.get(qk),
                    "source": row.get("rev_source") or row.get("source") or "",
                }
            )

        if not quarters_out:
            missing_quarterly.append(tk)
            continue

        quarters_out.sort(key=lambda r: r["qkey"])
        tier_num, tier_label = _classify_chain(ppi_sid, sub.get("label") or "")

        # Pre-aggregate annual nominal totals & mean deflator indexes per year
        ann_buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for q in quarters_out:
            ann_buckets[q["qkey"][:4]].append(q)
        annual_out = []
        for yr in sorted(ann_buckets.keys()):
            qs_y = ann_buckets[yr]
            revs = [q["rev_nom"] for q in qs_y if q["rev_nom"] is not None]
            epss = [q["eps_nom"] for q in qs_y if q["eps_nom"] is not None]
            ocfs = [q["ocf_nom"] for q in qs_y if q["ocf_nom"] is not None]
            fcfs = [q["fcf_nom"] for q in qs_y if q["fcf_nom"] is not None]
            ppis = [q["ppi_idx"] for q in qs_y if q["ppi_idx"] is not None]
            cpis = [q["cpi_idx"] for q in qs_y if q["cpi_idx"] is not None]
            annual_out.append({
                "year": yr,
                "q_count": len(qs_y),
                "rev_nom": round(sum(revs), 2) if revs else None,
                "eps_nom": round(sum(epss), 4) if epss else None,
                "ocf_nom": round(sum(ocfs), 2) if ocfs else None,
                "fcf_nom": round(sum(fcfs), 2) if fcfs else None,
                "ppi_idx": round(sum(ppis) / len(ppis), 4) if ppis else None,
                "cpi_idx": round(sum(cpis) / len(cpis), 4) if cpis else None,
            })

        records[tk] = {
            "ticker": tk,
            "company_name": q_doc.get("company_name") or st.get("name") or tk,
            "group": st.get("group") or "Coverage",
            "subsector": sub.get("label") or "",
            "chain_tier": tier_num,
            "chain_stage": tier_label,
            "ppi_series": ppi_sid,
            "ppi_name": ppi_name,
            "deflator_why": defl_doc.get("why") or "",
            "start_q": quarters_out[0]["qkey"],
            "end_q": quarters_out[-1]["qkey"],
            "quarters": quarters_out,
            "annual": annual_out,
        }

    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "units": {"revenue": "$mm", "ocf": "$mm", "fcf": "$mm", "eps": "$/sh"},
        "cpi_series": "CPIAUCSL",
        "cpi_title": cpi_entry.get("title") or "CPI-U All Urban Consumers",
        "tickers": sorted(records.keys()),
        "missing_quarterly": sorted(missing_quarterly),
        "records": records,
    }


def write_ppi_reconciliation(root: Path) -> Path:
    out_path = root / "data" / "briefs" / "ppi_reconciliation.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = collate_ppi_reconciliation(root)
    out_path.write_text(json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")
    return out_path


if __name__ == "__main__":
    repo = Path(__file__).resolve().parent.parent
    p = write_ppi_reconciliation(repo)
    doc = json.loads(p.read_text(encoding="utf-8"))
    print(f"Wrote {p} ({len(doc['tickers'])} tickers collated, {len(doc['missing_quarterly'])} missing quarterly)")
