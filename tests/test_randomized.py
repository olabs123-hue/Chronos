"""2,000 seeded differential comparisons against the reference evaluator."""
import random
from datetime import datetime,timedelta,timezone
from chronos import ChronosStore,Observation,QueryEngine
BASE=datetime(2024,1,1,tzinfo=timezone.utc)
def test_randomized_reference_equivalence():
    rng=random.Random(20261128)
    with ChronosStore() as db:
        records=[Observation(rng.choice(("AAPL","MSFT","IBM")),"px_last",
             BASE+timedelta(days=rng.randint(-50,50)),BASE+timedelta(days=rng.randint(-50,50)),
             str(rng.randint(1,1000))) for _ in range(450)]
        db.append_many(records)
        q=QueryEngine(db)
        for _ in range(2000):
            n=rng.randint(1,30)
            day=f'2024-{rng.randint(1,3):02d}-{rng.randint(1,28):02d}'
            expr=f'px_last(AAPL, MSFT, IBM).rolling_mean({n}).as_of("{day}")'
            assert q.execute(expr)==q.execute(expr,optimized=False)
