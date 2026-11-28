"""Fictional demonstration: no information from future revisions."""
from datetime import datetime,timezone
from chronos import ChronosStore,Observation
def d(s):return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)
with ChronosStore() as db:
    db.append(Observation("AAPL","eps",d("2023-12-31"),d("2024-02-01"),"2.00"))
    db.append(Observation("AAPL","eps",d("2023-12-31"),d("2024-04-10"),"1.95"))
    for at in ("2024-03-03","2024-05-01"):
        r=db.point_in_time("AAPL","eps",valid_at=d("2023-12-31"),as_of=d(at))
        print(at,r.observation.value if r else None)
