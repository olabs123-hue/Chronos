"""Offline repeatability and source-integrity checks for SEC companyfacts reports."""
import json
from pathlib import Path
import pytest
from examples.sec_real_companyfacts import run

FIXTURE=Path(__file__).parent/"fixtures"/"sec_companyfacts_synthetic.json"

def test_offline_sec_report_is_hash_verifiable_and_preserves_accessions(tmp_path):
    report=tmp_path/"provenance.json"
    out=run(320193,"AAPL",user_agent="",output=report,
            tag="EarningsPerShareBasic",source_json=FIXTURE)
    assert out["observation_count"]==2
    assert out["annual_periods_with_different_reported_values"]==1
    assert out["source_sha256_canonical_json"]
    assert out["example_revisions"][0]["accessions"]==[
        "0000000000-24-000001","0000000000-24-000002"]
    assert json.loads(report.read_text())["source_sha256_canonical_json"]==out[
        "source_sha256_canonical_json"]
    repeated=run(320193,"AAPL",user_agent="",output=report,
                 tag="EarningsPerShareBasic",source_json=FIXTURE)
    assert repeated["source_sha256_canonical_json"]==out["source_sha256_canonical_json"]

def test_sec_report_refuses_wrong_cik(tmp_path):
    with pytest.raises(ValueError,match="CIK"):
        run(999,"AAPL",user_agent="",output=tmp_path/"no.json",
            tag="EarningsPerShareBasic",source_json=FIXTURE)
    assert not (tmp_path/"no.json").exists()

def test_sec_report_requires_identity_for_live_download(tmp_path):
    with pytest.raises(ValueError,match="CHRONOS_SEC_USER_AGENT"):
        run(320193,"AAPL",user_agent="",output=tmp_path/"no.json",
            tag="EarningsPerShareBasic")
