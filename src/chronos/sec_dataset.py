"""Reproducible SEC companyfacts dataset build with source hashing.

This is an opt-in, operator-run data ingestion pipeline. No fabricated data, no
bundled downloaded SEC responses, and no claim about intraday dissemination.

Usage:
  export CHRONOS_SEC_USER_AGENT="Your Name contact@yourdomain.com"
  python -m chronos.sec_dataset --output ./evidence/sec-research

Offline verification:
  python -m chronos.sec_dataset --verify ./evidence/sec-research/manifest.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.request import Request, urlopen
from typing import Any, TYPE_CHECKING, cast

if TYPE_CHECKING:
    from .store import ChronosStore


SEC_BASE = "https://data.sec.gov/api/xbrl/companyfacts/"
COMPANIES: dict[str, int] = {"AAPL": 320193, "MSFT": 789019}
TAG = "EarningsPerShareBasic"
UNIT = "USD/shares"


def canonical_bytes(document: object) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"),
                      default=str, ensure_ascii=False).encode("utf-8")


def digest(document: object) -> str:
    return hashlib.sha256(canonical_bytes(document)).hexdigest()


def download_raw_companyfacts(cik: int, *, user_agent: str) -> bytes:
    """Retrieve and preserve the SEC's exact response bytes in one request."""
    if not 1 <= cik <= 9_999_999_999:
        raise ValueError("Invalid CIK")
    if "@" not in user_agent or len(user_agent.strip()) < 10:
        raise ValueError("A genuine SEC research contact is required")
    request = Request(
        f"{SEC_BASE}CIK{cik:010d}.json",
        headers={"User-Agent": user_agent, "Accept": "application/json"},
    )
    with urlopen(request, timeout=20) as response:
        raw = response.read(100_000_001)
    if len(raw) > 100_000_000:
        raise ValueError("SEC companyfacts response exceeds 100 MB limit")
    return cast(bytes, raw)


@dataclass(frozen=True)
class AnnualFact:
    instrument: str
    cik: int
    period_start: str
    period_end: str
    known_day: str
    accession: str
    form: str
    value: str

    def as_dict(self) -> dict[str, str | int]:
        return {
            "instrument": self.instrument, "cik": self.cik,
            "period_start": self.period_start, "period_end": self.period_end,
            "known_day": self.known_day, "accession": self.accession,
            "form": self.form, "value": self.value,
        }


def annual_facts(document: dict[str, Any], symbol: str, cik: int) -> list[AnnualFact]:
    """Keep annual-duration USD/share facts with complete SEC provenance.

    Important: repeated comparative facts are distinct disclosures, but NOT
    automatically a restatement. Multiple XBRL contexts may share a period.
    """
    if int(document.get("cik", -1)) != cik:
        raise ValueError("companyfacts CIK mismatch")
    entries = document["facts"]["us-gaap"][TAG]["units"][UNIT]
    unique: dict[tuple[str, str, str, str], AnnualFact] = {}
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("form") not in ("10-K", "10-K/A"):
            continue
        if any(key not in entry for key in ("start", "end", "filed", "accn", "val")):
            continue
        try:
            start = date.fromisoformat(entry["start"])
            end = date.fromisoformat(entry["end"])
            known = date.fromisoformat(entry["filed"])
            value = Decimal(str(entry["val"]))
        except (ValueError, TypeError, InvalidOperation, ArithmeticError):
            continue
        if not value.is_finite() or not 330 <= (end - start).days <= 380:
            continue
        accession = str(entry["accn"])
        if not accession or not all(ch.isdigit() or ch == "-" for ch in accession):
            continue
        value_string = str(value)
        fact = AnnualFact(
            symbol, cik, start.isoformat(), end.isoformat(),
            known.isoformat(), accession, str(entry["form"]), value_string
        )
        unique[(fact.period_start, fact.period_end, fact.known_day, fact.accession)] = fact
    return sorted(unique.values(),
                  key=lambda x: (x.period_end, x.known_day, x.accession))


def build_dataset(*, user_agent: str, output: Path,
                  companies: dict[str, int] | None = None,
                  downloaded_documents: dict[str, dict[str, Any]] | None = None
                  ) -> dict[str, Any]:
    """Write source responses, normalized facts and a verifiable SHA256 manifest.

    Test-only downloaded_documents allows offline integration checks. Actual
    live retrieval requires an operator's identifying SEC User-Agent.
    """
    selected = companies or COMPANIES
    if downloaded_documents is None and (
        "@" not in user_agent or len(user_agent.strip()) < 10
    ):
        raise ValueError("Set CHRONOS_SEC_USER_AGENT to your real research contact")
    if output.exists() and any(output.iterdir()):
        raise FileExistsError("Refusing to overwrite nonempty evidence directory")
    output.mkdir(parents=True, exist_ok=True)
    raw_dir = output / "raw"
    raw_dir.mkdir(exist_ok=True)
    sources: list[dict[str, Any]] = []
    facts: list[AnnualFact] = []
    for symbol, cik in sorted(selected.items()):
        if downloaded_documents is not None:
            # Offline synthetic tests supply a JSON object, not an HTTP response.
            raw_bytes = canonical_bytes(downloaded_documents[symbol])
        else:
            raw_bytes = download_raw_companyfacts(cik, user_agent=user_agent)
        doc = json.loads(raw_bytes.decode("utf-8"), parse_float=Decimal)
        selected_facts = annual_facts(doc, symbol, cik)
        if not selected_facts:
            raise ValueError(f"No complete annual EPS records for {symbol}")
        filename = f"{symbol}-CIK{cik:010d}.json"
        (raw_dir / filename).write_bytes(raw_bytes)
        sources.append({
            "symbol": symbol, "cik": cik,
            "url": f"{SEC_BASE}CIK{cik:010d}.json",
            "raw_file": f"raw/{filename}",
            "sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "record_count": len(selected_facts),
        })
        facts.extend(selected_facts)
    facts_payload = [row.as_dict() for row in facts]
    (output / "annual-eps.json").write_bytes(canonical_bytes(facts_payload) + b"\n")
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "dataset": "SEC companyfacts annual basic EPS",
        "companies": sources,
        "facts_file": "annual-eps.json",
        "facts_sha256": digest(facts_payload),
        "facts_count": len(facts_payload),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "disclosure_note": ("known_day uses SEC 'filed' date at UTC day end; "
                            "not independently verified publication time"),
        "revision_note": ("a repeated comparative value is not automatically "
                          "a corrected restatement"),
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    verify_dataset(output / "manifest.json")
    return manifest


def verify_dataset(manifest_path: Path) -> dict[str, Any]:
    """Re-derive every annual fact from raw responses, not only checksum files."""
    root = manifest_path.parent
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1:
        raise ValueError("Unsupported evidence schema")
    sources = manifest["companies"]
    expected_facts: list[AnnualFact] = []
    for entry in sources:
        raw_path = (root / entry["raw_file"]).resolve()
        if not raw_path.is_relative_to(root.resolve()):
            raise ValueError("Source path escapes evidence directory")
        raw_bytes = raw_path.read_bytes()
        if hashlib.sha256(raw_bytes).hexdigest() != entry["sha256"]:
            raise ValueError("SEC raw source checksum mismatch")
        raw = json.loads(raw_bytes.decode("utf-8"), parse_float=Decimal)
        rederived = annual_facts(raw, entry["symbol"], int(entry["cik"]))
        if len(rederived) != entry["record_count"]:
            raise ValueError("SEC fact count mismatch")
        expected_facts.extend(rederived)
    payload = [row.as_dict() for row in expected_facts]
    saved_path = (root / manifest["facts_file"]).resolve()
    if not saved_path.is_relative_to(root.resolve()):
        raise ValueError("Fact path escapes evidence directory")
    saved = json.loads(saved_path.read_text(encoding="utf-8"))
    if saved != payload or digest(saved) != manifest["facts_sha256"]:
        raise ValueError("Normalized SEC facts do not match raw source")
    if len(payload) != manifest["facts_count"]:
        raise ValueError("SEC manifest count mismatch")
    return {"companies": len(sources), "facts": len(payload), "verified": True}



def load_verified_evidence(manifest_path: Path, store: "ChronosStore") -> int:
    """Only ingest facts after re-verifying their raw SEC responses.

    This is research-grade point-in-time EPS data. Repeated comparative periods
    are new immutable disclosures, not proof of economic restatement.
    """
    from .model import Observation
    from .store import ChronosStore
    if not isinstance(store, ChronosStore):
        raise TypeError("Expected an open ChronosStore")
    verify_dataset(manifest_path)
    root = manifest_path.parent
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    facts = json.loads((root / manifest["facts_file"]).read_text(encoding="utf-8"))
    observations = []
    for item in facts:
        valid = datetime.combine(date.fromisoformat(item["period_end"]),
                                 time.max, tzinfo=timezone.utc)
        known = datetime.combine(date.fromisoformat(item["known_day"]),
                                 time.max, tzinfo=timezone.utc)
        observations.append(Observation(
            item["instrument"], TAG, valid, known, Decimal(item["value"]),
            source=(f'SEC companyfacts CIK{item["cik"]:010d} '
                    f'accession {item["accession"]} period '
                    f'{item["period_start"]}:{item["period_end"]}; '
                    f'filed-day UTC proxy')
        ))
    store.append_many(observations)
    return len(observations)

def main() -> None:
    parser = argparse.ArgumentParser(description="Build/verify SEC companyfacts evidence")
    parser.add_argument("--output", type=Path, default=Path("evidence/sec-research"))
    parser.add_argument("--verify", type=Path, default=None)
    parser.add_argument("--load-db", type=Path, default=None,
                        help="Import an independently verified manifest into a new SQLite DB")
    args = parser.parse_args()
    if args.verify is not None:
        if args.load_db is not None:
            if args.load_db.exists():
                raise FileExistsError("Refusing to overwrite an existing database")
            from .store import ChronosStore
            with ChronosStore(args.load_db) as store:
                count = load_verified_evidence(args.verify, store)
            print(json.dumps({"imported": count, "database": str(args.load_db)}))
        else:
            print(json.dumps(verify_dataset(args.verify), indent=2))
        return
    if args.load_db is not None:
        parser.error("--load-db requires --verify manifest.json")
    result = build_dataset(
        user_agent=os.environ.get("CHRONOS_SEC_USER_AGENT", ""), output=args.output
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
