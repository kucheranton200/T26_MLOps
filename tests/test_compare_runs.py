"""Tests for scripts/compare_runs.py (Lab 4)."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

SCRIPTS_ROOT = Path(__file__).parent.parent / "scripts"
if str(SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_ROOT))

from compare_runs import (
    bootstrap_ci,
    format_markdown_report,
    paired_bootstrap_diff,
)


def test_bootstrap_ci_bounds_and_determinism() -> None:
    y_true = np.array([0, 1, 2, 0, 1, 2, 0, 2, 2, 1, 0, 2])
    y_pred = np.array([0, 1, 2, 0, 2, 2, 0, 2, 1, 1, 0, 2])

    res1 = bootstrap_ci(y_true, y_pred, n_bootstrap=1000, seed=42)
    res2 = bootstrap_ci(y_true, y_pred, n_bootstrap=1000, seed=42)
    assert res1 == res2

    for key in ("macro_f1", "f1_dropout"):
        point, lo, hi = res1[key]
        assert 0.0 <= lo <= point <= hi <= 1.0


def test_paired_bootstrap_diff_detects_improvement() -> None:
    rng = np.random.default_rng(7)
    y_true = rng.integers(0, 3, size=120)
    # Early: noisy predictions; Late: nearly exact predictions
    y_pred_early = (y_true + rng.choice([0, 1, 2], size=120, p=[0.4, 0.3, 0.3])) % 3
    y_pred_late = y_true.copy()

    diff_res = paired_bootstrap_diff(
        y_true=y_true,
        y_pred_early=y_pred_early,
        y_pred_late=y_pred_late,
        n_bootstrap=1000,
        seed=42,
    )
    for key in ("macro_f1", "f1_dropout"):
        entry = diff_res[key]
        assert entry["diff"] > 0.0
        assert entry["ci_low"] <= entry["diff"] <= entry["ci_high"]
        assert entry["ci_width"] == pytest.approx(
            float(entry["ci_high"]) - float(entry["ci_low"])
        )
        assert entry["significant"] is True


def test_format_markdown_report_contains_tables() -> None:
    run_results = [
        {
            "run_name": "baseline-majority-seed42",
            "feature_set": "none",
            "prediction_moment": "none",
            "data_sha256": "abc123",
            "metrics": {
                "macro_f1": 0.243,
                "f1_dropout": 0.0,
                "f1_enrolled": 0.0,
                "f1_graduate": 0.729,
                "weighted_f1": 0.418,
            },
            "ci": {
                "macro_f1": (0.243, 0.210, 0.275),
                "f1_dropout": (0.0, 0.0, 0.0),
            },
        }
    ]
    paired = {
        "macro_f1": {
            "early": 0.45,
            "late": 0.65,
            "diff": 0.20,
            "ci_low": 0.10,
            "ci_high": 0.30,
            "ci_width": 0.20,
            "significant": True,
        },
        "f1_dropout": {
            "early": 0.50,
            "late": 0.70,
            "diff": 0.20,
            "ci_low": 0.08,
            "ci_high": 0.32,
            "ci_width": 0.24,
            "significant": True,
        },
    }
    md = format_markdown_report(run_results, paired, n_bootstrap=1000)
    assert "| `baseline-majority-seed42` |" in md
    assert "| macro-F1 | 0.450 | 0.650 | +0.200 |" in md
    assert "Число бутстреп-повторов: `1000`" in md


def test_compare_runs_mlflow_end_to_end(tmp_path: Path) -> None:
    if importlib.util.find_spec("mlflow") is None:
        pytest.skip("mlflow is not installed")

    script = f"""
import csv
import os
import sys
from pathlib import Path
import mlflow
import numpy as np

sys.path.insert(0, {str(SCRIPTS_ROOT)!r})
from compare_runs import compare_runs, main

tmp_path = Path({str(tmp_path)!r})
db_path = tmp_path / "mlflow.db"
tracking_uri = f"sqlite:///{{db_path}}"
os.environ["MLFLOW_TRACKING_URI"] = tracking_uri
mlflow.set_tracking_uri(tracking_uri)
mlflow.set_experiment("student-dropout")

y_true = np.array([0, 1, 2, 0, 1, 2, 2, 2, 0, 1, 2, 2, 0, 2, 1] * 4)
preds_map = [
    ("baseline-majority-seed42", "none", "none", np.full_like(y_true, 2)),
    (
        "logreg-early-seed42",
        "early",
        "enrollment",
        np.where(np.arange(len(y_true)) % 3 == 0, y_true, 2),
    ),
    ("logreg-late-seed42", "late", "after_sem2", y_true.copy()),
]

for idx, (run_name, feat_set, pred_moment, y_pred) in enumerate(preds_map):
    pred_file = tmp_path / f"pred_{{idx}}" / "test_predictions.csv"
    pred_file.parent.mkdir(parents=True, exist_ok=True)
    with open(pred_file, "w", newline="\\n", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["y_true", "y_pred"])
        for yt, yp in zip(y_true.tolist(), y_pred.tolist()):
            writer.writerow([yt, yp])
    with mlflow.start_run(run_name=run_name):
        mlflow.set_tags(
            {{
                "feature_set": feat_set,
                "prediction_moment": pred_moment,
                "data_sha256": "deadbeef" * 8,
            }}
        )
        mlflow.log_artifact(str(pred_file), artifact_path="evaluation")

results, paired, md = compare_runs(
    experiment_name="student-dropout",
    tracking_uri=tracking_uri,
    n_bootstrap=1000,
    seed=42,
)
assert [r["feature_set"] for r in results] == ["none", "early", "late"]
assert paired is not None
assert paired["macro_f1"]["diff"] > 0.0
assert "| `logreg-early-seed42` |" in md
assert "| `logreg-late-seed42` |" in md

out_md = tmp_path / "report.md"
exit_code = main(
    [
        "--experiment",
        "student-dropout",
        "--tracking-uri",
        tracking_uri,
        "--n-bootstrap",
        "100",
        "--output",
        str(out_md),
    ]
)
assert exit_code == 0
assert out_md.exists()
assert "Парный бутстреп разности" in out_md.read_text(encoding="utf-8")
"""
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
