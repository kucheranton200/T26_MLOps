"""Unit tests for Lab 9 train stage, failure scenario, and run-summary (@Z0rko32).

Kept separate from `tests/test_students_orchestration.py` (owned by @GlooshSl).
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from mlops_project.students.evaluate import _load_skops
from mlops_project.students.preprocess import DEFAULT_EARLY_FEATURES
from mlops_project.students.train_orchestration import (
    TRAIN_TASK_RETRIES,
    build_run_summary,
    main,
    train_stage,
)


def _write_sample_train_split(tmp_path: Path) -> tuple[Path, Path]:
    x_path = tmp_path / "X_train.csv"
    y_path = tmp_path / "y_train.csv"
    rows = [
        [18, 1, 1, 0, 120, 125],
        [20, 0, 1, 1, 140, 145],
        [22, 1, 0, 0, 110, 115],
        [19, 0, 1, 1, 150, 155],
        [21, 1, 1, 0, 130, 132],
        [23, 0, 0, 1, 115, 118],
    ]
    labels = [0, 2, 1, 2, 1, 0]

    with open(x_path, "w", newline="\n", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(DEFAULT_EARLY_FEATURES)
        writer.writerows(rows)

    with open(y_path, "w", newline="\n", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Target"])
        for y in labels:
            writer.writerow([y])

    return x_path, y_path


def test_train_stage_saves_skops_and_writes_report(tmp_path: Path) -> None:
    x_path, y_path = _write_sample_train_split(tmp_path)
    model_path = tmp_path / "models" / "model.skops"
    run_dir = tmp_path / "reports" / "prefect" / "lr9-success"

    report = train_stage(
        x_train_path=x_path,
        y_train_path=y_path,
        model_path=model_path,
        run_dir=run_dir,
        c_param=0.5,
        random_state=42,
    )

    assert TRAIN_TASK_RETRIES == 0
    assert model_path.exists()
    assert report["passed"] is True
    assert report["n_train"] == 6
    assert report["n_features"] == 6
    assert len(report["model_sha256"]) == 64

    saved = json.loads((run_dir / "03-training.json").read_text(encoding="utf-8"))
    assert saved["model_sha256"] == report["model_sha256"]

    loaded = _load_skops(model_path)
    assert hasattr(loaded, "predict_proba")


def test_train_stage_failure_on_unwritable_model_path(tmp_path: Path) -> None:
    """Assigned @Z0rko32 failure scenario: invalid --model path fails before evaluate."""
    x_path, y_path = _write_sample_train_split(tmp_path)
    run_dir = tmp_path / "reports" / "prefect" / "lr9-train-fail"
    # Passing an existing directory as --model triggers deterministic OSError
    bad_model_path = tmp_path / "existing_dir"
    bad_model_path.mkdir()

    with pytest.raises(OSError, match="directory"):
        train_stage(
            x_train_path=x_path,
            y_train_path=y_path,
            model_path=bad_model_path,
            run_dir=run_dir,
        )

    failed = json.loads((run_dir / "03-training.json").read_text(encoding="utf-8"))
    assert failed["passed"] is False
    assert failed["error"]


def test_build_run_summary_and_cli(tmp_path: Path) -> None:
    x_path, y_path = _write_sample_train_split(tmp_path)
    model_path = tmp_path / "model.skops"
    run_dir = tmp_path / "run-cli"

    rc = main(
        [
            "--x-train",
            str(x_path),
            "--y-train",
            str(y_path),
            "--model",
            str(model_path),
            "--run-dir",
            str(run_dir),
            "--C",
            "1.0",
            "--random-state",
            "42",
        ]
    )
    assert rc == 0

    summary_path = run_dir / "run-summary.json"
    assert summary_path.exists()
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["flow_name"] == "student-dropout-training"
    assert summary["stages"]["train"]["passed"] is True

    updated = build_run_summary(run_dir, training=summary["stages"]["train"], status="completed")
    assert updated["status"] == "completed"
