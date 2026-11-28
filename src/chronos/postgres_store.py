"""Optional PostgreSQL bitemporal storage backend.

Requires psycopg>=3 and a caller-provided PostgreSQL DSN. This is a separate
storage implementation, not a failover or distributed production database.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from .model import Observation, StoredObservation, utc_time

SCHEMA = """
CREATE TABLE IF NOT EXISTS chronos_observations(
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    instrument TEXT NOT NULL, field TEXT NOT NULL,
    valid_at TIMESTAMPTZ NOT NULL, known_at TIMESTAMPTZ NOT NULL,
    value TEXT NOT NULL, source TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS chronos_pit_idx
    ON chronos_observations(instrument,field,valid_at DESC,known_at DESC,id DESC);
CREATE OR REPLACE FUNCTION chronos_forbid_mutation() RETURNS trigger
LANGUAGE plpgsql AS $chronos$
BEGIN
    RAISE EXCEPTION 'immutable Chronos observation';
END
$chronos$;
DROP TRIGGER IF EXISTS chronos_immutable_update ON chronos_observations;
CREATE TRIGGER chronos_immutable_update BEFORE UPDATE OR DELETE ON chronos_observations
FOR EACH ROW EXECUTE FUNCTION chronos_forbid_mutation();
"""

class PostgresChronosStore:
    def __init__(self, dsn: str) -> None:
        try:
            import psycopg
        except ImportError as exc:
            raise RuntimeError("Install optional postgres extra: pip install '.[postgres]'") from exc
        self._db = psycopg.connect(dsn, autocommit=False)
        self._generation = 0
        try:
            # psycopg does not allow multiple SQL statements with parameters;
            # schema statements have no parameters and are split here.
            for statement in SCHEMA.strip().split(";\n"):
                # PL/pgSQL body must remain intact. Use explicit DDL instead.
                pass
            with self._db.transaction():
                self._db.execute("""CREATE TABLE IF NOT EXISTS chronos_observations (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    instrument TEXT NOT NULL, field TEXT NOT NULL,
                    valid_at TIMESTAMPTZ NOT NULL, known_at TIMESTAMPTZ NOT NULL,
                    value TEXT NOT NULL, source TEXT NOT NULL)""")
                self._db.execute("""CREATE INDEX IF NOT EXISTS chronos_pit_idx
                    ON chronos_observations(instrument,field,valid_at DESC,known_at DESC,id DESC)""")
                self._db.execute("""CREATE OR REPLACE FUNCTION chronos_forbid_mutation()
                    RETURNS trigger LANGUAGE plpgsql AS $$
                    BEGIN RAISE EXCEPTION 'immutable Chronos observation'; END $$""")
                self._db.execute("DROP TRIGGER IF EXISTS chronos_immutable_update ON chronos_observations")
                self._db.execute("""CREATE TRIGGER chronos_immutable_update
                    BEFORE UPDATE OR DELETE ON chronos_observations
                    FOR EACH ROW EXECUTE FUNCTION chronos_forbid_mutation()""")
            self._db.commit()
        except Exception:
            self._db.close()
            raise

    def __enter__(self) -> PostgresChronosStore: return self
    def __exit__(self, *_: object) -> None: self.close()
    def close(self) -> None: self._db.close()
    @property
    def generation(self) -> int: return self._generation

    @staticmethod
    def _row(row: tuple[Any, ...]) -> StoredObservation:
        return StoredObservation(row[0], Observation(row[1],row[2],row[3],row[4],Decimal(row[5]),row[6]))

    def append(self, observation: Observation) -> int:
        with self._db.transaction():
            row=self._db.execute("""INSERT INTO chronos_observations
                (instrument,field,valid_at,known_at,value,source)
                VALUES (%s,%s,%s,%s,%s,%s) RETURNING id""",
                (observation.instrument,observation.field,observation.valid_at,observation.known_at,
                 str(observation.value),observation.source)).fetchone()
        self._db.commit()
        if row is None:
            raise RuntimeError('PostgreSQL INSERT returned no identity')
        self._generation += 1
        return int(row[0])

    def append_many(self, observations: list[Observation]) -> None:
        with self._db.transaction():
            for o in observations:
                self._db.execute("""INSERT INTO chronos_observations
                    (instrument,field,valid_at,known_at,value,source) VALUES (%s,%s,%s,%s,%s,%s)""",
                    (o.instrument,o.field,o.valid_at,o.known_at,str(o.value),o.source))
        self._db.commit()
        self._generation += 1

    def point_in_time(self, instrument: str, field: str, *,
                      valid_at: datetime, as_of: datetime) -> StoredObservation | None:
        row=self._db.execute("""SELECT id,instrument,field,valid_at,known_at,value,source
            FROM chronos_observations WHERE instrument=%s AND field=%s
            AND valid_at<=%s AND known_at<=%s
            ORDER BY valid_at DESC,known_at DESC,id DESC LIMIT 1""",
            (instrument,field,utc_time(valid_at),utc_time(as_of))).fetchone()
        return self._row(row) if row else None

    def history(self, instrument: str, field: str) -> list[StoredObservation]:
        rows=self._db.execute("""SELECT id,instrument,field,valid_at,known_at,value,source
            FROM chronos_observations WHERE instrument=%s AND field=%s
            ORDER BY known_at,valid_at,id""",(instrument,field)).fetchall()
        return [self._row(row) for row in rows]

    def latest_window(self,instrument:str,field:str,*,valid_at:datetime,
                      as_of:datetime,window:int)->Decimal|None:
        if not 1<=window<=1000: raise ValueError("invalid window")
        rows=self._db.execute("""WITH ranked AS (
            SELECT value,valid_at,ROW_NUMBER() OVER
             (PARTITION BY valid_at ORDER BY known_at DESC,id DESC) AS rn
            FROM chronos_observations
            WHERE instrument=%s AND field=%s AND valid_at<=%s AND known_at<=%s)
            SELECT value FROM ranked WHERE rn=1 ORDER BY valid_at DESC LIMIT %s""",
            (instrument,field,utc_time(valid_at),utc_time(as_of),window)).fetchall()
        if not rows:return None
        values=[Decimal(row[0]) for row in rows]
        return sum(values,Decimal(0))/Decimal(len(values)) if window>1 else values[0]

    def count(self) -> int:
        row = self._db.execute("SELECT count(*) FROM chronos_observations").fetchone()
        if row is None:
            raise RuntimeError("PostgreSQL count returned no row")
        return int(row[0])
