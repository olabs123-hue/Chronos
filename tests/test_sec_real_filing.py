"""One verified actual SEC filing value; explicitly not raw companyfacts JSON."""
import json
from pathlib import Path
from datetime import datetime,time,date,timezone
from decimal import Decimal
from chronos import ChronosStore,Observation,QueryEngine

FIXTURE=Path(__file__).resolve().parents[1]/"examples/data/apple_2024_verified_10k_eps.json"

def test_real_sec_filing_value_obeys_historical_cutoff():
    fact=json.loads(FIXTURE.read_text())
    assert fact["accession"]=="0000320193-24-000123"
    assert fact["source_type"].startswith("MANUALLY TRANSCRIBED")
    o=Observation("AAPL",fact["tag"],
                  datetime.combine(date.fromisoformat(fact["period_end"]),time.max,tzinfo=timezone.utc),
                  datetime.combine(date.fromisoformat(fact["filed"]),time.max,tzinfo=timezone.utc),
                  Decimal(fact["value"]),source=f'SEC 10-K accession {fact["accession"]}; filed-day proxy')
    with ChronosStore() as store:
        store.append(o)
        q=QueryEngine(store)
        assert q.execute('EarningsPerShareBasic(AAPL).as_of("2024-10-31")')=={"AAPL":None}
        assert q.execute('EarningsPerShareBasic(AAPL).as_of("2024-11-01")')=={
            "AAPL":Decimal("6.11")}

def test_annual_entries_rejects_quarterly_periods_and_non_finite_values():
    from examples.sec_real_companyfacts import annual_entries
    data={"facts":{"us-gaap":{"EarningsPerShareBasic":{"units":{"USD/shares":[
        {"start":"2023-10-01","end":"2024-09-28","filed":"2024-11-01","accn":"a","form":"10-K","val":"6.11"},
        {"start":"2024-07-01","end":"2024-09-28","filed":"2024-11-01","accn":"b","form":"10-K","val":"1.60"},
        {"start":"2023-10-01","end":"2024-09-28","filed":"2024-11-01","accn":"c","form":"10-K","val":"NaN"}
    ]}}}}}}
    got=annual_entries(data)
    assert len(got)==1
    assert got[0]["accn"]=="a"
