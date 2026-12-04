"""Tests for LR12 monitoring decision gate, PSI, mature cohort, and one-to-one join."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import pytest

from mlops_project.students.monitoring_gate import (
    compute_categorical_psi,
    compute_numerical_psi,
    decide_monitoring_action,
    join_mature_cohort,
    validate_feature_window,
)


def _valid_row(age: int = 20) -> dict[str, int]:
    return {
        "Age": age,
        "Gender": 1,
        "DaytimeAttendance": 1,
        "Scholarship": 0,
        "PrevGrade": 130,
        "AdmissionGrade": 125,
    }


def test_data_quality_incident_triggers_incident_review() -> None:
    errors = validate_feature_window([_valid_row(age=900)])
    assert errors
    decision = decide_monitoring_action(
        data_errors=errors,
        max_psi=0.0,
        psi_threshold=0.25,
        joined_rows=[],
        minimum_labeled_rows=10,
        minimum_macro_f1=0.60,
    )
    assert decision["decision"] == "incident_review"
    assert decision["reason"] == "data_quality_violation"


def test_numerical_psi_uses_reference_bins_only() -> None:
    ref = np.array([18, 19, 20, 21, 22, 23, 24, 25, 26, 27], dtype=float)
    same = ref.copy()
    shifted = np.array([35, 36, 37, 38, 39, 40, 41, 42, 43, 44], dtype=float)

    psi_same = compute_numerical_psi(ref, same, n_bins=5)
    psi_shifted = compute_numerical_psi(ref, shifted, n_bins=5)
    assert psi_same == pytest.approx(0.0, abs=1e-6)
    assert psi_shifted > 0.25


def test_categorical_psi_handles_unseen_category() -> None:
    ref = [0, 0, 1, 1, 0, 1]
    cur = [0, 1, 2, 2, 2, 2]
    psi = compute_categorical_psi(ref, cur)
    assert psi > 0.25


def test_mature_cohort_excludes_recent_predictions() -> None:
    as_of = datetime(2026, 12, 10, tzinfo=UTC)
    preds = [
        {"request_id": "r1", "event_time": "2026-12-01T10:00:00+00:00", "predicted_class": 2},
        {"request_id": "r2", "event_time": "2026-12-09T10:00:00+00:00", "predicted_class": 0},
    ]
    labels = [
        {"request_id": "r1", "label_time": "2026-12-05T10:00:00+00:00", "Target": 2},
        {"request_id": "r2", "label_time": "2026-12-09T12:00:00+00:00", "Target": 0},
    ]
    joined, mature_count = join_mature_cohort(preds, labels, as_of=as_of, maturity_days=7)
    assert mature_count == 1
    assert [r["request_id"] for r in joined] == ["r1"]


def test_duplicate_request_id_in_labels_raises_error() -> None:
    """Verify one-to-one join contract rejects duplicate request_id in labels.csv."""
    as_of = datetime(2026, 12, 10, tzinfo=UTC)
    preds = [
        {"request_id": "dup-1", "event_time": "2026-12-01T10:00:00+00:00", "predicted_class": 2},
    ]
    labels = [
        {"request_id": "dup-1", "label_time": "2026-12-05T10:00:00+00:00", "Target": 2},
        {"request_id": "dup-1", "label_time": "2026-12-06T10:00:00+00:00", "Target": 0},
    ]
    with pytest.raises(ValueError, match="Duplicate request_id in labels: 'dup-1'"):
        join_mature_cohort(preds, labels, as_of=as_of, maturity_days=7)


def test_insufficient_evidence_triggers_hold() -> None:
    joined = [{"request_id": "r1", "y_true": 2, "y_pred": 2}]
    decision = decide_monitoring_action(
        data_errors=[],
        max_psi=0.05,
        psi_threshold=0.25,
        joined_rows=joined,
        minimum_labeled_rows=10,
        minimum_macro_f1=0.60,
    )
    assert decision["decision"] == "hold"
    assert decision["reason"] == "insufficient_evidence"


def test_drift_only_triggers_investigate_without_retraining() -> None:
    joined = [
        {"request_id": f"r{i}", "y_true": i % 3, "y_pred": i % 3}
        for i in range(15)
    ]
    decision = decide_monitoring_action(
        data_errors=[],
        max_psi=0.45,
        psi_threshold=0.25,
        joined_rows=joined,
        minimum_labeled_rows=10,
        minimum_macro_f1=0.60,
    )
    assert decision["decision"] == "investigate"
    assert decision["reason"] == "feature_drift_without_quality_drop"


def test_quality_degradation_triggers_retraining_review_and_healthy_no_action() -> None:
    bad_joined = [
        {"request_id": f"r{i}", "y_true": i % 3, "y_pred": 2}
        for i in range(15)
    ]
    degraded = decide_monitoring_action(
        data_errors=[],
        max_psi=0.10,
        psi_threshold=0.25,
        joined_rows=bad_joined,
        minimum_labeled_rows=10,
        minimum_macro_f1=0.60,
    )
    assert degraded["decision"] == "retraining_review"

    good_joined = [
        {"request_id": f"r{i}", "y_true": i % 3, "y_pred": i % 3}
        for i in range(15)
    ]
    healthy = decide_monitoring_action(
        data_errors=[],
        max_psi=0.05,
        psi_threshold=0.25,
        joined_rows=good_joined,
        minimum_labeled_rows=10,
        minimum_macro_f1=0.60,
    )
    assert healthy["decision"] == "no_action"
