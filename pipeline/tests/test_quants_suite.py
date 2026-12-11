from pathlib import Path
from pipeline.quants import run_quants
from pipeline.quants.run_quants import run_quants_for_desk
from pipeline.stocklist import build_stocklist


def test_repo_root_is_parents_two():
    expected_root = Path(run_quants.__file__).resolve().parents[2]
    assert (expected_root / "pipeline" / "quants").is_dir()


def test_full_universe_and_missing_bars(tmp_path: Path):
    bars_dir = tmp_path / "data" / "bars"
    bars_dir.mkdir(parents=True)
    for tk in ("AAA", "BBB", "CCC", "DDD"):
        lines = ["date,open,high,low,close,volume"]
        for i in range(90):
            px = 100.0 + i * 0.2
            lines.append(f"2025-01-{(i % 28) + 1:02d},{px:.2f},{px+1:.2f},{px-1:.2f},{px+0.3:.2f},1000")
        (bars_dir / f"S_{tk}.csv").write_text("\n".join(lines), encoding="utf-8")

    res = run_quants_for_desk(tmp_path, ["AAA", "BBB", "CCC", "DDD", "MISSING_TK"])
    assert res["symbols_processed"] == 5
    assert "MISSING_TK" in res["missing_bar_tickers"]
    assert (tmp_path / "data" / "briefs" / "quants.json").exists()


def test_stocklist_includes_energy_undercovered_65_payout(tmp_path: Path):
    cov_path = tmp_path / "coverage.json"
    q_path = tmp_path / "queue.json"
    excl_path = tmp_path / "exclusions.json"
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()

    cov_path.write_text('[{"ticker": "PSX", "name": "Phillips 66", "action": "Monitor", "status": "Active"}]', encoding="utf-8")
    q_path.write_text('{"tickers": ["VLO"], "names": {"VLO": "Valero"}}', encoding="utf-8")
    excl_path.write_text('{"tickers": ["EXCL"]}', encoding="utf-8")

    csv_body = (
        "Ticker,Company,Sector,Current Payment,Pending Review\n"
        "E65A,High Pay Energy Co,Energy,$65,No\n"
        "E75B,Higher Pay Energy Co,Energy,$75,False\n"
        "E50C,Low Pay Energy Co,Energy,$50,No\n"
        "TECH,High Pay Tech Co,Information Technology,$65,No\n"
        "EXCL,Excluded Energy Co,Energy,$65,No\n"
        "PEND,Pending Energy Co,Energy,$65,Yes\n"
    )
    (raw_dir / "undercovered-stocks-2026-12-06.csv").write_text(csv_body, encoding="utf-8")

    out, added = build_stocklist(
        cov_path=str(cov_path),
        q_path=str(q_path),
        raw_dir=str(raw_dir),
        excl_path=str(excl_path),
        min_payout=65.0,
    )
    tickers = [s["ticker"] for s in out["stocks"]]
    assert added == 2
    assert tickers == ["PSX", "VLO", "E65A", "E75B"]
