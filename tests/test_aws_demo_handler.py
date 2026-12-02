"""Offline checks for AWS demo handler; never contacts AWS."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path

from chronos.demo_seed import seed


def _load():
    path = Path(__file__).resolve().parents[1] / "aws_demo" / "handler.py"
    spec = importlib.util.spec_from_file_location("chronos_lambda_handler", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _event(path: str, expression: str | None = None) -> dict:
    return {
        "rawPath": path,
        "requestContext": {"http": {"method": "GET"}},
        "queryStringParameters": {"expression": expression} if expression else {},
    }


def test_health_requires_no_snapshot():
    h = _load()
    result = h.handler(_event("/health"), None)
    assert result["statusCode"] == 200


def test_invalid_query_rejected_before_s3():
    h = _load()
    assert h.handler(_event("/query"), None)["statusCode"] == 400
    assert h.handler(_event("/query", "x" * 513), None)["statusCode"] == 400
    assert h.handler(_event("/nope"), None)["statusCode"] == 404


def test_real_query_engine_with_fictional_snapshot(monkeypatch, tmp_path):
    h = _load()
    db = tmp_path / "fictional.sqlite3"
    seed(db)
    monkeypatch.setattr(h, "_download_snapshot", lambda: db)
    response = h.handler(_event("/query", 'eps(AAPL).as_of("2024-03-03")'), None)
    assert response["statusCode"] == 200
    payload = json.loads(response["body"])
    assert payload["values"]["AAPL"] == "2.00"
    assert payload["data"] == "fictional research demo snapshot"
    assert h.handler(_event("/query", "not an expression"), None)["statusCode"] == 422


def test_internal_failure_logs_exception_type_only(monkeypatch, capsys):
    h = _load()

    def failure():
        raise RuntimeError("private bucket name and internal details")

    monkeypatch.setattr(h, "_download_snapshot", failure)
    response = h.handler(_event("/query", 'eps(AAPL).as_of("2024-03-03")'), None)
    assert response["statusCode"] == 500
    assert "private bucket" not in response["body"]
    log = capsys.readouterr().out
    assert "RuntimeError" in log
    assert "private bucket" not in log
