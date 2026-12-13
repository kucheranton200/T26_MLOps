"""Tests for scripts/api_contract_smoke.py using an isolated mock HTTP server."""

from __future__ import annotations

import json
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

SCRIPTS_ROOT = Path(__file__).parent.parent / "scripts"
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

from api_contract_smoke import _validate_valid_prediction, main, run_api_contract_smoke

_FIELD_BOUNDS: dict[str, tuple[int, int]] = {
    "Age": (16, 99),
    "Gender": (0, 1),
    "DaytimeAttendance": (0, 1),
    "Scholarship": (0, 1),
    "PrevGrade": (100, 185),
    "AdmissionGrade": (100, 185),
}


def _make_mock_handler(strict_types: bool = True) -> type[BaseHTTPRequestHandler]:
    class MockHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, status: int, payload: dict[str, Any], req_id: str) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("X-Request-ID", req_id)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            req_id = self.headers.get("X-Request-ID") or str(uuid.uuid4())
            if self.path == "/healthz":
                self._send_json(200, {"status": "ok"}, req_id)
            elif self.path == "/readyz":
                self._send_json(200, {"status": "ready", "model_version": "early-mock123"}, req_id)
            elif self.path == "/openapi.json":
                self._send_json(200, {"openapi": "3.1.0", "info": {"version": "0.3.0"}}, req_id)
            elif self.path == "/metrics":
                self._send_json(200, {"requests_total": 1}, req_id)
            else:
                self._send_json(404, {"error": "not_found"}, req_id)

        def do_POST(self) -> None:
            req_id = self.headers.get("X-Request-ID") or str(uuid.uuid4())
            if self.path != "/predict":
                self._send_json(404, {"error": "not_found"}, req_id)
                return

            length = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            details: list[dict[str, str]] = []

            extra = set(data.keys()) - set(_FIELD_BOUNDS.keys())
            if extra:
                for key in sorted(extra):
                    details.append(
                        {
                            "location": f"body.{key}",
                            "message": "Extra inputs are not permitted",
                            "error_type": "extra_forbidden",
                        }
                    )

            for field, (lo, hi) in _FIELD_BOUNDS.items():
                if field not in data:
                    details.append(
                        {
                            "location": f"body.{field}",
                            "message": "Field required",
                            "error_type": "missing",
                        }
                    )
                    continue
                val = data[field]
                if strict_types:
                    if isinstance(val, bool) or not isinstance(val, int):
                        details.append(
                            {
                                "location": f"body.{field}",
                                "message": "Input should be a valid integer",
                                "error_type": "int_type",
                            }
                        )
                        continue
                else:
                    try:
                        val = int(val)
                    except (TypeError, ValueError):
                        details.append(
                            {
                                "location": f"body.{field}",
                                "message": "Invalid integer",
                                "error_type": "int_parsing",
                            }
                        )
                        continue
                if not (lo <= val <= hi):
                    details.append(
                        {
                            "location": f"body.{field}",
                            "message": f"Value must be in [{lo}, {hi}]",
                            "error_type": "value_error",
                        }
                    )

            if details:
                self._send_json(
                    422,
                    {
                        "error_code": "validation_error",
                        "message": "Request validation failed",
                        "request_id": req_id,
                        "details": details,
                    },
                    req_id,
                )
                return

            self._send_json(
                200,
                {
                    "predicted_class": "Graduate",
                    "probabilities": {"Dropout": 0.1, "Enrolled": 0.2, "Graduate": 0.7},
                    "model_version": "early-mock123",
                    "request_id": req_id,
                },
                req_id,
            )

    return MockHandler


def test_api_contract_smoke_passes_against_mock_server(tmp_path: Path) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _make_mock_handler(strict_types=True))
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        out_file = tmp_path / "lr7-contract-smoke.json"
        exit_code = main(["--base-url", f"http://127.0.0.1:{port}", "--output", str(out_file)])
        assert exit_code == 0
        assert out_file.exists()
        report = json.loads(out_file.read_text(encoding="utf-8"))
        assert report["passed"] is True
        assert report["api_version"] == "0.3.0"
        for case in report["cases"]:
            assert case["request"]
            assert case["response_headers"]["X-Request-ID"] == case["response"]["request_id"]
        assert [c["case"] for c in report["cases"]] == [
            "valid",
            "out_of_range",
            "unknown_field",
            "wrong_type",
        ]
    finally:
        server.shutdown()
        server.server_close()


def test_api_contract_smoke_fails_when_strict_types_disabled() -> None:
    """Verify defect injection: non-strict int parsing accepts '19' and fails wrong_type."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _make_mock_handler(strict_types=False))
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with pytest.raises(AssertionError, match="Case 'wrong_type': expected status 422, got 200"):
            run_api_contract_smoke(base_url=f"http://127.0.0.1:{port}", timeout=5.0)
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("label", [0, 1, 2, True, "unknown"])
def test_smoke_rejects_incompatible_class_labels(label: Any) -> None:
    body = {
        "predicted_class": label,
        "model_version": "early-test",
        "request_id": "case-1",
        "probabilities": {"Dropout": 0.1, "Enrolled": 0.2, "Graduate": 0.7},
    }
    with pytest.raises(AssertionError, match="Invalid predicted_class"):
        _validate_valid_prediction(body, {"x-request-id": "case-1"}, "case-1")
