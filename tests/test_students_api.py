"""HTTP API tests for `mlops_project.students.serve` (Lab 6, variant 10).

Starts an in-process `ThreadingHTTPServer` on an ephemeral localhost port with
a real `skops`-serialized model (and separately with a missing/broken model)
to verify `/healthz`, `/readyz`, `/predict`, error codes (422/503/404), and
end-to-end compatibility with `scripts/container_smoke.py`.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import skops.io as sio
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from mlops_project.students.serve import (
    CLASS_NAMES,
    ModelState,
    create_handler,
    load_model_state,
)
from scripts.container_smoke import SAMPLE_PAYLOAD, run_smoke

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = REPO_ROOT / "data" / "students_contract.json"
PARAMS_PATH = REPO_ROOT / "students" / "params.yaml"


def _http_request(
    url: str,
    method: str = "GET",
    body: bytes | None = None,
    content_type: str = "application/json",
) -> tuple[int, dict[str, Any]]:
    headers = {"Content-Type": content_type} if body is not None else {}
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            return int(resp.status), json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return int(exc.code), json.loads(exc.read().decode("utf-8"))


@contextmanager
def _running_server(state: ModelState):
    server = ThreadingHTTPServer(("127.0.0.1", 0), create_handler(state))
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2.0)


@pytest.fixture()
def trained_skops_model(tmp_path: Path) -> Path:
    X = np.array(
        [
            [18, 1, 1, 0, 120, 125],
            [20, 0, 1, 1, 140, 145],
            [22, 1, 0, 0, 110, 115],
            [19, 0, 1, 1, 150, 155],
            [21, 1, 1, 0, 130, 132],
            [23, 0, 0, 1, 115, 118],
        ],
        dtype=float,
    )
    y = np.array([0, 2, 1, 2, 1, 0], dtype=int)
    clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(X, y)
    model_path = tmp_path / "model.skops"
    sio.dump(clf, model_path)
    return model_path


def test_healthz_readyz_and_predict_valid(trained_skops_model: Path) -> None:
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    assert state.ready is True
    assert state.model_version and state.model_version.startswith("early-")

    with _running_server(state) as base_url:
        status, health = _http_request(f"{base_url}/healthz")
        assert status == 200
        assert health == {"status": "ok"}

        status, ready = _http_request(f"{base_url}/readyz")
        assert status == 200
        assert ready["status"] == "ready"
        assert ready["model_version"] == state.model_version

        raw = json.dumps(SAMPLE_PAYLOAD).encode("utf-8")
        status, pred = _http_request(f"{base_url}/predict", method="POST", body=raw)
        assert status == 200
        assert pred["predicted_class"] in CLASS_NAMES
        assert set(pred["probabilities"].keys()) == set(CLASS_NAMES)
        assert abs(sum(pred["probabilities"].values()) - 1.0) <= 1e-5
        assert pred["model_version"] == state.model_version
        assert isinstance(pred["request_id"], str) and pred["request_id"]


def test_not_ready_returns_503_while_healthz_stays_200(tmp_path: Path) -> None:
    missing_state = load_model_state(
        model_path=tmp_path / "missing.skops",
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    assert missing_state.ready is False

    with _running_server(missing_state) as base_url:
        status, health = _http_request(f"{base_url}/healthz")
        assert status == 200
        assert health == {"status": "ok"}

        status, ready = _http_request(f"{base_url}/readyz")
        assert status == 503
        assert ready["error_code"] == "not_ready"
        assert ready["message"]

        raw = json.dumps(SAMPLE_PAYLOAD).encode("utf-8")
        status, err = _http_request(f"{base_url}/predict", method="POST", body=raw)
        assert status == 503
        assert err["request_id"]


@pytest.mark.parametrize(
    "bad_payload",
    [
        # Missing required field
        {k: v for k, v in SAMPLE_PAYLOAD.items() if k != "Age"},
        # Unknown / future-leakage field
        {**SAMPLE_PAYLOAD, "Sem1Grade": 14},
        {**SAMPLE_PAYLOAD, "Target": 2},
        # Out of contract range
        {**SAMPLE_PAYLOAD, "Age": 5},
        {**SAMPLE_PAYLOAD, "AdmissionGrade": 999},
        # Wrong types (string and bool)
        {**SAMPLE_PAYLOAD, "Age": "20"},
        {**SAMPLE_PAYLOAD, "Scholarship": True},
    ],
    ids=[
        "missing_age",
        "future_sem1_grade",
        "future_target",
        "age_below_min",
        "admission_grade_above_max",
        "string_type",
        "bool_type",
    ],
)
def test_predict_rejects_invalid_payloads_with_422(
    trained_skops_model: Path,
    bad_payload: dict[str, Any],
) -> None:
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    state.feature_bounds = {
        "Age": (16.0, 99.0),
        "Gender": (0.0, 1.0),
        "DaytimeAttendance": (0.0, 1.0),
        "Scholarship": (0.0, 1.0),
        "PrevGrade": (95.0, 200.0),
        "AdmissionGrade": (95.0, 200.0),
    }
    with _running_server(state) as base_url:
        raw = json.dumps(bad_payload).encode("utf-8")
        status, err = _http_request(f"{base_url}/predict", method="POST", body=raw)
        assert status == 422
        assert err["detail"]
        assert err["request_id"]


def test_invalid_json_returns_422_and_unknown_route_returns_404(
    trained_skops_model: Path,
) -> None:
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    with _running_server(state) as base_url:
        status, err = _http_request(f"{base_url}/predict", method="POST", body=b"{invalid json")
        assert status == 422
        assert err["request_id"]

        status, _ = _http_request(f"{base_url}/does-not-exist", method="GET")
        assert status == 404


def test_container_smoke_script_against_live_serve(
    trained_skops_model: Path,
    tmp_path: Path,
) -> None:
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    out_report = tmp_path / "lr6-smoke.json"
    with _running_server(state) as base_url:
        report = run_smoke(base_url, out_report, timeout_seconds=5.0)

    assert out_report.exists()
    assert report["readyz_status"] == 200
    assert report["predict_status"] == 200
    assert report["response"]["predicted_class"] in CLASS_NAMES
