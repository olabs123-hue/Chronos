# Chronos architecture and verification

## Storage semantics

A financial observation has a valid_at time (when the value applies) and a known_at time (when it was recorded as available). The immutable SQLite observations table stores every correction as a new row and uses an index over instrument, field, valid_at, known_at and id. A point read selects the latest (valid_at, known_at, id) row meeting both explicit time cutoffs.

## Query pipeline

1. Parse the restricted grammar without eval or SQL injection.
2. Normalize quoted YYYY-MM-DD cutoffs to end-of-day UTC.
3. Push instrument, field, valid_at and known_at predicates into SQLite.
4. Use ROW_NUMBER over valid_at to choose the most recently known revision at each financial valid instant.
5. Take N distinct valid instants and compute a Decimal rolling mean.
6. Optionally cache by local store generation; compare with a slow Python full-history reference.

## Corporate actions

Actions have independent effective_at and known_at timestamps. Stock splits scale historical prices by denominator/numerator, and cash dividends subtract cash values in a limited backward adjustment. Ticker changes can be resolved at a specified cutoff. This is a deliberately simplified learning model, not a full production adjustment engine or a merger model.

## Quality, data and service boundaries

The quality checker uses generic stale-time/gap/outlier thresholds rather than an exchange calendar. SEC companyfacts parsing sets known_at to the end of the filed date as a conservative proxy, not independently verified publication/availability. API is read-only and suitable only for localhost development. Query caching is not cross-process coherent.

## Evidence

The project contains deterministic differential tests, Hypothesis properties, unit/API tests, and a CI workflow. Check Actions for current passes. Do not claim tested features that are not present or quote performance improvements from single-run diagnostics. No public live service is deployed.
