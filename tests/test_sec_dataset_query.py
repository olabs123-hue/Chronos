"""SEC evidence loader parity and no-look-ahead checks on synthetic API shapes."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from decimal import Decimal
from chronos import ChronosStore, QueryEngine
from chronos.sec_dataset import build_dataset, load_verified_evidence, verify_dataset


def _raw(cik: int, old: str, new: str) -> dict:
    return {
        "cik": cik, "entityName": "SYNTHETIC",
        "facts": {"us-gaap": {"EarningsPerShareBasic": {"units": {
            "USD/shares": [
                {"start": "2022-10-01", "end": "2023-09-30",
                 "filed": "2023-11-01", "accn": f"{cik:010d}-23-000001",
                 "form": "10-K", "val": old},
                {"start": "2022-10-01", "end": "2023-09-30",
                 "filed": "2024-11-01", "accn": f"{cik:010d}-24-000001",
                 "form": "10-K/A", "val": new},
            ]}}}}
    }


def test_revalidated_raw_sec_facts_work_in_query_engine(tmp_path: Path) -> None:
    root = tmp_path / "evidence"
    build_dataset(
        user_agent="", output=root,
        companies={"AAPL": 320193, "MSFT": 789019},
        downloaded_documents={
            "AAPL": _raw(320193, "6.16", "6.10"),
            "MSFT": _raw(789019, "9.68", "9.72"),
        },
    )
    with ChronosStore() as store:
        assert load_verified_evidence(root / "manifest.json", store) == 4
        engine = QueryEngine(store, cache_size=0)
        field = "EarningsPerShareBasic"
        expr = lambda cutoff: f'{field}(AAPL, MSFT).as_of("{cutoff}")'
        assert engine.execute(expr("2023-10-31")) == {"AAPL": None, "MSFT": None}
        assert engine.execute(expr("2023-11-02")) == {
            "AAPL": Decimal("6.16"), "MSFT": Decimal("9.68")}
        assert engine.execute(expr("2024-11-02")) == {
            "AAPL": Decimal("6.10"), "MSFT": Decimal("9.72")}
        assert store.history("AAPL", field)[0].observation.source.startswith(
            "SEC companyfacts CIK0000320193 accession"
        )
