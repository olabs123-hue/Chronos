"""Time-based data-quality heuristics, not an exchange-calibrated rules engine."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime,timedelta
from decimal import Decimal
from .store import ChronosStore
from .model import StoredObservation
@dataclass(frozen=True)
class QualityReport:
    instrument:str
    field:str
    stale:bool
    gap_count:int
    outlier_count:int
    revision_count:int
    samples:int
def audit(store:ChronosStore,instrument:str,field:str,*,as_of:datetime,
          max_age:timedelta=timedelta(days=7),expected_gap:timedelta=timedelta(days=4),
          outlier_multiple:Decimal=Decimal("10"))->QualityReport:
    entries=[r for r in store.history(instrument,field)
             if r.observation.known_at<=as_of and r.observation.valid_at<=as_of]
    latest: dict[datetime, StoredObservation] = {}
    for row in entries:
        t=row.observation.valid_at
        old=latest.get(t)
        if old is None or (row.observation.known_at,row.id)>(old.observation.known_at,old.id):
            latest[t]=row
    ordered=[r.observation for _,r in sorted(latest.items())]
    gaps=sum(b.valid_at-a.valid_at>expected_gap for a,b in zip(ordered,ordered[1:]))
    outliers=sum(a.value!=0 and abs(b.value/a.value)>outlier_multiple for a,b in zip(ordered,ordered[1:]))
    return QualityReport(instrument,field,not ordered or as_of-ordered[-1].valid_at>max_age,
                         gaps,outliers,len(entries)-len(ordered),len(ordered))
