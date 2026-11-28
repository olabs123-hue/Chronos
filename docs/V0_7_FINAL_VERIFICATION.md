# Chronos v0.7 — Source-verified financial data and package-wide type analysis

## What is implemented

### Package-wide mypy validation

GitHub Actions checks every module under `src/chronos` using:

```bash
python -m mypy --strict --ignore-missing-imports src/chronos
```

This checks all Chronos package modules in `mypy --strict` mode; an
`--ignore-missing-imports` exception remains for optional dependency stubs.
Tests, examples and notebooks are not covered by this package-only gate.

### Reproducible SEC EDGAR companyfacts dataset

The `chronos.sec_dataset` module supports **two real SEC API companyfacts sources**:

- Apple Inc., AAPL, CIK `0000320193`
- Microsoft Corp., MSFT, CIK `0000789019`

Official public endpoint: `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json`.
Annual basic EPS (`us-gaap:EarningsPerShareBasic`, `USD/shares`) is filtered
to Form 10-K/10-K/A reports and 330–380-day durations. Each normalized value
retains its instrument, annual period start/end, filed day, filing form and
SEC accession. Quarterly EPS contexts are excluded.

Download using a genuine identifying contact in the environment:

```bash
python -m pip install -e '.[dev,api]'
export CHRONOS_SEC_USER_AGENT='Your Actual Name contact@yourdomain.com'
python -m chronos.sec_dataset --output evidence/sec-research
```

PowerShell users should use:

```powershell
$env:CHRONOS_SEC_USER_AGENT = 'Your Actual Name contact@yourdomain.com'
python -m chronos.sec_dataset --output evidence/sec-research
```

The operator controls the contact; **do not use a fake identity or hammer SEC**.
The dataset saves the original HTTP response bytes from both SEC APIs
under `raw/`, records a SHA-256 digest for each, and writes `annual-eps.json`
plus a manifest. Later verification re-derives annual values from the raw
responses and rejects modified source files or incorrect CIK identities.

```bash
python -m chronos.sec_dataset --verify evidence/sec-research/manifest.json
python -m chronos.sec_dataset --verify evidence/sec-research/manifest.json --load-db chronos-sec.sqlite3
```

The loader refuses to overwrite an existing database. Its tests use synthetic
SEC-shaped responses with explicit labels; these are not presented as live data.

### Jupyter notebook

`notebooks/sec_companyfacts_multi_company.ipynb` loads/re-verifies the dataset,
executes AAPL/MSFT as-of EPS queries, lists accessions and source hashes, and
compares repeated disclosures of the same annual period. **Repeated comparative
values, or even differences between them, are not by themselves proof of a
formal financial restatement**.

### Knowledge-time caution

SEC companyfacts provide a `filed` *date*, not verified public-release time.
Chronos conservatively converts it to the end of that UTC day.
This is appropriate for a day-level example but not an intraday trading
backtest; acceptance timestamps and trading calendars must be verified separately.

## Evidence boundaries

- CI verifies two-company ingestion and hash validation with synthetic API
  response fixtures; real SEC downloads require an operator's User-Agent.
- The separate two-filing genuine Apple dataset remains available at
  `examples/data/apple_sec_annual_eps_2023_2024.json`.
- A separate manual workflow `.github/workflows/sec-real-dataset.yml` runs the live
  pipeline only after a legitimate `CHRONOS_SEC_USER_AGENT` repository secret
  is configured. It uploads a seven-day research artifact. It is deliberately
  not scheduled and was not exercised in CI without that secret.
- There is no continually hosted SEC feed and the public GitHub Pages demo
  is still a synthetic static page, not a live API.
- The v0.6 ~140x query result applies only to the documented selective query
  and benchmark environment; no general speedup or production SLA is claimed.

## Reproducibility

```bash
python -m pytest -q
python -m mypy --check-untyped-defs --ignore-missing-imports src/chronos
python -m chronos.demo_seed --db chronos-demo.sqlite3
uvicorn chronos.api:app --host 127.0.0.1 --port 8000
```

Additional production security, fully strict typing, a sustained live-data
pipeline and independently verified intraday disclosure timestamps remain
outside the research-prototype scope.
