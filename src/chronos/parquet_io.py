"""Optional Parquet interchange for immutable observation histories.

This is an explicit export/import boundary, not a transactional Parquet engine.
Importing the same file twice deliberately creates additional immutable revisions.
"""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from decimal import Decimal
from typing import Any
from .model import Observation
from .store import ChronosStore

COLUMNS=("instrument","field","valid_at","known_at","value","source")
EXPORT_COLUMNS=("revision_seq",)+COLUMNS

def _arrow() -> tuple[Any, Any]:
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise RuntimeError("Install the parquet extra: pip install '.[parquet]'") from exc
    return pa,pq

def export_parquet(store:ChronosStore,path:str|Path)->int:
    """Export all current SQLite observation rows with no destructive rewriting."""
    pa,pq=_arrow()
    data=store._db.execute("""SELECT id,instrument,field,valid_at,known_at,value,source
                              FROM observations ORDER BY id""").fetchall()
    rows=[{"revision_seq":int(row["id"]),**{field:str(row[field]) for field in COLUMNS}} for row in data]
    schema=pa.schema([pa.field("revision_seq",pa.int64(),nullable=False)]+[pa.field(field,pa.string(),nullable=False) for field in COLUMNS],
                     metadata={b"chronos_schema":b"observations-v2",
                               b"semantics":b"append-only UTC ISO8601; decimal string exact"})
    table=pa.Table.from_pylist(rows,schema=schema)
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    pq.write_table(table,path,compression="zstd")
    return len(rows)

def import_parquet(store:ChronosStore,path:str|Path,*,max_rows:int=1_000_000)->int:
    pa,pq=_arrow()
    if not 1<=max_rows<=10_000_000:raise ValueError("invalid row limit")
    parquet=pq.ParquetFile(str(path))
    if parquet.metadata.num_rows>max_rows:raise ValueError("Parquet row limit exceeded")
    schema=parquet.schema_arrow
    if schema.metadata is None or schema.metadata.get(b"chronos_schema")!=b"observations-v2":
        raise ValueError("Unsupported Chronos parquet schema")
    if schema.names!=list(EXPORT_COLUMNS):raise ValueError("Unexpected parquet columns")
    data=parquet.read().to_pylist()
    records=[Observation(row["instrument"],row["field"],datetime.fromisoformat(row["valid_at"]),
               datetime.fromisoformat(row["known_at"]),Decimal(row["value"]),row["source"])
             for row in data]
    store.append_many(records) # validate all rows first; transaction inserts all or none
    return len(records)
