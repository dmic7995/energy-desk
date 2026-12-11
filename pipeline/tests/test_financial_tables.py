import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import financial_tables as ft  # noqa: E402


def test_periods():
    cases = {
        "Three months ended Sep 30, 2026": (3, "2026Q3"), "Nine months ended Sep 30, 2026": (9, "2026Q3"),
        "2019  Jan-Mar": (3, "2019Q1"), "2018  Jan-Dec": (12, "2018Q4"), "Apr - Jun 2020": (3, "2020Q2"),
        "Q3 2026": (3, "2026Q3"), "3Q25": (3, "2025Q3"), "Fourth quarter 2024": (3, "2024Q4"), "FY 2023": (12, "2023Q4"),
    }
    for h, want in cases.items():
        assert ft.parse_period(h, "") == want, h
    assert ft.parse_period("September 30, 2026", "for the three months ended") == (3, "2026Q3")
    assert ft.parse_period("September 30, 2026", "nine months ended") is None  # ambiguous: never guess


def test_scale():
    assert ft.detect_scale("(in thousands of $)")[0] == 1e3
    assert ft.detect_scale("Billion (COP) 1Q 2019")[0] == 1e9
    assert ft.detect_scale("expressed in billions of Colombian pesos")[0] == 1e9
    assert ft.detect_scale("US$ million")[0] == 1e6


def test_numbers():
    assert ft._num("(13,556") == -13556 and ft._num("1,043,584") == 1043584
    assert ft._num("Sep 30, 2026") is None and ft._num("—") is None and ft._num("12%") is None


def test_rows():
    assert ft.classify_row("Total revenues")[0] == "revenue"
    assert ft.classify_row("Vessel revenue")[0] == "revenue"
    assert ft.classify_row("Net cash provided by operating activities")[0] == "operating_cash_flow"
    assert ft.classify_row("Adjusted diluted earnings per share") is None
    assert ft.classify_row("Additions to newbuildings, vessels and equipment")[0] == "capex"


def test_rows_6k_cash_flow_labels():
    from financial_tables import classify_row
    assert classify_row("Net cash inflow from operating activities")[0] == "operating_cash_flow"
    assert classify_row("Net operating cash flow")[0] == "operating_cash_flow"
    assert classify_row("Acquisition of vessels and payments for vessels under construction")[0] == "capex"
    assert classify_row("Intangible assets and property, plant and equipment additions")[0] == "capex"
    assert classify_row("Shipping revenues")[0] == "revenue"
    assert classify_row("Adjusted net cash from operating activities") is None
