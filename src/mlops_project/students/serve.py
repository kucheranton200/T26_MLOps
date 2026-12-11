"""Strict FastAPI prediction contract (Lab 7, students variant)."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import uuid
import zipfile
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Self

import numpy as np
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.exceptions import HTTPException

DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8080
DEFAULT_MODEL_PATH = "/app/models/model.skops"
DEFAULT_CONTRACT_PATH = "data/students_contract.json"
DEFAULT_PARAMS_PATH = "students/params.yaml"

EARLY_FEATURES: tuple[str, ...] = (
    "Age",
    "Gender",
    "DaytimeAttendance",
    "Scholarship",
    "PrevGrade",
    "AdmissionGrade",
)

CLASS_NAMES: tuple[str, ...] = ("Dropout", "Enrolled", "Graduate")


@dataclass
class ModelState:
    ready: bool
    reason: str | None = None
    model: Any = None
    model_version: str | None = None
    expected_features: tuple[str, ...] = EARLY_FEATURES
    feature_bounds: dict[str, tuple[float | None, float | None]] | None = None


def _resolve_request_id(headers: Any) -> str:
    incoming = headers.get("X-Request-ID") if headers is not None else None
    if incoming and re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", incoming):
        return incoming
    return str(uuid.uuid4())


def _sha256_prefix(path: Path, length: int = 12) -> str:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest[:length]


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


def load_model_state(
    model_path: str | Path | None = None,
    contract_path: str | Path | None = None,
    params_path: str | Path | None = None,
) -> ModelState:
    """Load skops model once: 503-ready state when missing, fail loudly if corrupted."""
    m_path = Path(model_path or os.getenv("MODEL_PATH", DEFAULT_MODEL_PATH))
    c_path = Path(contract_path or os.getenv("CONTRACT_PATH", DEFAULT_CONTRACT_PATH))
    p_path = Path(params_path or os.getenv("PARAMS_PATH", DEFAULT_PARAMS_PATH))

    feature_config = _detect_feature_config(p_path)
    try:
        bounds = _load_contract_bounds(c_path, EARLY_FEATURES)
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Invalid contract file at {c_path}: {exc}") from exc

    if not m_path.exists() or not m_path.is_file():
        return ModelState(
            ready=False,
            reason=f"Model file not found: {m_path}",
            expected_features=EARLY_FEATURES,
            feature_bounds=bounds,
        )

    try:
        import skops.io as sio

        untrusted = sio.get_untrusted_types(file=m_path)
        if untrusted:
            raise RuntimeError("Untrusted types detected in skops artifact")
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
        raise RuntimeError(f"Failed to load skops model: {exc}") from exc

    _, model_features = _extract_estimator_and_features(model)
    if model_features is not None and tuple(model_features) != EARLY_FEATURES:
        raise RuntimeError(
            f"Feature mismatch: expected {list(EARLY_FEATURES)}, got {model_features}"
        )

    if not hasattr(model, "predict_proba"):
        raise RuntimeError("Loaded model does not support predict_proba")

    sha_prefix = _sha256_prefix(m_path, length=12)
    model_version = f"{feature_config}-{sha_prefix}"

    return ModelState(
        ready=True,
        reason=None,
        model=model,
        model_version=model_version,
        expected_features=EARLY_FEATURES,
        feature_bounds=bounds,
    )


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
    payload: Any,
    state: ModelState,
) -> tuple[np.ndarray | None, str | None]:
    """Validate incoming JSON payload strictly against 6 features and contract bounds."""
    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object"

    expected_set = set(state.expected_features)
    provided_set = set(payload.keys())

    missing = [f for f in state.expected_features if f not in provided_set]
    extra = sorted(provided_set - expected_set)

    if missing:
        return None, f"Missing required fields: {missing}"
    if extra:
        return None, f"Unexpected fields: {extra}"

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
    # Bounds are pinned to data contract 2.0.0; the schema test detects drift.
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
    body = ErrorResponse(
        error_code=code,
        message=message,
        request_id=request.state.request_id,
        details=details or [],
    )
    return JSONResponse(status_code=status, content=body.model_dump())


def create_app(
    model_path: str | Path | None = None,
    contract_path: str | Path | None = None,
    params_path: str | Path | None = None,
) -> FastAPI:
    """Create an app without loading a model until ASGI startup."""

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        with model_lifespan(model_path, contract_path, params_path) as state:
            application.state.model_state = state
            yield

    application = FastAPI(
        title="Student dropout prediction API", version="0.3.0", lifespan=lifespan
    )
    application.state.model_state = ModelState(ready=False)
    application.state.requests_total = 0

    @application.middleware("http")
    async def correlate_request(request: Request, call_next):
        request.state.request_id = _resolve_request_id(request.headers)
        try:
            response = await call_next(request)
        except Exception:
            logging.getLogger(__name__).exception(
                "Prediction API failure request_id=%s",
                request.state.request_id,
            )
            response = _error(request, 500, "internal_error", "Internal server error")
        response.headers["X-Request-ID"] = request.state.request_id
        application.state.requests_total += 1
        return response

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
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
        return _error(
            request,
            503,
            "not_ready",
            "Model is not ready",
            [
                ErrorDetail(
                    location=["model"], message="Model is unavailable", error_type="not_ready"
                ),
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
        if error is not None:
            return _error(
                request,
                422,
                "validation_error",
                "Request violates data contract",
                [
                    ErrorDetail(location=["body"], message=error, error_type="value_error"),
                ],
            )
        probs = _format_probabilities(state.model, state.model.predict_proba(row)[0])
        return PredictionResponse(
            predicted_class=max(probs, key=probs.get),
            probabilities=Probabilities(**probs),
            model_version=state.model_version,
            request_id=request.state.request_id,
        )

    @application.get("/metrics")
    def metrics() -> dict[str, int]:
        return {"requests_total": application.state.requests_total}

    return application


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
