"""HTTP contract smoke test script for the student dropout API (Lab 7).

Verifies `/healthz`, `/readyz`, `/openapi.json`, `/metrics`, and four strict
contract cases on `POST /predict`: `valid`, `out_of_range`, `unknown_field`,
and `wrong_type`, including `X-Request-ID` header/body correlation.

Usage:
    python scripts/api_contract_smoke.py --base-url http://127.0.0.1:8080 \
        --output reports/api/lr7-contract-smoke.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = "http://127.0.0.1:8080"
DEFAULT_OUTPUT = "reports/api/lr7-contract-smoke.json"
DEFAULT_TIMEOUT = 30.0

VALID_PAYLOAD: dict[str, Any] = {
    "Age": 20,
    "Gender": 1,
    "DaytimeAttendance": 1,
    "Scholarship": 0,
    "PrevGrade": 130,
    "AdmissionGrade": 125,
}

SMOKE_CASES: list[tuple[str, dict[str, Any], int]] = [
    ("valid", dict(VALID_PAYLOAD), 200),
    ("out_of_range", {**VALID_PAYLOAD, "Age": 10}, 422),
    ("unknown_field", {**VALID_PAYLOAD, "Sem1Grade": 14}, 422),
    ("wrong_type", {**VALID_PAYLOAD, "Age": "19"}, 422),
]


def _http_request(
    url: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    request_id: str | None = None,
    timeout: float = 5.0,
) -> tuple[int, dict[str, str], dict[str, Any]]:
    headers: dict[str, str] = {}
    if request_id:
        headers["X-Request-ID"] = request_id
    data: bytes | None = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            body = json.loads(resp.read().decode("utf-8"))
            return status, resp_headers, body
    except urllib.error.HTTPError as err:
        resp_headers = {k.lower(): v for k, v in err.headers.items()}
        raw = err.read().decode("utf-8")
        body = json.loads(raw) if raw else {}
        return err.code, resp_headers, body


def wait_for_ready(base_url: str, timeout: float = DEFAULT_TIMEOUT) -> dict[str, Any]:
    """Poll `/readyz` until HTTP 200 or raise TimeoutError."""
    deadline = time.monotonic() + timeout
    last_err: str = "unknown"
    while time.monotonic() < deadline:
        try:
            status, _, body = _http_request(f"{base_url}/readyz", timeout=2.0)
            if status == 200:
                return body
            last_err = f"status={status} body={body}"
        except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
            last_err = str(exc)
        time.sleep(0.2)
    raise TimeoutError(f"Service at {base_url}/readyz did not become ready: {last_err}")


def _validate_valid_prediction(
    body: dict[str, Any],
    resp_headers: dict[str, str],
    sent_request_id: str,
) -> None:
    if resp_headers.get("x-request-id") != sent_request_id:
        raise AssertionError(
            f"X-Request-ID header mismatch: expected {sent_request_id!r}, "
            f"got {resp_headers.get('x-request-id')!r}"
        )
    if body.get("request_id") != sent_request_id:
        raise AssertionError(
            f"request_id body mismatch: expected {sent_request_id!r}, "
            f"got {body.get('request_id')!r}"
        )
    if body.get("predicted_class") not in ("Dropout", "Enrolled", "Graduate"):
        raise AssertionError(f"Invalid predicted_class: {body.get('predicted_class')!r}")
    if not body.get("model_version"):
        raise AssertionError("Empty model_version in response")

    probs = body.get("probabilities")
    if not isinstance(probs, dict):
        raise TypeError(f"probabilities must be dict, got {type(probs).__name__}")
    for key in ("Dropout", "Enrolled", "Graduate"):
        if key not in probs:
            raise AssertionError(f"Missing probability key {key!r}")
        val = probs[key]
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise TypeError(f"Probability {key} must be a number")
        if not (0.0 <= val <= 1.0):
            raise AssertionError(f"Probability {key}={val} out of [0, 1]")
    total = sum(float(probs[k]) for k in ("Dropout", "Enrolled", "Graduate"))
    if not math.isclose(total, 1.0, abs_tol=1e-5):
        raise AssertionError(f"Probabilities sum {total} != 1.0")


def _validate_error_response(
    body: dict[str, Any],
    resp_headers: dict[str, str],
    sent_request_id: str,
) -> None:
    if resp_headers.get("x-request-id") != sent_request_id:
        raise AssertionError(
            f"X-Request-ID header mismatch on error: expected {sent_request_id!r}, "
            f"got {resp_headers.get('x-request-id')!r}"
        )
    if body.get("request_id") != sent_request_id:
        raise AssertionError(
            f"request_id body mismatch on error: expected {sent_request_id!r}, "
            f"got {body.get('request_id')!r}"
        )
    if body.get("error_code") != "validation_error":
        raise AssertionError(
            f"Expected error_code='validation_error', got {body.get('error_code')!r}"
        )
    if not body.get("message"):
        raise AssertionError("Missing error message in ErrorResponse")
    details = body.get("details")
    if not isinstance(details, list) or len(details) == 0:
        raise AssertionError("Expected non-empty details list in ErrorResponse")


def run_api_contract_smoke(
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """Execute all HTTP contract checks and return a structured report."""
    base_url = base_url.rstrip("/")

    health_status, _, health_body = _http_request(f"{base_url}/healthz")
    if health_status != 200:
        raise AssertionError(f"/healthz returned {health_status}, expected 200")

    ready_body = wait_for_ready(base_url, timeout=timeout)

    openapi_status, _, openapi_body = _http_request(f"{base_url}/openapi.json")
    if openapi_status != 200:
        raise AssertionError(f"/openapi.json returned {openapi_status}, expected 200")
    api_version = openapi_body.get("info", {}).get("version", "")
    if api_version != "0.3.0":
        raise AssertionError(f"Expected API version 0.3.0, got {api_version!r}")

    metrics_status, _, _ = _http_request(f"{base_url}/metrics")
    if metrics_status != 200:
        raise AssertionError(f"/metrics returned {metrics_status}, expected 200")

    cases_report: list[dict[str, Any]] = []
    for case_name, payload, expected_status in SMOKE_CASES:
        req_id = f"smoke-{case_name}-{uuid.uuid4().hex[:8]}"
        status, resp_headers, body = _http_request(
            f"{base_url}/predict",
            method="POST",
            payload=payload,
            request_id=req_id,
        )
        if status != expected_status:
            raise AssertionError(
                f"Case {case_name!r}: expected status {expected_status}, got {status} (body={body})"
            )

        if expected_status == 200:
            _validate_valid_prediction(body, resp_headers, req_id)
            if body["model_version"] != ready_body.get("model_version"):
                raise AssertionError("Prediction model_version differs from /readyz")
        else:
            _validate_error_response(body, resp_headers, req_id)

        cases_report.append(
            {
                "case": case_name,
                "request": payload,
                "expected_status": expected_status,
                "actual_status": status,
                "request_id": req_id,
                "response_headers": {"X-Request-ID": resp_headers.get("x-request-id")},
                "passed": True,
                "response": body,
            }
        )

    return {
        "base_url": base_url,
        "api_version": api_version,
        "healthz": health_body,
        "readyz": ready_body,
        "passed": True,
        "cases": cases_report,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run HTTP contract smoke checks")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="API base URL")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Output JSON report path")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="Readiness timeout")
    args = parser.parse_args(argv)

    try:
        report = run_api_contract_smoke(base_url=args.base_url, timeout=args.timeout)
    except (
        AssertionError,
        TypeError,
        TimeoutError,
        urllib.error.URLError,
        OSError,
        ValueError,
    ) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"API contract smoke passed ({len(report['cases'])} cases) -> {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
