"""data/lists/*.json is globbed by the live-quote jobs, so load_stocks must skip files that are not watchlists."""
import json

from pipeline.mercatus import load_stocks


def test_lookup_files_are_skipped_and_watchlists_kept(tmp_path):
    files = {
        "stocks.json": {"stocks": [{"ticker": "XOM", "group": "Coverage"}]},
        "plain.json": [{"ticker": "TVK:CA"}],
        "industry_map.json": {"_note": "lookup", "added": "2026-12-12", "tickers": [{"ticker": "AMLP"}]},
    }
    for name, body in files.items():
        (tmp_path / name).write_text(json.dumps(body))
    out, meta = load_stocks([str(tmp_path / n) for n in files])
    assert [(row[0], row[1]) for row in out] == [("S_XOM", "XOM"), ("S_TVK_CA", "TVK.TO")]
    assert meta["S_XOM"]["list"] == "stocks"
