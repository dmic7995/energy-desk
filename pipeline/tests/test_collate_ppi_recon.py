import json
from pathlib import Path
from pipeline.collate_ppi_recon import collate_ppi_reconciliation


def test_collate_ppi_reconciliation_runs_on_repo():
    root = Path(__file__).resolve().parent.parent.parent
    doc = collate_ppi_reconciliation(root)
    assert isinstance(doc["tickers"], list)
    assert len(doc["tickers"]) > 0
    sample_tk = doc["tickers"][0]
    rec = doc["records"][sample_tk]
    assert rec["ppi_series"]
    assert len(rec["quarters"]) > 0
    q0 = rec["quarters"][0]
    assert "qkey" in q0 and "rev_nom" in q0 and "eps_nom" in q0
    assert q0["cpi_idx"] is None or q0["cpi_idx"] > 0
