"""Known-answer tests for pipeline/market_stats.py (fixtures are built in a temp folder, never committed)."""
import json
import math
from datetime import date, timedelta

from pipeline import market_stats as ms


def _write(tmp, key, closes, start=date(2020, 1, 1)):
    lines = ["date,open,high,low,close,volume,final,q,src"]
    d = start
    for c in closes:
        lines.append(f"{d.isoformat()},{c},{c},{c},{c},0,1,0,T")
        d += timedelta(days=1)
    (tmp / f"{key}.csv").write_text("\n".join(lines) + "\n")


def _summary(tmp, series):
    p = tmp / "summary.json"
    p.write_text(json.dumps({"series": series}))
    return p


def test_trend_range_and_moves(tmp_path):
    up = [100 * (1.001 ** i) for i in range(400)]          # steady climb: trend up, at the 52-week high
    _write(tmp_path, "WTI", up)
    _write(tmp_path, "SPX", [50 + (i % 7) for i in range(400)])
    _write(tmp_path, "US10Y", [4.0 + 0.01 * i for i in range(400)])
    out = ms.build(_summary(tmp_path, {"WTI": {"name": "WTI"}, "SPX": {}, "US10Y": {"rate": True}}), tmp_path)
    w = out["series"]["WTI"]
    assert w["trend"] == "up"
    assert w["pos_52w"] == 1.0 and w["dd_52w"] == 0.0
    assert math.isclose(w["move_1d"], 0.1, rel_tol=1e-3)
    assert w["vol20"] is not None and w["vol20"] < 0.01        # a constant return has (almost) no volatility
    r = out["series"]["US10Y"]
    assert r["move_unit"] == "bp" and math.isclose(r["move_1d"], 1.0, rel_tol=1e-6)
    assert r["dd_52w"] is None and r["dd_52w_bp"] == 0.0
    assert "_moves" not in w


def test_unusual_move_and_z(tmp_path):
    base = [100 + (0.5 if i % 2 else -0.5) for i in range(200)]
    base[-1] = base[-2] * 1.08                                 # an 8% jump after +/-1% chop
    _write(tmp_path, "WTI", base)
    _write(tmp_path, "SPX", [100 + (i % 3) for i in range(200)])
    out = ms.build(_summary(tmp_path, {"WTI": {}, "SPX": {}}), tmp_path)
    w = out["series"]["WTI"]
    assert w["z_1d"] > ms.UNUSUAL_Z
    assert out["unusual"][0]["key"] == "WTI"
    assert w["z_n"] == ms.Z_WINDOW


def test_correlation_sign_and_minimum(tmp_path):
    import random
    rnd = random.Random(7)
    a, b, c = [100.0], [100.0], [100.0]
    for _ in range(120):
        e = rnd.gauss(0, 0.01)
        a.append(a[-1] * math.exp(e)); b.append(b[-1] * math.exp(-e)); c.append(c[-1] * math.exp(e))
    _write(tmp_path, "WTI", a)
    _write(tmp_path, "SPX", b)
    _write(tmp_path, "BRENT", c)
    _write(tmp_path, "SHORT", a[-20:])                         # too few common days: no correlation
    out = ms.build(_summary(tmp_path, {"WTI": {}, "SPX": {}, "BRENT": {}, "SHORT": {}}), tmp_path)
    assert out["series"]["BRENT"]["corr_wti"] > 0.99
    assert out["series"]["WTI"]["corr_spx"] < -0.99
    assert out["series"]["SHORT"]["corr_wti"] is None
    m = out["matrix"]
    i, j = m["keys"].index("WTI"), m["keys"].index("SPX")
    assert m["short"][i][j] < -0.99 and m["short"][i][i] == 1.0


def test_missing_bars_are_listed_not_filled(tmp_path):
    _write(tmp_path, "WTI", [1, 2, 3, 4])
    out = ms.build(_summary(tmp_path, {"WTI": {}, "NOPE": {}}), tmp_path)
    assert {"key": "NOPE", "reason": "no bar file"} in out["missing"]
    assert "NOPE" not in out["series"]
    assert out["series"]["WTI"]["pctl_5y"] is None             # too short for a 5-year percentile
    assert out["series"]["WTI"]["trend"] is None


def test_provisional_bar_is_skipped(tmp_path):
    _write(tmp_path, "WTI", [100 + i for i in range(30)])
    with (tmp_path / "WTI.csv").open("a") as f:
        f.write("2099-01-01,1,1,1,1,0,0,1,Y\n")               # final=0: an intraday snapshot
    out = ms.build(_summary(tmp_path, {"WTI": {}}), tmp_path)
    assert out["series"]["WTI"]["close"] == 129 and out["series"]["WTI"]["last"] != "2099-01-01"
