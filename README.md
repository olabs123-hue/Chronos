# Chronos — Point-in-Time Financial Data & Query Engine

Chronos is an independent educational Python project for financial observation revisions and historical knowledge-cutoff queries. Its seeded example EPS/price values are fictional.

## Standalone research dashboard

Chronos has its own local web interface; it does not call TradeLoop or another application. The Python package includes the HTML dashboard, the FastAPI backend, SQLite data store, and seed command.

~~~bash
python -m pip install -e '.[dev,api]'
python -m chronos.demo_seed --db chronos-demo.sqlite3
# Windows PowerShell:
$env:CHRONOS_DB = "chronos-demo.sqlite3"
# macOS / Linux: export CHRONOS_DB=chronos-demo.sqlite3
uvicorn chronos.api:app --host 127.0.0.1 --port 8000
~~~

Open **http://127.0.0.1:8000/** for the dashboard. Available sections: Overview, Query Lab, Revision Explorer, Corporate Actions, and Data Quality. The seeded records are explicitly **fictional**, including securities identified by familiar ticker symbols. Every dashboard endpoint is read-only. The seed command refuses to overwrite an existing database.

Run its integration tests with:

~~~bash
python -m pytest tests/test_dashboard.py -q
~~~

**Security:** The app is for localhost exploration only. It has no authorization, rate limits, per-user access control or independent security assessment. Do not bind it to 0.0.0.0, put it on a public Render service, or expose your real datasets. A public read-only synthetic static preview would require a separate reviewed release.

## Verification upgrade: real SEC evidence and million-row tests

- **Real SEC filing:** verified Apple FY2024 10-K basic EPS (USD 6.11), accession `0000320193-24-000123`. This is a transcribed fact from an actual filing, not a claimed amendment or scraped companyfacts snapshot.
- **Historical correctness:** 5,000 Hypothesis no-future histories, 1,000 Hypothesis differential histories, and 2,000 deterministic comparisons.
- **Typed API:** CI runs scoped mypy checking for `api.py` and `model.py` (not project-wide strict typing).
- **Benchmarks:** 100,000 and 1,000,000-row synthetic comparisons with p50/p95, exact answers and measured process RSS. SQLite was *slower* than pandas on the 1M-row benchmark; no universal speedup is claimed.
- **Notebooks:** `notebooks/verified_sec_2024_offline.ipynb` runs without network on the sourced filing, while `notebooks/sec_edgar_real_data.ipynb` fetches real companyfacts using an operator-provided SEC contact identity.

Full evidence and limitations: [verified report](docs/EVIDENCE_VERIFICATION_2026_11_28.md).
## v0.6: Indexed historical queries and verified SEC filing history

Chronos now uses **bounded composite-index seeks** in SQLite to retrieve the
most recent eligible observation at each required valid instant, avoiding
full-history window ranking for small rolling windows. At 1M **synthetic**
rows the measured median was **0.204 ms**, versus **61.898 ms** for the
previous SQL plan, **28.446 ms** for pandas, and **17.739 ms** for Polars,
on one narrowly defined 20-period query. These are **not general speedup
guarantees**. All four results matched exactly.

The project also includes a **real, source-linked six-record annual EPS
history** from Apple's 2023 and 2024 SEC 10-K filings. These repeated
comparatives are genuine disclosures, not evidence of actual restatements.
To explore the historical cutoffs, run:

~~~bash
python examples/verified_sec_history.py
~~~

Or open `notebooks/verified_sec_two_filing_demo.ipynb`.
Read [v0.6 measured evidence and limitations](docs/V0_6_PERFORMANCE_AND_SEC_EVIDENCE.md).
## v0.7: Reproducible SEC companyfacts and package-wide type checks

Chronos now includes an **operator-run, two-company SEC companyfacts research
pipeline** for Apple (CIK 320193) and Microsoft (CIK 789019). It downloads
genuine raw SEC API responses using the operator's identifying User-Agent,
derives annual basic EPS observations with source accession and filing dates,
records SHA-256 source digests, and validates those digests before loading
observations into a new SQLite research database.

```bash
python -m pip install -e '.[dev,api]'
# Set CHRONOS_SEC_USER_AGENT to your real SEC contact identity first
python -m chronos.sec_dataset --output evidence/sec-research
python -m chronos.sec_dataset --verify evidence/sec-research/manifest.json
python -m chronos.sec_dataset --verify evidence/sec-research/manifest.json --load-db chronos-sec.sqlite3
```

Notebook: [`notebooks/sec_companyfacts_multi_company.ipynb`](notebooks/sec_companyfacts_multi_company.ipynb).
Full reproducibility, Windows PowerShell commands and limitations:
[v0.7 verification guide](docs/V0_7_FINAL_VERIFICATION.md).

**Note:** CI uses synthetic companyfacts fixtures. A real two-filing Apple
example is also included, but the live two-company SEC download requires
an actual operator identity and was not run as part of CI. Filed dates
are used as a conservative end-of-day UTC proxy, not intraday availability.

Every Python package module is checked by mypy with
`--strict --ignore-missing-imports` (optional third-party stub exception).
## Verified public SEC EDGAR notebook — Apple and Microsoft

An **offline, executable Jupyter demo with real SEC 10-K figures** is available
at [`notebooks/sec_edgar_apple_microsoft_real_filings.ipynb`](notebooks/sec_edgar_apple_microsoft_real_filings.ipynb).
It uses 12 sourced basic-EPS disclosures from four actual 2023–2024 SEC
filings across Apple and Microsoft, preserving the primary SEC filing URLs,
accession IDs, filed-day cutoffs and historical values.

```bash
python examples/verified_sec_multicompany.py
python -m pytest tests/test_sec_real_multicompany.py tests/test_sec_real_notebook.py -q
```

**Scope:** these are manually curated real SEC filings, **not** a raw SEC
companyfacts API download or byte-level hash-verified SEC response.
See [primary sources and limits](docs/REAL_SEC_TWO_COMPANY_DEMO.md).
The separate private-secret-backed live SEC companyfacts workflow
still requires a successful operator-run execution.
## Features

- Append-only bitemporal SQLite and optional PostgreSQL observations with UTC times, exact decimal numbers, and database mutation guards.
- Historical as-of reads: revisions entered later never rewrite earlier query results.
- Corporate-action records (splits, cash dividends, symbol changes and simplified merger entitlements) with effective and knowledge timestamps. Backward price adjustment is opt-in and is **not** a total-return calculation.
- Restricted query grammar with a Python reference evaluator, SQL filter pushdown, bounded indexed SQLite seeks, rolling means, explanation output, and bounded in-memory caching.
- Data-quality heuristics for stale samples, unexpected date gaps, ratio outliers and revision counts.
- Read-only localhost FastAPI endpoints for query, revision history, corporate actions, dataset overview and quality reports.
- Self-contained responsive local research dashboard and deterministic fictional seed dataset.
- Optional SEC EDGAR companyfacts parser and downloader. A filing date is a **day-level proxy** for known-at time, not verified publication time.
- Schema-checked Parquet history interchange and Polars lazy point-in-time analytics.
- Repeated correctness-gated SQLite/Polars/pandas benchmarks, plus property-based/differential tests.
- Standalone synthetic-only public static preview with no backend requests.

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

## Independent backend and analytics development (v0.4)

Optional PostgreSQL backend: install with `python -m pip install -e '.[postgres]'`, then import `PostgresChronosStore` from `chronos.postgres_store`. Its historical query behavior is tested against SQLite using disposable PostgreSQL 16 in CI. It does not yet persist corporate-action events and is not a high-availability database.

Optional Parquet and Polars: install with `python -m pip install -e '.[parquet,analytics]'`. Export an SQLite observation history with `chronos.parquet_io.export_parquet(store, path)` and query a versioned snapshot using `chronos.polars_query.execute_parquet(expression, path)`. Parquet snapshots are immutable files, **not live database replicas**; reimporting a snapshot adds new records.

Repeated synthetic comparison: run `python benchmarks/repeatable.py --rows 10000 --rounds 3`. It compares SQLite, Polars and pandas answers first and outputs a JSON report of multiple timed cohorts. No result establishes production speed or latency.

The `site/index.html` public preview uses fictional figures only, with no API calls or personal data. The localhost FastAPI dashboard is separate and must not be exposed on the Internet.

Merger entitlements are modeled as simplified share/cash conversions; production corporate-action accounting and tax treatment remain outside scope.

## Technical limitations

Known-at values supplied by callers cannot be independently verified. SEC filed-day timestamps are only a proxy; late amendments, acceptance timestamps and trading calendars require careful handling. Price adjustments are simplified and cannot represent full corporate mergers or total returns. The SQLite-backed in-memory query cache does **not** invalidate on other processes' writes. API has no authorization, tenant isolation, rate limiting or public TLS and **must not be publicly exposed**.

The project does not implement arbitrary query expressions, a full valid-interval engine, complete real-world merger processing, continuously hosted ingestion, or an authenticated public data API. A public static preview is not a production deployment. Those capabilities require separate development and security review.

See [architecture notes](docs/ARCHITECTURE.md), [release readiness](docs/RELEASE_READINESS.md), unit tests in tests/, and workflow runs under Actions.

## AWS proof-of-concept (not deployed)

An optional, IAM-protected **fictional-data** Lambda/S3/API Gateway/Terraform
blueprint is available in [aws_demo/README.md](aws_demo/README.md). Its
offline tests and CI checks do **not** establish an AWS deployment or live
cloud latency. The localhost-only research API remains private; do not publish
it unchanged. No free-tier or zero-cost claim is made.
