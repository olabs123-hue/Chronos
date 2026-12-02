"""Run bounded SigV4-signed Chronos API checks and produce evidence JSON.

This does not provision AWS resources. It uses local AWS profile/SSO credentials.
Only run against your own authorized Chronos API. No credentials are saved.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import statistics
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


def percentile(values: list[float], percent: int) -> float:
    """Nearest-rank percentile; same deterministic convention for p50/p95."""
    if not values or not 0 < percent <= 100:
        raise ValueError("expected nonempty values and percentile 1..100")
    ordered = sorted(values)
    return ordered[math.ceil((percent / 100) * len(ordered)) - 1]


def request_url(base_url: str, expression: str) -> str:
    parsed = urlsplit(base_url)
    if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment:
        raise ValueError("API base URL must be an https URL without query or fragment")
    return base_url.rstrip("/") + "/query?" + urlencode({"expression": expression})


def sign_headers(url: str, region: str, credentials: object) -> dict[str, str]:
    from botocore.auth import SigV4Auth
    from botocore.awsrequest import AWSRequest

    signing_request = AWSRequest(method="GET", url=url)
    SigV4Auth(credentials, "execute-api", region).add_auth(signing_request)
    return dict(signing_request.headers.items())


def sample(url: str, *, region: str, credentials: object, timeout: float) -> tuple[float, int, object]:
    headers = sign_headers(url, region, credentials)
    started = time.perf_counter_ns()
    try:
        with urlopen(Request(url, method="GET", headers=headers), timeout=timeout) as response:
            code = int(response.status)
            data = json.loads(response.read(16384))
    except HTTPError as exc:
        code = exc.code
        data = None
        exc.close()
    except (json.JSONDecodeError, URLError, TimeoutError, OSError):
        code = 0
        data = None
    elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
    return elapsed_ms, code, data


def evaluate(samples: list[tuple[float, int, object]], expected_value: str) -> dict[str, object]:
    success = [
        elapsed for elapsed, code, data in samples
        if code == 200 and isinstance(data, dict)
        and data.get("values", {}).get("AAPL") == expected_value
    ]
    return {
        "requests": len(samples),
        "successful_correct_responses": len(success),
        "failed_requests": len(samples) - len(success),
        "p50_ms": round(percentile(success, 50), 3) if success else None,
        "p95_ms": round(percentile(success, 95), 3) if success else None,
        "mean_ms": round(statistics.mean(success), 3) if success else None,
        "methodology": "client-observed round-trip elapsed ms, sequential requests, nearest-rank percentiles",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Terraform api_url output, e.g. https://<id>.execute-api.eu-west-1.amazonaws.com")
    parser.add_argument("--region", default="eu-west-1")
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--interval", type=float, default=1.1, help="minimum seconds between starts (default respects 1 req/s throttle)")
    parser.add_argument("--timeout", type=float, default=12.0)
    parser.add_argument("--output", default="aws-demo-results.json")
    args = parser.parse_args()
    if not 1 <= args.requests <= 500:
        parser.error("--requests must be 1..500")
    if args.interval < 1.0:
        parser.error("--interval must be >= 1 second to respect the demo API rate limit")
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    import botocore.session
    session = botocore.session.get_session()
    credentials = session.get_credentials()
    if credentials is None:
        parser.error("No AWS credentials found; configure aws configure sso or an AWS profile first")
    credentials = credentials.get_frozen_credentials()
    expression = 'eps(AAPL).as_of("2024-03-03")'
    url = request_url(args.url, expression)
    samples: list[tuple[float, int, object]] = []
    start_time = datetime.now(timezone.utc).isoformat()
    for i in range(args.requests):
        beginning = time.monotonic()
        result = sample(url, region=args.region, credentials=credentials, timeout=args.timeout)
        samples.append(result)
        if (i + 1) % 25 == 0 or i == 0:
            print(f"Completed {i + 1}/{args.requests}, last HTTP status {result[1]}")
        if i + 1 < args.requests:
            time.sleep(max(0.0, args.interval - (time.monotonic() - beginning)))
    report = evaluate(samples, expected_value="2.00")
    report.update({
        "start_utc": start_time,
        "end_utc": datetime.now(timezone.utc).isoformat(),
        "region": args.region,
        "lambda_memory_mb": 256,
        "expected_fictional_query": expression,
        "cold_start_classification": "not established",
        "cloudwatch_note": "API Gateway service-side latency may differ from these client round-trip metrics",
        "status_counts": {str(s): sum(1 for _, code, _ in samples if code == s) for s in sorted({code for _, code, _ in samples})},
    })
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["failed_requests"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
