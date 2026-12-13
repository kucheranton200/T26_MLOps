"""Responsible AI governance audit: grouped metrics, F1 gap, and policy checks (Lab 14)."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import f1_score


def load_policy(policy_path: Path | str) -> dict[str, Any]:
    """Load JSON governance policy."""
    return json.loads(Path(policy_path).read_text(encoding="utf-8"))


def load_evaluation_rows(csv_path: Path | str) -> list[dict[str, Any]]:
    """Load evaluation CSV containing segment column, `y_true`, and `y_pred`."""
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"Evaluation CSV is empty: {csv_path}")
    return rows


def check_model_card_completeness(
    model_card_path: Path | str,
    required_headings: list[str],
) -> list[str]:
    """Return list of missing required H2/H3 headings in model-card.md."""
    path = Path(model_card_path)
    if not path.exists():
        return [f"Missing model card file: {path}"]
    text = path.read_text(encoding="utf-8")
    return [h for h in required_headings if h not in text]


def _compute_group_metrics(rows: list[dict[str, Any]]) -> dict[str, float | int]:
    y_true = np.array([int(r["y_true"]) for r in rows], dtype=int)
    y_pred = np.array([int(r["y_pred"]) for r in rows], dtype=int)
    macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    per_cls = f1_score(y_true, y_pred, labels=[0, 1, 2], average=None, zero_division=0)
    return {
        "n_rows": len(rows),
        "macro_f1": round(macro_f1, 6),
        "f1_dropout": round(float(per_cls[0]), 6),
    }


def evaluate_governance(
    rows: list[dict[str, Any]],
    policy: dict[str, Any],
    model_card_path: Path | str | None = None,
) -> dict[str, Any]:
    """Run overall & grouped governance audit and return release decision."""
    seg_col = str(policy["segment_column"])
    min_macro = float(policy["minimum_macro_f1"])
    max_gap = float(policy["maximum_macro_f1_gap"])
    min_group_rows = int(policy["minimum_group_rows"])

    overall = _compute_group_metrics(rows)

    grouped_rows: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if seg_col not in row:
            raise KeyError(f"Segment column {seg_col!r} missing in evaluation row")
        grouped_rows.setdefault(str(row[seg_col]), []).append(row)

    groups_report: dict[str, dict[str, Any]] = {}
    sufficient_scores: list[float] = []
    has_insufficient = False

    for group_val, g_rows in sorted(grouped_rows.items()):
        gm = _compute_group_metrics(g_rows)
        status = "ok" if gm["n_rows"] >= min_group_rows else "insufficient_sample"
        if status == "insufficient_sample":
            has_insufficient = True
        else:
            sufficient_scores.append(float(gm["macro_f1"]))
        groups_report[group_val] = {**gm, "status": status}

    macro_f1_gap: float | None = None
    if len(sufficient_scores) >= 2:
        macro_f1_gap = round(max(sufficient_scores) - min(sufficient_scores), 6)

    missing_headings: list[str] = []
    if model_card_path is not None:
        missing_headings = check_model_card_completeness(
            model_card_path,
            list(policy.get("required_model_card_headings", [])),
        )

    if missing_headings:
        decision = "rejected_model_card"
    elif float(overall["macro_f1"]) < min_macro:
        decision = "rejected_quality"
    elif has_insufficient or macro_f1_gap is None:
        decision = "hold_insufficient_sample"
    elif macro_f1_gap > max_gap:
        decision = "rejected_gap"
    else:
        decision = "approved"

    return {
        "policy_version": policy.get("policy_version", "1.0.0"),
        "segment_column": seg_col,
        "overall": overall,
        "groups": groups_report,
        "macro_f1_gap": macro_f1_gap,
        "missing_model_card_headings": missing_headings,
        "release_decision": decision,
        "disclaimer": policy.get("educational_disclaimer", ""),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run LR14 governance audit")
    parser.add_argument("--data", default="data/governance/evaluation.csv", help="Evaluation CSV")
    parser.add_argument(
        "--policy",
        default="governance/responsible_ai_policy.json",
        help="Policy JSON path",
    )
    parser.add_argument("--model-card", default=None, help="Optional path to model-card.md")
    parser.add_argument("--output", default=None, help="Optional output JSON report path")
    args = parser.parse_args(argv)

    try:
        policy = load_policy(args.policy)
        rows = load_evaluation_rows(args.data)
        report = evaluate_governance(rows, policy, model_card_path=args.model_card)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return 0 if report["release_decision"] == "approved" else 1


if __name__ == "__main__":
    sys.exit(main())
