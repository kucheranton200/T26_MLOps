"""Tests for scripts/load_profile.py using an isolated mock /predict server (Lab 15)."""

from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

SCRIPTS_ROOT = Path(__file__).parent.parent / "scripts"
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

from load_profile import main, run_load_profile


class _MockPredictHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        self.rfile.read(length)
        if self.path != "/predict":
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps(
            {
                "predicted_class": 2,
                "probabilities": {"Dropout": 0.1, "Enrolled": 0.2, "Graduate": 0.7},
            }
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def test_load_profile_separates_warmup_and_records_raw_json(tmp_path: Path) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _MockPredictHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        out_file = tmp_path / "steady.json"
        rc = main(
            [
                "--base-url",
                f"http://127.0.0.1:{port}",
                "--mode",
                "steady",
                "--requests",
                "12",
                "--concurrency",
                "4",
                "--warmup",
                "5",
                "--output",
                str(out_file),
            ]
        )
        assert rc == 0
        report = json.loads(out_file.read_text(encoding="utf-8"))
        assert report["warmup_count"] == 5
        assert report["requests_count"] == 12
        assert len(report["results"]) == 12
        assert report["wall_duration_s"] > 0
        assert all(r["ok"] and r["status_code"] == 200 and r["latency_ms"] > 0 for r in report["results"])

        burst = run_load_profile(
            base_url=f"http://127.0.0.1:{port}",
            mode="burst",
            requests_count=10,
            concurrency=5,
            warmup=5,
        )
        assert burst["mode"] == "burst"
        assert len(burst["results"]) == 10
    finally:
        server.shutdown()
        server.server_close()
