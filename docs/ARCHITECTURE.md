# Chronos architecture and verification

## Storage semantics

A financial observation has a valid_at time (when the value applies) and a known_at time (when it was recorded as available). The immutable SQLite observations table stores every correction as a new row and uses an index over instrument, field, valid_at, known_at and id. A point read selects the latest (valid_at, known_at, id) row meeting both explicit time cutoffs.

## Query pipeline

1. Parse the restricted grammar without eval or SQL injection.
2. Normalize quoted YYYY-MM-DD cutoffs to end-of-day UTC.
3. Push instrument, field, valid_at and known_at predicates into SQLite.
4. For SQLite, use up to N bounded composite-index seeks: select the latest eligible `(valid_at, known_at, id)` row and move to strictly earlier `valid_at`, without ranking every eligible record. For PostgreSQL the alternative adapter still uses SQL `ROW_NUMBER` partitioning.
5. Convert at most N resulting values to Decimal and compute the rolling mean. Parquet/Polars analytical snapshots use their own lazy filtering and sorting strategy.
6. Optionally cache by local store generation; compare with a slow Python full-history reference.

## Corporate actions

Actions have independent effective_at and known_at timestamps. Stock splits scale historical prices by denominator/numerator, and cash dividends subtract cash values in a limited backward adjustment. Ticker changes can be resolved at a specified cutoff. The simplified entitlement model also supports cash/stock merger consideration. It is not a full production adjustment, tax or settlement engine.

## Quality, data and service boundaries

The quality checker uses generic stale-time/gap/outlier thresholds rather than an exchange calendar. SEC companyfacts parsing sets known_at to the end of the filed date as a conservative proxy, not independently verified publication/availability. API is read-only and suitable only for localhost development. Query caching is not cross-process coherent.

## Evidence

The project contains deterministic differential tests, Hypothesis properties, unit/API tests, and a CI workflow. Check Actions for current passes. Do not claim tested features that are not present or quote performance improvements from single-run diagnostics. No public live service is deployed.

## v0.6 performance and source data

A reproducible benchmark now compares the original SQLite window query with the bounded-index alternative and independent pandas/Polars paths. The 100K/1M-row measurements and caveats are in [v0.6 evidence](V0_6_PERFORMANCE_AND_SEC_EVIDENCE.md). An offline multi-filing SEC dataset uses **real** annual EPS values from two official Apple 10-K reports; these are repeated comparative disclosures, not asserted restatements. SEC companyfacts live ingestion is a separate opt-in script and requires an identifying contact.
