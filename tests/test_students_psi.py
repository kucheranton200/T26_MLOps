"""Unit tests for numeric and categorical PSI drift calculation (Lab 12)."""

from __future__ import annotations

import math

import pytest

from mlops_project.students.monitoring import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    compute_categorical_psi,
    compute_feature_drift,
    compute_numeric_psi,
)


def test_numeric_psi_zero_for_identical_windows() -> None:
    ref = [18, 19, 20, 21, 22, 23, 24, 25, 26, 27] * 5
    psi = compute_numeric_psi(ref, ref, n_bins=5)
    assert psi == pytest.approx(0.0, abs=1e-6)


def test_numeric_psi_detects_distribution_shift() -> None:
    ref = [18, 19, 20, 21, 22] * 20
    cur = [30, 31, 32, 33, 34] * 20
    psi = compute_numeric_psi(ref, cur, n_bins=5)
    assert psi > 0.2
    assert math.isfinite(psi)


def test_categorical_psi_handles_unseen_category_and_zeros() -> None:
    ref = [0, 0, 1, 1, 1] * 10
    cur = [0, 1, 1, 2, 2] * 10  # unseen category 2 in current
    psi = compute_categorical_psi(ref, cur)
    assert psi > 0.2
    assert math.isfinite(psi)


def test_compute_feature_drift_covers_all_six_early_features() -> None:
    ref_rows = [
        {
            "Age": 18 + (i % 6),
            "Gender": i % 2,
            "DaytimeAttendance": 1 if i % 4 else 0,
            "Scholarship": i % 2,
            "PrevGrade": 120 + (i % 20),
            "AdmissionGrade": 115 + (i % 20),
        }
        for i in range(60)
    ]
    cur_rows = [dict(row, Age=row["Age"] + 15) for row in ref_rows]

    result = compute_feature_drift(ref_rows, cur_rows, n_bins=5, alert_threshold=0.2)
    expected_cols = set(NUMERIC_FEATURES) | set(CATEGORICAL_FEATURES)
    assert set(result["feature_psi"].keys()) == expected_cols
    assert "Age" in result["drifted_features"]
    assert result["feature_psi"]["Gender"] == pytest.approx(0.0, abs=1e-6)
    assert result["max_psi"] >= 0.2


def test_psi_rejects_empty_windows() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        compute_numeric_psi([], [1.0, 2.0])
    with pytest.raises(ValueError, match="non-empty"):
        compute_categorical_psi([0, 1], [])
