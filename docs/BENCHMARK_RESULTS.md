# Synthetic point-in-time benchmark evidence

**GitHub Actions run:** https://github.com/olabs123-hue/Chronos/actions/runs/46171124980

Dataset: 10,000 fictional bitemporal observations, one hosted runner, three rounds,
three as-of cutoffs per round, **9 queries per engine**, SQL caching disabled.
All SQLite/Polars/pandas results were compared for exact Decimal equality.

| Engine | Median duration per query |
|---|---:|
| Indexed SQLite | 0.376617 ms |
| pandas filter/sort/reference | 2.031581 ms |
| Polars lazy Parquet snapshot | 2.393236 ms |

Source: machine-readable `chronos-synthetic-benchmarks` artifact in the linked run.
The benchmark starts timing after dataset setup; startup/import, data loading,
snapshot materialization, storage I/O differences, and concurrent requests are excluded.
Polars starts from a Parquet snapshot whereas SQLite reads an in-memory SQLite database;
these measurements do **not** prove universal framework superiority.

Do not quote a generalized x-times speedup without additional calibrated workloads,
multiple independent runners, cold/warm cache controls and measured uncertainty.
