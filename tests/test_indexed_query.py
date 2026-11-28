"""Regressions for the bounded indexed-seek SQLite query path."""
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import random
from chronos import ChronosStore,Observation,QueryEngine

BASE=datetime(2024,1,1,tzinfo=timezone.utc)

def test_latest_revision_with_many_future_known_rows():
    with ChronosStore() as db:
        db.append(Observation("AAPL","eps",BASE,BASE+timedelta(days=1),"10"))
        # Thousands of revisions that must NOT be known at the cutoff.
        db.append_many([
            Observation("AAPL","eps",BASE,BASE+timedelta(days=10+i),"999")
            for i in range(500)
        ])
        db.append(Observation("AAPL","eps",BASE-timedelta(days=1),
                              BASE+timedelta(days=1),"4"))
        q=QueryEngine(db,cache_size=0)
        expression='eps(AAPL).rolling_mean(2).as_of("2024-01-03")'
        assert q.execute(expression)==q.execute(expression,optimized=False)=={
            "AAPL":Decimal("7")}

def test_latest_window_skips_revisions_and_distinct_valid_times():
    with ChronosStore() as db:
        observations=[]
        for day in range(30):
            for revision in range(7):
                observations.append(Observation("X","px",
                    BASE+timedelta(days=day),
                    BASE+timedelta(days=day+revision+1),
                    str(day*10+revision)))
        db.append_many(observations)
        q=QueryEngine(db,cache_size=0)
        for size in (1,2,5,20,1000):
            for date in ("2024-01-01","2024-01-08","2024-01-20","2024-03-01"):
                expression=f'px(X).rolling_mean({size}).as_of("{date}")'
                assert q.execute(expression)==q.execute(expression,optimized=False)

def test_query_uses_existing_composite_index():
    with ChronosStore() as db:
        plans=db._db.execute("""EXPLAIN QUERY PLAN
            SELECT valid_at,value FROM observations
            WHERE instrument=? AND field=? AND valid_at<=? AND known_at<=?
            ORDER BY valid_at DESC,known_at DESC,id DESC LIMIT 1""",
            ("X","px","2024-02-01T00:00:00.000000+00:00",
             "2024-02-01T00:00:00.000000+00:00")).fetchall()
        details=" ".join(str(r["detail"]) for r in plans).lower()
        assert "observations_pit_idx" in details
        assert "search" in details
        assert "temp b-tree" not in details

def test_new_sql_matches_previous_window_query_on_random_histories():
    from benchmarks.large_scale import legacy_sqlite_window
    rng=random.Random(604)
    with ChronosStore() as db:
        db.append_many([Observation("S00","px_last",
            BASE+timedelta(days=rng.randint(-20,30)),
            BASE+timedelta(days=rng.randint(-20,30)),
            str(rng.randint(-1000,1000)))
            for _ in range(800)])
        for day in range(-20,40):
            instant=BASE+timedelta(days=day)
            expected=legacy_sqlite_window(db,cutoff=instant)
            actual=db.latest_window("S00","px_last",valid_at=instant,as_of=instant,window=20)
            assert actual==expected
