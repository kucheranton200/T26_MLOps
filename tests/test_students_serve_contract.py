"""Regression tests for serving contract loading and invalid model artifacts."""

from __future__ import annotations

from pathlib import Path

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


def test_corrupt_skops_artifact_returns_not_ready(tmp_path: Path) -> None:
    model_path = tmp_path / "corrupt.skops"
    model_path.write_bytes(b"not a skops archive")

    state = load_model_state(
        model_path=model_path,
        contract_path=CONTRACT_PATH,
        params_path=PARAMS_PATH,
    )

    assert state.ready is False
    assert state.reason is not None
    assert state.reason.startswith("Failed to load skops model:")
