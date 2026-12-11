"""FastAPI prediction service with Prometheus metrics and structured JSON logs (Lab 11)."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
import uuid
import zipfile
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Literal, Self

import numpy as np
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.exceptions import HTTPException

DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8080
DEFAULT_MODEL_PATH = "/app/models/model.skops"
DEFAULT_CONTRACT_PATH = "data/students_contract.json"
DEFAULT_PARAMS_PATH = "students/params.yaml"
DEFAULT_MODEL_NAME = "team-2-students-dropout-classifier"

KNOWN_ROUTES: frozenset[str] = frozenset({"/healthz", "/readyz", "/predict", "/metrics"})

EARLY_FEATURES: tuple[str, ...] = (
    "Age",
    "Gender",
    "DaytimeAttendance",
    "Scholarship",
    "PrevGrade",
    "AdmissionGrade",
)

CLASS_NAMES: tuple[str, ...] = ("Dropout", "Enrolled", "Graduate")

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests received by the service",
    labelnames=("method", "route", "status"),
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    labelnames=("method", "route"),
)

PREDICTION_OUTCOMES_TOTAL = Counter(
    "prediction_outcomes_total",
    "Total prediction outcomes and error states",
    labelnames=("outcome",),
)

MODEL_INFO = Gauge(
    "model_info",
    "Active model metadata gauge (value is always 1 when set)",
    labelnames=("model_name", "model_version", "source_commit"),
)


@dataclass
class ModelState:
    ready: bool
    reason: str | None = None
    model: Any = None
    model_name: str = DEFAULT_MODEL_NAME
    model_version: str = "unversioned"
    source_commit: str = "unknown"
    expected_features: tuple[str, ...] = EARLY_FEATURES
    feature_bounds: dict[str, tuple[float | None, float | None]] | None = None


def normalize_route(request: Request) -> str:
    route_obj = request.scope.get("route")
    template = getattr(route_obj, "path", None)
    if isinstance(template, str) and template in KNOWN_ROUTES:
        return template
    raw_path = request.url.path
    return raw_path if raw_path in KNOWN_ROUTES else "unmatched"


def _resolve_request_id(headers: Any) -> str:
    incoming = headers.get("X-Request-ID") if headers is not None else None
    if incoming and re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", incoming):
        return incoming
    return str(uuid.uuid4())


def _resolve_model_name() -> str:
    val = os.getenv("MODEL_NAME", "").strip()
    return val if val else DEFAULT_MODEL_NAME


def _resolve_source_commit() -> str:
    val = os.getenv("SOURCE_COMMIT", "").strip()
    return val if val else "unknown"


def _sha256_prefix(path: Path, length: int = 12) -> str:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest[:length]


def _resolve_model_version(feature_config: str, model_path: Path) -> str:
    env_version = os.getenv("MODEL_VERSION", "").strip()
    if env_version:
        return env_version
    if model_path.exists() and model_path.is_file():
        return f"{feature_config}-{_sha256_prefix(model_path, length=12)}"
    return f"{feature_config}-unloaded"


def _set_model_info_gauge(state: ModelState) -> None:
    MODEL_INFO.clear()
    MODEL_INFO.labels(
        model_name=state.model_name,
        model_version=state.model_version,
        source_commit=state.source_commit,
    ).set(1.0)


def _emit_json_log(
    *,
    request_id: str,
    status: int,
    duration_ms: float,
    model_name: str,
    model_version: str,
) -> None:
    record = {
        "request_id": request_id,
        "status": int(status),
        "duration_ms": round(float(duration_ms), 3),
        "model_name": model_name,
        "model_version": model_version,
    }
    print(json.dumps(record, ensure_ascii=False), flush=True)


def _detect_feature_config(params_path: Path) -> str:
    if not params_path.exists():
        return "early"
    try:
        for raw_line in params_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if line.startswith("config:"):
                val = line.split(":", 1)[1].strip().strip('"').strip("'")
                if val:
                    return val
    except OSError:
        pass
    return "early"


def _load_contract_bounds(
    contract_path: Path,
    features: tuple[str, ...],
) -> dict[str, tuple[float | None, float | None]]:
    bounds: dict[str, tuple[float | None, float | None]] = {name: (None, None) for name in features}
    if not contract_path.exists():
        return bounds

    data = json.loads(contract_path.read_text(encoding="utf-8"))
    columns = data.get("columns")
    if not isinstance(columns, dict):
        return bounds

    for name in features:
        col_cfg = columns.get(name)
        if not isinstance(col_cfg, dict):
            continue
        min_v = col_cfg.get("minimum")
        max_v = col_cfg.get("maximum")
        low = float(min_v) if min_v is not None else None
        high = float(max_v) if max_v is not None else None
        bounds[name] = (low, high)

    return bounds


def _extract_estimator_and_features(model: Any) -> tuple[Any, list[str] | None]:
    if hasattr(model, "feature_names_in_"):
        return model, [str(x) for x in model.feature_names_in_]
    if hasattr(model, "named_steps"):
        for step in reversed(list(model.named_steps.values())):
            if hasattr(step, "feature_names_in_"):
                return model, [str(x) for x in step.feature_names_in_]
    if hasattr(model, "steps"):
        for _, step in reversed(list(model.steps)):
            if hasattr(step, "feature_names_in_"):
                return model, [str(x) for x in step.feature_names_in_]
    return model, None


def _not_ready_state(
    *,
    reason: str,
    model_name: str,
    model_version: str,
    source_commit: str,
    bounds: dict[str, tuple[float | None, float | None]],
) -> ModelState:
    state = ModelState(
        ready=False,
        reason=reason,
        model=None,
        model_name=model_name,
        model_version=model_version,
        source_commit=source_commit,
        expected_features=EARLY_FEATURES,
        feature_bounds=bounds,
    )
    _set_model_info_gauge(state)
    return state


def load_model_state(
    model_path: str | Path | None = None,
    contract_path: str | Path | None = None,
    params_path: str | Path | None = None,
) -> ModelState:
    """Load skops model safely once: 503-ready state when missing or corrupt."""
    m_path = Path(model_path or os.getenv("MODEL_PATH", DEFAULT_MODEL_PATH))
    c_path = Path(contract_path or os.getenv("CONTRACT_PATH", DEFAULT_CONTRACT_PATH))
    p_path = Path(params_path or os.getenv("PARAMS_PATH", DEFAULT_PARAMS_PATH))

    model_name = _resolve_model_name()
    source_commit = _resolve_source_commit()
    feature_config = _detect_feature_config(p_path)
    model_version = _resolve_model_version(feature_config, m_path)

    try:
        bounds = _load_contract_bounds(c_path, EARLY_FEATURES)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Invalid contract file at {c_path}: {exc}") from exc

    if not m_path.exists() or not m_path.is_file():
        return _not_ready_state(
            reason=f"Model file not found: {m_path}",
            model_name=model_name,
            model_version=model_version,
            source_commit=source_commit,
            bounds=bounds,
        )

    try:
        import skops.io as sio

        untrusted = sio.get_untrusted_types(file=m_path)
        if untrusted:
            return _not_ready_state(
                reason="Untrusted types detected in skops artifact",
                model_name=model_name,
                model_version=model_version,
                source_commit=source_commit,
                bounds=bounds,
            )
        model = sio.load(m_path, trusted=[])
    except (
        OSError,
        ValueError,
        RuntimeError,
        KeyError,
        ImportError,
        AttributeError,
        zipfile.BadZipFile,
    ) as exc:
        return _not_ready_state(
            reason=f"Failed to load skops model: {exc}",
            model_name=model_name,
            model_version=model_version,
            source_commit=source_commit,
            bounds=bounds,
        )

    _, model_features = _extract_estimator_and_features(model)
    if model_features is not None and tuple(model_features) != EARLY_FEATURES:
        return _not_ready_state(
            reason=f"Feature mismatch: expected {list(EARLY_FEATURES)}, got {model_features}",
            model_name=model_name,
            model_version=model_version,
            source_commit=source_commit,
            bounds=bounds,
        )

    if not hasattr(model, "predict_proba"):
        return _not_ready_state(
            reason="Loaded model does not support predict_proba",
            model_name=model_name,
            model_version=model_version,
            source_commit=source_commit,
            bounds=bounds,
        )

    state = ModelState(
        ready=True,
        reason=None,
        model=model,
        model_name=model_name,
        model_version=model_version,
        source_commit=source_commit,
        expected_features=EARLY_FEATURES,
        feature_bounds=bounds,
    )
    _set_model_info_gauge(state)
    return state


@contextmanager
def model_lifespan(
    model_path: str | Path | None = None,
    contract_path: str | Path | None = None,
    params_path: str | Path | None = None,
) -> Iterator[ModelState]:
    state = load_model_state(
        model_path=model_path,
        contract_path=contract_path,
        params_path=params_path,
    )
    try:
        yield state
    finally:
        state.model = None
        state.ready = False


def validate_and_build_row(
    payload: dict[str, Any],
    state: ModelState,
) -> tuple[np.ndarray | None, str | None]:
    """Validate incoming payload against 6 features and contract bounds."""
    bounds = state.feature_bounds or {f: (None, None) for f in state.expected_features}
    values: list[float] = []

    for name in state.expected_features:
        raw_val = payload[name]
        if isinstance(raw_val, bool) or not isinstance(raw_val, (int, float)):
            return None, f"Field '{name}' must be a finite number"
        num_val = float(raw_val)
        if not np.isfinite(num_val):
            return None, f"Field '{name}' must be a finite number"

        low, high = bounds.get(name, (None, None))
        if low is not None and num_val < low:
            return None, f"Field '{name}' value {num_val} is below min {low}"
        if high is not None and num_val > high:
            return None, f"Field '{name}' value {num_val} is above max {high}"

        values.append(num_val)

    return np.array([values], dtype=float), None


def _format_probabilities(model: Any, probs_row: np.ndarray) -> dict[str, float]:
    classes = getattr(model, "classes_", None)
    result: dict[str, float] = {name: 0.0 for name in CLASS_NAMES}

    if classes is not None and len(classes) == len(probs_row):
        for cls_val, p_val in zip(classes, probs_row):
            p_float = float(p_val)
            try:
                idx = int(cls_val)
                if 0 <= idx < len(CLASS_NAMES):
                    result[CLASS_NAMES[idx]] = p_float
                    continue
            except (ValueError, TypeError):
                pass
            label = str(cls_val)
            if label in result:
                result[label] = p_float
    else:
        for idx, name in enumerate(CLASS_NAMES):
            if idx < len(probs_row):
                result[name] = float(probs_row[idx])

    return result


class PredictionRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        json_schema_extra={
            "examples": [
                {
                    "Age": 20,
                    "Gender": 1,
                    "DaytimeAttendance": 1,
                    "Scholarship": 0,
                    "PrevGrade": 130,
                    "AdmissionGrade": 125,
                }
            ]
        },
    )

    Age: int = Field(ge=16, le=99)
    Gender: int = Field(ge=0, le=1)
    DaytimeAttendance: int = Field(ge=0, le=1)
    Scholarship: int = Field(ge=0, le=1)
    PrevGrade: int = Field(ge=100, le=185)
    AdmissionGrade: int = Field(ge=100, le=185)


class Probabilities(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    Dropout: float = Field(ge=0, le=1)
    Enrolled: float = Field(ge=0, le=1)
    Graduate: float = Field(ge=0, le=1)


class PredictionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    predicted_class: Literal["Dropout", "Enrolled", "Graduate"]
    probabilities: Probabilities
    model_version: str = Field(min_length=1)
    request_id: str = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def consistent_prediction(self) -> Self:
        probs = self.probabilities.model_dump()
        if not math.isclose(sum(probs.values()), 1.0, rel_tol=0, abs_tol=1e-5):
            raise ValueError("Probabilities must sum to one")
        if probs[self.predicted_class] != max(probs.values()):
            raise ValueError("Predicted class must have maximum probability")
        return self


class ErrorDetail(BaseModel):
    location: list[str | int]
    message: str
    error_type: str


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    request_id: str = Field(min_length=1, max_length=128)
    details: list[ErrorDetail]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ReadyResponse(BaseModel):
    status: Literal["ready"] = "ready"
    model_version: str = Field(min_length=1)


def _error(
    request: Request,
    status: int,
    code: str,
    message: str,
    details: list[ErrorDetail] | None = None,
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None) or _resolve_request_id(request.headers)
    body = ErrorResponse(
        error_code=code,
        message=message,
        request_id=request_id,
        details=details or [],
    )
    return JSONResponse(status_code=status, content=body.model_dump())


def create_app(
    model_path: str | Path | None = None,
    contract_path: str | Path | None = None,
    params_path: str | Path | None = None,
) -> FastAPI:
    """Create FastAPI app with Prometheus metrics and JSON logs."""

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        with model_lifespan(model_path, contract_path, params_path) as state:
            application.state.model_state = state
            yield

    application = FastAPI(
        title="Student dropout prediction API", version="0.3.0", lifespan=lifespan
    )
    initial_state = ModelState(
        ready=False,
        model_name=_resolve_model_name(),
        model_version=_resolve_model_version(
            _detect_feature_config(
                Path(params_path or os.getenv("PARAMS_PATH", DEFAULT_PARAMS_PATH))
            ),
            Path(model_path or os.getenv("MODEL_PATH", DEFAULT_MODEL_PATH)),
        ),
        source_commit=_resolve_source_commit(),
    )
    _set_model_info_gauge(initial_state)
    application.state.model_state = initial_state

    @application.middleware("http")
    async def observe_request(request: Request, call_next):
        started_at = time.perf_counter()
        request_id = _resolve_request_id(request.headers)
        request.state.request_id = request_id
        route = normalize_route(request)
        status_code = 500

        try:
            response = await call_next(request)
            status_code = int(response.status_code)
        except Exception:  # noqa: BLE001
            route = normalize_route(request)
            response = _error(request, 500, "internal_error", "Internal server error")
            status_code = int(response.status_code)

        route = normalize_route(request)
        elapsed_sec = max(0.0, time.perf_counter() - started_at)
        response.headers["X-Request-ID"] = request_id

        HTTP_REQUESTS_TOTAL.labels(
            method=request.method,
            route=route,
            status=str(status_code),
        ).inc()
        HTTP_REQUEST_DURATION_SECONDS.labels(
            method=request.method,
            route=route,
        ).observe(elapsed_sec)

        state: ModelState = getattr(application.state, "model_state", initial_state)
        _emit_json_log(
            request_id=request_id,
            status=status_code,
            duration_ms=elapsed_sec * 1000.0,
            model_name=state.model_name,
            model_version=state.model_version,
        )
        return response

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        PREDICTION_OUTCOMES_TOTAL.labels(outcome="validation_error").inc()
        details = [
            ErrorDetail(
                location=list(item["loc"]),
                message=item["msg"],
                error_type=item["type"],
            )
            for item in exc.errors()
        ]
        return _error(request, 422, "validation_error", "Request violates API contract", details)

    @application.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        codes = {404: "not_found", 405: "method_not_allowed"}
        return _error(
            request,
            exc.status_code,
            codes.get(exc.status_code, "http_error"),
            "Endpoint not found" if exc.status_code == 404 else "HTTP request rejected",
        )

    def unavailable(request: Request) -> JSONResponse:
        PREDICTION_OUTCOMES_TOTAL.labels(outcome="not_ready").inc()
        return _error(
            request,
            503,
            "not_ready",
            "Model is not ready",
            [
                ErrorDetail(
                    location=["model"], message="Model is unavailable", error_type="not_ready"
                )
            ],
        )

    @application.get("/healthz", response_model=HealthResponse)
    def healthz():
        return HealthResponse()

    @application.get(
        "/readyz", response_model=ReadyResponse, responses={503: {"model": ErrorResponse}}
    )
    def readyz(request: Request):
        state = application.state.model_state
        if not state.ready or state.model is None:
            return unavailable(request)
        return ReadyResponse(model_version=state.model_version)

    @application.post(
        "/predict",
        response_model=PredictionResponse,
        responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
    )
    def predict(payload: PredictionRequest, request: Request):
        state = application.state.model_state
        if not state.ready or state.model is None:
            return unavailable(request)
        row, error = validate_and_build_row(payload.model_dump(), state)
        if error is not None or row is None:
            PREDICTION_OUTCOMES_TOTAL.labels(outcome="validation_error").inc()
            return _error(
                request,
                422,
                "validation_error",
                "Request violates data contract",
                [
                    ErrorDetail(
                        location=["body"],
                        message=error or "Invalid input",
                        error_type="value_error",
                    )
                ],
            )
        probs = _format_probabilities(state.model, state.model.predict_proba(row)[0])
        predicted_class = max(probs, key=probs.get)
        PREDICTION_OUTCOMES_TOTAL.labels(outcome=predicted_class).inc()
        return PredictionResponse(
            predicted_class=predicted_class,
            probabilities=Probabilities(**probs),
            model_version=state.model_version,
            request_id=request.state.request_id,
        )

    @application.get("/metrics")
    def metrics() -> Response:
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return application


def create_handler(state: ModelState | None = None) -> type[BaseHTTPRequestHandler]:
    """Create a stdlib BaseHTTPRequestHandler subclass backed by the service state."""
    active_state = state or ModelState(
        ready=False,
        model_name=_resolve_model_name(),
        model_version=_resolve_model_version(
            _detect_feature_config(Path(os.getenv("PARAMS_PATH", DEFAULT_PARAMS_PATH))),
            Path(os.getenv("MODEL_PATH", DEFAULT_MODEL_PATH)),
        ),
        source_commit=_resolve_source_commit(),
    )

    class _ServiceHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, status: int, body: dict[str, Any]) -> None:
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_bytes(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _handle(self, method: str) -> None:
            started_at = time.perf_counter()
            req_id = _resolve_request_id(self.headers)
            parsed_path = self.path.split("?", 1)[0]
            route = parsed_path if parsed_path in KNOWN_ROUTES else "unmatched"
            content_len = int(self.headers.get("Content-Length", "0") or "0")
            raw_body = self.rfile.read(content_len) if content_len > 0 else b""

            if method == "GET" and parsed_path == "/healthz":
                status_code = 200
                self._send_json(status_code, {"status": "ok"})
            elif method == "GET" and parsed_path == "/readyz":
                if not active_state.ready or active_state.model is None:
                    PREDICTION_OUTCOMES_TOTAL.labels(outcome="not_ready").inc()
                    status_code = 503
                    self._send_json(
                        status_code,
                        {
                            "status": "not_ready",
                            "reason": active_state.reason or "Model is not ready",
                            "error_code": "not_ready",
                            "message": "Model is not ready",
                            "detail": "Model is not ready",
                            "request_id": req_id,
                            "details": [],
                        },
                    )
                else:
                    status_code = 200
                    self._send_json(
                        status_code,
                        {"status": "ready", "model_version": active_state.model_version},
                    )
            elif method == "GET" and parsed_path == "/metrics":
                status_code = 200
                self._send_bytes(status_code, CONTENT_TYPE_LATEST, generate_latest())
            elif method == "POST" and parsed_path == "/predict":
                if not active_state.ready or active_state.model is None:
                    PREDICTION_OUTCOMES_TOTAL.labels(outcome="not_ready").inc()
                    status_code = 503
                    self._send_json(
                        status_code,
                        {
                            "status": "not_ready",
                            "error_code": "not_ready",
                            "message": "Model is not ready",
                            "detail": "Model is not ready",
                            "request_id": req_id,
                            "details": [],
                        },
                    )
                else:
                    try:
                        data = json.loads(raw_body.decode("utf-8"))
                        if not isinstance(data, dict):
                            raise TypeError("Payload must be a JSON object")
                        req_model = PredictionRequest.model_validate(data)
                        row, err = validate_and_build_row(req_model.model_dump(), active_state)
                        if err or row is None:
                            raise ValueError(err or "Invalid payload")
                        probs = _format_probabilities(
                            active_state.model,
                            active_state.model.predict_proba(row)[0],
                        )
                        predicted_class = max(probs, key=probs.get)
                        PREDICTION_OUTCOMES_TOTAL.labels(outcome=predicted_class).inc()
                        resp = PredictionResponse(
                            predicted_class=predicted_class,
                            probabilities=Probabilities(**probs),
                            model_version=active_state.model_version,
                            request_id=req_id,
                        )
                        status_code = 200
                        self._send_bytes(
                            status_code,
                            "application/json",
                            resp.model_dump_json().encode("utf-8"),
                        )
                    except Exception as exc:  # noqa: BLE001
                        PREDICTION_OUTCOMES_TOTAL.labels(outcome="validation_error").inc()
                        status_code = 422
                        self._send_json(
                            status_code,
                            {
                                "status": "validation_error",
                                "error_code": "validation_error",
                                "message": str(exc),
                                "detail": str(exc),
                                "request_id": req_id,
                                "details": [],
                            },
                        )
            else:
                status_code = 404
                self._send_json(
                    status_code,
                    {
                        "status": "not_found",
                        "error_code": "not_found",
                        "message": "Endpoint not found",
                        "detail": "Endpoint not found",
                        "request_id": req_id,
                        "details": [],
                    },
                )

            elapsed_sec = max(0.0, time.perf_counter() - started_at)
            HTTP_REQUESTS_TOTAL.labels(
                method=method,
                route=route,
                status=str(status_code),
            ).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=method,
                route=route,
            ).observe(elapsed_sec)
            _emit_json_log(
                request_id=req_id,
                status=status_code,
                duration_ms=elapsed_sec * 1000.0,
                model_name=active_state.model_name,
                model_version=active_state.model_version,
            )

        def do_GET(self) -> None:
            self._handle("GET")

        def do_POST(self) -> None:
            self._handle("POST")

    return _ServiceHandler


app = create_app()


def run_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> None:
    import uvicorn

    uvicorn.run(app, host=host, port=port)


def main() -> None:
    run_server(
        host=os.getenv("APP_HOST", DEFAULT_HOST),
        port=int(os.getenv("APP_PORT", str(DEFAULT_PORT))),
    )


if __name__ == "__main__":
    main()
