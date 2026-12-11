"""Evaluate stage and quality gate for student dropout orchestration (Lab 9).

Provides a pure `evaluate_stage` function (independent of Prefect runtime)
that writes `04-evaluation.json` BEFORE raising `ValueError` when
`macro_f1 < minimum_macro_f1`, plus an optional Prefect `@task` wrapper
(`retries=0`, no retries on deterministic quality gate failures).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from mlops_project.students.evaluate import _load_skops, _read_xy, compute_metrics

EVALUATE_TASK_RETRIES = 0


def evaluate_stage(
    x_test_path: Path | str,
    y_test_path: Path | str,
    model_path: Path | str,
    run_dir: Path | str,
    minimum_macro_f1: float = 0.40,
) -> dict[str, Any]:
    """Evaluate skops model, write `04-evaluation.json`, and enforce quality gate.

    Always persists `04-evaluation.json` before raising `ValueError` if
    `macro_f1 < minimum_macro_f1`.
    """
    x_path = Path(x_test_path)
    y_path = Path(y_test_path)
    m_path = Path(model_path)
    out_dir = Path(run_dir)

    for required in (x_path, y_path, m_path):
        if not required.exists():
            raise FileNotFoundError(f"Required evaluation input not found: {required}")

    X_test, y_true = _read_xy(x_path, y_path)
    model = _load_skops(m_path)
    y_pred = np.asarray(model.predict(X_test), dtype=int)

    metrics = compute_metrics(y_true, y_pred)
    macro_f1 = float(metrics["macro_f1"])
    passed = macro_f1 >= float(minimum_macro_f1)

    report: dict[str, Any] = {
        "stage": "evaluate",
        "model_path": str(m_path),
        "minimum_macro_f1": float(minimum_macro_f1),
        "macro_f1": macro_f1,
        "f1_dropout": float(metrics["f1_dropout"]),
        "f1_enrolled": float(metrics["f1_enrolled"]),
        "f1_graduate": float(metrics["f1_graduate"]),
        "weighted_f1": float(metrics["weighted_f1"]),
        "n_test": int(metrics["n_test"]),
        "passed": passed,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    eval_report_path = out_dir / "04-evaluation.json"
    with open(eval_report_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        f.write("\n")

    if not passed:
        raise ValueError(
            f"Quality gate failed: macro_f1={macro_f1:.6f} < minimum_macro_f1={minimum_macro_f1:.6f}"
        )

    return report


def run_evaluate_task(
    x_test_path: Path | str,
    y_test_path: Path | str,
    model_path: Path | str,
    run_dir: Path | str,
    minimum_macro_f1: float = 0.40,
) -> dict[str, Any]:
    """Run `evaluate_stage` via Prefect `@task(retries=0)` if Prefect is installed."""
    try:
        from prefect import task
    except ImportError:
        return evaluate_stage(
            x_test_path=x_test_path,
            y_test_path=y_test_path,
            model_path=model_path,
            run_dir=run_dir,
            minimum_macro_f1=minimum_macro_f1,
        )

    @task(name="evaluate", retries=EVALUATE_TASK_RETRIES)
    def _prefect_evaluate() -> dict[str, Any]:
        return evaluate_stage(
            x_test_path=x_test_path,
            y_test_path=y_test_path,
            model_path=model_path,
            run_dir=run_dir,
            minimum_macro_f1=minimum_macro_f1,
        )

    return _prefect_evaluate()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Student dropout evaluate quality gate (LR9)")
    parser.add_argument("--x-test", required=True, help="Path to X_test.csv")
    parser.add_argument("--y-test", required=True, help="Path to y_test.csv")
    parser.add_argument("--model", required=True, help="Path to model.skops")
    parser.add_argument("--run-dir", required=True, help="Directory for 04-evaluation.json")
    parser.add_argument("--minimum-macro-f1", type=float, default=0.40, help="Quality gate")
    args = parser.parse_args(argv)

    try:
        report = evaluate_stage(
            x_test_path=args.x_test,
            y_test_path=args.y_test,
            model_path=args.model,
            run_dir=args.run_dir,
            minimum_macro_f1=args.minimum_macro_f1,
        )
    except (OSError, ValueError, ImportError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        f"Evaluate gate PASSED: macro_f1={report['macro_f1']:.6f} >= "
        f"{report['minimum_macro_f1']:.6f}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
