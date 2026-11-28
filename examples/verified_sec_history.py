"""Read the manually verified, multi-filing SEC annual EPS dataset.

No network request is needed; all facts originate from official SEC 10-K
source pages linked in examples/data/apple_sec_annual_eps_2023_2024.json.
Comparative reports repeat values and are *not* automatically restatements.
"""
from __future__ import annotations
import json
from datetime import date,datetime,time,timezone
from decimal import Decimal
from pathlib import Path

from chronos import ChronosStore,Observation,QueryEngine

DATASET=Path(__file__).parent/"data"/"apple_sec_annual_eps_2023_2024.json"

def observations_from_verified_filings(path:Path=DATASET)->list[Observation]:
    document=json.loads(path.read_text(encoding="utf-8"))
    field=document["field"]
    instrument=document["instrument"]
    observations=[]
    for filing in document["filings"]:
        accession=filing["accession"]
        source=filing["source_url"]
        known=datetime.combine(date.fromisoformat(filing["filed"]),time.max,tzinfo=timezone.utc)
        for fact in filing["facts"]:
            valid=datetime.combine(date.fromisoformat(fact["period_end"]),time.max,tzinfo=timezone.utc)
            observations.append(Observation(
                instrument,field,valid,known,Decimal(fact["value"]),
                source=f"SEC Form 10-K accession {accession} {source}; filed-day proxy"))
    return observations

def main()->None:
    print("SEC historical disclosure dataset — verified annual basic EPS")
    with ChronosStore() as db:
        rows=observations_from_verified_filings()
        db.append_many(rows)
        engine=QueryEngine(db)
        for cutoff in ("2023-11-02","2023-11-03","2024-10-31","2024-11-01"):
            expression=f'EarningsPerShareBasic(AAPL).as_of("{cutoff}")'
            print(cutoff,engine.execute(expression)["AAPL"])
        print("Reported revisions, including repeated comparative disclosures:")
        for row in db.history("AAPL","EarningsPerShareBasic"):
            observation=row.observation
            print(observation.valid_at.date(),observation.known_at.date(),
                  observation.value,observation.source)
if __name__=="__main__":
    main()
