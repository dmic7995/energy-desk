"""Tests for pipeline/api_wsb.py. The rows below are made-up test values, not API data."""
import csv
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import api_wsb  # noqa: E402

CFG = api_wsb.load_config()
ROWS = [  # synthetic
    {"period": "2026-11-20", "series": "crude", "value": "430.0", "change": "", "units": "mbbl"},
    {"period": "2026-11-27", "series": "crude", "value": "432.5", "change": "", "units": "mbbl", "release_date": "2026-12-02"},
    {"period": "2026-11-27", "series": "gasoline", "value": "", "change": "-1.2", "units": "mbbl", "consensus": "0.5"},
    {"period": "2026-11-27", "series": "jet", "value": "1", "change": "1"},
    {"period": "not-a-date", "series": "crude", "value": "1"},
]


def test_normalize_units_aliases_and_derived_change():
    out = api_wsb.normalize(ROWS, CFG, CFG["db"]["field_map"])
    crude = out["series"]["crude_commercial"]
    assert [r["value"] for r in crude] == [430000.0, 432500.0]
    assert crude[1]["change"] == 2500.0 and crude[1]["change_derived"]
    assert crude[0]["change"] is None  # no prior week: left empty, not invented
    assert crude[0]["release_date"] == "2026-11-24" and crude[0]["release_assumed"]
    assert crude[1]["release_date"] == "2026-12-02" and not crude[1]["release_assumed"]
    gas = out["series"]["gasoline_total"][0]
    assert gas["change"] == -1200.0 and gas["consensus"] == 500.0
    assert len(out["skipped"]) == 2


def test_csv_and_sqlite_injection(tmp_path):
    cols = ["period", "series", "value", "change", "units", "release_date", "consensus"]
    p = tmp_path / "in.csv"
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows([{c: r.get(c, "") for c in cols} for r in ROWS[:3]])
    db = tmp_path / "in.sqlite"
    con = sqlite3.connect(db)
    con.execute(f"CREATE TABLE api_wsb ({', '.join(cols)})")
    con.executemany(f"INSERT INTO api_wsb VALUES ({','.join('?' * len(cols))})", [[r.get(c) for c in cols] for r in ROWS[:3]])
    con.commit(); con.close()
    for src in (p, db):
        out = tmp_path / f"out_{src.suffix[1:]}.json"
        assert api_wsb.main(["--from-db", str(src), "--out", str(out)]) == 0
        doc = json.loads(out.read_text())
        assert doc["series"]["crude_commercial"][1]["change"] == 2500.0
        assert "Do not redistribute" in doc["license_note"]
        assert api_wsb.main(["--check", "--out", str(out)]) == 0


def test_check_flags_bad_rows():
    bad = {"series": {"crude_commercial": [
        {"period": "2026-11-26", "release_date": "2026-11-24", "value": 1, "change": None}]}}
    probs = api_wsb.check(bad)
    assert any("not a Friday" in p for p in probs) and any("not after" in p for p in probs)


def test_http_needs_secrets(monkeypatch):
    monkeypatch.delenv("API_WSB_URL", raising=False)
    monkeypatch.delenv("API_WSB_KEY", raising=False)
    try:
        api_wsb.read_http(CFG)
    except SystemExit as e:
        assert "API_WSB_KEY" in str(e)
    else:
        raise AssertionError("expected SystemExit")
