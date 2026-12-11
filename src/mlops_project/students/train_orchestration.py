"""Train stage, unified `student-dropout-training` flow, and CLI (Lab 9, @Z0rko32).

Provides pure stage functions and a unified flow independent of the Prefect runtime
(automatically using `@flow` / `@task` when `prefect` is installed):
- `train_stage(...)`: trains `StandardScaler + LogisticRegression`, saves `skops`
  (pickle forbidden), writes `03-training.json`;
- `build_run_summary(...)`: aggregates stage reports into `run-summary.json`;
- `student_dropout_training_flow(...)`: end-to-end flow
  `validate -> preprocess -> train -> evaluate -> run-summary.json`;
- `compare_idempotent_runs(...)`: compares `model_sha256` and `macro_f1` across two
  independent runs to verify idempotency.

Usage (full flow):
    python -m mlops_project.students.train_orchestration \
        --data data/students_sample.csv \
        --contract data/students_contract.json \
        --model students/models/model.skops \
        --run-dir reports/prefect/lr9-success \
        --minimum-macro-f1 0.40
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from mlops_project.students.evaluate import _load_skops, _read_xy, compute_metrics
from mlops_project.students.preprocess import preprocess as _run_preprocess
from mlops_project.students.split_data import split_data as _run_split
from mlops_project.validate_data import validate_data

TRAIN_TASK_RETRIES = 0
PREPROCESS_TASK_RETRIES = 2
VALIDATE_TASK_RETRIES = 0
EVALUATE_TASK_RETRIES = 0


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _dump_skops(model: Any, model_path: Path) -> None:
    import skops.io as sio

    if model_path.exists() and model_path.is_dir():
        raise IsADirectoryError(f"Model output path is a directory: {model_path}")
    if model_path.parent.exists() and not model_path.parent.is_dir():
        raise NotADirectoryError(f"Model parent path is not a directory: {model_path.parent}")

    model_path.parent.mkdir(parents=True, exist_ok=True)
    sio.dump(model, model_path)


def train_stage(
    x_train_path: Path | str,
    y_train_path: Path | str,
    model_path: Path | str,
    run_dir: Path | str,
    *,
    c_param: float = 1.0,
    max_iter: int = 500,
    random_state: int = 42,
    features_config: str = "early",
) -> dict[str, Any]:
    """Pure train stage: train skops model and write `03-training.json`."""
    x_path = Path(x_train_path)
    y_path = Path(y_train_path)
    m_path = Path(model_path)
    out_dir = Path(run_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / "03-training.json"

    for required in (x_path, y_path):
        if not required.exists():
            raise FileNotFoundError(f"Required training input not found: {required}")

    X_train, y_train = _read_xy(x_path, y_path)

    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "clf",
                LogisticRegression(
                    C=float(c_param),
                    max_iter=int(max_iter),
                    random_state=int(random_state),
                ),
            ),
        ]
    )
    pipeline.fit(X_train, y_train)

    try:
        _dump_skops(pipeline, m_path)
    except OSError as exc:
        failed_report: dict[str, Any] = {
            "stage": "train",
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "model_path": str(m_path),
            "features_config": features_config,
            "params": {
                "C": float(c_param),
                "max_iter": int(max_iter),
                "random_state": int(random_state),
            },
            "passed": False,
            "error": str(exc),
        }
        _write_json(report_path, failed_report)
        raise

    report: dict[str, Any] = {
        "stage": "train",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "model_path": str(m_path),
        "model_sha256": _file_sha256(m_path),
        "n_train": int(X_train.shape[0]),
        "n_features": int(X_train.shape[1]),
        "features_config": features_config,
        "params": {
            "C": float(c_param),
            "max_iter": int(max_iter),
            "random_state": int(random_state),
        },
        "passed": True,
    }
    _write_json(report_path, report)
    return report


def _validate_stage_local(
    data_path: Path | str,
    contract_path: Path | str,
    run_dir: Path | str,
) -> dict[str, Any]:
    out_dir = Path(run_dir)
    result = validate_data(Path(data_path), Path(contract_path))
    if isinstance(result, tuple):
        passed = bool(result[0])
        report = result[1] if len(result) > 1 and isinstance(result[1], dict) else {}
    else:
        report = result if isinstance(result, dict) else {}
        passed = bool(report.get("passed", report.get("status") in ("passed", "ok")))
    payload: dict[str, Any] = {
        "stage": "validate",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "data_path": str(data_path),
        "contract_path": str(contract_path),
        "data_sha256": _file_sha256(Path(data_path)),
        "passed": passed,
        "errors": list(report.get("errors", [])),
    }
    _write_json(out_dir / "01-validation.json", payload)
    if not payload["passed"]:
        raise ValueError(f"Data contract validation failed: {payload['errors']}")
    return payload


def _preprocess_and_split_stage_local(
    data_path: Path | str,
    run_dir: Path | str,
    *,
    features_config: str = "early",
    test_size: float = 0.2,
    random_state: int = 42,
    simulate_transient_failure: bool = False,
) -> dict[str, Any]:
    out_dir = Path(run_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    marker_path = out_dir / ".retry-once"
    if simulate_transient_failure and not marker_path.exists():
        marker_path.write_text("simulated transient failure\n", encoding="utf-8")
        raise OSError(f"Simulated transient preprocess failure; retry marker: {marker_path}")

    prepared_path = out_dir / "prepared.csv"
    split_dir = out_dir / "split"
    params: dict[str, Any] = {
        "features": {
            "input_data": str(data_path),
            "output_data": str(prepared_path),
            "config": features_config,
            "target_col": "Target",
        },
        "split": {
            "input_data": str(prepared_path),
            "train_path": str(split_dir / "X_train.csv"),
            "test_path": str(split_dir / "X_test.csv"),
            "train_labels": str(split_dir / "y_train.csv"),
            "test_labels": str(split_dir / "y_test.csv"),
            "test_size": float(test_size),
            "random_state": int(random_state),
            "target_col": "Target",
        },
    }
    _run_preprocess(params)
    _run_split(params)

    payload: dict[str, Any] = {
        "stage": "preprocess",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "prepared_path": str(prepared_path),
        "prepared_sha256": _file_sha256(prepared_path),
        "split_dir": str(split_dir),
        "features_config": features_config,
        "test_size": float(test_size),
        "random_state": int(random_state),
        "passed": True,
    }
    _write_json(out_dir / "02-preprocess.json", payload)
    return payload


def _evaluate_stage_local(
    x_test_path: Path | str,
    y_test_path: Path | str,
    model_path: Path | str,
    run_dir: Path | str,
    *,
    minimum_macro_f1: float = 0.40,
) -> dict[str, Any]:
    X_test, y_true = _read_xy(Path(x_test_path), Path(y_test_path))
    model = _load_skops(Path(model_path))
    y_pred = np.asarray(model.predict(X_test), dtype=int)
    metrics = compute_metrics(y_true, y_pred)
    macro_f1 = float(metrics["macro_f1"])
    passed = macro_f1 >= float(minimum_macro_f1)

    report: dict[str, Any] = {
        "stage": "evaluate",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "model_path": str(model_path),
        "minimum_macro_f1": float(minimum_macro_f1),
        "macro_f1": macro_f1,
        "f1_dropout": float(metrics["f1_dropout"]),
        "f1_enrolled": float(metrics["f1_enrolled"]),
        "f1_graduate": float(metrics["f1_graduate"]),
        "weighted_f1": float(metrics["weighted_f1"]),
        "n_test": int(metrics["n_test"]),
        "passed": passed,
    }
    _write_json(Path(run_dir) / "04-evaluation.json", report)
    if not passed:
        raise ValueError(
            f"Quality gate failed: macro_f1={macro_f1:.6f} < minimum_macro_f1={minimum_macro_f1:.6f}"
        )
    return report


def build_run_summary(
    run_dir: Path | str,
    *,
    flow_name: str = "student-dropout-training",
    status: str = "completed",
    validation: dict[str, Any] | None = None,
    preprocess: dict[str, Any] | None = None,
    training: dict[str, Any] | None = None,
    evaluation: dict[str, Any] | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    """Assemble and persist `run-summary.json` for an orchestrated run."""
    out_dir = Path(run_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    summary: dict[str, Any] = {
        "flow_name": flow_name,
        "status": status,
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "model_sha256": training.get("model_sha256") if isinstance(training, dict) else None,
        "data_sha256": validation.get("data_sha256") if isinstance(validation, dict) else None,
        "prepared_sha256": (
            preprocess.get("prepared_sha256") if isinstance(preprocess, dict) else None
        ),
        "error": error,
        "stages": {
            "validate": validation,
            "preprocess": preprocess,
            "train": training,
            "evaluate": evaluation,
        },
    }
    _write_json(out_dir / "run-summary.json", summary)
    return summary


def compare_idempotent_runs(run_dir_a: Path | str, run_dir_b: Path | str) -> dict[str, Any]:
    """Compare `data_sha256`, `prepared_sha256`, and `macro_f1` of two completed runs."""
    sum_a = json.loads((Path(run_dir_a) / "run-summary.json").read_text(encoding="utf-8"))
    sum_b = json.loads((Path(run_dir_b) / "run-summary.json").read_text(encoding="utf-8"))

    data_a = sum_a.get("data_sha256")
    data_b = sum_b.get("data_sha256")
    prep_a = sum_a.get("prepared_sha256")
    prep_b = sum_b.get("prepared_sha256")
    f1_a = (sum_a.get("stages", {}).get("evaluate") or {}).get("macro_f1")
    f1_b = (sum_b.get("stages", {}).get("evaluate") or {}).get("macro_f1")

    return {
        "data_sha256_equal": bool(data_a and data_a == data_b),
        "prepared_sha256_a": prep_a,
        "prepared_sha256_b": prep_b,
        "prepared_sha256_equal": bool(prep_a and prep_a == prep_b),
        "model_sha256_a": sum_a.get("model_sha256"),
        "model_sha256_b": sum_b.get("model_sha256"),
        "macro_f1_a": f1_a,
        "macro_f1_b": f1_b,
        "macro_f1_equal": f1_a == f1_b,
    }


def _execute_flow_body(
    *,
    data_path: Path | str,
    contract_path: Path | str,
    model_path: Path | str,
    run_dir: Path | str,
    features_config: str = "early",
    test_size: float = 0.2,
    c_param: float = 1.0,
    max_iter: int = 500,
    random_state: int = 42,
    minimum_macro_f1: float = 0.40,
    simulate_transient_failure: bool = False,
) -> dict[str, Any]:
    validation: dict[str, Any] | None = None
    preprocess_rep: dict[str, Any] | None = None
    training: dict[str, Any] | None = None
    evaluation: dict[str, Any] | None = None

    try:
        validation = _validate_stage_local(data_path, contract_path, run_dir)
        preprocess_rep = _preprocess_and_split_stage_local(
            data_path,
            run_dir,
            features_config=features_config,
            test_size=test_size,
            random_state=random_state,
            simulate_transient_failure=simulate_transient_failure,
        )
        split_dir = Path(preprocess_rep["split_dir"])
        training = train_stage(
            x_train_path=split_dir / "X_train.csv",
            y_train_path=split_dir / "y_train.csv",
            model_path=model_path,
            run_dir=run_dir,
            c_param=c_param,
            max_iter=max_iter,
            random_state=random_state,
            features_config=features_config,
        )
        evaluation = _evaluate_stage_local(
            x_test_path=split_dir / "X_test.csv",
            y_test_path=split_dir / "y_test.csv",
            model_path=model_path,
            run_dir=run_dir,
            minimum_macro_f1=minimum_macro_f1,
        )
    except Exception as exc:
        eval_file = Path(run_dir) / "04-evaluation.json"
        if evaluation is None and eval_file.exists():
            evaluation = json.loads(eval_file.read_text(encoding="utf-8"))
        build_run_summary(
            run_dir,
            status="failed",
            validation=validation,
            preprocess=preprocess_rep,
            training=training,
            evaluation=evaluation,
            error=str(exc),
        )
        raise

    return build_run_summary(
        run_dir,
        status="completed",
        validation=validation,
        preprocess=preprocess_rep,
        training=training,
        evaluation=evaluation,
    )


def student_dropout_training_flow(
    data_path: Path | str = "data/students_sample.csv",
    contract_path: Path | str = "data/students_contract.json",
    model_path: Path | str = "students/models/model.skops",
    run_dir: Path | str = "reports/prefect/lr9-success",
    *,
    features_config: str = "early",
    test_size: float = 0.2,
    c_param: float = 1.0,
    max_iter: int = 500,
    random_state: int = 42,
    minimum_macro_f1: float = 0.40,
    simulate_transient_failure: bool = False,
) -> dict[str, Any]:
    """Run unified `student-dropout-training` flow (via Prefect 3 if installed)."""
    try:
        from prefect import flow
    except ImportError:
        return _execute_flow_body(
            data_path=data_path,
            contract_path=contract_path,
            model_path=model_path,
            run_dir=run_dir,
            features_config=features_config,
            test_size=test_size,
            c_param=c_param,
            max_iter=max_iter,
            random_state=random_state,
            minimum_macro_f1=minimum_macro_f1,
            simulate_transient_failure=simulate_transient_failure,
        )

    @flow(name="student-dropout-training")
    def _prefect_flow() -> dict[str, Any]:
        return _execute_flow_body(
            data_path=data_path,
            contract_path=contract_path,
            model_path=model_path,
            run_dir=run_dir,
            features_config=features_config,
            test_size=test_size,
            c_param=c_param,
            max_iter=max_iter,
            random_state=random_state,
            minimum_macro_f1=minimum_macro_f1,
            simulate_transient_failure=simulate_transient_failure,
        )

    return _prefect_flow()


def run_train_task(
    x_train_path: Path | str,
    y_train_path: Path | str,
    model_path: Path | str,
    run_dir: Path | str,
    *,
    c_param: float = 1.0,
    max_iter: int = 500,
    random_state: int = 42,
    features_config: str = "early",
) -> dict[str, Any]:
    """Run `train_stage` via Prefect `@task(name='train', retries=0)` if Prefect is installed."""
    try:
        from prefect import task
    except ImportError:
        return train_stage(
            x_train_path=x_train_path,
            y_train_path=y_train_path,
            model_path=model_path,
            run_dir=run_dir,
            c_param=c_param,
            max_iter=max_iter,
            random_state=random_state,
            features_config=features_config,
        )

    @task(name="train", retries=TRAIN_TASK_RETRIES)
    def _prefect_train() -> dict[str, Any]:
        return train_stage(
            x_train_path=x_train_path,
            y_train_path=y_train_path,
            model_path=model_path,
            run_dir=run_dir,
            c_param=c_param,
            max_iter=max_iter,
            random_state=random_state,
            features_config=features_config,
        )

    return _prefect_train()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Student dropout `student-dropout-training` flow & train stage CLI (Lab 9)"
    )
    parser.add_argument("--data", default=None, help="Raw dataset CSV for full flow mode")
    parser.add_argument("--contract", default=None, help="Data contract JSON for full flow mode")
    parser.add_argument("--x-train", default=None, help="Path to X_train.csv (train-only mode)")
    parser.add_argument("--y-train", default=None, help="Path to y_train.csv (train-only mode)")
    parser.add_argument("--model", required=True, help="Output path for model.skops")
    parser.add_argument("--run-dir", required=True, help="Run directory for stage JSON reports")
    parser.add_argument("--C", dest="c_param", type=float, default=1.0, help="Inverse reg strength")
    parser.add_argument("--max-iter", type=int, default=500, help="Max LogisticRegression iters")
    parser.add_argument("--random-state", type=int, default=42, help="Random seed")
    parser.add_argument("--test-size", type=float, default=0.2, help="Test split fraction")
    parser.add_argument("--features-config", default="early", help="Feature config name")
    parser.add_argument(
        "--minimum-macro-f1",
        type=float,
        default=0.40,
        help="Deterministic quality gate threshold",
    )
    parser.add_argument(
        "--simulate-transient-failure",
        action="store_true",
        help="Trigger one transient failure on preprocess stage",
    )
    args = parser.parse_args(argv)

    try:
        if args.data and args.contract:
            summary = student_dropout_training_flow(
                data_path=args.data,
                contract_path=args.contract,
                model_path=args.model,
                run_dir=args.run_dir,
                features_config=args.features_config,
                test_size=args.test_size,
                c_param=args.c_param,
                max_iter=args.max_iter,
                random_state=args.random_state,
                minimum_macro_f1=args.minimum_macro_f1,
                simulate_transient_failure=args.simulate_transient_failure,
            )
            macro_f1 = summary["stages"]["evaluate"]["macro_f1"]
            print(
                f"Flow student-dropout-training COMPLETED: macro_f1={macro_f1:.6f}, "
                f"model_sha256={summary['model_sha256'][:12]} -> {args.run_dir}"
            )
            return 0

        if not (args.x_train and args.y_train):
            raise ValueError("Specify either --data & --contract (flow) or --x-train & --y-train")

        training = train_stage(
            x_train_path=args.x_train,
            y_train_path=args.y_train,
            model_path=args.model,
            run_dir=args.run_dir,
            c_param=args.c_param,
            max_iter=args.max_iter,
            random_state=args.random_state,
            features_config=args.features_config,
        )
        build_run_summary(args.run_dir, training=training, status="trained")
    except (OSError, ValueError, TypeError, ImportError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(
        f"Train stage PASSED: n_train={training['n_train']}, "
        f"model_sha256={training['model_sha256'][:12]} -> {training['model_path']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
