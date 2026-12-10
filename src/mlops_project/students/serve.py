"""HTTP service for student dropout predictions (Lab 6–7, variant 10)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import numpy as np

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


def _not_ready_payload(request_id: str, reason: str) -> dict[str, Any]:
    return {
        "error_code": "not_ready",
        "message": "Model artifact is not loaded or not ready",
        "request_id": request_id,
        "details": [
            {
                "location": ["model"],
                "message": "Model is unavailable",
                "error_type": "not_ready",
            }
        ],
    }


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
    bounds: dict[str, tuple[float | None, float | None]] = {
        name: (None, None) for name in features
    }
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


def create_handler(state: ModelState) -> type[BaseHTTPRequestHandler]:
    class StudentDropoutHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _send_json(
            self,
            status_code: int,
            body: dict[str, Any],
            request_id: str | None = None,
        ) -> None:
            raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            if request_id:
                self.send_header("X-Request-ID", request_id)
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            request_id = _resolve_request_id(self.headers)
            if path == "/healthz":
                self._send_json(HTTPStatus.OK, {"status": "ok"}, request_id=request_id)
                return

            if path == "/readyz":
                if not state.ready or state.model is None:
                    self._send_json(
                        HTTPStatus.SERVICE_UNAVAILABLE,
                        _not_ready_payload(
                            request_id=request_id,
                            reason=state.reason or "Model is not loaded",
                        ),
                        request_id=request_id,
                    )
                    return
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ready",
                        "model_version": state.model_version,
                    },
                    request_id=request_id,
                )
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"}, request_id=request_id)

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            request_id = _resolve_request_id(self.headers)
            if path != "/predict":
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"}, request_id=request_id)
                return

            if not state.ready or state.model is None:
                self._send_json(
                    HTTPStatus.SERVICE_UNAVAILABLE,
                    _not_ready_payload(
                        request_id=request_id,
                        reason=state.reason or "Model is not loaded",
                    ),
                    request_id=request_id,
                )
                return

            content_length_raw = self.headers.get("Content-Length", "0")
            try:
                content_length = int(content_length_raw)
            except ValueError:
                self._send_json(
                    HTTPStatus.UNPROCESSABLE_ENTITY,
                    {"detail": "Invalid Content-Length", "request_id": request_id},
                    request_id=request_id,
                )
                return

            raw_body = self.rfile.read(max(content_length, 0))
            try:
                payload = json.loads(raw_body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(
                    HTTPStatus.UNPROCESSABLE_ENTITY,
                    {"detail": "Invalid JSON payload", "request_id": request_id},
                    request_id=request_id,
                )
                return

            row, err = validate_and_build_row(payload, state)
            if err is not None or row is None:
                self._send_json(
                    HTTPStatus.UNPROCESSABLE_ENTITY,
                    {"detail": err, "request_id": request_id},
                    request_id=request_id,
                )
                return

            probs = state.model.predict_proba(row)[0]
            prob_map = _format_probabilities(state.model, probs)
            pred_idx = int(np.argmax(probs))
            predicted_class = (
                CLASS_NAMES[pred_idx] if 0 <= pred_idx < len(CLASS_NAMES) else str(pred_idx)
            )

            self._send_json(
                HTTPStatus.OK,
                {
                    "predicted_class": predicted_class,
                    "probabilities": prob_map,
                    "model_version": state.model_version,
                    "request_id": request_id,
                },
                request_id=request_id,
            )

        def log_message(self, format: str, *args: Any) -> None:
            return

    return StudentDropoutHandler


def run_server(
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    state: ModelState | None = None,
) -> None:
    if state is not None:
        resolved_state = state
        handler = create_handler(resolved_state)
        server = ThreadingHTTPServer((host, port), handler)
        try:
            server.serve_forever()
        finally:
            server.server_close()
        return

    with model_lifespan() as loaded_state:
        handler = create_handler(loaded_state)
        server = ThreadingHTTPServer((host, port), handler)
        try:
            server.serve_forever()
        finally:
            server.server_close()


def main() -> None:
    host = os.getenv("APP_HOST", DEFAULT_HOST)
    port = int(os.getenv("APP_PORT", str(DEFAULT_PORT)))
    run_server(host=host, port=port)


if __name__ == "__main__":
    main()
