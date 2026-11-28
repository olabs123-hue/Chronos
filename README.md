# Chronos — Point-in-Time Financial Data & Query Engine

Chronos is an educational Python project for financial observation revisions and historical knowledge-cutoff queries. It is independent of Bloomberg and **not** Bloomberg Query Language (BQL). The example EPS/price values are fictional.

## Features

- Append-only bitemporal SQLite observations with UTC times, exact decimal numbers, and immutable database triggers.
- Historical as-of reads: revisions entered later never rewrite earlier query results.
- Corporate-action records (splits, cash dividends, symbol changes) with effective and knowledge timestamps. Backward price adjustment is opt-in and is **not** a total-return calculation.
- Restricted query grammar with a Python reference evaluator, SQL filter pushdown, last-known revisions per date, rolling means, explanation output, and bounded in-memory caching.
- Data-quality heuristics for stale samples, unexpected date gaps, ratio outliers and revision counts.
- Read-only localhost FastAPI endpoints for query and quality reports.
- Optional SEC EDGAR companyfacts parser and downloader. A filing date is a **day-level proxy** for known-at time, not verified publication time.
- Synthetic pandas benchmark and property-based/differential tests, plus GitHub Actions.

## Install and run

Requires Python 3.10+. Use Python 3.12 for GitHub CI.

~~~bash
python -m venv .venv
# Activate the environment
python -m pip install -e '.[dev,api]'
python -m pytest -q
python -m chronos.cli
uvicorn chronos.api:app --host 127.0.0.1 --port 8000
~~~

Open http://127.0.0.1:8000/docs for the local HTTP API.

### Example

~~~python
from datetime import datetime, timezone
from chronos import ChronosStore, Observation, QueryEngine

def t(s): return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)

with ChronosStore() as store:
    store.append(Observation("AAPL", "eps", t("2023-12-31"), t("2024-02-01"), "2.00"))
    store.append(Observation("AAPL", "eps", t("2023-12-31"), t("2024-04-10"), "1.95"))
    q = QueryEngine(store)
    print(q.execute('eps(AAPL).as_of("2024-03-03")'))  # 2.00
    print(q.execute('eps(AAPL).as_of("2024-05-01")'))  # 1.95
~~~

Example DSL: px_last(AAPL, MSFT).rolling_mean(20).as_of("2024-03-03").

Dates in quoted as_of expressions mean end-of-day UTC; both valid_at and known_at must pass the cutoff. Unknown observations return None. The DSL does not execute Python or arbitrary SQL.

### SEC ingestion (requires Internet access)

~~~bash
python examples/sec_import.py --cik 320193 --symbol AAPL \
  --user-agent 'Researcher YourName contact@example.com' \
  --tag EarningsPerShareBasic --unit USD/shares
~~~

SEC fair-access guidance applies. The importer is opt-in; example earnings values are not real data.

For a synthetic pandas comparison:

~~~bash
python benchmarks/compare.py --rows 10000
~~~

The benchmark checks output equivalence but a **single-run result is not a credible general speed-up claim**.

## Technical limitations

Known-at values supplied by callers cannot be independently verified. SEC filed-day timestamps are only a proxy; late amendments, acceptance timestamps and trading calendars require careful handling. Price adjustments are simplified and cannot represent full corporate mergers or total returns. The SQLite-backed in-memory query cache does **not** invalidate on other processes' writes. API has no authorization, tenant isolation, rate limiting or public TLS and **must not be publicly exposed**.

The project does not implement Polars/Arrow, Parquet, a PostgreSQL backend, arbitrary query expressions, a full valid-interval engine, full corporate merger handling, production deployment or a hosted demo. Those require separate development and testing.

See [architecture notes](docs/ARCHITECTURE.md), unit tests in tests/, and workflow runs under Actions.
