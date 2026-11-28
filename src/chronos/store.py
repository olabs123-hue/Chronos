"""SQLite-backed append-only bitemporal store."""
from __future__ import annotations
import sqlite3
from pathlib import Path
from datetime import datetime
from decimal import Decimal
from .model import Observation, StoredObservation, utc_time
from .actions import CorporateAction
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
 id INTEGER PRIMARY KEY AUTOINCREMENT, instrument TEXT NOT NULL, field TEXT NOT NULL,
 valid_at TEXT NOT NULL, known_at TEXT NOT NULL, value TEXT NOT NULL, source TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS observations_pit_idx ON observations(instrument,field,valid_at DESC,known_at DESC,id DESC);
CREATE TRIGGER IF NOT EXISTS immutable_obs_update BEFORE UPDATE ON observations
BEGIN SELECT RAISE(ABORT,'immutable observation'); END;
CREATE TRIGGER IF NOT EXISTS immutable_obs_delete BEFORE DELETE ON observations
BEGIN SELECT RAISE(ABORT,'immutable observation'); END;
CREATE TABLE IF NOT EXISTS corporate_actions (
 id INTEGER PRIMARY KEY AUTOINCREMENT, instrument TEXT NOT NULL, kind TEXT NOT NULL,
 effective_at TEXT NOT NULL, known_at TEXT NOT NULL, numerator TEXT NOT NULL,
 denominator TEXT NOT NULL, cash TEXT NOT NULL, new_symbol TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS actions_pit_idx ON corporate_actions(instrument,effective_at,known_at);
CREATE TRIGGER IF NOT EXISTS immutable_action_update BEFORE UPDATE ON corporate_actions
BEGIN SELECT RAISE(ABORT,'immutable corporate action'); END;
CREATE TRIGGER IF NOT EXISTS immutable_action_delete BEFORE DELETE ON corporate_actions
BEGIN SELECT RAISE(ABORT,'immutable corporate action'); END;
"""
def stamp(value:datetime)->str:
    return utc_time(value).isoformat(timespec="microseconds")

class ChronosStore:
    def __init__(self, db_path:str|Path=":memory:") -> None:
        self._db=sqlite3.connect(str(db_path))
        self._db.row_factory=sqlite3.Row
        self._db.executescript(SCHEMA)
        self._generation=0
    def __enter__(self) -> ChronosStore: return self
    def __exit__(self,*_: object) -> None: self.close()
    def close(self) -> None: self._db.close()
    @property
    def generation(self) -> int: return self._generation
    def append(self, observation:Observation)->int:
        with self._db:
            cur=self._db.execute("INSERT INTO observations(instrument,field,valid_at,known_at,value,source) VALUES (?,?,?,?,?,?)",
                (observation.instrument,observation.field,stamp(observation.valid_at),stamp(observation.known_at),str(observation.value),observation.source))
        self._generation+=1
        if cur.lastrowid is None:
            raise RuntimeError('SQLite insert did not return a row id')
        return int(cur.lastrowid)
    def append_many(self,observations:list[Observation])->None:
        records=[(o.instrument,o.field,stamp(o.valid_at),stamp(o.known_at),str(o.value),o.source) for o in observations]
        with self._db:
            self._db.executemany("INSERT INTO observations(instrument,field,valid_at,known_at,value,source) VALUES(?,?,?,?,?,?)",records)
        self._generation+=1
    @staticmethod
    def _parse(row: sqlite3.Row) -> StoredObservation:
        return StoredObservation(int(row["id"]),Observation(str(row["instrument"]),str(row["field"]),
            datetime.fromisoformat(row["valid_at"]),datetime.fromisoformat(row["known_at"]),
            Decimal(row["value"]),str(row["source"])))
    def point_in_time(self,instrument:str,field:str,*,valid_at:datetime,as_of:datetime)->StoredObservation|None:
        row=self._db.execute("""SELECT * FROM observations WHERE instrument=? AND field=? AND
            valid_at<=? AND known_at<=? ORDER BY valid_at DESC,known_at DESC,id DESC LIMIT 1""",
            (instrument,field,stamp(valid_at),stamp(as_of))).fetchone()
        return self._parse(row) if row else None
    def history(self,instrument:str,field:str)->list[StoredObservation]:
        rows=self._db.execute("SELECT * FROM observations WHERE instrument=? AND field=? ORDER BY known_at,valid_at,id",
                              (instrument,field)).fetchall()
        return [self._parse(r) for r in rows]
    def count(self)->int:
        return int(self._db.execute("SELECT count(*) FROM observations").fetchone()[0])
    def explain(self)->list[str]:
        rows=self._db.execute("""EXPLAIN QUERY PLAN SELECT id FROM observations WHERE instrument=?
        AND field=? AND valid_at<=? AND known_at<=? ORDER BY valid_at DESC,known_at DESC,id DESC LIMIT 1""",
        ("DEMO","px","2024-01-01T00:00:00.000000+00:00","2024-01-01T00:00:00.000000+00:00")).fetchall()
        return [str(r["detail"]) for r in rows]
    def latest_window(self,instrument:str,field:str,*,valid_at:datetime,as_of:datetime,window:int)->Decimal|None:
        if not 1<=window<=1000: raise ValueError("invalid window")
        # Keyset pagination visits only the most recent *distinct* valid instants.
        # Each indexed seek returns the newest eligible revision for that instant.
        # The older window-function query ranked ALL eligible rows, even for N=1.
        # Preserve both cutoffs: valid time and when the observation became known.
        cutoff = stamp(valid_at)
        knowledge = stamp(as_of)
        values: list[Decimal] = []
        for position in range(window):
            comparison = "<=" if position == 0 else "<"
            row = self._db.execute(
                "SELECT valid_at,value FROM observations "
                "WHERE instrument=? AND field=? AND valid_at" + comparison +
                "? AND known_at<=? "
                "ORDER BY valid_at DESC,known_at DESC,id DESC LIMIT 1",
                (instrument, field, cutoff, knowledge),
            ).fetchone()
            if row is None:
                break
            values.append(Decimal(row["value"]))
            cutoff = str(row["valid_at"])
        if not values:
            return None
        return (sum(values, Decimal(0)) / Decimal(len(values))
                if window > 1 else values[0])
    def append_action(self,action:CorporateAction)->int:
        from .actions import CorporateAction
        if not isinstance(action,CorporateAction):raise TypeError("expected CorporateAction")
        with self._db:
            cur=self._db.execute("""INSERT INTO corporate_actions
            (instrument,kind,effective_at,known_at,numerator,denominator,cash,new_symbol) VALUES (?,?,?,?,?,?,?,?)""",
            (action.instrument,action.kind,stamp(action.effective_at),stamp(action.known_at),
             str(action.numerator),str(action.denominator),str(action.cash),action.new_symbol))
        self._generation+=1
        if cur.lastrowid is None:
            raise RuntimeError('SQLite insert did not return a row id')
        return int(cur.lastrowid)
    def actions_as_of(self,instrument:str,*,as_of:datetime,through:datetime)->list[CorporateAction]:
        from .actions import CorporateAction
        rows=self._db.execute("""SELECT * FROM corporate_actions WHERE instrument=? AND known_at<=?
            AND effective_at<=? ORDER BY effective_at,known_at,id""",
            (instrument,stamp(as_of),stamp(through))).fetchall()
        return [CorporateAction(r["instrument"],r["kind"],datetime.fromisoformat(r["effective_at"]),
            datetime.fromisoformat(r["known_at"]),Decimal(r["numerator"]),Decimal(r["denominator"]),
            Decimal(r["cash"]),r["new_symbol"]) for r in rows]
    def resolve_symbol(self,instrument:str,*,as_of:datetime,through:datetime)->str:
        current=instrument
        visited=set()
        while current not in visited:
            visited.add(current)
            changes=[a for a in self.actions_as_of(current,as_of=as_of,through=through)
                     if a.kind=="symbol_change"]
            if not changes:return current
            current=changes[-1].new_symbol
        raise ValueError("cyclic symbol change")
