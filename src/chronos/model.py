from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

def utc_time(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    return value.astimezone(timezone.utc)

def exact_value(value: Decimal | str | int) -> Decimal:
    if isinstance(value, (bool, float)):
        raise TypeError("use Decimal, int or a decimal string, never float/bool")
    d = Decimal(value)
    if not d.is_finite():
        raise ValueError("observation must be finite")
    return d

@dataclass(frozen=True, slots=True)
class Observation:
    instrument: str
    field: str
    valid_at: datetime
    known_at: datetime
    value: Decimal
    source: str = "manual"

    def __post_init__(self) -> None:
        if not self.instrument.strip() or not self.field.strip() or not self.source.strip():
            raise ValueError("instrument, field, and source cannot be blank")
        object.__setattr__(self, "valid_at", utc_time(self.valid_at))
        object.__setattr__(self, "known_at", utc_time(self.known_at))
        object.__setattr__(self, "value", exact_value(self.value))

@dataclass(frozen=True, slots=True)
class StoredObservation:
    id: int
    observation: Observation
