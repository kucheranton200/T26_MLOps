"""Observability load-test for the student-dropout HTTP server.

Sends a mix of valid (200) and intentionally invalid (422) requests,
measures latency, and writes a JSON report. Exits non-zero if any 5xx
is observed or if any response status is neither the expected 200 nor 422.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path


def _percentile(sorted_values: list[float], p: float) -> float:
    """Linear-interpolation percentile (numpy-style)."""
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    k = (len(sorted_values) - 1) * (p / 100.0)
    lo = int(k)
    hi = min(lo + 1, len(sorted_values) - 1)
    if lo == hi:
        return sorted_values[lo]
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (k - lo)


def _post_json(url: str, payload: dict, timeout: float) -> tuple[int, float]:
    """Send POST JSON, return (status, elapsed_ms). Raises on connection errors."""
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
            status = resp.status
    except urllib.error.HTTPError as exc:
        exc.read()
        status = exc.code
    except urllib.error.URLError as exc:
        raise RuntimeError(f"connection error to {url}: {exc}") from exc
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    return status, elapsed_ms


def _valid_payload(rng: random.Random) -> dict:
    """Payload built from the 'early' feature set, within contract ranges."""
    return {
        "Age": rng.randint(18, 40),
        "Gender": rng.randint(0, 1),
        "DaytimeAttendance": rng.randint(0, 1),
        "Scholarship": rng.randint(0, 1),
        "PrevGrade": rng.randint(100, 185),
        "AdmissionGrade": rng.randint(100, 185),
    }


def _invalid_payload() -> dict:
    """Wrong type for a required field — the server must answer 422."""
    return {"Age": "not-an-integer"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--path", default="/predict")
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--invalid-every", type=int, default=10)
    parser.add_argument("--student-id", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--timeout", type=float, default=5.0)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    if args.requests <= 0:
        parser.error("--requests must be positive")
    if args.invalid_every <= 0:
        parser.error("--invalid-every must be positive")

    path = args.path if args.path.startswith("/") else "/" + args.path
    url = args.base_url.rstrip("/") + path

    rng = random.Random(args.seed)
    statuses: Counter[int] = Counter()
    latencies: list[float] = []
    mismatches: list[dict] = []
    server_5xx = 0

    for i in range(1, args.requests + 1):
        if i % args.invalid_every == 0:
            payload, expected = _invalid_payload(), 422
        else:
            payload, expected = _valid_payload(rng), 200

        try:
            status, elapsed_ms = _post_json(url, payload, timeout=args.timeout)
        except RuntimeError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2

        statuses[status] += 1
        latencies.append(elapsed_ms)

        if status >= 500:
            server_5xx += 1
            print(f"ERROR: 5xx at request #{i}: status={status}", file=sys.stderr)
            mismatches.append(
                {
                    "index": i,
                    "expected": expected,
                    "actual": status,
                    "kind": "5xx",
                    "payload": payload,
                }
            )
        elif status != expected:
            mismatches.append(
                {
                    "index": i,
                    "expected": expected,
                    "actual": status,
                    "kind": "unexpected_status",
                    "payload": payload,
                }
            )

    latencies_sorted = sorted(latencies)
    report = {
        "student_id": args.student_id,
        "base_url": args.base_url,
        "path": path,
        "requests": args.requests,
        "invalid_every": args.invalid_every,
        "statuses": {str(k): v for k, v in sorted(statuses.items())},
        "latency_ms": {
            "mean": round(statistics.fmean(latencies), 3) if latencies else 0.0,
            "p50": round(_percentile(latencies_sorted, 50), 3),
            "p95": round(_percentile(latencies_sorted, 95), 3),
            "max": round(latencies_sorted[-1], 3) if latencies_sorted else 0.0,
        },
        "server_5xx": server_5xx,
        "mismatches": mismatches,
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"Report: {output_path}")
    print(f"Statuses: {dict(sorted(statuses.items()))}")
    print(
        "Latency ms: "
        f"mean={report['latency_ms']['mean']} "
        f"p50={report['latency_ms']['p50']} "
        f"p95={report['latency_ms']['p95']} "
        f"max={report['latency_ms']['max']}"
    )

    if server_5xx:
        print(f"FAIL: {server_5xx} server error(s) (5xx)", file=sys.stderr)
        return 1
    if mismatches:
        print(f"FAIL: {len(mismatches)} unexpected status code(s)", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
