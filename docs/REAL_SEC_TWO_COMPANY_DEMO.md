# Verified SEC EDGAR Apple + Microsoft Jupyter demonstration

## Goal and status

This Chronos demonstration uses **actual annual basic EPS values** from
four public SEC Forms 10-K, preserving each fiscal period, filing date,
source accession, and official primary-source filing URL.
These values are manually extracted from primary SEC filings; this is
**not** a machine-downloaded or raw-byte hash-verified SEC companyfacts dataset.

| Security | SEC filing | Filed | Basic EPS by fiscal year (USD/share) |
|---|---|---|---|
| AAPL | [2023 10-K](https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/aapl-20230930.htm) (0000320193-23-000106) | 2023-11-03 | FY2023 6.16, FY2022 6.15, FY2021 5.67 |
| AAPL | [2024 10-K](https://www.sec.gov/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm) (0000320193-24-000123) | 2024-11-01 | FY2024 6.11, FY2023 6.16, FY2022 6.15 |
| MSFT | [2023 10-K](https://www.sec.gov/Archives/edgar/data/789019/000095017023035122/msft-20230630.htm) (0000950170-23-035122) | 2023-07-27 | FY2023 9.72, FY2022 9.70, FY2021 8.12 |
| MSFT | [2024 10-K](https://www.sec.gov/Archives/edgar/data/789019/000095017024087843/msft-20240630.htm) (0000950170-24-087843) | 2024-07-30 | FY2024 11.86, FY2023 9.72, FY2022 9.70 |

SEC filing-index pages confirm filing dates and accession numbers. EPS figures
can be found in the financial statements or the earnings-per-share note.
Disclosure from different filings for the same fiscal period is preserved
as independent immutable records, even when the stated amount does not change.

## Reproduce

```bash
python -m pip install -e '.[dev,api]'
python examples/verified_sec_multicompany.py
python -m pytest -q tests/test_sec_real_multicompany.py tests/test_sec_real_notebook.py
```

Open `notebooks/sec_edgar_apple_microsoft_real_filings.ipynb` in Jupyter.
The notebook executes entirely offline from two real filing-data JSON files
in `examples/data/`; no third-party service or SEC User-Agent is required.
The tests execute every code cell and check the chronological as-of output
against the independent reference evaluator.

## Distinguish this from a raw companyfacts verification run

The **operator-verified real SEC companyfacts snapshot** workflow uses
`CHRONOS_SEC_USER_AGENT` configured as a private Actions repository secret.
That workflow has not been run as part of this notebook addition.
The SEC-data pipeline in `src/chronos/sec_dataset.py` is ready for that
separate provenance exercise; it preserves the raw SEC response bytes and
checks SHA-256 before importing.

**Caveats:** Filed day at 23:59:59 UTC is a knowledge-time proxy, not
proof of a public intraday release. Reported comparative EPS amounts
remain unchanged between these paired filings: these values do **not**
demonstrate a confirmed earnings restatement. Do not market this tiny
12-record dataset as a large SEC companyfacts corpus.
