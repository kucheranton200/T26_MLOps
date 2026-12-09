"""HTTP smoke test for the containerized student dropout service (Lab 6).

Waits for GET /readyz (HTTP 200), sends a typed POST /predict request with the
6 early-configuration features, validates the response contract, and writes a
compact JSON report without secrets.

Usage:
    python scripts/container_smoke.py --base-url http://127.0.0.1:8080 --output reports/container/lr6-smoke.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = "http://127.0.0.1:8080"
DEFAULT_OUTPUT = "reports/container/lr6-smoke.json"
EXPECTED_CLASSES = ("Dropout", "Enrolled", "Graduate")

SAMPLE_PAYLOAD: dict[str, int] = {
    "Age": 20,
    "Gender": 1,
    "DaytimeAttendance": 1,
    "Scholarship": 0,
    "PrevGrade": 135,
    "AdmissionGrade": 128,
}


def _http_json(
    url: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    timeout: float = 5.0,
) -> tuple[int, dict[str, Any]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            return int(resp.status), body
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except json.JSONDecodeError:
            body = {"raw": raw}
        return int(exc.code), body


def wait_for_readyz(
    base_url: str,
    timeout_seconds: float = 30.0,
    interval_seconds: float = 1.0,
) -> dict[str, Any]:
    """Poll GET /readyz until it returns HTTP 200 or timeout expires."""
    url = f"{base_url.rstrip('/')}/readyz"
    deadline = time.monotonic() + timeout_seconds
    last_error = "no response"

    while time.monotonic() < deadline:
        try:
            status, body = _http_json(url, method="GET", timeout=3.0)
            if status == 200:
                return body
            last_error = f"HTTP {status}: {body}"
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = str(exc)
        time.sleep(interval_seconds)

    raise TimeoutError(f"/readyz did not become ready within {timeout_seconds}s ({last_error})")


def validate_predict_response(body: dict[str, Any]) -> None:
    """Validate /predict response schema, probabilities range, and sum == 1.0."""
    predicted_class = body.get("predicted_class")
    valid_class = not isinstance(predicted_class, bool) and predicted_class in (
        0,
        1,
        2,
        *EXPECTED_CLASSES,
    )
    if not valid_class:
        raise ValueError(
            f"Invalid predicted_class: {predicted_class!r} "
            f"(expected one of {EXPECTED_CLASSES} or 0, 1, 2)"
        )

    probs = body.get("probabilities")
    if not isinstance(probs, dict):
        raise TypeError("Missing or non-dict 'probabilities' field")

    missing = [cls for cls in EXPECTED_CLASSES if cls not in probs]
    if missing:
        raise ValueError(f"Missing classes in probabilities: {missing}")

    total = 0.0
    for cls in EXPECTED_CLASSES:
        val = float(probs[cls])
        if not (0.0 <= val <= 1.0):
            raise ValueError(f"Probability for {cls} out of [0, 1]: {val}")
        total += val

    if abs(total - 1.0) > 1e-5:
        raise ValueError(f"Probabilities sum {total} != 1.0 ± 1e-5")

    for field in ("model_version", "request_id"):
        val = body.get(field)
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"Field '{field}' must be a non-empty string")


def run_smoke(
    base_url: str,
    output_path: Path,
    timeout_seconds: float = 30.0,
) -> dict[str, Any]:
    """Execute readyz wait + /predict smoke request and save JSON report."""
    readyz_body = wait_for_readyz(base_url, timeout_seconds=timeout_seconds)
    predict_url = f"{base_url.rstrip('/')}/predict"
    status, predict_body = _http_json(
        predict_url,
        method="POST",
        payload=SAMPLE_PAYLOAD,
        timeout=5.0,
    )
    if status != 200:
        raise RuntimeError(f"POST /predict returned HTTP {status}: {predict_body}")

    validate_predict_response(predict_body)

    report = {
        "base_url": base_url.rstrip("/"),
        "readyz_status": 200,
        "readyz": readyz_body,
        "predict_status": status,
        "request": SAMPLE_PAYLOAD,
        "response": predict_body,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Container HTTP smoke test (Lab 6)")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Service base URL")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Output JSON report path")
    parser.add_argument("--timeout", type=float, default=30.0, help="Readiness timeout in seconds")
    args = parser.parse_args(argv)

    try:
        report = run_smoke(
            base_url=args.base_url,
            output_path=Path(args.output),
            timeout_seconds=args.timeout,
        )
        print(
            f"Container smoke PASSED: predicted_class={report['response']['predicted_class']}, "
            f"request_id={report['response']['request_id']} -> {args.output}"
        )
    except (OSError, TypeError, ValueError, RuntimeError, TimeoutError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
