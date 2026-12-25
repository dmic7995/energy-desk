"""universe_fundamentals: quarters from year-to-date figures, latest filing wins, tag choice, currency,
calendar years, the quarter check and sector sums on the same companies."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import universe_fundamentals as UF  # noqa: E402


def f(start, end, val, form="10-Q", filed="2025-01-01"):
    return {"start": start, "end": end, "val": val, "form": form, "filed": filed}


YTD = [f("2024-01-01", "2024-03-31", 100), f("2024-01-01", "2024-06-30", 250), f("2024-01-01", "2024-09-30", 450),
       f("2024-01-01", "2024-12-31", 700, "10-K", "2025-02-20")]


def cf(tags, currency="USD"):
    return {"facts": {"us-gaap": {t: {"units": {currency: rows}} for t, rows in tags.items()}}}


def test_quarters_from_ytd():
    annual, q = UF.flow_periods(YTD)
    assert annual == {"2024-12-31": 700.0}
    vals = {e: v for (_, e), (v, _) in q.items()}
    assert vals == {"2024-03-31": 100.0, "2024-06-30": 150.0, "2024-09-30": 200.0, "2024-12-31": 250.0}


def test_latest_filing_wins():
    rows = YTD + [f("2024-01-01", "2024-12-31", 720, "10-K/A", "2025-06-01")]
    annual, _ = UF.flow_periods(rows)
    assert annual["2024-12-31"] == 720.0


def test_priority_and_largest():
    c = cf({"Revenues": [f("2023-01-01", "2023-12-31", 500, "10-K")],
            "RevenueFromContractWithCustomerExcludingAssessedTax": [f("2023-01-01", "2023-12-31", 480, "10-K"),
                                                                   f("2024-01-01", "2024-12-31", 600, "10-K")]})
    a, _, _ = UF.pick(c, UF.FLOW["revenue"])
    assert a == {"2023-12-31": 500.0, "2024-12-31": 600.0}          # first tag per period, the next fills gaps
    c = cf({"PaymentsToAcquirePropertyPlantAndEquipment": [f("2024-01-01", "2024-12-31", 30, "10-K")],
            "PaymentsToExploreAndDevelopOilAndGasProperties": [f("2024-01-01", "2024-12-31", 400, "10-K")]})
    a, _, _ = UF.pick(c, UF.FLOW["capex"], largest=True)
    assert a == {"2024-12-31": 400.0}                                # largest tag, never a sum


def test_company_currency_and_years():
    m = {"ticker": "X", "name": "X", "sector": "E&P", "cik": 1}
    assert UF.company(cf({"Revenues": YTD}, "CAD"), m, 10)["currency"] == "CAD"
    c = UF.company(cf({"Revenues": YTD, "NetCashProvidedByUsedInOperatingActivities": YTD,
                       "PaymentsToAcquirePropertyPlantAndEquipment": [dict(r, val=r["val"] / 10) for r in YTD]}), m, None)
    y = c["years"][-1]
    assert y["cy"] == 2024 and y["revenue"] == 700 and y["fcf"] == 700 - 70
    assert c["ttm"]["revenue"] == 700 and c["ttm"]["basis"] == "quarters"


def test_calendar_year_and_quarter_check():
    assert UF.cal_year("2024-12-31") == 2024 and UF.cal_year("2024-06-30") == 2023
    m = 1e6
    bad = [f("2024-01-01", "2024-03-31", 100 * m), f("2024-04-01", "2024-06-30", 100 * m), f("2024-07-01", "2024-09-30", 100 * m),
           f("2024-10-01", "2024-12-31", 100 * m), f("2024-01-01", "2024-12-31", 500 * m, "10-K")]
    c = UF.company(cf({"Revenues": bad}), {"ticker": "Y", "name": "Y", "sector": "E&P", "cik": 2}, None)
    assert any("add to 400,000,000" in x for x in c["flags"])
    assert "ttm" not in c       # that year's quarters were dropped, and a fiscal year over 15 months old isn't a TTM


def test_sector_growth_uses_same_companies():
    comps = [{"ticker": "A", "sector": "Coal", "years": [{"cy": 2019, "revenue": 100, "ocf": 10, "capex": 5},
                                                        {"cy": 2020, "revenue": 110, "ocf": 10, "capex": 5}]},
             {"ticker": "B", "sector": "Coal", "years": [{"cy": 2020, "revenue": 1000, "ocf": 50}]}]
    s = UF.sectors(comps, {"series": {}})[0]
    y = {r["year"]: r for r in s["years"]}
    assert y[2020]["revenue"] == 1110 and abs(y[2020]["revenue_growth"] - 0.10) < 1e-12
    assert y[2020]["reinvestment"] == 0.5 and y[2020]["matched_n"] == 1   # B has no capex: left out of the ratio
    assert y[2018]["revenue_growth"] is None
