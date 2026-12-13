"""Contract tests for the real ASGI app using TestClient and temporary skops models."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import UUID

import numpy as np
import pytest
import skops.io as sio
from fastapi.testclient import TestClient
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from mlops_project.students import serve
from mlops_project.students.serve import CLASS_NAMES, EARLY_FEATURES, create_app
from scripts.container_smoke import SAMPLE_PAYLOAD

CONTRACT_PATH = Path("data/students_contract.json")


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


@pytest.fixture()
def client(trained_skops_model):
    with TestClient(create_app(model_path=trained_skops_model)) as test_client:
        yield test_client


def assert_error(response, status, code, request_id):
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error_code", "message", "request_id", "details"}
    assert body["error_code"] == code
    assert body["message"]
    assert body["request_id"] == response.headers["X-Request-ID"] == request_id
    assert isinstance(body["details"], list)
    return body


def test_healthz_readyz_and_predict_valid(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    ready = client.get("/readyz")
    assert ready.status_code == 200
    response = client.post(
        "/predict", json=SAMPLE_PAYLOAD, headers={"X-Request-ID": "student-case-1"}
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"predicted_class", "probabilities", "model_version", "request_id"}
    assert body["predicted_class"] in CLASS_NAMES
    assert set(body["probabilities"]) == set(CLASS_NAMES)
    assert all(0 <= value <= 1 for value in body["probabilities"].values())
    assert sum(body["probabilities"].values()) == pytest.approx(1, abs=1e-5)
    assert body["probabilities"][body["predicted_class"]] == max(body["probabilities"].values())
    assert body["model_version"] == ready.json()["model_version"]
    assert body["request_id"] == response.headers["X-Request-ID"] == "student-case-1"


@pytest.mark.parametrize("field", EARLY_FEATURES)
@pytest.mark.parametrize("value", ["19", True, 19.0, None])
def test_predict_rejects_non_integer_values(client, field, value):
    body = assert_error(
        client.post(
            "/predict",
            json={**SAMPLE_PAYLOAD, field: value},
            headers={"X-Request-ID": "wrong-type"},
        ),
        422,
        "validation_error",
        "wrong-type",
    )
    assert any(detail["location"] == ["body", field] for detail in body["details"])


@pytest.mark.parametrize("field", EARLY_FEATURES)
def test_predict_rejects_missing_field(client, field):
    payload = {key: value for key, value in SAMPLE_PAYLOAD.items() if key != field}
    body = assert_error(
        client.post(
            "/predict",
            json=payload,
            headers={"X-Request-ID": "missing-field"},
        ),
        422,
        "validation_error",
        "missing-field",
    )
    assert body["details"][0]["error_type"] == "missing"


@pytest.mark.parametrize(
    "field,value",
    [
        ("Age", 15),
        ("Age", 100),
        ("Gender", -1),
        ("Gender", 2),
        ("DaytimeAttendance", -1),
        ("DaytimeAttendance", 2),
        ("Scholarship", -1),
        ("Scholarship", 2),
        ("PrevGrade", 99),
        ("PrevGrade", 186),
        ("AdmissionGrade", 99),
        ("AdmissionGrade", 186),
    ],
)
def test_predict_rejects_out_of_range(client, field, value):
    body = assert_error(
        client.post(
            "/predict",
            json={**SAMPLE_PAYLOAD, field: value},
            headers={"X-Request-ID": "bounds"},
        ),
        422,
        "validation_error",
        "bounds",
    )
    assert body["details"][0]["location"] == ["body", field]


@pytest.mark.parametrize("field", ["Sem1Grade", "Sem2Grade", "Target", "unknown"])
def test_predict_rejects_unknown_and_future_fields(client, field):
    response = client.post(
        "/predict",
        json={**SAMPLE_PAYLOAD, field: "private-sensitive-value"},
        headers={"X-Request-ID": "extra-field"},
    )
    body = assert_error(response, 422, "validation_error", "extra-field")
    assert body["details"][0]["error_type"] == "extra_forbidden"
    assert body["details"][0]["location"] == ["body", field]
    assert "private-sensitive-value" not in response.text
    assert "input" not in body["details"][0]


@pytest.mark.parametrize("payload", [[], "string", 3, None])
def test_predict_requires_json_object(client, payload):
    assert_error(
        client.post(
            "/predict",
            content=json.dumps(payload),
            headers={
                "Content-Type": "application/json",
                "X-Request-ID": "not-object",
            },
        ),
        422,
        "validation_error",
        "not-object",
    )


def test_invalid_json_and_unknown_routes(client):
    response = client.post(
        "/predict",
        content="{broken",
        headers={
            "Content-Type": "application/json",
            "X-Request-ID": "bad-json",
        },
    )
    assert_error(response, 422, "validation_error", "bad-json")
    assert_error(
        client.get("/unknown", headers={"X-Request-ID": "missing"}), 404, "not_found", "missing"
    )
    assert_error(
        client.get("/predict", headers={"X-Request-ID": "method"}),
        405,
        "method_not_allowed",
        "method",
    )


@pytest.mark.parametrize("incoming", [None, "", " ", "a" * 129, "bad/id"])
def test_request_id_is_generated_for_absent_or_invalid_value(client, incoming):
    headers = {} if incoming is None else {"X-Request-ID": incoming}
    response = client.post("/predict", json=SAMPLE_PAYLOAD, headers=headers)
    assert response.status_code == 200
    request_id = response.json()["request_id"]
    assert str(UUID(request_id)) == request_id
    assert response.headers["X-Request-ID"] == request_id


def test_not_ready_returns_503_while_healthz_stays_200(tmp_path):
    with TestClient(create_app(model_path=tmp_path / "private-missing.skops")) as client:
        assert client.get("/healthz").json() == {"status": "ok"}
        for path, method in [("/readyz", "get"), ("/predict", "post")]:
            kwargs = {"json": SAMPLE_PAYLOAD} if method == "post" else {}
            response = getattr(client, method)(path, headers={"X-Request-ID": "no-model"}, **kwargs)
            assert_error(response, 503, "not_ready", "no-model")
            assert "private-missing.skops" not in response.text
            assert str(tmp_path) not in response.text
        assert client.get("/openapi.json").status_code == 200
        assert client.get("/metrics").status_code == 200


def test_corrupt_model_prevents_asgi_startup(tmp_path):
    path = tmp_path / "broken.skops"
    path.write_bytes(b"not an archive")
    with (
        pytest.raises(RuntimeError, match="Failed to load skops model"),
        TestClient(create_app(model_path=path)),
    ):
        pytest.fail("A corrupt model must prevent requests from being served")


def test_lifespan_loads_once_and_releases_model(trained_skops_model, monkeypatch):
    original_load = serve.load_model_state
    calls = []

    def counted_load(*args, **kwargs):
        calls.append(True)
        return original_load(*args, **kwargs)

    monkeypatch.setattr(serve, "load_model_state", counted_load)
    application = create_app(model_path=trained_skops_model)
    assert calls == []
    application.openapi()
    assert calls == []
    with TestClient(application) as client:
        assert len(calls) == 1
        assert client.post("/predict", json=SAMPLE_PAYLOAD).status_code == 200
        assert client.post("/predict", json=SAMPLE_PAYLOAD).status_code == 200
        state = application.state.model_state
        assert state.ready
        assert len(calls) == 1
    assert state.model is None and not state.ready


def test_internal_failure_returns_safe_correlated_500(client, monkeypatch):
    def fail(_):
        raise RuntimeError("private-internal-file-path")

    monkeypatch.setattr(client.app.state.model_state.model, "predict_proba", fail)
    response = client.post("/predict", json=SAMPLE_PAYLOAD, headers={"X-Request-ID": "failed"})
    assert_error(response, 500, "internal_error", "failed")
    assert "private-internal-file-path" not in response.text


def test_openapi_contract_and_data_bounds(client):
    schema = client.get("/openapi.json").json()
    assert schema["info"]["version"] == "0.3.0"
    operation = schema["paths"]["/predict"]["post"]
    assert operation["requestBody"]["required"] is True
    assert operation["requestBody"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/PredictionRequest"
    )
    request = schema["components"]["schemas"]["PredictionRequest"]
    assert set(request["required"]) == set(EARLY_FEATURES)
    assert request["additionalProperties"] is False
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))["columns"]
    for field in EARLY_FEATURES:
        prop = request["properties"][field]
        definition = contract[field]
        assert prop["type"] == "integer"
        assert prop["minimum"] == definition.get(
            "minimum", min(definition.get("allowed_values", [0]))
        )
        assert prop["maximum"] == definition.get(
            "maximum", max(definition.get("allowed_values", [0]))
        )
    for status, model in [
        ("200", "PredictionResponse"),
        ("422", "ErrorResponse"),
        ("503", "ErrorResponse"),
    ]:
        assert operation["responses"][status]["content"]["application/json"]["schema"][
            "$ref"
        ].endswith("/" + model)
    assert schema["paths"]["/readyz"]["get"]["responses"]["503"]["content"]["application/json"][
        "schema"
    ]["$ref"].endswith("/ErrorResponse")
    response_schema = schema["components"]["schemas"]["PredictionResponse"]
    assert set(response_schema["required"]) == {
        "predicted_class",
        "probabilities",
        "model_version",
        "request_id",
    }
    assert set(response_schema["properties"]["predicted_class"]["enum"]) == set(CLASS_NAMES)
    assert set(schema["components"]["schemas"]["ErrorResponse"]["required"]) == {
        "error_code",
        "message",
        "request_id",
        "details",
    }


def test_docs_and_metrics(client):
    assert client.get("/docs").status_code == 200
    assert "/openapi.json" in client.get("/docs").text
    # LR11: /metrics exposes Prometheus text format instead of a JSON counter.
    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    client.get("/healthz")
    body = client.get("/metrics").text
    assert "http_requests_total" in body
    assert 'route="/healthz"' in body


def test_contract_boundary_values_are_accepted(client):
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))["columns"]
    for field in EARLY_FEATURES:
        spec = contract[field]
        bounds = spec.get("allowed_values", [spec.get("minimum"), spec.get("maximum")])
        for value in bounds:
            assert client.post("/predict", json={**SAMPLE_PAYLOAD, field: value}).status_code == 200
