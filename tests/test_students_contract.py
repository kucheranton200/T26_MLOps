"""Automated tests for data contract and validation (student expulsion dataset)."""

import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

from mlops_project.validate_data import validate_data

REPO_ROOT = Path(__file__).resolve().parent.parent
REFERENCE_DATA = REPO_ROOT / "data" / "students_sample.csv"
REFERENCE_CONTRACT = REPO_ROOT / "data" / "students_contract.json"


# --------------------------------------------------------------------------- #
# Positive scenarios
# --------------------------------------------------------------------------- #


def test_reference_dataset_validity():
    """Positive test: reference sample must pass contract validation."""
    passed, report = validate_data(
        data_path=REFERENCE_DATA,
        contract_path=REFERENCE_CONTRACT,
    )
    assert passed is True
    assert report["passed"] is True
    assert report["dataset"] == "student-expulsion-training-sample"
    assert report["contract_version"] == "2.0.0"
    assert report["rows"] == 1200
    assert report["columns"] == [
        "Age",
        "Gender",
        "DaytimeAttendance",
        "Scholarship",
        "PrevGrade",
        "AdmissionGrade",
        "Sem1Enrolled",
        "Sem1Approved",
        "Sem1Grade",
        "Sem2Enrolled",
        "Sem2Approved",
        "Sem2Grade",
        "Target",
    ]
    assert report["sha256"] == "0c383e205124527cde0931896b8df7b67e8d33dbc799ea0b2b1d7cad2220c64c"

    for check_name, check_data in report["checks"].items():
        assert check_data["passed"] is True, f"Check {check_name} failed: {check_data['details']}"


def test_reference_dataset_cli_execution(tmp_path):
    """Test CLI execution of validator module on reference sample."""
    report_file = tmp_path / "report.json"
    cmd = [
        sys.executable,
        "-m",
        "mlops_project.validate_data",
        "--data",
        str(REFERENCE_DATA),
        "--contract",
        str(REFERENCE_CONTRACT),
        "--report",
        str(report_file),
    ]
    result = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)
    assert result.returncode == 0
    assert report_file.exists()
    report = json.loads(report_file.read_text(encoding="utf-8"))
    assert report["passed"] is True


# --------------------------------------------------------------------------- #
# Negative scenarios: invalid single value in a cell
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("column", "value", "check_name"),
    [
        ("Age", 100, "column_Age_range"),
        ("Gender", 2, "column_Gender_allowed_values"),
        ("Target", 3, "column_Target_allowed_values"),
    ],
)
def test_invalid_values_are_rejected(valid_frame, csv_factory, column, value, check_name):
    """Inject one bad value into a single cell; validator must reject it."""
    frame = valid_frame.copy()
    frame.loc[0, column] = value
    corrupted_data = csv_factory(frame)

    passed, report = validate_data(corrupted_data, REFERENCE_CONTRACT)
    assert passed is False
    assert report["passed"] is False
    assert check_name in report["checks"]
    assert report["checks"][check_name]["passed"] is False
    assert str(value) in report["checks"][check_name]["details"]

    # CLI must also return non-zero exit code
    cmd = [
        sys.executable,
        "-m",
        "mlops_project.validate_data",
        "--data",
        str(corrupted_data),
        "--contract",
        str(REFERENCE_CONTRACT),
    ]
    result = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)
    assert result.returncode == 1


# --------------------------------------------------------------------------- #
# Negative scenarios: structural violations (missing column / duplicates / rows)
# --------------------------------------------------------------------------- #


def test_negative_scenario_missing_column(valid_frame, csv_factory):
    """Missing required column Target must be rejected."""
    frame = valid_frame.drop(columns=["Target"])
    corrupted_data = csv_factory(frame)

    passed, report = validate_data(corrupted_data, REFERENCE_CONTRACT)
    assert passed is False
    assert report["passed"] is False
    assert report["checks"]["required_columns"]["passed"] is False
    assert "Target" in report["checks"]["required_columns"]["details"]


def test_negative_scenario_duplicate_rows(valid_frame, csv_factory):
    """Duplicate rows violate duplicate_rows: 'forbid'."""
    frame = pd.concat([valid_frame, valid_frame.iloc[[0]]], ignore_index=True)
    corrupted_data = csv_factory(frame)

    passed, report = validate_data(corrupted_data, REFERENCE_CONTRACT)
    assert passed is False
    assert report["passed"] is False
    assert report["checks"]["no_duplicate_rows"]["passed"] is False


def test_negative_scenario_insufficient_rows(valid_frame, csv_factory):
    """Fewer rows than minimum_rows must be rejected."""
    frame = valid_frame.head(3)
    corrupted_data = csv_factory(frame)

    passed, report = validate_data(corrupted_data, REFERENCE_CONTRACT)
    assert passed is False
    assert report["passed"] is False
    assert report["checks"]["minimum_rows"]["passed"] is False


# --------------------------------------------------------------------------- #
# Negative scenario: missing files
# --------------------------------------------------------------------------- #


def test_negative_scenario_nonexistent_files():
    """Missing files should raise FileNotFoundError and exit code 1 in CLI."""
    with pytest.raises(FileNotFoundError):
        validate_data("nonexistent_data.csv", REFERENCE_CONTRACT)

    cmd = [
        sys.executable,
        "-m",
        "mlops_project.validate_data",
        "--data",
        "nonexistent_data.csv",
        "--contract",
        str(REFERENCE_CONTRACT),
    ]
    result = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)
    assert result.returncode == 1
