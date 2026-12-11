"""Release-lead contract tests for LR9 stage artifacts and failure semantics."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

try:
    from mlops_project.students.orchestration import preprocess_stage, validate_stage
    from mlops_project.students.train_orchestration import build_run_summary
except ModuleNotFoundError as exc:
    if exc.name == "prefect":
        pytest.skip("LR9 orchestration extra is not installed", allow_module_level=True)
    raise


ROOT = Path(__file__).parents[1]
DATA = ROOT / "data" / "students_sample.csv"
CONTRACT = ROOT / "data" / "students_contract.json"


def test_validate_stage_persists_success_artifact(tmp_path: Path) -> None:
    report = validate_stage(DATA, CONTRACT, tmp_path)

    assert report["passed"] is True
    artifact = tmp_path / "01-validation.json"
    assert artifact.exists()
    assert json.loads(artifact.read_text(encoding="utf-8"))["passed"] is True


def test_preprocess_retry_marker_allows_second_attempt(tmp_path: Path) -> None:
    params = tmp_path / "params.yaml"
    output = tmp_path / "prepared.csv"
    params.write_text(
        "features:\n"
        f"  input_data: {DATA.as_posix()}\n"
        f"  output_data: {output.as_posix()}\n"
        "  config: early\n"
        "  target_col: Target\n",
        encoding="utf-8",
    )

    with pytest.raises(OSError, match="Simulated transient failure"):
        preprocess_stage(params, tmp_path, simulate_transient_failure=True)

    report = preprocess_stage(params, tmp_path, simulate_transient_failure=True)
    assert report["passed"] is True
    assert output.exists()
    assert (tmp_path / "02-preprocess.json").exists()


def test_run_summary_has_explicit_stage_slots(tmp_path: Path) -> None:
    summary = build_run_summary(tmp_path, validation={"passed": True}, status="completed")

    assert summary["flow_name"] == "student-dropout-training"
    assert set(summary["stages"]) == {"validate", "preprocess", "train", "evaluate"}
    assert (
        json.loads((tmp_path / "run-summary.json").read_text(encoding="utf-8"))["status"]
        == "completed"
    )


def test_quality_gate_writes_report_before_failure(tmp_path: Path) -> None:
    pytest.skip("Requires a trained LR9 model and split artifacts from the integrated flow")


def test_deterministic_gate_does_not_retry() -> None:
    from mlops_project.students.evaluate_gate import EVALUATE_TASK_RETRIES
    from mlops_project.students.train_orchestration import TRAIN_TASK_RETRIES

    assert EVALUATE_TASK_RETRIES == 0
    assert TRAIN_TASK_RETRIES == 0
