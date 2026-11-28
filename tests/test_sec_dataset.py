"""End-to-end offline SEC evidence tests, no live network access in CI."""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
import pytest
from chronos.sec_dataset import annual_facts, build_dataset, verify_dataset


def _synthetic(cik: int, *, first: str, second: str) -> dict:
    return {
        "cik": cik, "entityName": "SYNTHETIC CI FIXTURE (NOT REAL SEC DATA)",
        "facts": {"us-gaap": {"EarningsPerShareBasic": {"units": {
            "USD/shares": [
                {"start": "2022-10-01", "end": "2023-09-30",
                 "filed": "2023-11-01", "accn": f"{cik:010d}-23-000001",
                 "form": "10-K", "val": first},
                {"start": "2022-10-01", "end": "2023-09-30",
                 "filed": "2024-11-01", "accn": f"{cik:010d}-24-000001",
                 "form": "10-K", "val": second},
                {"start": "2023-07-01", "end": "2023-09-30",
                 "filed": "2023-11-01", "accn": f"{cik:010d}-23-000001",
                 "form": "10-K", "val": "2.00"},
                {"start": "2022-10-01", "end": "2023-09-30",
                 "filed": "2024-11-01", "accn": f"{cik:010d}-24-000001",
                 "form": "10-K", "val": "NaN"},
            ]}}}}
    }


def test_two_company_dataset_and_hash_replay(tmp_path: Path) -> None:
    output = tmp_path / "evidence"
    companies = {"AAPL": 320193, "MSFT": 789019}
    documents = {
        "AAPL": _synthetic(320193, first="6.16", second="6.16"),
        "MSFT": _synthetic(789019, first="9.68", second="9.70"),
    }
    manifest = build_dataset(
        user_agent="", output=output, companies=companies,
        downloaded_documents=documents,
    )
    assert manifest["facts_count"] == 4
    assert {row["symbol"] for row in manifest["companies"]} == {"AAPL", "MSFT"}
    assert verify_dataset(output / "manifest.json") == {
        "companies": 2, "facts": 4, "verified": True
    }
    values = json.loads((output / "annual-eps.json").read_text())
    assert len(values) == 4
    assert {v["value"] for v in values if v["instrument"] == "MSFT"} == {
        "9.68", "9.70"
    }
    with pytest.raises(FileExistsError):
        build_dataset(
            user_agent="", output=output, companies=companies,
            downloaded_documents=documents,
        )


def test_tampered_raw_response_rejected(tmp_path: Path) -> None:
    output = tmp_path / "evidence"
    build_dataset(
        user_agent="", output=output, companies={"AAPL": 320193},
        downloaded_documents={"AAPL": _synthetic(320193, first="1", second="2")},
    )
    raw = next((output / "raw").glob("*.json"))
    raw.write_text(raw.read_text().replace('"val":"1"', '"val":"999"'))
    with pytest.raises(ValueError, match="checksum"):
        verify_dataset(output / "manifest.json")


def test_incorrect_cik_is_rejected() -> None:
    with pytest.raises(ValueError, match="CIK"):
        annual_facts(_synthetic(320193, first="1", second="2"), "MSFT", 789019)


def test_live_fetch_requires_identifying_user_agent(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="CHRONOS_SEC_USER_AGENT"):
        build_dataset(user_agent="", output=tmp_path / "data")
