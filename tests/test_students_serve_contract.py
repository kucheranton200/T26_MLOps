"""Regression tests for serving contract loading and invalid model artifacts."""

from __future__ import annotations

from pathlib import Path

import pytest

from mlops_project.students import serve
from mlops_project.students.serve import (
    EARLY_FEATURES,
    ModelState,
    _load_contract_bounds,
    load_model_state,
    validate_and_build_row,
)

CONTRACT_PATH = Path("data/students_contract.json")
PARAMS_PATH = Path("students/params.yaml")


def test_contract_minimum_and_maximum_are_loaded() -> None:
    bounds = _load_contract_bounds(CONTRACT_PATH, EARLY_FEATURES)

    assert bounds["Age"] == (16.0, 99.0)
    assert bounds["PrevGrade"] == (100.0, 185.0)


def test_payload_outside_contract_bounds_is_rejected() -> None:
    bounds = _load_contract_bounds(CONTRACT_PATH, EARLY_FEATURES)
    state = ModelState(ready=True, expected_features=EARLY_FEATURES, feature_bounds=bounds)
    payload = {
        "Age": 15,
        "Gender": 0,
        "DaytimeAttendance": 1,
        "Scholarship": 0,
        "PrevGrade": 150,
        "AdmissionGrade": 150,
    }

    row, error = validate_and_build_row(payload, state)

    assert row is None
    assert error == "Field 'Age' value 15.0 is below min 16.0"


def test_corrupt_skops_artifact_fails_startup(tmp_path: Path) -> None:
    model_path = tmp_path / "corrupt.skops"
    model_path.write_bytes(b"not a skops archive")

    with pytest.raises(RuntimeError, match="Failed to load skops model"):
        load_model_state(
            model_path=model_path,
            contract_path=CONTRACT_PATH,
            params_path=PARAMS_PATH,
        )


def test_untrusted_skops_type_is_never_loaded(tmp_path: Path, monkeypatch) -> None:
    import skops.io as sio

    path = tmp_path / "untrusted.skops"
    path.write_bytes(b"test artifact")
    monkeypatch.setattr(sio, "get_untrusted_types", lambda **kwargs: ["custom.Untrusted"])

    def forbidden_load(*args, **kwargs):
        pytest.fail("Untrusted artifact must be rejected before deserialization")

    monkeypatch.setattr(sio, "load", forbidden_load)
    with pytest.raises(RuntimeError, match="Untrusted types"):
        load_model_state(path, CONTRACT_PATH, PARAMS_PATH)


def test_model_lifecycle_loads_once_and_releases_on_error(monkeypatch) -> None:
    state = ModelState(ready=True, model=object(), model_version="test")
    loads = []

    def load(**kwargs):
        loads.append(kwargs)
        return state

    monkeypatch.setattr(serve, "load_model_state", load)
    with pytest.raises(ValueError, match="request failed"), serve.model_lifespan() as loaded:
        assert loaded is state
        assert loaded.ready
        raise ValueError("request failed")
    assert len(loads) == 1
    assert state.model is None
    assert state.ready is False


def test_run_server_enters_model_lifecycle(monkeypatch) -> None:
    state = ModelState(ready=True, model=object(), model_version="test")
    monkeypatch.setattr(serve, "load_model_state", lambda **kwargs: state)
    events = []

    class Server:
        def __init__(self, *args):
            assert state.ready

        def serve_forever(self):
            events.append("serve")

        def server_close(self):
            events.append("close")

    monkeypatch.setattr(serve, "ThreadingHTTPServer", Server)
    serve.run_server()
    assert events == ["serve", "close"]
    assert not state.ready
