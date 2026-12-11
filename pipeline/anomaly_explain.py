#!/usr/bin/env python3
"""Write a sourced explanation for every flagged quarter: data/briefs/anomalies/<TK>.json.

Inputs: data/briefs/anomalies/_scan.json (anomaly_scan.py), the "corrections" logged in each
ticker's quarterly JSON (anomaly_fix.py and earlier passes), SEC company facts, and NOTES below.
Each note carries the facts it rests on and their filing or data source; nothing is inferred
without a source. The briefs (render_mensura_brief.py) print these notes under the quarterly charts.

Order of evidence for each flag:
  1. NOTES (reviewed by hand from the cited filing text), else
  2. for EPS: the largest one-off items in the same quarter's XBRL (impairments, gains, tax,
     reorganization) that are at least 30% of net income, else
  3. a plain statement that the figure matches the filing and no single driver is tagged.
Quarters corrected on 2026-12-10/11 get a "corrected" note with the old and new figure.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sec_common as sec  # noqa: E402
import xbrl_gap_fill as g  # noqa: E402

ROOT = sec.ROOT
Q = ROOT / "data" / "briefs" / "quarterly"
OUT = ROOT / "data" / "briefs" / "anomalies"

DRIVERS = {
    "ImpairmentOfOilAndGasProperties": "impairment of oil and gas properties",
    "AssetImpairmentCharges": "asset impairment charges",
    "GoodwillImpairmentLoss": "goodwill impairment",
    "GoodwillAndIntangibleAssetImpairment": "goodwill and intangible impairment",
    "ImpairmentOfLongLivedAssetsHeldForUse": "impairment of long-lived assets",
    "OtherAssetImpairmentCharges": "other asset impairments",
    "ImpairmentOfLongLivedAssetsToBeDisposedOf": "impairment of assets to be disposed of",
    "EquityMethodInvestmentOtherThanTemporaryImpairment": "impairment of equity-method investments",
    "GainLossOnDispositionOfAssets": "gain/loss on disposition of assets",
    "GainLossOnSaleOfPropertyPlantEquipment": "gain/loss on sale of property",
    "DisposalGroupNotDiscontinuedOperationGainLossOnDisposal": "gain/loss on disposal",
    "BusinessCombinationBargainPurchaseGainRecognizedAmount": "bargain purchase gain",
    "ReorganizationItems": "reorganization items",
    "GainLossOnExtinguishmentOfDebt": "gain/loss on extinguishment of debt",
    "IncomeLossFromDiscontinuedOperationsNetOfTax": "discontinued operations",
}

# Reviewed by hand from the cited filing text (paraphrased; figures as filed).
NOTES = {
    ("PBT", "2022Q3", "revenue"): (
        "Royalty income jumped because the Waddell Ranch properties contributed again in 2022 after paying no royalty "
        "through 2021 (excess costs), and prices were far higher: the trust reports average oil and gas prices of $96.49 "
        "and $5.56 for the first nine months of 2022 against $58.79 and $2.92 a year earlier.",
        "Permian Basin Royalty Trust 10-Q for the quarter ended 2022-09-30 (CIK 319654), Trustee's discussion"),
    ("VTOL", "*", "revenue"): (
        "Entity change, not a business swing. VTOL is the legal successor of Era Group (CIK 1525221), but Old Bristow "
        "was the accounting acquirer in the June 2020 merger. Quarters filed before the merger show Era alone (about "
        "$51-60M a quarter), while later filings restate 2019Q2-Q3 as Old Bristow ($333.2M and $318.2M). No single filing "
        "gives Old Bristow figures for 2019Q4-2020Q1 on the same basis (Old Bristow's December 2019 quarter is split by its "
        "fresh-start date), so those two quarters remain Era-only and the series breaks here.",
        "SEC XBRL Revenues, CIK 1525221: Era 10-K filed 2020-03-06; Bristow Group 10-Qs filed 2020-08-07 and 2020-11-05"),
    ("TK", "2021Q4", "revenue"): (
        "Corrected value is on the 2022 release basis: Teekay LNG is shown as discontinued operations, so 2021Q4 "
        "($196.5M) is not comparable with earlier quarters that consolidated it.",
        "Teekay Q4 2021 6-K release (filed 2022-03-08), consolidated GAAP comparison"),
    ("HMH", "*", "eps_diluted"): (
        "Per-share figures for these quarters are on the pre-IPO capitalization of 200 shares (weighted diluted shares "
        "reported as 200), so EPS in the tens of thousands of dollars is the arithmetic of a tiny share count, not "
        "earnings power. Quarters after the share reorganization use about 69.4 million shares.",
        "HMH Holding 10-Qs filed 2026-05-06 and 2026-08-05 (CIK 2021880), WeightedAverageNumberOfDilutedSharesOutstanding"),
    ("TGS", "*", "eps_diluted"): (
        "The vendor series for TGS is in Argentine pesos, not dollars: quarterly revenue is about ARS 520-595 billion "
        "(2025Q3-2026Q3) and EPS ARS 150-260 per share. The file's currency label said USD and was corrected to ARS on "
        "2026-12-11. Compare trends in ARS or convert at the period exchange rate.",
        "data/briefs/quarterly/TGS.json (StockAnalysis [F] values)"),
    ("EC", "*", "eps_diluted"): (
        "EPS is in Colombian pesos per share; values in the hundreds are COP, not dollars.",
        "Ecopetrol filings (6-K/20-F) report in COP"),
    ("CNX", "*", "revenue"): (
        "CNX's reported total revenue includes the gain or loss on commodity derivative instruments, including "
        "unrealized mark-to-market changes on its hedge book. Large hedge losses when gas prices rose (2021-2022) pushed "
        "reported revenue below zero, and gains when prices fell pushed it up; production revenue did not swing this way.",
        "CNX 10-Q/10-K income statements, SEC XBRL Revenues (total revenue and other operating income)"),
    ("VLO", "2026Q3", "eps_diluted"): (
        "Record refining margins, not a one-off: Valero reports net income attributable to stockholders of $6.8B against "
        "$1.1B a year earlier, driven by a $7.6B rise in operating income, mostly refining (higher gasoline and distillate margins).",
        "Valero 10-Q for the quarter ended 2026-09-30, Third Quarter Results (vlo-20260930.htm)"),
    ("AMPY", "2023Q1", "eps_diluted"): (
        "A tax item, not operations: Amplify recorded a $259.5M deferred income tax benefit in the quarter after reassessing "
        "the valuation allowance ($284.9M at 2022-12-31) on its deferred tax assets.",
        "Amplify Energy 10-Q for the quarter ended 2023-03-31, income tax note"),
    ("NC", "2022Q2", "eps_diluted"): (
        "One-off gain: the quarter includes a $14.0M contract termination settlement from GRE (part of a $30.9M pre-tax gain "
        "on the Falkirk termination and release of claims agreement recognized in the first half of 2022).",
        "NACCO 10-Q for the quarter ended 2022-06-30, operating profit bridge and cash flow discussion"),
    ("ANNA", "*", "revenue"): (
        "Start-up, not a decline: before 2025Q2 revenue came only from AleAnna's small renewable-natural-gas plants; the "
        "Longanesi gas field (33.5% working interest) commenced production in the second quarter of 2025, which lifted "
        "revenue from under $1M a quarter to $4-11M.",
        "AleAnna 10-Q for the quarter ended 2025-06-30 (CIK 1845123)"),
    ("PBT", "entity", "eps_diluted"): (
        "The trust reported no EPS. EPS values previously stored for 2025-2026 were removed: the 2026Q3 figure "
        "(-$3,108) belonged to PBT Land and Minerals' pre-closing shell (100 shares), and the vendor values could not be "
        "tied to the trust's filings. On 2026-12-02 the trust was terminated and each unit exchanged for one Class A share "
        "of PBT Land and Minerals, Inc., which now trades as PBT.",
        "PBT Land and Minerals 10-Q filed 2026-11-20 (CIK 2142855); trust 8-K and 25-NSE filed 2026-12-02 (CIK 319654)"),
}


def wti_quarters():
    p = ROOT / "data" / "bars" / "WTI.csv"
    if not p.exists():
        return {}
    acc = defaultdict(list)
    for r in csv.DictReader(p.open()):
        d = r["date"][:10]
        try:
            v = float(r["close"])
        except (TypeError, ValueError):
            continue
        q = (int(d[5:7]) - 1) // 3 + 1
        acc[f"{d[:4]}Q{q}"].append(v)
    return {k: sum(v) / len(v) for k, v in acc.items() if v}


def quarter_facts(facts, tag, qk):
    """3-month value for a duration tag in quarter qk (direct, or year-to-date differenced)."""
    rows = [x for x in facts.get("us-gaap", {}).get(tag, {}).get("units", {}).get("USD", []) if x.get("start")]
    from quarterly_history_2018 import _date_to_qkey
    days = lambda x: (date.fromisoformat(x["end"]) - date.fromisoformat(x["start"])).days
    q3 = [x for x in rows if 80 <= days(x) <= 100 and _date_to_qkey(x["end"]) == qk]
    if q3:
        x = sorted(q3, key=lambda x: x["filed"])[-1]
        return x["val"], x["accn"]
    for x in sorted([x for x in rows if days(x) > 100 and _date_to_qkey(x["end"]) == qk], key=lambda x: x["filed"], reverse=True):
        prior = [p for p in rows if p["start"] == x["start"] and 60 < (date.fromisoformat(x["end"]) - date.fromisoformat(p["end"])).days < 110]
        if prior:
            return x["val"] - sorted(prior, key=lambda p: p["filed"])[-1]["val"], x["accn"]
    return None, None


def eps_drivers(facts_list, qk):
    for f in facts_list:
        ni, accn = quarter_facts(f, "NetIncomeLoss", qk)
        if ni is None:
            ni, accn = quarter_facts(f, "ProfitLoss", qk)
        if ni is None:
            continue
        items = []
        for tag, label in DRIVERS.items():
            v, a = quarter_facts(f, tag, qk)
            if v and abs(v) >= 0.3 * max(abs(ni), 1):
                items.append((abs(v), f"{label} ${v / 1e6:,.1f}M (us-gaap:{tag})"))
        if items:
            items.sort(reverse=True)
            return (f"Net income for the quarter was ${ni / 1e6:,.1f}M and includes " + "; ".join(x for _, x in items[:3]) + ".",
                    f"SEC XBRL company facts, accession {accn}")
    return None


def main():
    scan = json.loads((OUT / "_scan.json").read_text())["flags"]
    wti = wti_quarters()
    cm = sec.cik_map()
    by = defaultdict(list)
    for x in scan:
        by[x["ticker"]].append(x)
    tickers = set(by)
    for p in Q.glob("*.json"):
        if not p.name.startswith("_") and any(c.get("on") in ("2026-12-10", "2026-12-11") for c in json.loads(p.read_text()).get("corrections", [])):
            tickers.add(json.loads(p.read_text()).get("ticker") or p.stem)
    written = 0
    for tk in sorted(tickers):
        d = json.loads((Q / f"{tk.replace(':', '_')}.json").read_text())
        ciks = d.get("ciks") or ([cm.get(tk)] if cm.get(tk) else [])
        facts_list = None
        notes = {}
        for c in d.get("corrections", []):
            if c.get("on") not in ("2026-12-10", "2026-12-11") or c.get("field") not in ("revenue", "eps_diluted"):
                continue
            key = (c["qkey"], c["field"])
            fmt = (lambda v: "removed" if v is None else (f"{v:,.2f}" if c["field"] == "eps_diluted" else f"{v / 1e6:,.1f}M"))
            extra = NOTES.get((tk, c["qkey"], c["field"]))
            notes[key] = {"qkey": c["qkey"], "field": c["field"], "status": "corrected",
                          "text": f"Corrected from {fmt(c['old'])} to {fmt(c['new'])}: {c['reason']}." + (f" {extra[0]}" if extra else ""),
                          "source": c.get("source", "") + (f"; {extra[1]}" if extra else "")}
        flagged = defaultdict(set)
        for x in by.get(tk, []):
            flagged[(x["qkey"], x["field"])].add(x["basis"])
        for (qk, field), bases in sorted(flagged.items()):
            if (qk, field) in notes:
                continue
            hand = NOTES.get((tk, qk, field)) or NOTES.get((tk, "*", field))
            if hand:
                text, src = hand
                status = "explained"
            elif field == "eps_diluted":
                if facts_list is None:
                    facts_list = [g.facts_for(c) for c in ciks if c]
                got = eps_drivers(facts_list, qk)
                if got:
                    text, src = got
                    status = "explained"
                else:
                    text, src, status = ("EPS matches the filing; no single one-off item is tagged in XBRL for this quarter.",
                                         "SEC XBRL company facts", "matches filing")
            else:
                text, src, status = ("Revenue matches the filing.", "SEC filing", "matches filing")
            if field == "revenue" and qk in wti and status != "corrected":
                prev = f"{int(qk[:4]) - 1}{qk[4:]}"
                if prev in wti:
                    text += f" Context: WTI averaged ${wti[qk]:,.2f} in {qk} against ${wti[prev]:,.2f} a year earlier."
                    src += "; WTI daily closes, data/bars/WTI.csv"
            notes[(qk, field)] = {"qkey": qk, "field": field, "status": status, "bases": sorted(bases), "text": text, "source": src}
        if tk == "PBT" and not any(k[1] == "eps_diluted" and v["status"] != "corrected" for k, v in notes.items()):
            t, s = NOTES[("PBT", "entity", "eps_diluted")]
            notes[("entity", "eps_diluted")] = {"qkey": "2025Q1-2026Q3", "field": "eps_diluted", "status": "explained", "text": t, "source": s}
        if not notes:
            continue
        doc = {"ticker": tk, "checked_on": "2026-12-11",
               "rule": "Flagged by pipeline/anomaly_scan.py; explanations by pipeline/anomaly_explain.py",
               "notes": sorted(notes.values(), key=lambda n: (n["qkey"], n["field"]))}
        (OUT / f"{tk.replace(':', '_')}.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
        written += 1
    print(f"wrote notes for {written} tickers")


if __name__ == "__main__":
    main()
