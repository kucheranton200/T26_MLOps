"""Tests for the LR8 quality job configuration in .github/workflows/ci.yml."""

from __future__ import annotations

from pathlib import Path

import yaml

CI_PATH = Path(__file__).parent.parent / ".github" / "workflows" / "ci.yml"


def _load_ci() -> dict:
    return yaml.safe_load(CI_PATH.read_text(encoding="utf-8"))


def test_ci_permissions_and_concurrency() -> None:
    ci = _load_ci()
    assert ci["permissions"] == {"contents": "read"}
    on_cfg = ci.get("on") if "on" in ci else ci[True]
    assert "pull_request_target" not in on_cfg
    assert "workflow_dispatch" in on_cfg
    assert ci["concurrency"]["cancel-in-progress"] is True


def test_ci_quality_job_steps_order() -> None:
    ci = _load_ci()
    steps = ci["jobs"]["quality"]["steps"]
    checkout = steps[0]
    assert checkout["uses"].startswith("actions/checkout@")
    assert checkout["with"]["persist-credentials"] is False

    runs = [s.get("run", "") for s in steps if "run" in s]
    combined = "\n".join(runs)
    assert "ruff check ." in combined
    assert "ruff format --check ." in combined
    assert "students_contract.json" in combined
    assert "--junitxml=reports/tests/ci.xml" in combined
    assert "reports/openapi/ci-openapi.json" in combined
    assert "mlops_project.students.train" in combined
