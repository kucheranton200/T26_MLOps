"""Tests for LR16 release policy (7 mandatory gates) and final README completeness."""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
POLICY_PATH = REPO_ROOT / "release" / "release_policy.json"
README_PATH = REPO_ROOT / "README.md"

EXPECTED_GATES = {
    "data_contract",
    "point_in_time_features",
    "monitoring_decision",
    "responsible_ai",
    "capacity",
    "model_card",
    "security",
}


def test_release_policy_contains_all_seven_mandatory_gates() -> None:
    policy = json.loads(POLICY_PATH.read_text(encoding="utf-8"))
    assert policy["require_independent_approval"] is True
    assert policy["forbid_latest_tag"] is True
    assert policy["require_full_40char_sha"] is True

    gates = {g["id"]: g for g in policy["mandatory_gates"]}
    assert set(gates.keys()) == EXPECTED_GATES
    for gate_id in EXPECTED_GATES:
        assert gates[gate_id]["artifact"]
        assert "latest" not in gates[gate_id]["artifact"]


def test_readme_contains_final_project_summary_sections() -> None:
    readme = README_PATH.read_text(encoding="utf-8")
    for required_fragment in (
        "Итоговый сводный отчёт проекта",
        "### Задача и архитектура",
        "### Quick Start",
        "### Ограничения и Rollback",
        "### Вклад команды",
        "team-2-students-dropout-classifier",
        "release/release_policy.json",
    ):
        assert required_fragment in readme
