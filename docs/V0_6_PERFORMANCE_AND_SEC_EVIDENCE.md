# Chronos v0.6 — Indexed point-in-time queries and SEC source evidence

## Query-performance change

The original `ChronosStore.latest_window` used `ROW_NUMBER() OVER (PARTITION BY valid_at...)`
to rank **all eligible financial observations** before returning the latest N
distinct valid dates. On a selective 20-period query this needlessly ranked
thousands of records.

v0.6 executes up to N bounded index seeks. Each seeks the most recent eligible
`valid_at`, orders revisions by `(known_at DESC, id DESC)`, and then uses a strict
`valid_at < prior_valid_at` predicate to skip older versions of the same period.
The existing `observations_pit_idx` composite index supports this access path.
Both `valid_at` and `known_at` constraints remain enforced; original full-ranking
SQL is retained in `benchmarks/large_scale.py` as an independent baseline.

### Measured 100,000- and 1,000,000-row comparison

Source: [GitHub Actions run 46174305778](https://github.com/olabs123-hue/Chronos/actions/runs/46174305778).
One runner, Python 3.12, synthetic 20-instrument dataset, 5 rounds, three
selected date cutoffs per round (15 queries per engine). SQLite query cache
disabled. **All four implementations returned identical Decimal results.**

| Rows | Engine | p50 ms | p95 ms |
|---:|---|---:|---:|
| 100,000 | SQLite old window SQL | 4.242 | 6.452 |
| 100,000 | SQLite bounded indexed seeks | 0.136 | 0.263 |
| 100,000 | pandas | 4.411 | 6.264 |
| 100,000 | Polars | 4.021 | 75.113 |
| 1,000,000 | SQLite old window SQL | 61.898 | 97.556 |
| 1,000,000 | SQLite bounded indexed seeks | 0.204 | 0.313 |
| 1,000,000 | pandas | 28.446 | 47.671 |
| 1,000,000 | Polars | 17.739 | 143.545 |

The ~139.5x indexed-SQLite/pandas median advantage at 1M is **only for this
particular selective query**, with an in-memory SQLite database, warmed file
caches and preloaded pandas frame. It excludes source ingestion, Parquet
generation, concurrency, network and production failure modes. This is NOT
a generally applicable speedup or a service p99 SLA.

Bounded seeks can be worse than vectorized scans for very large windows,
wide symbol selections or poorly indexed predicates; performance must be
assessed per query shape.

## Genuine SEC multi-filing dataset

`examples/data/apple_sec_annual_eps_2023_2024.json` contains **six source-backed
basic EPS disclosures from two actual Apple annual filings**, with filing day
and SEC accession recorded. It is a *manually curated filing-based dataset*,
not a direct SEC companyfacts API export.

- 2023 Form 10-K, accession `0000320193-23-000106`, filed **2023-11-03**:
  FY2023 6.16, FY2022 6.15, FY2021 5.67 USD per share.
  [SEC report](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm)
  and [filing detail](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/0000320193-23-000106-index.htm).
- 2024 Form 10-K, accession `0000320193-24-000123`, filed **2024-11-01**:
  FY2024 6.11, FY2023 6.16, FY2022 6.15 USD per share.
  [SEC report](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm)
  and [filing detail](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/0000320193-24-000123-index.html).

Run `python examples/verified_sec_history.py` or open
`notebooks/verified_sec_two_filing_demo.ipynb`. Historical cutoffs verify
that FY2024 EPS cannot appear before the 2024 filing and that the 2023
comparative EPS is the same in both filings. **No actual restatement is
claimed**; multiple filings for the same period are not necessarily revisions.

The optional `examples/sec_real_companyfacts.py --source-json path.json`
processes a raw original SEC API response offline, validates its CIK and
records SHA-256 over canonical JSON for reproducibility. Live retrieval
still requires an operator-provided legitimate SEC User-Agent. We did not
commit a verified raw SEC companyfacts dataset or establish intraday
disclosure availability.

## Correctness and limitations

- `tests/test_indexed_query.py` compares the new path to the old SQL,
  the Python reference engine and mixed future-known revision histories.
- Earlier tests include 5,000 Hypothesis no-future histories and 1,000
  Hypothesis differential histories, plus 2,000 seeded comparisons.
- The HTTP API remains localhost-only. PostgreSQL's query path still
  uses the previous window-function implementation; the optimization applies
  to SQLite until PostgreSQL is separately profiled.
- The project-wide strict mypy gate, a large validated real SEC API dataset,
  and complete production security are still not established.
