"""Integration smoke tests for the student dropout pipeline (Lab 5).

Covers the full isolated flow:
validate -> preprocess -> split -> train -> load -> predict -> evaluate
using `tmp_path` so reference datasets are never modified.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import numpy as np
import pytest

from mlops_project.students.evaluate import _load_skops, _read_xy, evaluate
from mlops_project.students.preprocess import (
    DEFAULT_EARLY_FEATURES,
    DEFAULT_LATE_FEATURES,
    preprocess,
)
from mlops_project.students.split_data import split_data
from mlops_project.students.train import train
from mlops_project.validate_data import validate_data

REPO_ROOT = Path(__file__).parent.parent
STUDENTS_DATA = REPO_ROOT / "data" / "students_sample.csv"
STUDENTS_CONTRACT = REPO_ROOT / "data" / "students_contract.json"


def _build_smoke_params(tmp_path: Path, feature_config: str) -> dict:
    processed = tmp_path / "processed" / "students.csv"
    split_dir = tmp_path / "split"
    models_dir = tmp_path / "models"
    reports_dir = tmp_path / "reports"
    eval_dir = tmp_path / "eval"
    return {
        "features": {
            "config": feature_config,
            "early": list(DEFAULT_EARLY_FEATURES),
            "late": list(DEFAULT_LATE_FEATURES),
            "input_data": str(STUDENTS_DATA),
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
            "random_state": 42,
        },
        "train": {
            "X_train": str(split_dir / "X_train.csv"),
            "y_train": str(split_dir / "y_train.csv"),
            "model_path": str(models_dir / "model.skops"),
            "run_path": str(reports_dir / "run.json"),
            "model": "logreg",
            "logreg_c": 1.0,
            "seed": 42,
        },
        "evaluate": {
            "X_test": str(split_dir / "X_test.csv"),
            "y_test": str(split_dir / "y_test.csv"),
            "model_path": str(models_dir / "model.skops"),
            "metrics_path": str(reports_dir / "metrics.json"),
            "predictions_path": str(eval_dir / "test_predictions.csv"),
            "run_path": str(reports_dir / "run.json"),
        },
    }


@pytest.mark.parametrize("feature_config", ["early", "late"])
def test_students_pipeline_end_to_end_smoke(tmp_path: Path, feature_config: str) -> None:
    """Run validate -> preprocess -> split -> train -> load -> predict -> evaluate."""
    pytest.importorskip("skops")

    validation_report = tmp_path / "reports" / "validation.json"
    passed, report = validate_data(
        data_path=STUDENTS_DATA,
        contract_path=STUDENTS_CONTRACT,
        report_path=validation_report,
    )
    assert passed is True
    assert report["passed"] is True
    assert validation_report.exists()

    params = _build_smoke_params(tmp_path, feature_config)
    preprocess(params)
    split_data(params)
    model_path = train(params, use_mlflow=False)
    assert model_path.exists()

    model = _load_skops(model_path)
    X_test, _ = _read_xy(
        Path(params["evaluate"]["X_test"]),
        Path(params["evaluate"]["y_test"]),
    )
    probs = model.predict_proba(X_test)
    assert probs.shape == (len(X_test), 3)
    assert np.allclose(probs.sum(axis=1), 1.0, atol=1e-5)

    metrics = evaluate(params, use_mlflow=False)
    metrics_file = Path(params["evaluate"]["metrics_path"])
    assert metrics_file.exists()
    loaded = json.loads(metrics_file.read_text(encoding="utf-8"))
    assert 0.0 <= float(loaded["macro_f1"]) <= 1.0
    assert int(metrics["n_test"]) == len(X_test)


def test_pipeline_load_model_corrupted(tmp_path: Path) -> None:
    """Verify loading a corrupted skops model file raises a controlled error."""
    pytest.importorskip("skops")

    corrupted_model = tmp_path / "models" / "model.skops"
    corrupted_model.parent.mkdir(parents=True, exist_ok=True)
    corrupted_model.write_bytes(b"CORRUPTED_NON_SKOPS_BYTES")

    with pytest.raises((zipfile.BadZipFile, OSError, ValueError, EOFError)):
        _load_skops(corrupted_model)
