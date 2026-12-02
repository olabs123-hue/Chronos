"""IAM-protected, read-only Chronos point-in-time Lambda demo.

Not the local FastAPI app. The S3 object must be an explicitly reviewed,
fictional SQLite snapshot. API Gateway enforces AWS_IAM on *all* routes.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from chronos.query import QueryEngine
from chronos.store import ChronosStore

MAX_EXPRESSION_LEN = 512
DATA_PATH = Path("/tmp/chronos-snapshot.sqlite3")
_SNAPSHOT_ETAG: str | None = None


def _download_snapshot() -> Path:
    """Download a *private* S3 object into writable Lambda scratch storage."""
    global _SNAPSHOT_ETAG
    import boto3  # Available in the AWS-managed Python 3.12 runtime.

    bucket = os.environ["CHRONOS_SNAPSHOT_BUCKET"]
    key = os.environ["CHRONOS_SNAPSHOT_KEY"]
    client = boto3.client("s3")
    meta = client.head_object(Bucket=bucket, Key=key)
    etag = str(meta["ETag"])
    if _SNAPSHOT_ETAG != etag or not DATA_PATH.exists():
        target = DATA_PATH.with_suffix(".download")
        try:
            client.download_file(bucket, key, str(target))
            # Check the SQLite signature rather than silently creating a new DB.
            with target.open("rb") as src:
                if src.read(16) != b"SQLite format 3\x00":
                    raise RuntimeError("Snapshot is not a SQLite database")
            target.replace(DATA_PATH)
            _SNAPSHOT_ETAG = etag
        finally:
            target.unlink(missing_ok=True)
    return DATA_PATH


def _reply(status: int, payload: dict[str, object]) -> dict[str, object]:
    return {
        "statusCode": status,
        "headers": {
            "content-type": "application/json",
            "cache-control": "no-store",
            "x-content-type-options": "nosniff",
        },
        "body": json.dumps(payload),
    }


def handler(event: dict[str, object], context: object) -> dict[str, object]:
    path = str(event.get("rawPath", ""))
    method = str((event.get("requestContext") or {}).get("http", {}).get("method", ""))
    if method != "GET":
        return _reply(405, {"error": "Method not allowed"})
    if path == "/health":
        return _reply(200, {"status": "ok", "service": "chronos-aws-demo"})
    if path != "/query":
        return _reply(404, {"error": "Not found"})

    params = event.get("queryStringParameters") or {}
    if not isinstance(params, dict):
        return _reply(400, {"error": "Invalid query parameters"})
    expression = params.get("expression")
    if not isinstance(expression, str) or not 1 <= len(expression) <= MAX_EXPRESSION_LEN:
        return _reply(400, {"error": "expression must have 1–512 characters"})

    try:
        db = _download_snapshot()
        # This is a private IAM-authenticated demo, using a downloaded
        # immutable source snapshot. ChronosStore initializes its schema in
        # the Lambda /tmp copy; no S3 mutation is possible through this API.
        with ChronosStore(db) as store:
            engine = QueryEngine(store)
            values = engine.execute(expression)
            return _reply(200, {
                "expression": expression,
                "values": {key: str(value) if value is not None else None
                           for key, value in values.items()},
                "plan": engine.explain(expression),
                "data": "fictional research demo snapshot",
            })
    except ValueError as exc:
        return _reply(422, {"error": str(exc)})
    except Exception as exc:
        # Exception class only: useful for CloudWatch triage without leaking
        # credentials, S3 object keys, database values or stack traces.
        print(f"Chronos demo query failed: {type(exc).__name__}", flush=True)
        return _reply(500, {"error": "Unable to process request"})
