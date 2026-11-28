"""Independent PostgreSQL, Parquet and Polars acceptance tests."""
import os
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path
import pytest
from chronos import ChronosStore,Observation,QueryEngine
from chronos.parquet_io import export_parquet,import_parquet

def t(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)

OBS=[
    Observation("AAPL","eps",t("2023-12-31"),t("2024-02-01"),"2.000"),
    Observation("AAPL","eps",t("2023-12-31"),t("2024-04-10"),"1.950"),
    Observation("AAPL","eps",t("2022-12-31"),t("2023-02-01"),"1.50"),
    Observation("MSFT","eps",t("2023-12-31"),t("2024-02-03"),"3.15"),
]

def test_parquet_round_trip(tmp_path):
    file=tmp_path/"facts.parquet"
    with ChronosStore() as original:
        original.append_many(OBS)
        assert export_parquet(original,file)==len(OBS)
    with ChronosStore() as copy:
        assert import_parquet(copy,file)==len(OBS)
        assert copy.count()==len(OBS)
        assert [r.observation for r in copy.history("AAPL","eps")]==[
            r for r in sorted(
                [r for r in OBS if r.instrument=="AAPL"],
                key=lambda o:(o.known_at,o.valid_at))]
        assert QueryEngine(copy).execute('eps(AAPL, MSFT).as_of("2024-03-03")')=={
            "AAPL":Decimal("2.000"),"MSFT":Decimal("3.15")}

def test_parquet_rejects_untrusted_schema(tmp_path):
    import pyarrow as pa
    import pyarrow.parquet as pq
    file=tmp_path/"wrong.parquet"
    pq.write_table(pa.table({"instrument":["AAPL"],"value":["9999"]}),file)
    with ChronosStore() as db:
        with pytest.raises(ValueError,match="schema"):
            import_parquet(db,file)
        assert db.count()==0

def test_polars_arrow_equivalence_on_parquet(tmp_path):
    import polars as pl
    from chronos.polars_query import execute_parquet,explain_parquet
    file=tmp_path/"truth.parquet"
    with ChronosStore() as db:
        db.append_many(OBS)
        export_parquet(db,file)
        expected=QueryEngine(db).execute('eps(AAPL).as_of("2024-03-03")')["AAPL"]
    frame=pl.scan_parquet(str(file)).filter(
        (pl.col("instrument")=="AAPL") & (pl.col("field")=="eps") &
        (pl.col("valid_at")<="2024-03-03T23:59:59.999999+00:00") &
        (pl.col("known_at")<="2024-03-03T23:59:59.999999+00:00"))
    ordered=frame.sort(["valid_at","known_at"],descending=True).limit(1).collect()
    assert Decimal(ordered["value"][0])==expected
    assert execute_parquet('eps(AAPL).as_of("2024-03-03")',file)=={"AAPL":expected}
    assert "SCAN" in explain_parquet('eps(AAPL).as_of("2024-03-03")',file).upper()

def test_postgres_matches_sqlite_for_pit_and_revision_queries():
    dsn=os.environ.get("CHRONOS_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("only runs with disposable CI PostgreSQL")
    from chronos.postgres_store import PostgresChronosStore
    import psycopg
    with PostgresChronosStore(dsn) as pg, ChronosStore() as sqlite:
        # Disposable database in CI is not shared with any other project.
        assert pg.count()==0
        pg.append_many(OBS)
        sqlite.append_many(OBS)
        expressions=[
            'eps(AAPL, MSFT).as_of("2024-03-03")',
            'eps(AAPL, MSFT).as_of("2024-05-01")',
            'eps(AAPL).rolling_mean(2).as_of("2024-05-01")',
        ]
        for expr in expressions:
            assert QueryEngine(pg).execute(expr)==QueryEngine(sqlite).execute(expr)
        cutoff=t("2024-03-03")
        assert pg.point_in_time("AAPL","eps",valid_at=t("2023-12-31"),
                                as_of=cutoff).observation.value==Decimal("2.000")
        with pytest.raises(psycopg.Error,match="immutable"):
            pg._db.execute("DELETE FROM chronos_observations")
        pg._db.rollback()
