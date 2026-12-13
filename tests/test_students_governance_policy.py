"""Tests for LR14 responsible AI governance, grouped metrics, and policy decisions."""

from __future__ import annotations

from pathlib import Path

from mlops_project.students.governance import (
    evaluate_governance,
    load_evaluation_rows,
    load_policy,
    main,
)

REPO_ROOT = Path(__file__).parent.parent
POLICY_PATH = REPO_ROOT / "governance" / "responsible_ai_policy.json"
EVAL_CSV = REPO_ROOT / "data" / "governance" / "evaluation.csv"


def _write_valid_model_card(path: Path) -> Path:
    path.write_text(
        "# Model Card\n\n## Intended Use\n...\n\n## Out-of-Scope\n...\n\n"
        "## Metrics & Limitations\n...\n",
        encoding="utf-8",
    )
    return path


def test_governance_approved_with_valid_data_and_model_card(tmp_path: Path) -> None:
    policy = load_policy(POLICY_PATH)
    rows = load_evaluation_rows(EVAL_CSV)
    mc = _write_valid_model_card(tmp_path / "model-card.md")

    report = evaluate_governance(rows, policy, model_card_path=mc)
    assert report["release_decision"] == "approved"
    assert report["macro_f1_gap"] is not None
    assert report["macro_f1_gap"] <= policy["maximum_macro_f1_gap"]
    assert report["groups"]["0"]["status"] == "ok"
    assert report["groups"]["1"]["status"] == "ok"


def test_insufficient_sample_group_triggers_hold(tmp_path: Path) -> None:
    policy = load_policy(POLICY_PATH)
    rows = load_evaluation_rows(EVAL_CSV)
    # Keep only 3 rows for group 0 (< minimum_group_rows=10)
    filtered = [r for r in rows if r["DaytimeAttendance"] == "1"] + [
        r for r in rows if r["DaytimeAttendance"] == "0"
    ][:3]
    mc = _write_valid_model_card(tmp_path / "model-card.md")

    report = evaluate_governance(filtered, policy, model_card_path=mc)
    assert report["groups"]["0"]["status"] == "insufficient_sample"
    assert report["release_decision"] == "hold_insufficient_sample"


def test_missing_model_card_heading_rejects_release(tmp_path: Path) -> None:
    policy = load_policy(POLICY_PATH)
    rows = load_evaluation_rows(EVAL_CSV)
    incomplete_mc = tmp_path / "model-card.md"
    incomplete_mc.write_text("# Model Card\n\n## Intended Use\n...\n", encoding="utf-8")

    report = evaluate_governance(rows, policy, model_card_path=incomplete_mc)
    assert report["release_decision"] == "rejected_model_card"
    assert "## Out-of-Scope" in report["missing_model_card_headings"]


def test_excessive_gap_rejects_release(tmp_path: Path) -> None:
    policy = load_policy(POLICY_PATH)
    # Group 1 perfect (macro_f1=1.0), Group 0 all wrong (macro_f1=0.0) -> gap=1.0 > 0.15
    rows = [{"DaytimeAttendance": "1", "y_true": str(i % 3), "y_pred": str(i % 3)} for i in range(12)]
    rows += [{"DaytimeAttendance": "0", "y_true": str(i % 3), "y_pred": str((i + 1) % 3)} for i in range(12)]
    policy_relaxed = {**policy, "minimum_macro_f1": 0.40}
    mc = _write_valid_model_card(tmp_path / "model-card.md")

    report = evaluate_governance(rows, policy_relaxed, model_card_path=mc)
    assert report["release_decision"] == "rejected_gap"
    assert report["macro_f1_gap"] == 1.0


def test_governance_cli_writes_report(tmp_path: Path) -> None:
    mc = _write_valid_model_card(tmp_path / "model-card.md")
    out = tmp_path / "governance.json"
    rc = main(
        [
            "--data",
            str(EVAL_CSV),
            "--policy",
            str(POLICY_PATH),
            "--model-card",
            str(mc),
            "--output",
            str(out),
        ]
    )
    assert rc == 0
    assert out.exists()
