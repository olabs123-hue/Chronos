"""Hypothesis random histories test, requires project dev extras."""
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from hypothesis import given,settings,strategies as st
from chronos import ChronosStore,Observation
BASE=datetime(2024,1,1,tzinfo=timezone.utc)
@settings(max_examples=300,deadline=None)
@given(st.lists(st.tuples(st.integers(-365,365),st.integers(-365,365),
                          st.integers(-100000,100000)),max_size=75),
       st.integers(-365,365),st.integers(-365,365))
def test_no_future_knowledge(raw,v,k):
    records=[Observation("AAPL","eps",BASE+timedelta(days=vd),
             BASE+timedelta(days=kd),Decimal(x)/100) for vd,kd,x in raw]
    valid=BASE+timedelta(days=v)
    known=BASE+timedelta(days=k)
    eligible=[(i,o) for i,o in enumerate(records) if o.valid_at<=valid and o.known_at<=known]
    expected=max(eligible,key=lambda p:(p[1].valid_at,p[1].known_at,p[0]))[1] if eligible else None
    with ChronosStore() as db:
        db.append_many(records)
        result=db.point_in_time("AAPL","eps",valid_at=valid,as_of=known)
    assert (result.observation if result else None)==expected
