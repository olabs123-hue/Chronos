# Chronos evidence hardening — verified results

## Historical correctness

- 5,000 Hypothesis-generated point-in-time histories (`test_no_future_knowledge`).
- 1,000 Hypothesis-generated optimized-versus-reference histories.
- The original 2,000 seeded differential query comparisons remain.
- These are test cases on generated data, **not a formal proof for all input histories**.

## Type checking

The CI gate runs:

```bash
python -m mypy --follow-imports=silent --ignore-missing-imports --disallow-untyped-defs src/chronos/api.py src/chronos/model.py
```

This is scoped mypy validation, not strict typing of the whole repository.

## Large-dataset performance

Evidence: https://github.com/olabs123-hue/Chronos/actions/runs/46172301210

One GitHub Actions runner, Python 3.12, five rounds × three as-of queries per engine
at each row count. Cached SQL responses disabled; all compared financial values
matched exactly. The results below are **synthetic**.

| Rows | Engine | p50 latency | p95 latency |
|---:|---|---:|---:|
| 100,000 | SQLite | 4.85 ms | 7.33 ms |
| 100,000 | pandas | 4.25 ms | 5.64 ms |
| 100,000 | Polars | 4.44 ms | 89.12 ms |
| 1,000,000 | SQLite | 57.59 ms | 86.56 ms |
| 1,000,000 | pandas | 26.40 ms | 39.31 ms |
| 1,000,000 | Polars | 17.53 ms | 132.11 ms |

Max process RSS observed in these runs: 399,464 KiB (100K) and 993,148 KiB (1M).
Memory figures are process-wide and include ingestion and dataframe materialization;
the benchmark does not isolate engine working-set memory.

Results exclude data generation/import and are not a production performance or
universal speedup claim. The 1M-row Polars p95 was significantly slower than its p50.

## SEC EDGAR evidence

**Directly verified filing:** Apple Inc. FY2024 Form 10-K, accession
`0000320193-24-000123`, filed 2024-11-01, period end 2024-09-28.
Basic EPS for that annual period is **USD 6.11 per share**.

- Primary filing: https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm
- Filing detail: https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/0000320193-24-000123-index.html
- Offline sourced example: `examples/data/apple_2024_verified_10k_eps.json`
- Reproducible notebook: `notebooks/verified_sec_2024_offline.ipynb`
- Optional **live** companyfacts fetch notebook: `notebooks/sec_edgar_real_data.ipynb`

The offline record is **manually transcribed from a real SEC 10-K**, not an SEC
companyfacts API dump. Its cutoff uses 23:59:59 UTC on the *filed date* as a
conservative proxy. An independent live companyfacts import workflow is supplied,
but no machine-generated companyfacts snapshot was committed or independently
reconciled against SEC acceptance logs. No real EPS amendment is asserted.

## Claims that are not supported

- No blanket [X]× improvement on million-row histories.
- No universal no-leak formal proof.
- No repository-wide strict mypy check.
- No live hosted API or continuously updated EDGAR feed.
- No verified restatement of Apple's 2024 earnings.
