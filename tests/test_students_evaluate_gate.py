"""Tests for LR9 evaluate_stage and quality gate (src/mlops_project/students/evaluate_gate.py)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mlops_project.students.evaluate_gate import (
    EVALUATE_TASK_RETRIES,
    evaluate_stage,
    main,
    run_evaluate_task,
)
from mlops_project.students.preprocess import DEFAULT_EARLY_FEATURES, preprocess
from mlops_project.students.split_data import split_data
from mlops_project.students.train import train

REPO_ROOT = Path(__file__).parent.parent
STUDENTS_DATA = REPO_ROOT / "data" / "students_sample.csv"


def _prepare_trained_artifacts(tmp_path: Path) -> tuple[Path, Path, Path]:
    processed = tmp_path / "processed" / "students.csv"
    split_dir = tmp_path / "split"
    model_path = tmp_path / "models" / "lr9-model.skops"
    params = {
        "features": {
            "config": "early",
            "early": list(DEFAULT_EARLY_FEATURES),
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
            "model_path": str(model_path),
            "model": "logreg",
            "logreg_c": 1.0,
            "seed": 42,
        },
    }
    preprocess(params)
    split_data(params)
    train(params, use_mlflow=False)
    return split_dir / "X_test.csv", split_dir / "y_test.csv", model_path


def test_evaluate_stage_passes_and_writes_report(tmp_path: Path) -> None:
    pytest.importorskip("skops")
    x_test, y_test, model_path = _prepare_trained_artifacts(tmp_path)
    run_dir = tmp_path / "run-pass"

    report = evaluate_stage(
        x_test_path=x_test,
        y_test_path=y_test,
        model_path=model_path,
        run_dir=run_dir,
        minimum_macro_f1=0.40,
    )
    assert report["passed"] is True
    assert report["macro_f1"] >= 0.40

    eval_file = run_dir / "04-evaluation.json"
    assert eval_file.exists()
    persisted = json.loads(eval_file.read_text(encoding="utf-8"))
    assert persisted["passed"] is True
    assert EVALUATE_TASK_RETRIES == 0


def test_evaluate_stage_writes_report_before_raising_on_gate_failure(tmp_path: Path) -> None:
    """Verify failure scenario (--minimum-macro-f1 1.1) writes 04-evaluation.json first."""
    pytest.importorskip("skops")
    x_test, y_test, model_path = _prepare_trained_artifacts(tmp_path)
    run_dir = tmp_path / "run-fail"

    with pytest.raises(ValueError, match="Quality gate failed"):
        run_evaluate_task(
            x_test_path=x_test,
            y_test_path=y_test,
            model_path=model_path,
            run_dir=run_dir,
            minimum_macro_f1=1.1,
        )

    eval_file = run_dir / "04-evaluation.json"
    assert eval_file.exists()
    persisted = json.loads(eval_file.read_text(encoding="utf-8"))
    assert persisted["passed"] is False
    assert persisted["minimum_macro_f1"] == 1.1
    assert persisted["macro_f1"] < 1.1

    rc = main(
        [
            "--x-test",
            str(x_test),
            "--y-test",
            str(y_test),
            "--model",
            str(model_path),
            "--run-dir",
            str(tmp_path / "run-cli-fail"),
            "--minimum-macro-f1",
            "1.1",
        ]
    )
    assert rc == 1
