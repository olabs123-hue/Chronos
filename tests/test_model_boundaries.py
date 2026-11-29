"""Regression tests for exact financial values and point-in-time timestamps."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from chronos.model import Observation, exact_value, utc_time


def test_utc_time_converts_aware_offset_without_changing_instant():
    original = datetime(2024, 4, 1, 18, 30, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    assert utc_time(original) == datetime(2024, 4, 1, 13, 0, tzinfo=timezone.utc)


def test_utc_time_rejects_naive_datetime():
    with pytest.raises(ValueError, match="timezone-aware"):
        utc_time(datetime(2024, 4, 1, 12, 0))


@pytest.mark.parametrize("raw,expected", [
    ("0.000000000000000001", Decimal("0.000000000000000001")),
    ("-123.4500", Decimal("-123.4500")),
    (0, Decimal(0)),
])
def test_exact_value_preserves_decimal_precision(raw, expected):
    assert exact_value(raw) == expected


@pytest.mark.parametrize("invalid", [
    True, False, 1.5, float("nan"), "NaN", "Infinity", "-Infinity",
])
def test_exact_value_rejects_float_boolean_and_nonfinite(invalid):
    expected_exception = TypeError if isinstance(invalid, (float, bool)) else ValueError
    with pytest.raises(expected_exception):
        exact_value(invalid)


def test_observation_normalizes_timestamps_and_keeps_exact_value():
    original = Observation(
        instrument="AAPL",
        field="eps",
        valid_at=datetime(2024, 1, 1, tzinfo=timezone(timedelta(hours=-5))),
        known_at=datetime(2024, 2, 1, tzinfo=timezone.utc),
        value="1.2300",
    )
    assert original.valid_at == datetime(2024, 1, 1, 5, tzinfo=timezone.utc)
    assert original.value == Decimal("1.2300")


@pytest.mark.parametrize("field,invalid", [
    ("instrument", " "),
    ("field", ""),
    ("source", "  "),
])
def test_observation_rejects_blank_identifiers(field, invalid):
    values = dict(
        instrument="AAPL",
        field="eps",
        valid_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
        known_at=datetime(2024, 2, 1, tzinfo=timezone.utc),
        value="1.23",
        source="manual",
    )
    values[field] = invalid
    with pytest.raises(ValueError, match="cannot be blank"):
        Observation(**values)
