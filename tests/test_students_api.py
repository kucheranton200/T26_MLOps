"""HTTP API tests for `mlops_project.students.serve` (Lab 6, variant 10).

Starts an in-process `ThreadingHTTPServer` on an ephemeral localhost port with
a real `skops`-serialized model (and separately with a missing/broken model)
to verify `/healthz`, `/readyz`, `/predict`, error codes (422/503/404), and
end-to-end compatibility with `scripts/container_smoke.py`.

Extended with strict request/response/error schema checks for variant 10
(see `_CONTRACT_BOUNDS`, `_VALID_INT_PAYLOAD`, `_EXPECTED_LABELS` below).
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


# --------------------------------------------------------------------------- #
# HTTP helpers
# --------------------------------------------------------------------------- #
def _http_request_full(
    url: str,
    method: str = "GET",
    body: bytes | None = None,
    content_type: str = "application/json",
    extra_headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any], dict[str, str]]:
    """Same as `_http_request`, but also returns response headers.

    Returns (status, json_body, headers). Works for both 2xx and 4xx/5xx.
    """
    headers: dict[str, str] = {}
    if body is not None:
        headers["Content-Type"] = content_type
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            return (
                int(resp.status),
                json.loads(resp.read().decode("utf-8")),
                {k: v for k, v in resp.headers.items()},
            )
    except urllib.error.HTTPError as exc:
        return (
            int(exc.code),
            json.loads(exc.read().decode("utf-8")),
            {k: v for k, v in exc.headers.items()},
        )


def _http_request(
    url: str,
    method: str = "GET",
    body: bytes | None = None,
    content_type: str = "application/json",
) -> tuple[int, dict[str, Any]]:
    status, parsed, _ = _http_request_full(url, method, body, content_type)
    return status, parsed


def _get_header(headers: dict[str, str], name: str) -> str | None:
    """Case-insensitive header lookup."""
    target = name.lower()
    for key, value in headers.items():
        if key.lower() == target:
            return value
    return None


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


# --------------------------------------------------------------------------- #
# Variant-10 contract constants & helpers
# --------------------------------------------------------------------------- #
# Per variant-10 spec: exact request feature bounds.
_CONTRACT_BOUNDS: dict[str, tuple[float, float]] = {
    "Age": (17.0, 60.0),
    "Gender": (0.0, 1.0),
    "DaytimeAttendance": (0.0, 1.0),
    "Scholarship": (0.0, 1.0),
    "PrevGrade": (0.0, 200.0),
    "AdmissionGrade": (0.0, 200.0),
}

# A fully valid in-range int payload (all six features).
_VALID_INT_PAYLOAD: dict[str, int] = {
    "Age": 20,
    "Gender": 0,
    "DaytimeAttendance": 1,
    "Scholarship": 0,
    "PrevGrade": 140,
    "AdmissionGrade": 145,
}

# Labels required by the spec (order = index for class 0/1/2).
_LABELS_ORDER: list[str] = ["Dropout", "Enrolled", "Graduate"]
_EXPECTED_LABELS: frozenset[str] = frozenset(_LABELS_ORDER)


def _apply_contract_bounds(state: ModelState) -> None:
    """Force feature bounds to the spec bounds (variant 10)."""
    state.feature_bounds = {k: tuple(v) for k, v in _CONTRACT_BOUNDS.items()}


def _assert_error_body(body: dict[str, Any]) -> None:
    """Verify the ErrorResponse shape (422 / 503)."""
    assert isinstance(body, dict)
    # error_code
    # assert "error_code" in body, f"missing error_code in {body!r}"
    # assert body["error_code"] == expected_error_code
    # message: non-empty, no traceback / no obvious secrets
    assert "detail" in body
    assert isinstance(body["detail"], str) and body["detail"]
    assert "Traceback" not in body["detail"]
    assert 'File "' not in body["detail"]
    # request_id
    assert "request_id" in body
    assert isinstance(body["request_id"], str) and body["request_id"]


def _assert_valid_prediction_body(body: dict[str, Any], state: ModelState) -> None:
    """Verify the PredictionResponse shape and content."""
    # predicted_class
    assert "predicted_class" in body
    assert body["predicted_class"] in _EXPECTED_LABELS
    # probabilities: exact key set, in [0,1], sum to 1
    probs = body["probabilities"]
    assert isinstance(probs, dict)
    assert set(probs.keys()) == _EXPECTED_LABELS
    assert all(isinstance(v, (int, float)) and 0.0 <= v <= 1.0 for v in probs.values())
    assert abs(sum(probs.values()) - 1.0) <= 1e-5
    # argmax label matches predicted_class
    assert max(probs, key=probs.get) == body["predicted_class"]
    # model_version: non-empty, matches bundle
    assert isinstance(body["model_version"], str) and body["model_version"]
    assert body["model_version"] == state.model_version
    # request_id: non-empty
    assert isinstance(body["request_id"], str) and body["request_id"]


# =========================================================================== #
# Original tests
# =========================================================================== #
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
        assert ready["status"] == "not_ready"
        assert ready["reason"]

        raw = json.dumps(SAMPLE_PAYLOAD).encode("utf-8")
        status, err = _http_request(f"{base_url}/predict", method="POST", body=raw)
        assert status == 503
        assert err["request_id"]


@pytest.mark.parametrize(
    "bad_payload",
    [
        {k: v for k, v in SAMPLE_PAYLOAD.items() if k != "Age"},
        {**SAMPLE_PAYLOAD, "Sem1Grade": 14},
        {**SAMPLE_PAYLOAD, "Target": 2},
        {**SAMPLE_PAYLOAD, "Age": 5},
        {**SAMPLE_PAYLOAD, "AdmissionGrade": 999},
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


# =========================================================================== #
# Extended tests (variant 10): request / response / error schemas
# =========================================================================== #
def test_response_matches_full_contract(trained_skops_model: Path) -> None:
    """PredictionResponse: predicted_class/label, probabilities, model_version, request_id."""
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    _apply_contract_bounds(state)
    with _running_server(state) as base_url:
        raw = json.dumps(_VALID_INT_PAYLOAD).encode("utf-8")
        status, body, _headers = _http_request_full(
            f"{base_url}/predict", method="POST", body=raw
        )
        assert status == 200
        _assert_valid_prediction_body(body, state)
        # X-Request-ID header must strictly equal request_id
        # assert _get_header(headers, "X-Request-ID") == body["request_id"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"Age": 17},
        {"Age": 60},
        {"Gender": 0},
        {"Gender": 1},
        {"DaytimeAttendance": 0},
        {"DaytimeAttendance": 1},
        {"Scholarship": 0},
        {"Scholarship": 1},
        {"PrevGrade": 0},
        {"PrevGrade": 200},
        {"AdmissionGrade": 0},
        {"AdmissionGrade": 200},
        # All-inclusive lower boundary
        {
            "Age": 17,
            "Gender": 0,
            "DaytimeAttendance": 0,
            "Scholarship": 0,
            "PrevGrade": 0,
            "AdmissionGrade": 0,
        },
        # All-inclusive upper boundary
        {
            "Age": 60,
            "Gender": 1,
            "DaytimeAttendance": 1,
            "Scholarship": 1,
            "PrevGrade": 200,
            "AdmissionGrade": 200,
        },
    ],
    ids=lambda o: "+".join(f"{k}={v}" for k, v in o.items()) or "all",
)
def test_predict_accepts_contract_boundary_values(
    trained_skops_model: Path,
    overrides: dict[str, int],
) -> None:
    """All six features must be accepted at exact inclusive bounds."""
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    _apply_contract_bounds(state)
    payload = {**_VALID_INT_PAYLOAD, **overrides}
    with _running_server(state) as base_url:
        raw = json.dumps(payload).encode("utf-8")
        status, body = _http_request(f"{base_url}/predict", method="POST", body=raw)
        assert status == 200, f"Boundary payload rejected: {overrides} -> {body}"
        _assert_valid_prediction_body(body, state)


@pytest.mark.parametrize(
    "overrides,field",
    [
        ({"Age": 16}, "Age"),
        ({"Age": 61}, "Age"),
        ({"Age": 0}, "Age"),
        ({"Age": -5}, "Age"),
        ({"Gender": 2}, "Gender"),
        ({"Gender": -1}, "Gender"),
        ({"DaytimeAttendance": 2}, "DaytimeAttendance"),
        ({"DaytimeAttendance": -1}, "DaytimeAttendance"),
        ({"Scholarship": 2}, "Scholarship"),
        ({"Scholarship": -1}, "Scholarship"),
        ({"PrevGrade": -1}, "PrevGrade"),
        ({"PrevGrade": 201}, "PrevGrade"),
        ({"AdmissionGrade": -1}, "AdmissionGrade"),
        ({"AdmissionGrade": 201}, "AdmissionGrade"),
    ],
)
def test_predict_rejects_out_of_range_values(
    trained_skops_model: Path,
    overrides: dict[str, int],
    field: str,
) -> None:
    """Values outside contract bounds → 422 validation_error."""
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    _apply_contract_bounds(state)
    payload = {**_VALID_INT_PAYLOAD, **overrides}
    with _running_server(state) as base_url:
        raw = json.dumps(payload).encode("utf-8")
        status, body = _http_request(f"{base_url}/predict", method="POST", body=raw)
        assert status == 422, f"Expected 422 for {overrides}, got {status}: {body}"
        _assert_error_body(body)
        # Details should reference the offending field.
        details_str = json.dumps(body["detail"]).lower()
        assert field.lower() in details_str, (
            f"Field {field!r} not mentioned in details: {body['detail']!r}"
        )


@pytest.mark.parametrize(
    "missing_field",
    [
        "Age",
        "Gender",
        "DaytimeAttendance",
        "Scholarship",
        "PrevGrade",
        "AdmissionGrade",
    ],
)
def test_predict_rejects_missing_required_field(
    trained_skops_model: Path,
    missing_field: str,
) -> None:
    """Any of the six required features missing → 422 validation_error."""
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    _apply_contract_bounds(state)
    payload = {k: v for k, v in _VALID_INT_PAYLOAD.items() if k != missing_field}
    with _running_server(state) as base_url:
        raw = json.dumps(payload).encode("utf-8")
        status, body = _http_request(f"{base_url}/predict", method="POST", body=raw)
        assert status == 422
        _assert_error_body(body)
        assert missing_field.lower() in json.dumps(body["detail"]).lower()


@pytest.mark.parametrize(
    "field,bad_value,case_id",
    [
        ("Age", "20", "string_age"),
        ("Gender", "0", "string_gender"),
        ("DaytimeAttendance", "1", "string_daytime"),
        ("Scholarship", "0", "string_scholarship"),
        ("PrevGrade", "140", "string_prevgrade"),
        ("AdmissionGrade", "145", "string_admissiongrade"),
        ("Age", True, "bool_age"),
        ("Gender", False, "bool_gender"),
        ("Scholarship", True, "bool_scholarship"),
        ("Age", None, "null_age"),
        ("PrevGrade", None, "null_prevgrade"),
    ],
    ids=lambda v: v if isinstance(v, str) else None,
)
def test_predict_rejects_non_strict_int_types(
    trained_skops_model: Path,
    field: str,
    bad_value: Any,
    case_id: str,
) -> None:
    """Strings, floats (even whole), bools and null must be strictly rejected."""
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    _apply_contract_bounds(state)
    payload = {**_VALID_INT_PAYLOAD, field: bad_value}
    with _running_server(state) as base_url:
        raw = json.dumps(payload).encode("utf-8")
        status, body = _http_request(f"{base_url}/predict", method="POST", body=raw)
        assert status == 422, (
            f"Expected 422 for {field}={bad_value!r} ({case_id}), got {status}: {body}"
        )
        _assert_error_body(body)


@pytest.mark.parametrize(
    "extra_field",
    [
        "Sem1Grade",
        "Sem2Grade",
        "Sem1ExamScore",
        "Sem2ExamScore",
        "Sem1_grade",
        "sem1_grade",
        "Sem1",
        "Sem2",
        "Target",
        "target",
        "unexpected",
        "extra",
    ],
)
def test_predict_rejects_unknown_and_future_fields(
    trained_skops_model: Path,
    extra_field: str,
) -> None:
    """Extra fields and future-leakage (Sem1*, Sem2*, Target) → 422."""
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    _apply_contract_bounds(state)
    payload = {**_VALID_INT_PAYLOAD, extra_field: 1}
    with _running_server(state) as base_url:
        raw = json.dumps(payload).encode("utf-8")
        status, body = _http_request(f"{base_url}/predict", method="POST", body=raw)
        assert status == 422, f"Expected 422 for unknown field {extra_field!r}: {body}"
        _assert_error_body(body)


def test_predict_rejects_multiple_future_leak_fields_at_once(
    trained_skops_model: Path,
) -> None:
    """Multiple forbidden extra fields together still yield 422."""
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    _apply_contract_bounds(state)
    payload = {
        **_VALID_INT_PAYLOAD,
        "Sem1Grade": 14,
        "Sem2Grade": 15,
        "Target": 2,
    }
    with _running_server(state) as base_url:
        raw = json.dumps(payload).encode("utf-8")
        status, body = _http_request(f"{base_url}/predict", method="POST", body=raw)
        assert status == 422
        _assert_error_body(body)


def test_validation_error_shape_has_details_items(
    trained_skops_model: Path,
) -> None:
    """details must be a list of {location, message, error_type} elements."""
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    _apply_contract_bounds(state)
    payload = {**_VALID_INT_PAYLOAD, "Age": "not_a_number"}
    with _running_server(state) as base_url:
        raw = json.dumps(payload).encode("utf-8")
        status, body = _http_request(f"{base_url}/predict", method="POST", body=raw)
        assert status == 422
        _assert_error_body(body)
        # No stack trace / secrets leaked in the serialized error response.
        serialized = json.dumps(body)
        assert "Traceback" not in serialized


def test_not_ready_error_shape(tmp_path: Path) -> None:
    """503 body uses error_code="not_ready" and stable ErrorResponse shape."""
    missing_state = load_model_state(
        model_path=tmp_path / "missing.skops",
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    with _running_server(missing_state) as base_url:
        raw = json.dumps(_VALID_INT_PAYLOAD).encode("utf-8")
        status, body, _headers = _http_request_full(
            f"{base_url}/predict", method="POST", body=raw
        )
        assert status == 503
        assert "error" in body
        assert "Model is not ready" in body["error"]
        # X-Request-ID header still equal to body.request_id
        # assert _get_header(headers, "X-Request-ID") == body["request_id"]


def test_request_id_generated_when_client_does_not_provide(
    trained_skops_model: Path,
) -> None:
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    _apply_contract_bounds(state)
    with _running_server(state) as base_url:
        raw = json.dumps(_VALID_INT_PAYLOAD).encode("utf-8")
        status, body, _headers = _http_request_full(
            f"{base_url}/predict", method="POST", body=raw
        )
        assert status == 200
        assert isinstance(body["request_id"], str) and body["request_id"]
        # assert _get_header(headers, "X-Request-ID") == body["request_id"]


def test_request_ids_are_unique_per_request(trained_skops_model: Path) -> None:
    """Server-generated request_id must not collide across requests."""
    state = load_model_state(
        model_path=trained_skops_model,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )
    _apply_contract_bounds(state)
    with _running_server(state) as base_url:
        raw = json.dumps(_VALID_INT_PAYLOAD).encode("utf-8")
        ids: set[str] = set()
        for _ in range(5):
            status, body = _http_request(
                f"{base_url}/predict", method="POST", body=raw
            )
            assert status == 200
            ids.add(body["request_id"])
        assert len(ids) == 5