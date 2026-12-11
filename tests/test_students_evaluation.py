from __future__ import annotations

import numpy as np
import pytest

from mlops_project.students.evaluate import compute_metrics


def _validate_evaluation_inputs(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    proba: np.ndarray | None = None,
) -> None:
    y_true_arr = np.asarray(y_true)
    y_pred_arr = np.asarray(y_pred)

    if len(y_true_arr) == 0 or len(y_true_arr) != len(y_pred_arr):
        raise ValueError(
            f"Length mismatch or empty inputs: y_true={len(y_true_arr)}, y_pred={len(y_pred_arr)}"
        )

    unique_classes = np.unique(y_true_arr)
    if len(unique_classes) < 2:
        raise ValueError(
            f"Degenerate target classes: expected at least two classes, got {unique_classes.tolist()}"
        )

    if proba is not None:
        proba_arr = np.asarray(proba, dtype=float)
        if np.any(np.isnan(proba_arr)) or np.any(proba_arr < 0.0) or np.any(proba_arr > 1.0):
            raise ValueError("Probabilities must be in [0.0, 1.0]")


def test_compute_metrics_expected_values() -> None:
    y_true = np.array([0, 1, 2, 0, 1, 2])
    y_pred = np.array([0, 1, 2, 0, 2, 2])

    _validate_evaluation_inputs(y_true, y_pred)
    result = compute_metrics(y_true, y_pred)

    assert set(result.keys()) == {
        "macro_f1",
        "f1_dropout",
        "f1_enrolled",
        "f1_graduate",
        "weighted_f1",
        "n_test",
    }
    assert result["n_test"] == 6
    assert 0.0 <= float(result["macro_f1"]) <= 1.0
    assert 0.0 <= float(result["f1_dropout"]) <= 1.0
    assert 0.0 <= float(result["f1_enrolled"]) <= 1.0
    assert 0.0 <= float(result["f1_graduate"]) <= 1.0
    assert 0.0 <= float(result["weighted_f1"]) <= 1.0
    assert result["f1_dropout"] == pytest.approx(1.0)
    assert result["f1_graduate"] == pytest.approx(0.8, abs=1e-5)


def test_evaluation_rejects_mismatched_lengths() -> None:
    y_true = np.array([0, 1, 2])
    y_pred = np.array([0, 1])

    with pytest.raises(ValueError, match="Length mismatch"):
        _validate_evaluation_inputs(y_true, y_pred)


def test_evaluation_validates_probability_range() -> None:
    y_true = np.array([0, 1, 2])
    y_pred = np.array([0, 1, 2])
    invalid_proba = np.array(
        [
            [1.2, -0.2, 0.0],
            [0.1, 0.8, 0.1],
            [0.0, 0.2, 0.8],
        ]
    )

    with pytest.raises(ValueError, match=r"Probabilities must be in \[0\.0, 1\.0\]"):
        _validate_evaluation_inputs(y_true, y_pred, proba=invalid_proba)


def test_evaluation_raises_on_single_class() -> None:
    y_true = np.array([2, 2, 2])
    y_pred = np.array([2, 2, 2])

    with pytest.raises(ValueError, match="at least two classes"):
        _validate_evaluation_inputs(y_true, y_pred)
