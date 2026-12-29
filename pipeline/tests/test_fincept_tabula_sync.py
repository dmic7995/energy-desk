"""Fincept sync: sector news is read from the right field, EIA data comes back, and the key never leaks."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from pipeline import fincept_tabula_sync as sync  # noqa: E402


def test_sector_news_reads_the_data_field(monkeypatch):
    # the shape fetch_company_news.py returns
    reply = {"success": True, "count": 1, "data": [{"title": "Crude rises", "url": "https://x.test/1", "publisher": "Reuters",
                                                  "published_date": "2026-12-20T10:00:00Z", "description": ""}]}
    monkeypatch.setattr(sync, "run_fincept_script", lambda *a, **k: {"ok": True, "data": reply, "error": None})
    out = sync.fetch_sector_gnews(Path("."))
    assert [i["topic"] for i in out] == ["energy", "natgas"]
    assert out[0]["title"] == "Crude rises" and out[0]["source"] == "Reuters"


def test_sector_news_survives_a_failed_call(monkeypatch):
    monkeypatch.setattr(sync, "run_fincept_script", lambda *a, **k: {"ok": False, "data": None, "error": "timeout"})
    assert sync.fetch_sector_gnews(Path(".")) == []


def test_cap_keeps_sector_news_and_order():
    items = [{"title": str(i)} for i in range(200)] + [{"title": "old", "topic": "energy"}]
    out = sync.cap_news(items)
    assert len(out) == 150 and out[-1]["title"] == "old" and out[0]["title"] == "0"


def test_eia_rows_and_failure_keeps_last_good_without_the_key(monkeypatch):
    monkeypatch.setenv("EIA_API_KEY", "SECRETKEY")

    def fake(key, route, series_id, start, end):
        if series_id == "WCRRIUS2":
            raise OSError(f"refused api_key={key}")
        return [("2026-12-11", 1.0), ("2026-12-18", 2.0)], "MBBL", {}

    monkeypatch.setattr(sync.eia_sources, "eia_api", fake)
    old = {"refinery_runs": {"rows": [{"period": "2026-12-11", "value": 9.0}]}}
    out = sync.fetch_eia_if_configured(old)
    assert out["crude_stocks"]["latest_period"] == "2026-12-18" and "error" not in out["crude_stocks"]
    assert out["refinery_runs"]["rows"][0]["value"] == 9.0 and out["refinery_runs"]["error"]
    assert "SECRETKEY" not in str(out)


def test_eia_skipped_without_a_key(monkeypatch):
    monkeypatch.delenv("EIA_API_KEY", raising=False)
    assert sync.fetch_eia_if_configured() is None
