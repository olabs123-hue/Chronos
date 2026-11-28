"""Repeatable synthetic SQLite vs Polars vs pandas point-in-time comparison.

No benchmark is a production SLA. The three execution strategies must produce
exactly equal Decimal answers before timing is reported.
"""
from __future__ import annotations
import argparse,json,platform,random,statistics,time
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path

from chronos import ChronosStore,Observation,QueryEngine
from chronos.parquet_io import export_parquet
from chronos.polars_query import execute_parquet

BASE=datetime(2020,1,1,tzinfo=timezone.utc)

def make_data(rows:int)->list[Observation]:
    rng=random.Random(8472)
    result=[]
    for i in range(rows):
        valid=BASE+timedelta(days=i//20)
        known=valid+timedelta(days=rng.randint(0,20))
        result.append(Observation(f"S{i%20:02d}","px_last",valid,known,
                                  Decimal(rng.randint(50,20000))/100,"SYNTHETIC"))
    return result

def pandas_query(df,cutoff:datetime)->Decimal|None:
    x=df[(df["instrument"]=="S00")&(df["field"]=="px_last")&
         (df["known_at"]<=cutoff)&(df["valid_at"]<=cutoff)]
    if x.empty:return None
    x=x.sort_values(["valid_at","known_at","id"],ascending=[False,False,False])
    vals=x.drop_duplicates("valid_at").head(20)["value"].tolist()
    return sum(vals,Decimal(0))/Decimal(len(vals))

def benchmark(rows:int=10000,rounds:int=3,out:str|Path="benchmark-results/chronos-repeatable.json")->dict:
    import pandas as pd
    if not 100<=rows<=500000 or not 2<=rounds<=20:
        raise ValueError("rows must be 100..500000; rounds 2..20")
    observations=make_data(rows)
    path=Path(out)
    path.parent.mkdir(parents=True,exist_ok=True)
    parquet=path.parent/"chronos-synthetic.parquet"
    with ChronosStore() as store:
        store.append_many(observations)
        export_parquet(store,parquet)
        engine=QueryEngine(store,cache_size=0)
        df=pd.DataFrame([{"id":i+1,"instrument":o.instrument,"field":o.field,
                          "known_at":o.known_at,"valid_at":o.valid_at,"value":o.value}
                         for i,o in enumerate(observations)])
        funcs={"sqlite":[],"polars":[],"pandas":[]}
        cutoffs=[BASE+timedelta(days=d) for d in (70,140,270)]
        for _ in range(rounds):
            for cutoff in cutoffs:
                exp=f'px_last(S00).rolling_mean(20).as_of("{cutoff.date().isoformat()}")'
                # DSL as_of means END of that day, not start of the day.
                end=datetime.combine(cutoff.date(),datetime.max.time(),tzinfo=timezone.utc)
                start=time.perf_counter();sql=engine.execute(exp)["S00"]
                funcs["sqlite"].append(time.perf_counter()-start)
                start=time.perf_counter();polars=execute_parquet(exp,parquet)["S00"]
                funcs["polars"].append(time.perf_counter()-start)
                start=time.perf_counter();pandas=pandas_query(df,end)
                funcs["pandas"].append(time.perf_counter()-start)
                if not sql==polars==pandas:
                    raise AssertionError(f"engine mismatch at {exp}: {sql}, {polars}, {pandas}")
        medians={k:statistics.median(v) for k,v in funcs.items()}
        output={"dataset":"synthetic fictional point-in-time observations",
                "rows":rows,"rounds":rounds,"queries_per_engine":rounds*len(cutoffs),
                "python":platform.python_version(),
                "median_seconds":medians,
                "min_seconds":{k:min(v) for k,v in funcs.items()},
                "max_seconds":{k:max(v) for k,v in funcs.items()},
                "all_answers_equal":True,
                "scope":"Single CI runner and file; no concurrency, I/O isolation or production SLA."}
        path.write_text(json.dumps(output,indent=2,sort_keys=True)+"\n",encoding="utf-8")
        print(json.dumps(output,indent=2,sort_keys=True))
        return output

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--rows",type=int,default=10000)
    p.add_argument("--rounds",type=int,default=3)
    p.add_argument("--output",default="benchmark-results/chronos-repeatable.json")
    args=p.parse_args()
    benchmark(args.rows,args.rounds,args.output)
