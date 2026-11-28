"""Large synthetic bitemporal benchmark with bounded ingestion memory.

The benchmark excludes data generation/import from query timings and compares
SQLite, pandas and Polars for identical Decimal answers on each query.
A Parquet snapshot is materialized once before query timing.
"""
from __future__ import annotations
import argparse,json,platform,random,resource,statistics,time
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path

from chronos import ChronosStore,Observation,QueryEngine
from chronos.polars_query import execute_parquet

BASE=datetime(2020,1,1,tzinfo=timezone.utc)
SYMBOLS=20
BATCH_SIZE=10000

def populate(store:ChronosStore,rows:int)->None:
    rng=random.Random(8472)
    for begin in range(0,rows,BATCH_SIZE):
        block=[]
        for i in range(begin,min(begin+BATCH_SIZE,rows)):
            valid=BASE+timedelta(days=i//SYMBOLS)
            known=valid+timedelta(days=rng.randint(0,20))
            block.append(Observation(f"S{i%SYMBOLS:02d}","px_last",valid,known,
                                     Decimal(rng.randint(50,20000))/100,"SYNTHETIC"))
        store.append_many(block)

def stream_parquet(store:ChronosStore,path:Path)->None:
    import pyarrow as pa
    import pyarrow.parquet as pq
    fields=["revision_seq","instrument","field","valid_at","known_at","value","source"]
    schema=pa.schema([pa.field("revision_seq",pa.int64(),nullable=False)]+[
        pa.field(name,pa.string(),nullable=False) for name in fields[1:]],
        metadata={b"chronos_schema":b"observations-v2",
                  b"semantics":b"append-only UTC ISO8601; decimal string exact"})
    cursor=store._db.execute("""SELECT id,instrument,field,valid_at,known_at,value,source
                              FROM observations ORDER BY id""")
    with pq.ParquetWriter(path,schema,compression="zstd") as writer:
        while batch:=cursor.fetchmany(BATCH_SIZE):
            records=[dict(zip(fields,(int(row[0]),)+tuple(str(v) for v in row[1:])))
                     for row in batch]
            writer.write_table(pa.Table.from_pylist(records,schema=schema))

def legacy_sqlite_window(store:ChronosStore,*,cutoff:datetime)->Decimal|None:
    """Old full-history window ranking: used only as a measured baseline."""
    from chronos.store import stamp
    rows=store._db.execute("""WITH ranked AS (
        SELECT value,valid_at,ROW_NUMBER() OVER (
            PARTITION BY valid_at ORDER BY known_at DESC,id DESC
        ) AS rn
        FROM observations
        WHERE instrument=? AND field=? AND valid_at<=? AND known_at<=?
    ) SELECT value FROM ranked WHERE rn=1 ORDER BY valid_at DESC LIMIT ?""",
        ("S00","px_last",stamp(cutoff),stamp(cutoff),20)).fetchall()
    values=[Decimal(row["value"]) for row in rows]
    return sum(values,Decimal(0))/Decimal(len(values)) if values else None

def summarize(values:list[float])->dict[str,float]:
    ordered=sorted(values)
    p95_index=max(0,int((0.95*len(ordered)+0.999999))-1)
    return {"p50_ms":1000*statistics.median(ordered),
            "p95_ms":1000*ordered[p95_index],
            "min_ms":1000*ordered[0],
            "max_ms":1000*ordered[-1]}

def benchmark(rows:int,rounds:int,out:Path)->dict:
    if not 1000<=rows<=1_000_000 or not 3<=rounds<=20:
        raise ValueError("rows must be 1000..1000000 and rounds 3..20")
    import pandas as pd
    out.parent.mkdir(parents=True,exist_ok=True)
    parquet=out.parent/f"chronos-{rows}-synthetic.parquet"
    start_setup=time.perf_counter()
    with ChronosStore() as store:
        populate(store,rows)
        assert store.count()==rows
        stream_parquet(store,parquet)
        frame=pd.read_parquet(parquet)
        frame["known_at"]=pd.to_datetime(frame["known_at"],utc=True)
        frame["valid_at"]=pd.to_datetime(frame["valid_at"],utc=True)
        engine=QueryEngine(store,cache_size=0)
        last=max(10,rows//SYMBOLS)
        offsets=[last//4,last//2,(3*last)//4]
        samples={"sqlite":[],"sqlite_window_legacy":[],"pandas":[],"polars":[]}
        cutoff_dates=[(BASE+timedelta(days=day)).date().isoformat() for day in offsets]
        setup_s=time.perf_counter()-start_setup

        for iteration in range(rounds):
            for day in cutoff_dates:
                expression=f'px_last(S00).rolling_mean(20).as_of("{day}")'
                cutoff=datetime.fromisoformat(day).replace(tzinfo=timezone.utc)+timedelta(days=1)-timedelta(microseconds=1)
                started=time.perf_counter()
                sqlite_result=engine.execute(expression)["S00"]
                samples["sqlite"].append(time.perf_counter()-started)
                started=time.perf_counter()
                legacy_result=legacy_sqlite_window(store,cutoff=cutoff)
                samples["sqlite_window_legacy"].append(time.perf_counter()-started)
                started=time.perf_counter()
                polars_result=execute_parquet(expression,parquet)["S00"]
                samples["polars"].append(time.perf_counter()-started)
                started=time.perf_counter()
                filtered=frame[(frame["instrument"]=="S00")&(frame["field"]=="px_last")&
                               (frame["valid_at"]<=cutoff)&(frame["known_at"]<=cutoff)]
                latest=filtered.sort_values(["valid_at","known_at","revision_seq"],
                              ascending=[False,False,False]).drop_duplicates("valid_at").head(20)
                nums=[Decimal(v) for v in latest["value"].to_list()]
                pandas_result=(sum(nums,Decimal(0))/Decimal(len(nums))) if nums else None
                samples["pandas"].append(time.perf_counter()-started)
                if not sqlite_result==legacy_result==polars_result==pandas_result:
                    raise AssertionError(f"Different answers: {expression}")

    output={"rows":rows,"rounds":rounds,"queries_per_engine":3*rounds,
            "cutoff_dates":cutoff_dates,"query":"px_last(S00).rolling_mean(20).as_of(date)",
            "python":platform.python_version(),
            "synthetic":True,"exact_decimal_equivalence":True,"cache":"SQLite query cache disabled",
            "sqlite_strategy":"bounded indexed seeks vs original full-history ROW_NUMBER ranking",
            "summary":{engine:summarize(timings) for engine,timings in samples.items()},
            "peak_process_rss_kib_linux":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "dataset_setup_seconds_excluded":setup_s,
            "limits":"One runner; warm file caches, no concurrent users, no production SLA."}
    out.write_text(json.dumps(output,sort_keys=True,indent=2)+"\n")
    print(json.dumps(output,indent=2))
    return output

def main()->None:
    p=argparse.ArgumentParser()
    p.add_argument("--rows",type=int,default=100_000)
    p.add_argument("--rounds",type=int,default=5)
    p.add_argument("--output",type=Path,default=Path("benchmark-results/large-scale.json"))
    a=p.parse_args()
    benchmark(a.rows,a.rounds,a.output)
if __name__=="__main__":
    main()
