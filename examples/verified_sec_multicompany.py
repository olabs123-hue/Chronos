"""Actual SEC 10-K annual basic EPS research demonstration for Apple and Microsoft.

This bundled dataset is manually curated from 2023/2024 official SEC filings,
not a raw SEC companyfacts API download or a proof of restatements.
"""
from __future__ import annotations

import json
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path

from chronos import ChronosStore, Observation, QueryEngine

DATA = Path(__file__).parent / "data"
FILES = {
    "AAPL": DATA / "apple_sec_annual_eps_2023_2024.json",
    "MSFT": DATA / "msft_sec_annual_eps_2023_2024.json",
}


def load_disclosures() -> list[Observation]:
    """Preserve filing, period and accession separately, with no deduplication."""
    results: list[Observation] = []
    for symbol, path in FILES.items():
        document = json.loads(path.read_text(encoding="utf-8"))
        if document["instrument"] != symbol or document["field"] != "EarningsPerShareBasic":
            raise ValueError("Incorrect source identity or annual EPS field")
        for filing in document["filings"]:
            known = datetime.combine(date.fromisoformat(filing["filed"]), time.max, tzinfo=timezone.utc)
            for fact in filing["facts"]:
                valid = datetime.combine(date.fromisoformat(fact["period_end"]), time.max, tzinfo=timezone.utc)
                results.append(Observation(
                    symbol, "EarningsPerShareBasic", valid, known,
                    Decimal(fact["value"]),
                    source=(f"SEC 10-K {filing['accession']} "
                            f"{filing['source_url']} "
                            "filed-day availability proxy"),
                ))
    return results


def main() -> None:
    with ChronosStore() as store:
        store.append_many(load_disclosures())
        query = QueryEngine(store, cache_size=0)
        for cutoff in ("2023-07-26", "2023-07-28", "2023-11-04",
                       "2024-07-31", "2024-11-02"):
            expression = f'EarningsPerShareBasic(AAPL, MSFT).as_of("{cutoff}")'
            print(cutoff, query.execute(expression))
        print("Source count:", store.count())
        print("NOTE: Filing dates are end-of-day UTC knowledge-time proxies.")


if __name__ == "__main__":
    main()
