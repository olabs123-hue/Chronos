"""Offline SEC schema and no-look-ahead regression checks; fixture is SYNTHETIC."""
from pathlib import Path
from datetime import datetime,timezone
from decimal import Decimal
import json
from chronos.sec import observations_from_companyfacts
from chronos import ChronosStore,QueryEngine

FIXTURE=Path(__file__).parent/"fixtures"/"sec_companyfacts_synthetic.json"

def test_edgar_companyfacts_preserves_filed_day_revision_history():
    document=json.loads(FIXTURE.read_text())
    rows=observations_from_companyfacts(document,taxonomy="us-gaap",tag="EarningsPerShareBasic",
                                         unit="USD/shares",instrument="AAPL")
    assert len(rows)==3
    assert all("filed-day proxy" in r.source for r in rows)
    with ChronosStore() as db:
        db.append_many(rows)
        engine=QueryEngine(db)
        assert engine.execute('EarningsPerShareBasic(AAPL).as_of("2024-03-03")')=={
            "AAPL":Decimal("2.0")}
        assert engine.execute('EarningsPerShareBasic(AAPL).as_of("2024-05-01")')=={
            "AAPL":Decimal("1.95")}
        assert engine.execute('EarningsPerShareBasic(AAPL).as_of("2024-01-01")')=={
            "AAPL":Decimal("1.5")}

def test_invalid_companyfacts_values_are_rejected():
    d=json.loads(FIXTURE.read_text())
    sample=d["facts"]["us-gaap"]["EarningsPerShareBasic"]["units"]["USD/shares"]
    sample.append({"end":"2024-12-31","filed":"2025-02-01","val":"NaN"})
    sample.append({"end":"not-a-date","filed":"2025-02-01","val":"100"})
    rows=observations_from_companyfacts(d,taxonomy="us-gaap",tag="EarningsPerShareBasic",
                                         unit="USD/shares",instrument="AAPL")
    assert len(rows)==3

def test_filed_day_end_is_not_intraday_disclosure_proof():
    d=json.loads(FIXTURE.read_text())
    rows=observations_from_companyfacts(d,taxonomy="us-gaap",tag="EarningsPerShareBasic",
                                         unit="USD/shares",instrument="AAPL")
    assert all(r.known_at.tzinfo==timezone.utc for r in rows)
    assert all((r.known_at.hour,r.known_at.minute,r.known_at.second)==(23,59,59) for r in rows)
