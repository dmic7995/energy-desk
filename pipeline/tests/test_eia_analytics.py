import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import eia_analytics as ea  # noqa: E402


def weekly(start, n, f):
    d0 = dt.date.fromisoformat(start)
    return [{"period": (d0 + dt.timedelta(days=7 * i)).isoformat(), "value": f(i)} for i in range(n)]


def test_surprise_against_same_week_norm():
    # a build of +10 every week, except the latest week (+40): the norm for that week is +10
    hist = weekly("2019-01-04", 52 * 7, lambda i: 1000 + 10 * i)
    hist[-1]["value"] = hist[-2]["value"] + 40
    r = ea.surprise({"history": hist})
    assert r["change"] == 40 and r["norm_5y"] == 10 and r["vs_norm"] == 30
    assert r["rank_pct_same_week"] == 100.0 and r["same_week_max"] == 40


def test_days_of_supply_and_net_imports():
    n = 80
    series = {
        "crude_commercial": {"history": weekly("2024-01-05", n, lambda i: 420000.0)},
        "refinery_crude_inputs": {"history": weekly("2024-01-05", n, lambda i: 16000.0)},
        "crude_imports": {"history": weekly("2024-01-05", n, lambda i: 6500.0)},
        "crude_exports": {"history": weekly("2024-01-05", n, lambda i: 4000.0)},
    }
    out, skipped = ea.derived_series(series)
    assert out["days_supply_crude"]["latest_value"] == 26.25          # 420,000 / 16,000
    assert out["net_crude_imports"]["latest_value"] == 2500.0
    assert {s["id"] for s in skipped} >= {"days_supply_gasoline", "days_supply_distillate", "stocks_big_three"}
    assert "formula" in out["days_supply_crude"]
