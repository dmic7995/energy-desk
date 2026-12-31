"""Tests for pipeline/liquidity/: business days, netting, dedupe, parsers, buyback windows, statistics, gates."""
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline"))

from pipeline.liquidity import buybacks as bb  # noqa: E402
from pipeline.liquidity import liq_calendar as lc  # noqa: E402
from pipeline.liquidity import mail  # noqa: E402
from pipeline.liquidity import sources as src  # noqa: E402
from pipeline.liquidity import swing_study as ss  # noqa: E402


def test_fed_holidays_follow_reserve_bank_rules():
    h26 = lc.fed_holidays(2026)
    assert dt.date(2026, 6, 19) in h26 and dt.date(2026, 11, 26) in h26 and dt.date(2026, 12, 25) in h26
    h27 = lc.fed_holidays(2027)
    assert dt.date(2027, 7, 5) in h27              # Sunday July 4 -> Monday
    assert dt.date(2027, 6, 18) not in h27         # Saturday Juneteenth is not observed on Friday
    assert dt.date(2021, 6, 18) not in lc.fed_holidays(2021)   # Juneteenth starts in 2022
    assert lc.next_bday(dt.date(2027, 1, 1)) == dt.date(2027, 1, 4)


def test_tax_dates_move_to_business_days():
    days = dict(lc.tax_days(2026))
    assert dt.date(2026, 1, 15) in days and dt.date(2026, 6, 15) in days
    assert dt.date(2025, 6, 16) in dict(lc.tax_days(2025))   # June 15, 2025 is a Sunday


def a(cusip, typ, term, issue, maturity, offering, accepted=None, soma=None, pm=None, auction="2026-12-20"):
    return {"cusip": cusip, "type": typ, "term": term, "issue_date": issue, "maturity_date": maturity, "auction_date": auction,
            "offering": offering, "accepted": accepted, "soma_accepted": soma, "public_maturing_by_type": pm}


def test_maturing_is_summed_per_group_not_per_row():
    rows = [a("N1", "Note", "2-Year", "2026-04-30", "2028-04-30", 69e9, 70e9, 1e9, 229.92e9),
            a("N2", "Note", "5-Year", "2026-04-30", "2031-04-30", 70e9, 71e9, 1e9, 229.92e9),
            a("B1", "Bond", "20-Year", "2026-04-30", "2046-04-30", 13e9, 13e9, 0, 229.92e9),
            a("T1", "Bill", "13-Week", "2026-04-30", "2026-07-30", 89e9, 90e9, 1e9, 249.865e9),
            a("T2", "Bill", "26-Week", "2026-04-30", "2026-10-29", 77e9, 78e9, 1e9, 249.865e9)]
    s = lc.settlements(rows, today=dt.date(2026, 4, 30))["2026-04-30"]
    assert s["gross_mn"] == pytest.approx(318_000)
    assert s["maturing_mn"] == pytest.approx(229_920 + 249_865)
    assert s["label"] == "known"


def test_dedupe_by_cusip_and_issue_date_keeps_results():
    ann = a("X", "Bill", "4-Week", "2027-01-05", "2027-02-02", 90e9, auction=None)
    res = a("X", "Bill", "4-Week", "2027-01-05", "2027-02-02", 90e9, 95e9, 5e9, 80e9, auction="2026-12-31")
    reopen = a("X", "Bill", "4-Week", "2027-01-12", "2027-02-02", 40e9, auction="2027-01-07")
    out = lc.dedupe_auctions([ann, res, reopen])
    assert len(out) == 2
    first = next(r for r in out if r["issue_date"] == "2027-01-05")
    assert first["accepted"] == 95e9 and first["auction_date"] == "2026-12-31"


def test_computed_maturities_subtract_current_fed_holdings():
    rows = [a("X0", "Bill", "4-Week", "2026-12-08", "2027-01-05", 85e9, 86e9, 3e9)]
    s = lc.settlements(rows, {"X0": 5e9}, "2026-12-23", today=dt.date(2026, 12, 31))
    assert s["2027-01-05"]["maturing_mn"] == pytest.approx(83_000)     # (85 + 3 add-on) - 5 held now


def test_fomc_parser_reads_both_page_layouts_and_skips_minutes_dates():
    hist = "January 28-29 Meeting - 2020 March 2 (unscheduled) Meeting - 2020 Minutes Released February 19, 2020 December 15-16 Meeting - 2020"
    r = src.parse_fomc_page(hist)
    assert [x["date"] for x in r] == ["2020-01-29", "2020-03-02", "2020-12-16"] and r[1]["kind"] == "unscheduled"
    cur = "| 2027 FOMC Meetings | January | 26-27 | Minutes (Released February 17, 2027) | March | 16-17* | Upcoming January 26-27, 2027"
    r = src.parse_fomc_page(cur)
    assert [(x["date"], x["sep"]) for x in r] == [("2027-01-27", False), ("2027-03-17", True)]


@pytest.mark.parametrize("cat,key", [("Taxes - Corporate Income", "tax_corporate"), ("Corporation Income Taxes", "tax_corporate"),
                                     ("Individual Income and Employment Taxes, Not Withheld", "tax_nonwithheld"),
                                     ("Taxes - Non Withheld Ind/SECA Electronic", "tax_nonwithheld"), ("Taxes - Withheld Individual/FICA", "tax_withheld"),
                                     ("Public Debt Cash Redemp. (Table III-B)", "debt_redemptions"), ("Public Debt Cash Issues (Table IIIB)", "debt_issues")])
def test_dts_category_patterns_cover_both_layouts(cat, key):
    assert next(k for k, p in src.FLOW_PATTERNS.items() if p.search(cat)) == key


def test_treasurydirect_keys_are_case_insensitive():
    r = src.norm_td({"CUSIP": "912797XY1", "SecurityType": "Bill", "securityTerm": "4-Week", "issueDate": "2027-01-05T00:00:00",
                     "AuctionDate": "2026-12-31T00:00:00", "offeringAmount": "90000000000", "totalAccepted": "95000000000",
                     "EstimatedAmountOfPubliclyHeldMaturingSecuritiesByType": "80000000000"})
    assert r["issue_date"] == "2027-01-05" and r["auction_date"] == "2026-12-31" and r["accepted"] == 95e9 and r["public_maturing_by_type"] == 80e9


def test_buyback_quarters_unaccumulate_ytd():
    facts = [{"start": "2025-09-28", "end": "2025-12-27", "val": 20e9, "filed": "2026-01-30"},
             {"start": "2025-09-28", "end": "2026-03-28", "val": 37e9, "filed": "2026-05-01"},
             {"start": "2025-09-28", "end": "2026-06-27", "val": 62e9, "filed": "2026-07-31"},
             {"start": "2025-09-28", "end": "2026-09-26", "val": 90e9, "filed": "2026-10-30"}]
    assert [round(q["usd"] / 1e9) for q in bb.derive_quarters(facts)] == [20, 17, 25, 28]


def test_windows_for_a_52_week_filer():
    sub = {"fiscalYearEnd": "0926", "_all": [
        {"form": "10-K", "reportDate": "2026-09-26", "filingDate": "2026-10-30"}, {"form": "10-Q", "reportDate": "2026-06-27", "filingDate": "2026-08-01"},
        {"form": "10-Q", "reportDate": "2026-03-28", "filingDate": "2026-05-02"}, {"form": "10-Q", "reportDate": "2025-12-27", "filingDate": "2026-01-31"},
        {"form": "8-K", "items": "2.02,9.01", "filingDate": "2026-10-30"}, {"form": "8-K", "items": "2.02", "filingDate": "2026-07-31"},
        {"form": "8-K", "items": "2.02", "filingDate": "2026-05-01"}, {"form": "8-K", "items": "2.02", "filingDate": "2026-01-29"}]}
    w = bb.company_windows(sub, dt.date(2026, 12, 31))
    assert w["next"]["period_end"] == "2026-12-26" and w["next"]["blackout_start"] == "2026-12-12"
    assert bb.in_blackout(w["windows"], "2026-12-31") is w["next"]
    assert bb.in_blackout(w["windows"], "2026-11-03") is None       # reopened two business days after the Oct 30 release


def test_bh_and_signflip():
    sig, adj = ss.bh([0.001, 0.01, 0.04, 0.5], 0.10)
    assert sig == [True, True, True, False] and adj[0] == pytest.approx(0.004)
    rng = np.random.default_rng(1)
    assert ss.signflip_p(np.full(40, 0.2) + rng.normal(0, 0.05, 40), rng, 2000) < 0.01
    assert ss.signflip_p(rng.normal(0, 1, 40), rng, 2000) > 0.01


def test_prereg_lock_matches():
    lock = json.loads((ROOT / "research" / "liquidity" / "PREREG_LOCK.json").read_text())
    assert hashlib.sha256((ROOT / "research" / "liquidity" / "prereg.yml").read_bytes()).hexdigest() == lock["sha256"]


def test_recipient_parsing_drops_junk_and_duplicates():
    assert mail.recipients("a@x.com; b@y.org\nA@x.com, not-an-address") == ["a@x.com", "b@y.org"]


def test_trace_text_flags_numbers_without_a_source():
    from brief_gates import trace_text
    ok = trace_text("SOFR 4.20% is +5 bp to IORB 4.15% on 2026-12-30; net +$61.7 bn (n=46).", [4.2, 5.0, 4.15, 61.7])
    assert ok == []
    assert trace_text("ranges ran 33% wider", [15.0]) == ["33%"]


def test_trailing_twelve_from_reported_facts():
    facts = [{"start": "2025-01-01", "end": "2025-12-31", "val": 40e9, "filed": "2026-02-20"},
             {"start": "2025-01-01", "end": "2025-09-30", "val": 30e9, "filed": "2025-11-01"},
             {"start": "2026-01-01", "end": "2026-09-30", "val": 27e9, "filed": "2026-11-01"}]
    ttm, through, how = bb.trailing_twelve(facts)
    assert ttm == pytest.approx(37e9) and through == "2026-09-30"
