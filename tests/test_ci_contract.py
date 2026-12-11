"""CI workflow security & contract tests (Lab 8, variant 10, role @Z0rko32).

Validates `.github/workflows/ci.yml` against LR8 security and gate requirements:
- minimal `permissions: contents: read`;
- prohibition of `pull_request_target` trigger;
- prohibition of mutable `:latest` Docker image tags;
- mandatory `quality` job steps (`ruff`, `validate_data`, `pytest`);
- when LR8 `container` / `concurrency` / `upload-artifact` blocks are present
  (or in full-contract mode), verifies `needs: quality`, immutable
  `${{ github.sha }}` tag, `concurrency.cancel-in-progress: true`,
  `persist-credentials: false`, and `if: always()` + `retention-days`.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
CI_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "ci.yml"

_DOCKER_LATEST_RE = re.compile(r"docker\s+build[^\n]*:latest\b", re.IGNORECASE)


def _get_triggers(workflow: dict[str, Any]) -> Any:
    """Return workflow triggers handling YAML 1.1 `on` -> True key parsing."""
    if "on" in workflow:
        return workflow["on"]
    return workflow.get(True)


def _collect_run_commands(steps: list[dict[str, Any]]) -> str:
    return "\n".join(str(step.get("run", "")) for step in steps if isinstance(step, dict))


def validate_ci_workflow(
    workflow: dict[str, Any],
    raw_text: str,
    *,
    require_lr8_full: bool = True,
) -> None:
    """Validate CI workflow dict and raw YAML text against LR8 contract rules."""
    if not isinstance(workflow, dict):
        raise TypeError("Workflow YAML must deserialize to a mapping")

    # 1. Forbid pull_request_target
    triggers = _get_triggers(workflow)
    if isinstance(triggers, dict) and "pull_request_target" in triggers:
        raise ValueError("Forbidden trigger 'pull_request_target' detected in CI workflow")
    if isinstance(triggers, list) and "pull_request_target" in triggers:
        raise ValueError("Forbidden trigger 'pull_request_target' detected in CI workflow")
    if isinstance(triggers, str) and triggers == "pull_request_target":
        raise ValueError("Forbidden trigger 'pull_request_target' detected in CI workflow")

    # 2. Forbid :latest in docker build tags
    if _DOCKER_LATEST_RE.search(raw_text):
        raise ValueError("Mutable ':latest' Docker tag is forbidden in CI workflow")

    # 3. Minimal permissions
    permissions = workflow.get("permissions")
    if not isinstance(permissions, dict) or permissions != {"contents": "read"}:
        raise ValueError(
            f"CI workflow must define minimal permissions {{'contents': 'read'}}, "
            f"got {permissions!r}"
        )

    # 4. Jobs and quality gate
    jobs = workflow.get("jobs")
    if not isinstance(jobs, dict) or "quality" not in jobs:
        raise ValueError("CI workflow must define a 'quality' job")

    quality_steps = jobs["quality"].get("steps", [])
    quality_runs = _collect_run_commands(quality_steps)
    for required_cmd in ("ruff check", "validate_data", "pytest"):
        if required_cmd not in quality_runs:
            raise ValueError(f"Missing required step '{required_cmd}' in 'quality' job")

    # 5. Concurrency (mandatory in full LR8 mode or whenever declared)
    concurrency = workflow.get("concurrency")
    if require_lr8_full or concurrency is not None:
        if not isinstance(concurrency, dict):
            raise ValueError("CI workflow must define a 'concurrency' mapping")
        if not str(concurrency.get("group", "")).strip():
            raise ValueError("CI workflow concurrency must define a non-empty 'group'")
        if concurrency.get("cancel-in-progress") is not True:
            raise ValueError("CI workflow concurrency must set 'cancel-in-progress: true'")

    # 6. Container job (mandatory in full LR8 mode or whenever declared)
    container_job = jobs.get("container")
    if require_lr8_full or container_job is not None:
        if not isinstance(container_job, dict):
            raise ValueError("CI workflow must define a 'container' job")
        needs = container_job.get("needs")
        needs_list = [needs] if isinstance(needs, str) else list(needs or [])
        if "quality" not in needs_list:
            raise ValueError("Job 'container' must declare 'needs: quality'")

        container_steps = container_job.get("steps", [])
        container_runs = _collect_run_commands(container_steps)
        if "${{ github.sha }}" not in container_runs:
            raise ValueError("Job 'container' must tag image immutably with '${{ github.sha }}'")

        for step in container_steps:
            if isinstance(step, dict) and str(step.get("uses", "")).startswith("actions/checkout"):
                with_cfg = step.get("with", {})
                if (
                    not isinstance(with_cfg, dict)
                    or with_cfg.get("persist-credentials") is not False
                ):
                    raise ValueError(
                        "actions/checkout in 'container' job must set 'persist-credentials: false'"
                    )

    # 7. Diagnostic artifact upload (mandatory in full LR8 mode or whenever declared)
    upload_steps = [
        step
        for step in quality_steps
        if isinstance(step, dict)
        and str(step.get("uses", "")).startswith("actions/upload-artifact")
    ]
    if require_lr8_full or upload_steps:
        if not upload_steps:
            raise ValueError("Job 'quality' must include an 'actions/upload-artifact' step")
        for step in upload_steps:
            if step.get("if") != "always()":
                raise ValueError("Diagnostic upload-artifact step must set 'if: always()'")
            with_cfg = step.get("with", {})
            if not isinstance(with_cfg, dict) or not with_cfg.get("retention-days"):
                raise ValueError("Diagnostic upload-artifact step must set 'retention-days'")


def test_repo_ci_workflow_satisfies_contract() -> None:
    assert CI_WORKFLOW_PATH.exists(), f"Missing CI workflow: {CI_WORKFLOW_PATH}"
    raw_text = CI_WORKFLOW_PATH.read_text(encoding="utf-8")
    workflow = yaml.safe_load(raw_text)
    validate_ci_workflow(workflow, raw_text, require_lr8_full=False)


def _reference_lr8_workflow_yaml() -> str:
    return """name: CI
on:
  push:
  pull_request:
  workflow_dispatch:
permissions:
  contents: read
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
jobs:
  quality:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - run: python -m ruff check .
      - run: python -m mlops_project.validate_data --data data/students_sample.csv
      - run: python -m pytest -q --junitxml=reports/tests/ci.xml
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: diagnostics-${{ github.run_id }}
          path: reports/tests/ci.xml
          retention-days: 14
  container:
    needs: quality
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - run: docker build --tag mlops-students-dropout:${{ github.sha }} .
"""


def test_full_lr8_workflow_reference_passes() -> None:
    raw = _reference_lr8_workflow_yaml()
    validate_ci_workflow(yaml.safe_load(raw), raw, require_lr8_full=True)


@pytest.mark.parametrize(
    ("mutator", "match"),
    [
        (
            lambda raw: raw.replace("pull_request:", "pull_request_target:"),
            "pull_request_target",
        ),
        (
            lambda raw: raw.replace("contents: read", "contents: write"),
            "minimal permissions",
        ),
        (
            lambda raw: raw.replace("${{ github.sha }}", "latest"),
            ":latest",
        ),
        (
            lambda raw: raw.replace("    needs: quality\n", ""),
            "needs: quality",
        ),
        (
            lambda raw: raw.replace("cancel-in-progress: true", "cancel-in-progress: false"),
            "cancel-in-progress",
        ),
        (
            lambda raw: raw.replace("        if: always()\n", ""),
            r"if: always\(\)",
        ),
    ],
    ids=[
        "forbid_pull_request_target",
        "forbid_write_permissions",
        "forbid_latest_docker_tag",
        "require_container_needs_quality",
        "require_concurrency_cancel",
        "require_upload_if_always",
    ],
)
def test_full_lr8_workflow_rejects_security_and_gate_violations(mutator, match: str) -> None:
    bad_raw = mutator(_reference_lr8_workflow_yaml())
    with pytest.raises(ValueError, match=match):
        validate_ci_workflow(yaml.safe_load(bad_raw), bad_raw, require_lr8_full=True)
