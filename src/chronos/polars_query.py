"""Vectorized point-in-time queries over an exported Chronos Parquet snapshot.

This is an opt-in analytical read path. The Parquet snapshot is not transactional
or automatically refreshed when the authoritative SQLite/PostgreSQL store changes.
"""
from __future__ import annotations
from decimal import Decimal
from pathlib import Path
from .query import parse

def execute_parquet(expression:str,path:str|Path)->dict[str,Decimal|None]:
    try:
        import polars as pl
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise RuntimeError("Install optional analytics/parquet extras") from exc
    schema=pq.ParquetFile(str(path)).schema_arrow
    if schema.metadata is None or schema.metadata.get(b"chronos_schema")!=b"observations-v2":
        raise ValueError("Requires Chronos Parquet observations-v2")
    plan=parse(expression)
    cutoff=plan.as_of.isoformat(timespec="microseconds")
    base=pl.scan_parquet(str(path)).filter(
        (pl.col("field")==plan.field) &
        (pl.col("valid_at")<=cutoff) & (pl.col("known_at")<=cutoff) &
        (pl.col("instrument").is_in(list(plan.instruments))))
    results={}
    for symbol in plan.instruments:
        # Revision order is deterministic even if valid and known instants tie.
        revisions=(base.filter(pl.col("instrument")==symbol)
                   .sort(["valid_at","known_at","revision_seq"],descending=[True,True,True])
                   .unique(subset=["valid_at"],keep="first",maintain_order=True)
                   .sort("valid_at",descending=True)
                   .limit(plan.window)
                   .select("value").collect())
        values=[Decimal(value) for value in revisions["value"].to_list()]
        results[symbol]=(sum(values,Decimal(0))/Decimal(len(values))
                         if plan.window>1 else values[0]) if values else None
    return results

def explain_parquet(expression:str,path:str|Path)->str:
    """Readable optimized lazy plan for filter pushdown and row resolution."""
    import polars as pl
    plan=parse(expression)
    cutoff=plan.as_of.isoformat(timespec="microseconds")
    return (pl.scan_parquet(str(path))
            .filter((pl.col("field")==plan.field) &
                    pl.col("instrument").is_in(list(plan.instruments)) &
                    (pl.col("valid_at")<=cutoff) & (pl.col("known_at")<=cutoff))
            .explain(optimized=True))
