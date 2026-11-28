"""Two genuinely sourced SEC annual reports (not synthetic companyfacts)."""
import json
from pathlib import Path
from decimal import Decimal
from datetime import datetime,timezone
from chronos import ChronosStore,QueryEngine
from examples.verified_sec_history import DATASET,observations_from_verified_filings

def test_verified_sec_multi_filing_eps_history():
    document=json.loads(DATASET.read_text(encoding="utf-8"))
    assert len(document["filings"])==2
    assert {f["accession"] for f in document["filings"]}=={
        "0000320193-23-000106","0000320193-24-000123"}
    rows=observations_from_verified_filings()
    assert len(rows)==6
    assert all("SEC Form 10-K accession" in row.source for row in rows)
    with ChronosStore() as db:
        db.append_many(rows)
        engine=QueryEngine(db)
        assert engine.execute('EarningsPerShareBasic(AAPL).as_of("2023-11-02")')=={
            "AAPL":None}
        assert engine.execute('EarningsPerShareBasic(AAPL).as_of("2023-11-03")')=={
            "AAPL":Decimal("6.16")}
        assert engine.execute('EarningsPerShareBasic(AAPL).as_of("2024-10-31")')=={
            "AAPL":Decimal("6.16")}
        assert engine.execute('EarningsPerShareBasic(AAPL).as_of("2024-11-01")')=={
            "AAPL":Decimal("6.11")}
        # The FY2023 amount appears in BOTH filings, same value:
        revisions=[r for r in db.history("AAPL","EarningsPerShareBasic")
                   if r.observation.valid_at.date().isoformat()=="2023-09-30"]
        assert len(revisions)==2
        assert {r.observation.value for r in revisions}=={Decimal("6.16")}
        # Repeated comparative values are not proof of a restatement.
        assert all("proxy" in r.observation.source for r in revisions)
        assert engine.execute('EarningsPerShareBasic(AAPL).rolling_mean(2).as_of("2024-11-01")')=={
            "AAPL":Decimal("6.135")}

def test_two_sec_filings_have_distinct_valid_and_known_times():
    rows=observations_from_verified_filings()
    assert {r.known_at.date().isoformat() for r in rows}=={
        "2023-11-03","2024-11-01"}
    assert {r.valid_at.date().isoformat() for r in rows}=={
        "2021-09-25","2022-09-24","2023-09-30","2024-09-28"}
