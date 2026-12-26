"""Rates & Risk pipeline: the curve bootstrap and bond pricer, the DTCC trade filters, the VaR backtest
and its tests, the French file parser, lagged regimes, and the factor regression."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fx_var  # noqa: E402
import rates_curve as rc  # noqa: E402
import swaps_dtcc as sd  # noqa: E402
import universe_risk as ur  # noqa: E402
import vol_factors as vf  # noqa: E402

PAR = {"1M": 4.35, "3M": 4.46, "6M": 4.66, "1Y": 4.77, "2Y": 4.85, "3Y": 4.85, "5Y": 4.86, "7Y": 4.93,
       "10Y": 5.04, "20Y": 5.46, "30Y": 5.43}


# ------------------------------------------------------------------------------------------ curve
def test_par_bonds_price_at_100_on_their_own_curve():
    nodes = rc.bootstrap(PAR)
    for col, years in (("2Y", 2), ("5Y", 5), ("10Y", 10), ("30Y", 30)):
        assert abs(rc.price_bond(nodes, PAR[col], years)["price"] - 100) < 1e-9


def test_reference_bond_24_dec_2026():
    # 10-year 4% bond on the 24 Dec 2026 curve: 91.87 (the reference figure)
    b = rc.price_bond(rc.bootstrap(PAR), 4.0, 10)
    assert round(b["price"], 2) == 91.87
    assert 5.0 < b["ytm_pct"] < 5.1 and 7.5 < b["modified"] < 8.5


def test_bills_are_zero_rates_and_discount_is_monotone():
    nodes = rc.bootstrap(PAR)
    six = next(n for n in nodes if n["t"] == 0.5)
    assert abs(six["zero_sa"] - 4.66) < 1e-9
    dfs = [n["df"] for n in nodes]
    assert all(a > b for a, b in zip(dfs, dfs[1:]))
    assert abs(rc.discount(nodes, 10) - next(n["df"] for n in nodes if n["t"] == 10)) < 1e-12


def test_parse_year_keeps_blank_tenors_out():
    text = 'Date,"1 Mo","2 Mo","10 Yr","20 Yr"\n12/24/2026,4.35,N/A,5.04,\n'
    assert rc.parse_year(text) == {"2026-12-24": {"1M": 4.35, "10Y": 5.04}}


# ------------------------------------------------------------------------------------------ swaps
def _trade(**kw):
    base = {"Action type": "NEWT", "Event type": "TRAD", "UPI FISN": "NA/Swap OIS USD", "UPI Underlier Name": "USD-SOFR-OIS Compound",
            "Package indicator": "FALSE", "Execution Timestamp": "2026-12-23T15:00:00Z", "Effective Date": "2026-12-28",
            "Expiration Date": "2036-12-28", "Fixed rate-Leg 1": "0.0466", "Notional amount-Leg 1": "100,000,000",
            "Dissemination Identifier": "1", "Original Dissemination Identifier": ""}
    base.update(kw)
    return base


def test_sofr_curve_filters():
    rows = [_trade(**{"Dissemination Identifier": "1"}),
            _trade(**{"Dissemination Identifier": "2", "Fixed rate-Leg 1": "0.0470", "Notional amount-Leg 1": "250,000,000+"}),
            _trade(**{"Dissemination Identifier": "3", "Package indicator": "TRUE", "Fixed rate-Leg 1": "0.0100"}),       # package
            _trade(**{"Dissemination Identifier": "4", "Effective Date": "2027-12-28", "Expiration Date": "2037-12-28"}),  # forward start
            _trade(**{"Dissemination Identifier": "5", "UPI Underlier Name": "USD-Federal Funds-OIS Compound"}),         # not SOFR
            _trade(**{"Dissemination Identifier": "6", "Fixed rate-Leg 1": "0.0900"}),
            {"Action type": "EROR", "Event type": "", "Dissemination Identifier": "7", "Original Dissemination Identifier": "6"},  # cancels 6
            _trade(**{"Dissemination Identifier": "8", "Expiration Date": "2033-06-28"})]                                 # 6.5y: no tenor
    c = sd.sofr_curve(rows)
    assert list(c) == [10]
    assert c[10]["trades"] == 2 and c[10]["median"] == 4.68
    assert c[10]["notional_musd"] == 350.0 and c[10]["capped"] == 1


def test_energy_families_and_bad_quantities():
    assert sd.family_of("HO NMX") == "Distillates"
    assert sd.family_of("NATURAL GAS - TTF - DAY AHEAD AND WEEKEND UNWEIGHTED AVERAGE PRICE - HEREN") == "Natural gas, Europe"
    assert sd.family_of("Henry Hub Natural Gas (NYMEX)") == "Natural gas, US & other"
    assert sd.family_of("Brent Crude (ICE and NYMEX)") == "Crude oil"
    assert sd.family_of("NGL-MONT BELVIEU PROPANE TET)-OPIS") == "NGLs"
    assert sd.family_of("SOYOIL CBT") is None and sd.family_of("PALM OIL BMDB") is None
    sub = "Underlying asset subtype or underlying contract subtype-Leg 1"
    rows = [{"Action type": "NEWT", "Event type": "TRAD", "Dissemination Identifier": str(i), sub: "WTI NMX",
             "Total notional quantity-Leg 1": q, "Quantity unit of measure-Leg 1": "BARL", "Price": p,
             "Price unit of measure": "BARL", "Price currency": "USD"} for i, (q, p) in enumerate([("1,000", "70"), ("2,000", "72"), ("2e20", "71")])]
    (e,) = sd.energy_swaps(rows)
    assert e["trades"] == 3 and e["qty"] == 3000 and e["qty_dropped"] == 1 and e["median_price"] == 71


# --------------------------------------------------------------------------------------------- VaR
def test_kupiec_and_christoffersen_reference_values():
    k = fx_var.kupiec(101, 6914, 0.01)
    assert 12 < k["lr"] < 14 and k["p_value"] < 0.001
    assert fx_var.kupiec(69, 6900, 0.01)["p_value"] > 0.95
    clustered = [0] * 100 + [1, 1, 1, 1] + [0] * 100
    spread = ([0] * 50 + [1]) * 4
    assert fx_var.christoffersen(clustered)["p_value"] < 0.01
    assert fx_var.christoffersen(spread)["p_value"] > 0.5


def test_var_uses_only_earlier_days():
    rng = np.random.default_rng(7)
    r = rng.standard_normal(1000) * 0.01
    dates = [f"d{i:04d}" for i in range(1000)]
    a = fx_var.var_backtest(dates, r, keep_series=True)
    r2 = r.copy()
    r2[600] = -1.0  # a crash on day 600 cannot change the VaR forecast for day 600 or before
    b = fx_var.var_backtest(dates, r2, keep_series=True)
    i = 600 - fx_var.WINDOW
    assert a["series"]["var"][: i + 1] == b["series"]["var"][: i + 1]
    assert b["series"]["break"][i] == 1
    assert a["traffic_light"] in ("green", "yellow", "red") and a["expected"] == round(750 * 0.01, 1)


def test_usd_cross_from_euro_quotes():
    rows = {"2026-12-24": {"USD": 1.0695, "NOK": 10.664}}
    assert fx_var.usd_per_unit(rows, "EUR") == [("2026-12-24", 1.0695)]
    assert abs(fx_var.usd_per_unit(rows, "NOK")[0][1] - 1.0695 / 10.664) < 1e-12


# ---------------------------------------------------------------------------------------- regimes
def test_lagged_percentile_excludes_today():
    vals = list(range(300)) + [150]
    p = vf.lagged_pctl(vals, window=1260, min_obs=252)
    assert p[251] is None and p[252] == 1.0          # higher than all 252 earlier values
    assert abs(p[300] - 150 / 300) < 1e-9             # rank among the 300 earlier values only
    assert vf.regime(0.2) == "calm" and vf.regime(0.5) == "normal" and vf.regime(0.9) == "stressed"


def test_french_parser_first_table_only():
    import io
    import zipfile
    csv = ("This file was created by...\n\n,Mkt-RF,SMB,RF\n20261029,  -0.31,   0.83,   0.02\n20261030,  -1.93, -99.99,   0.02\n\n"
           "  Annual Factors\n,Mkt-RF,SMB,RF\n2025,  10.0,  1.0,  4.0\n")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("x.CSV", csv)
    out = vf.parse_french(buf.getvalue())
    assert out == {"2026-10-29": {"Mkt-RF": -0.0031, "SMB": 0.0083, "RF": 0.0002},
                   "2026-10-30": {"Mkt-RF": -0.0193, "RF": 0.0002}}


# ---------------------------------------------------------------------------------------- factors
def test_factor_regression_recovers_known_betas():
    rng = np.random.default_rng(3)
    n = 800
    dates = [f"2024-{1 + i // 28 % 12:02d}-{1 + i % 28:02d}x{i}" for i in range(n)]
    fac = {}
    y = []
    for d in dates:
        f = {k: float(rng.standard_normal() * 0.01) for k in ("mkt_rf", "smb", "hml", "rmw", "cma", "mom")}
        f["rf"] = 0.0001
        oilx = float(rng.standard_normal() * 0.01)
        f["oil"] = oilx + f["mkt_rf"] + f["rf"]
        fac[d] = f
        y.append(f["rf"] + 1.2 * f["mkt_rf"] + 0.9 * oilx - 0.3 * f["hml"] + float(rng.standard_normal() * 0.002))
    out = ur.factor_betas(dates, np.array(y), fac)
    assert abs(out["mkt_rf"] - 1.2) < 0.05 and abs(out["oilx"] - 0.9) < 0.05 and abs(out["hml"] + 0.3) < 0.05
    assert out["r2"] > 0.9


def test_thin_series_flags():
    m = {"members": [{"ticker": "A", "stale": True}, {"ticker": "B", "erratic": "x", "adv_20": 5e6},
                     {"ticker": "C", "adv_20": 2e5}, {"ticker": "D", "adv_20": 5e7}]}
    assert ur.thin_reasons(m) == {"A": "stale price series", "B": "erratic price series", "C": "trades under $1M a day"}
    assert math.isclose(sd.treasury_par_at({"2Y": 4.0, "5Y": 4.6}, 3.5), 4.3)
