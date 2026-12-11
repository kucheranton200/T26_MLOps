"""Model invariant tests for the student dropout skops bundle (Lab 5).

Covers:
- skops serialization & empty untrusted types list
- predict_proba availability, shape (N, 3), bounds [0, 1], row sums == 1.0 ± 1e-5
- feature count/order & class alignment for early and late configurations
- training determinism across repeated runs with the same seed
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pytest
import skops.io as sio

from mlops_project.students.preprocess import (
    DEFAULT_EARLY_FEATURES,
    DEFAULT_LATE_FEATURES,
    preprocess,
)
from mlops_project.students.split_data import split_data
from mlops_project.students.train import train

STUDENTS_CSV = Path("data/students_sample.csv")


def _build_trained_bundle(
    tmp_path: Path, config: str = "early", seed: int = 42
) -> tuple[Path, Path]:
    """Run preprocess -> split -> train in an isolated tmp_path directory."""
    processed = tmp_path / "processed" / "students.csv"
    split_dir = tmp_path / "split"
    model_path = tmp_path / "models" / "model.skops"

    params = {
        "features": {
            "config": config,
            "early": list(DEFAULT_EARLY_FEATURES),
            "late": list(DEFAULT_LATE_FEATURES),
            "input_data": str(STUDENTS_CSV),
            "output_data": str(processed),
            "target_col": "Target",
        },
        "split": {
            "input_data": str(processed),
            "train_path": str(split_dir / "X_train.csv"),
            "test_path": str(split_dir / "X_test.csv"),
            "train_labels": str(split_dir / "y_train.csv"),
            "test_labels": str(split_dir / "y_test.csv"),
            "test_size": 0.2,
            "random_state": seed,
        },
        "train": {
            "X_train": str(split_dir / "X_train.csv"),
            "y_train": str(split_dir / "y_train.csv"),
            "model_path": str(model_path),
            "model": "logreg",
            "logreg_c": 1.0,
            "seed": seed,
        },
    }
    preprocess(params)
    split_data(params)
    train(params, use_mlflow=False)
    return model_path, split_dir / "X_test.csv"


def _load_x(path: Path) -> np.ndarray:
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        cols = list(reader.fieldnames or [])
        return np.array([[float(row[c]) for c in cols] for row in reader], dtype=float)


def test_skops_bundle_loads_with_empty_untrusted_types(tmp_path: Path) -> None:
    model_path, _ = _build_trained_bundle(tmp_path, config="early")
    untrusted = sio.get_untrusted_types(file=model_path)
    assert untrusted == [], f"Unexpected untrusted types in skops bundle: {untrusted}"
    model = sio.load(model_path, trusted=untrusted)
    assert model is not None


def test_predict_proba_shape_range_and_row_sum(tmp_path: Path) -> None:
    model_path, x_test_path = _build_trained_bundle(tmp_path, config="early")
    model = sio.load(model_path, trusted=sio.get_untrusted_types(file=model_path))
    X_test = _load_x(x_test_path)

    assert hasattr(model, "predict_proba"), "Model must expose predict_proba"
    probs = model.predict_proba(X_test)

    assert probs.shape == (len(X_test), 3)
    assert np.all(probs >= 0.0)
    assert np.all(probs <= 1.0)
    assert probs.sum(axis=1) == pytest.approx(np.ones(len(X_test)), abs=1e-5)


@pytest.mark.parametrize(
    ("config", "expected_features"),
    [
        ("early", DEFAULT_EARLY_FEATURES),
        ("late", DEFAULT_LATE_FEATURES),
    ],
    ids=["early_features", "late_features"],
)
def test_model_features_order(
    tmp_path: Path,
    config: str,
    expected_features: list[str],
) -> None:
    model_path, x_test_path = _build_trained_bundle(tmp_path / config, config=config)
    model = sio.load(model_path, trusted=sio.get_untrusted_types(file=model_path))

    with open(x_test_path, newline="", encoding="utf-8") as f:
        header = next(csv.reader(f))

    assert header == expected_features, (
        f"feature names mismatch: expected {expected_features}, got {header}"
    )
    assert model.n_features_in_ == len(expected_features)
    assert list(model.classes_) == [0, 1, 2]


def test_training_determinism_with_same_seed(tmp_path: Path) -> None:
    model_path_1, x_test_path_1 = _build_trained_bundle(tmp_path / "run1", config="early", seed=42)
    model_path_2, x_test_path_2 = _build_trained_bundle(tmp_path / "run2", config="early", seed=42)

    m1 = sio.load(model_path_1, trusted=sio.get_untrusted_types(file=model_path_1))
    m2 = sio.load(model_path_2, trusted=sio.get_untrusted_types(file=model_path_2))
    X_test_1 = _load_x(x_test_path_1)
    X_test_2 = _load_x(x_test_path_2)

    assert X_test_1 == pytest.approx(X_test_2)
    assert m1.predict_proba(X_test_1) == pytest.approx(m2.predict_proba(X_test_2), abs=1e-12)
