"""Load generator for student dropout prediction service (Lab 15).

Performs a warm-up phase (default 5 requests) separated from the measured
steady/burst phase executed via `ThreadPoolExecutor`, and writes raw JSON
results with per-request latency, HTTP status, and wall-clock duration.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

DEFAULT_PAYLOAD: dict[str, int] = {
    "Age": 20,
    "Gender": 1,
    "DaytimeAttendance": 1,
    "Scholarship": 0,
    "PrevGrade": 130,
    "AdmissionGrade": 125,
}


def _send_predict(url: str, payload: dict[str, int], timeout: float = 5.0) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
            status = int(resp.status)
    except urllib.error.HTTPError as err:
        err.read()
        status = int(err.code)
    except (urllib.error.URLError, OSError):
        status = 0
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "status_code": status,
        "ok": status == 200,
        "latency_ms": round(elapsed_ms, 3),
    }


def run_load_profile(
    base_url: str,
    mode: str = "steady",
    requests_count: int = 40,
    concurrency: int = 4,
    warmup: int = 5,
    timeout: float = 5.0,
) -> dict[str, Any]:
    """Run warm-up + measured load profile and return raw JSON report."""
    if mode not in ("steady", "burst"):
        raise ValueError(f"Unsupported mode {mode!r} (expected 'steady' or 'burst')")
    if requests_count < 1 or concurrency < 1 or warmup < 0:
        raise ValueError("requests_count >= 1, concurrency >= 1, warmup >= 0 required")

    predict_url = f"{base_url.rstrip('/')}/predict"

    # Warm-up phase (excluded from measured results)
    warmup_results = [_send_predict(predict_url, DEFAULT_PAYLOAD, timeout) for _ in range(warmup)]

    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [
            pool.submit(_send_predict, predict_url, DEFAULT_PAYLOAD, timeout)
            for _ in range(requests_count)
        ]
        results = [f.result() for f in futures]
    wall_duration_s = time.perf_counter() - t_start

    return {
        "base_url": base_url.rstrip("/"),
        "mode": mode,
        "warmup_count": len(warmup_results),
        "requests_count": len(results),
        "concurrency": concurrency,
        "wall_duration_s": round(wall_duration_s, 6),
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run HTTP load profile against /predict")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080", help="API base URL")
    parser.add_argument("--mode", choices=["steady", "burst"], default="steady", help="Load mode")
    parser.add_argument("--requests", type=int, default=40, help="Measured request count")
    parser.add_argument("--concurrency", type=int, default=4, help="Worker thread count")
    parser.add_argument("--warmup", type=int, default=5, help="Warm-up request count")
    parser.add_argument("--output", required=True, help="Output raw JSON report path")
    args = parser.parse_args(argv)

    try:
        report = run_load_profile(
            base_url=args.base_url,
            mode=args.mode,
            requests_count=args.requests,
            concurrency=args.concurrency,
            warmup=args.warmup,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"Load profile ({report['mode']}) completed: "
        f"{report['requests_count']} requests in {report['wall_duration_s']:.3f}s -> {out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
