"""Single-run synthetic benchmark; no stable performance claims."""
from __future__ import annotations
import argparse
from datetime import datetime,timedelta,timezone
from time import perf_counter
from decimal import Decimal
from chronos import ChronosStore,Observation,QueryEngine
BASE=datetime(2024,1,1,tzinfo=timezone.utc)

def run(rows:int=10000):
    import pandas as pd
    if not 10<=rows<=200000:raise ValueError("invalid row count")
    records=[Observation("SYM"+str(i%20),"px_last",BASE+timedelta(days=i//20),
              BASE+timedelta(days=i//20+1),str(i%101)) for i in range(rows)]
    expr='px_last(SYM0).rolling_mean(20).as_of("2026-12-31")'
    with ChronosStore() as db:
        db.append_many(records)
        engine=QueryEngine(db,cache_size=0)
        a=perf_counter()
        sql=engine.execute(expr)
        sql_t=perf_counter()-a
        df=pd.DataFrame([dict(instrument=o.instrument,field=o.field,valid_at=o.valid_at,
             known_at=o.known_at,value=o.value,id=i) for i,o in enumerate(records)])
        cutoff=datetime(2026,12,31,23,59,59,999999,tzinfo=timezone.utc)
        a=perf_counter()
        selected=df[(df.instrument=="SYM0") & (df.field=="px_last") &
                    (df.valid_at<=cutoff) & (df.known_at<=cutoff)]
        selected=selected.sort_values(["valid_at","known_at","id"],
                                     ascending=[False,False,False]).drop_duplicates("valid_at").head(20)
        expected=sum(selected.value,Decimal(0))/Decimal(len(selected)) if len(selected) else None
        pandas_t=perf_counter()-a
        assert sql["SYM0"]==expected
        print({"rows":rows,"sqlite_seconds":sql_t,"pandas_seconds":pandas_t,
               "pandas_over_sqlite":pandas_t/sql_t if sql_t else None,
               "caution":"one synthetic run, not a production speedup claim"})
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--rows",type=int,default=10000)
    run(p.parse_args().rows)
