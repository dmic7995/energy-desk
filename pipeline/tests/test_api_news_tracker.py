"""Tests for pipeline/api_news_tracker.py. All headlines and numbers here are invented test strings."""
import sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import api_news_tracker as t  # noqa: E402


def p(text):
    return {r["series"]: r["mbbl"] for r in t.parse_text(text)}


def test_parse_common_headline_shapes():
    assert p("API Reports Crude Draw of 4.3 Million Barrels") == {"crude_commercial": -4.3}
    assert p("Oil prices rise after API reports 2.1 million barrel crude build") == {"crude_commercial": 2.1}
    assert p("API: crude inventories fell by 3.2 million barrels, gasoline stocks rose 1.1 mln bbl") == {
        "crude_commercial": -3.2, "gasoline_total": 1.1}
    assert p("American Petroleum Institute says Cushing stocks drop 0.6 million barrels") == {"crude_cushing": -0.6}


def test_parse_skips_unclear_or_other_numbers():
    assert p("API reports surprise crude build") == {}  # no number
    assert p("Analysts expect API to show a 1.5 million barrel crude draw") == {}  # forecast
    assert p("EIA says crude stocks fell 2 million barrels") == {}  # not API
    assert p("U.S. crude production rose 0.2 million bpd, API data showed") == {}  # output, not stocks
    assert p("api crude fell 2 million barrels") == {}  # lower-case "api" is not counted


def test_release_calendar_and_week():
    tz = timezone.utc
    # Tuesday 2026-12-08, 22:00 UTC = 17:00 ET -> that day's release; week ending Friday 2026-12-04
    rel = t.release_for_publish_time(datetime(2026, 12, 8, 22, 0, tzinfo=tz), {})
    assert rel == date(2026, 12, 8) and t.week_ending(rel) == date(2026, 12, 4)
    # Before 16:30 ET on Tuesday -> previous week's release
    assert t.release_for_publish_time(datetime(2026, 12, 8, 15, 0, tzinfo=tz), {}) == date(2026, 12, 1)
    # MLK Day Monday 2027-01-18 -> Wednesday 2027-01-20 release, week ending 2027-01-15
    rel = t.release_for_week(date(2027, 1, 19), {})
    assert rel == date(2027, 1, 20) and t.week_ending(rel) == date(2027, 1, 15)
    assert t.release_for_week(date(2027, 1, 19), {"2027-01-19": "2027-01-21"}) == date(2027, 1, 21)


def _item(outlet, text, ts=datetime(2026, 12, 8, 22, 30, tzinfo=timezone.utc)):
    return {"origin": "test", "outlet": outlet, "url": f"https://{outlet}/{abs(hash(text))}", "published": ts, "text": text}


def test_two_outlet_agreement_conflicts_and_unconfirmed():
    items = [
        _item("a.com", "API reports crude draw of 4.3 million barrels"),
        _item("b.com", "Crude stocks fell 4.4 million barrels last week, API says"),
        _item("a.com", "API: gasoline stocks rose 1.0 million barrels"),          # one outlet only
        _item("c.com", "API reports distillate draw of 0.5 million barrels"),
        _item("d.com", "API: distillate stocks fell 0.5 million barrels"),
        _item("e.com", "API: distillate stocks rose 1.9 million barrels"),
        _item("f.com", "API reports distillate build of 1.9 million barrels"),
    ]
    res = t.decide(t.to_readings(items, {}))
    acc = {r["series"]: r for r in res["accepted"]}
    assert acc["crude_commercial"]["change"] == -4350.0 and acc["crude_commercial"]["period"] == "2026-12-04"
    assert [c["series"] for c in res["conflicts"]] == ["distillate_total"]
    assert [u["series"] for u in res["unconfirmed"]] == ["gasoline_total"]


def test_old_items_are_not_assigned_to_a_release():
    late = _item("a.com", "API reports crude draw of 4.3 million barrels", datetime(2026, 12, 11, 15, 0, tzinfo=timezone.utc))
    assert t.to_readings([late], {}) == []  # Friday: three days after the Tuesday release
