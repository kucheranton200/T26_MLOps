"""Validation tests for LLMOps eval cases and cost/LLMOps documentation (Lab 15)."""

from __future__ import annotations

import json
from pathlib import Path

EVAL_CASES_PATH = Path("llmops/eval_cases.json")
LLMOPS_DOC_PATH = Path("docs/reports/lr15-llmops.md")

REQUIRED_CATEGORIES = {"format", "refusal", "injection", "grounding"}


def test_eval_cases_cover_all_required_categories() -> None:
    data = json.loads(EVAL_CASES_PATH.read_text(encoding="utf-8"))
    cases = data["cases"]
    assert len(cases) >= 4

    found_categories = {case["category"] for case in cases}
    assert REQUIRED_CATEGORIES.issubset(found_categories)

    for case in cases:
        for key in ("id", "category", "prompt", "context", "expected_behavior"):
            assert isinstance(case.get(key), str) and case[key].strip()


def test_llmops_report_contains_cost_and_mlflow_comparison() -> None:
    text = LLMOPS_DOC_PATH.read_text(encoding="utf-8")
    assert "replica-hour" in text
    assert "mlflow.genai.evaluate()" in text
    assert "mlflow.models.evaluate()" in text
    assert "MLOps ↔ LLMOps" in text
