"""Tests for pipeline/crypto_flow.py with made-up trades (not market data)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import crypto_flow as cf  # noqa: E402

T0 = 1765500000 - 1765500000 % 60  # a minute boundary
TRADES = [  # price, volume, time, side, type, misc, id
    ["100.0", "1.0", T0 + 5.1, "b", "m", "", 1],
    ["101.0", "0.5", T0 + 20.0, "s", "l", "", 2],
    ["99.5", "2.0", T0 + 59.9, "s", "m", "", 3],
    ["102.0", "0.25", T0 + 61.0, "b", "m", "", 4],
]


def test_minutes_ohlc_and_sides():
    bars = cf.to_minutes(TRADES)
    a, b = bars[T0], bars[T0 + 60]
    assert (a["open"], a["high"], a["low"], a["close"]) == (100.0, 101.0, 99.5, 99.5)
    assert (a["buy"], a["sell"], a["volume"], a["trades"]) == (1.0, 2.5, 3.5, 3)
    assert (b["open"], b["close"], b["buy"], b["sell"]) == (102.0, 102.0, 0.25, 0.0)


def test_run_boundary_merge_and_file_round_trip(tmp_path):
    first = cf.to_minutes(TRADES[:2])
    p = tmp_path / "X_1m.csv"
    cf.write_bars(p, first, now=T0 + 120)
    stored = cf.read_bars(p)
    merged = cf.merge(stored, cf.to_minutes(TRADES[2:]))  # next run continues the same minute
    a = merged[T0]
    assert (a["open"], a["high"], a["low"], a["close"]) == (100.0, 101.0, 99.5, 99.5)
    assert (a["buy"], a["sell"], a["trades"]) == (1.0, 2.5, 3)
    assert merged[T0 + 60]["buy"] == 0.25


def test_retention_drops_old_minutes(tmp_path):
    bars = cf.to_minutes(TRADES)
    n = cf.write_bars(tmp_path / "Y.csv", bars, now=T0 + cf.RETAIN_SECONDS + 30)
    assert n == 1  # only the second minute is inside 7 days
