"""No-network tests for the signed AWS demo benchmark."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import pytest


def _bench():
    path = Path(__file__).resolve().parents[1] / "aws_demo" / "benchmark_signed.py"
    spec = importlib.util.spec_from_file_location("signed_benchmark", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_percentile_nearest_rank():
    b = _bench()
    assert b.percentile([5.0, 4.0, 1.0, 3.0, 2.0], 50) == 3.0
    assert b.percentile([5.0, 4.0, 1.0, 3.0, 2.0], 95) == 5.0
    with pytest.raises(ValueError):
        b.percentile([], 95)


def test_signed_request_url_encodes_expression():
    b = _bench()
    url = b.request_url("https://example.execute-api.eu-west-1.amazonaws.com/", 'eps(AAPL).as_of("2024-03-03")')
    assert url.startswith("https://example.execute-api.eu-west-1.amazonaws.com/query?")
    assert "expression=" in url
    assert "%22" in url
    with pytest.raises(ValueError):
        b.request_url("http://example.com", "test")
    with pytest.raises(ValueError):
        b.request_url("https://example.com?token=secret", "test")


def test_correctness_gates_latency_metrics():
    b = _bench()
    data = [
        (10.0, 200, {"values": {"AAPL": "2.00"}}),
        (30.0, 200, {"values": {"AAPL": "2.00"}}),
        (50.0, 200, {"values": {"AAPL": "INCORRECT"}}),
        (40.0, 403, {}),
    ]
    r = b.evaluate(data, "2.00")
    assert r["requests"] == 4
    assert r["successful_correct_responses"] == 2
    assert r["failed_requests"] == 2
    assert r["p50_ms"] == 10.0
    assert r["p95_ms"] == 30.0


def test_invalid_json_http_200_counts_as_failed(monkeypatch):
    b = _bench()

    class FakeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self, limit):
            return b"<not-json>"

    monkeypatch.setattr(b, "sign_headers", lambda *args, **kwargs: {})
    monkeypatch.setattr(b, "urlopen", lambda request, timeout: FakeResponse())
    elapsed, status, payload = b.sample(
        "https://example.execute-api.eu-west-1.amazonaws.com/query?expression=x",
        region="eu-west-1", credentials=object(), timeout=2,
    )
    assert elapsed >= 0
    assert status == 0
    assert payload is None
    report = b.evaluate([(elapsed, status, payload)], "2.00")
    assert report["failed_requests"] == 1
    assert report["successful_correct_responses"] == 0
    assert report["p95_ms"] is None
