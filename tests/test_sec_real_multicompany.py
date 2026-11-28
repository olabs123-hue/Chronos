"""Real, sourced SEC 10-K research regression (not live companyfacts ingestion)."""
from __future__ import annotations

from datetime import timezone
from decimal import Decimal
import json

from chronos import ChronosStore, QueryEngine
from examples.verified_sec_multicompany import FILES, load_disclosures


def test_two_company_real_sec_eps_cutoff_queries() -> None:
    rows = load_disclosures()
    assert len(rows) == 12
    assert {r.instrument for r in rows} == {"AAPL", "MSFT"}
    assert all(r.known_at.tzinfo == timezone.utc for r in rows)
    assert all("SEC 10-K" in r.source for r in rows)
    with ChronosStore() as store:
        store.append_many(rows)
        engine = QueryEngine(store, cache_size=0)
        expect = [
            ("2023-07-26", None, None),
            ("2023-07-28", None, Decimal("9.72")),
            ("2023-11-04", Decimal("6.16"), Decimal("9.72")),
            ("2024-07-31", Decimal("6.16"), Decimal("11.86")),
            ("2024-11-02", Decimal("6.11"), Decimal("11.86")),
        ]
        for cutoff, aapl, msft in expect:
            expr = f'EarningsPerShareBasic(AAPL, MSFT).as_of("{cutoff}")'
            actual = engine.execute(expr)
            assert actual == {"AAPL": aapl, "MSFT": msft}
            assert actual == engine.execute(expr, optimized=False)


def test_real_sec_filing_provenance_and_comparatives() -> None:
    for symbol, path in FILES.items():
        document = json.loads(path.read_text(encoding="utf-8"))
        assert document["instrument"] == symbol
        assert len(document["filings"]) == 2
        assert all(f["source_url"].startswith("https://www.sec.gov/Archives/edgar/")
                   for f in document["filings"])
        assert all(len(f["accession"]) == 20 for f in document["filings"])
        assert sum(len(f["facts"]) for f in document["filings"]) == 6
        by_period = {}
        for filing in document["filings"]:
            for fact in filing["facts"]:
                by_period.setdefault(fact["period_end"], []).append(fact["value"])
        # Two repeated comparative years retain the SAME reported EPS.
        assert sum(len(values) >= 2 for values in by_period.values()) == 2
        assert all(len(set(values)) == 1 for values in by_period.values())
