import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import yaml
from prefect import flow, task

from .evaluate_gate import EVALUATE_TASK_RETRIES, evaluate_stage
from .split_data import split_data
from .train_orchestration import TRAIN_TASK_RETRIES, build_run_summary, train_stage


def validate_stage(
    data_path: str | Path,
    contract_path: str | Path,
    run_dir: str | Path,
) -> dict[str, Any]:
    """Чистая функция валидации данных по контракту с записью 01-validation.json."""
    csv_file = Path(data_path)
    contract_file = Path(contract_path)
    out_dir = Path(run_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = out_dir / "01-validation.json"

    contract = json.loads(contract_file.read_text(encoding="utf-8"))
    columns_spec: dict[str, dict[str, Any]] = contract.get("columns", {})
    expected_cols = list(columns_spec.keys())
    min_rows = int(contract.get("minimum_rows", 0))
    allow_extra = bool(contract.get("allow_extra_columns", True))
    forbid_duplicates = contract.get("duplicate_rows") == "forbid"

    errors: list[dict[str, Any]] = []
    df: pd.DataFrame | None = None

    if not csv_file.exists():
        errors.append({"code": "missing_file", "message": f"Data file not found: {csv_file}"})
    else:
        df = pd.read_csv(csv_file)
        actual_cols = list(df.columns)

        missing_cols = [col for col in expected_cols if col not in actual_cols]
        if missing_cols:
            errors.append(
                {
                    "code": "missing_columns",
                    "columns": missing_cols,
                    "message": f"Missing required columns: {missing_cols}",
                }
            )

        if not allow_extra:
            extra_cols = [col for col in actual_cols if col not in columns_spec]
            if extra_cols:
                errors.append(
                    {
                        "code": "extra_columns",
                        "columns": extra_cols,
                        "message": f"Unexpected columns found: {extra_cols}",
                    }
                )

        if len(df) < min_rows:
            errors.append(
                {
                    "code": "minimum_rows_violated",
                    "rows": len(df),
                    "minimum_rows": min_rows,
                    "message": f"Row count {len(df)} is less than minimum_rows {min_rows}",
                }
            )

        if forbid_duplicates and len(df) > 0:
            dup_count = int(df.duplicated().sum())
            if dup_count > 0:
                errors.append(
                    {
                        "code": "duplicate_rows",
                        "count": dup_count,
                        "message": f"Found {dup_count} duplicate rows",
                    }
                )

        for col, spec in columns_spec.items():
            if col not in df.columns:
                continue
            series = df[col]
            nullable = bool(spec.get("nullable", True))
            null_count = int(series.isna().sum())
            if not nullable and null_count > 0:
                errors.append(
                    {
                        "code": "null_values_forbidden",
                        "column": col,
                        "count": null_count,
                        "message": f"Column '{col}' has {null_count} null values",
                    }
                )

            non_null = series.dropna()
            col_type = spec.get("type")
            if col_type == "integer" and len(non_null) > 0:
                non_int_mask = ~non_null.apply(
                    lambda v: (
                        isinstance(v, (int, float))
                        and not isinstance(v, bool)
                        and float(v).is_integer()
                    )
                )
                if bool(non_int_mask.any()):
                    errors.append(
                        {
                            "code": "invalid_type",
                            "column": col,
                            "expected_type": "integer",
                            "bad_values_sample": non_null[non_int_mask].head(5).tolist(),
                            "message": f"Column '{col}' contains non-integer values",
                        }
                    )
                    continue
                numeric_vals = non_null.astype(int)
                if "minimum" in spec and int(numeric_vals.min()) < int(spec["minimum"]):
                    errors.append(
                        {
                            "code": "below_minimum",
                            "column": col,
                            "minimum": spec["minimum"],
                            "actual_min": int(numeric_vals.min()),
                            "message": f"Column '{col}' min {int(numeric_vals.min())} < {spec['minimum']}",
                        }
                    )
                if "maximum" in spec and int(numeric_vals.max()) > int(spec["maximum"]):
                    errors.append(
                        {
                            "code": "above_maximum",
                            "column": col,
                            "maximum": spec["maximum"],
                            "actual_max": int(numeric_vals.max()),
                            "message": f"Column '{col}' max {int(numeric_vals.max())} > {spec['maximum']}",
                        }
                    )
                if "allowed_values" in spec:
                    allowed = set(spec["allowed_values"])
                    disallowed = sorted({int(v) for v in numeric_vals if int(v) not in allowed})
                    if disallowed:
                        errors.append(
                            {
                                "code": "disallowed_values",
                                "column": col,
                                "allowed_values": spec["allowed_values"],
                                "invalid_values": disallowed,
                                "message": f"Column '{col}' has disallowed values {disallowed}",
                            }
                        )

    passed = len(errors) == 0
    report: dict[str, Any] = {
        "stage": "validate",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "contract_version": contract.get("contract_version"),
        "dataset": contract.get("dataset"),
        "data_path": str(csv_file),
        "contract_path": str(contract_file),
        "rows": len(df) if df is not None else 0,
        "columns": len(df.columns) if df is not None else 0,
        "passed": passed,
        "errors": errors,
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if not passed:
        summary = "; ".join(err["message"] for err in errors)
        raise ValueError(f"Data contract validation failed: {summary}")

    return report


@task(name="validate")
def validate(
    data_path: str | Path,
    contract_path: str | Path,
    run_dir: str | Path,
) -> dict[str, Any]:
    """Prefect task валидации без retries: при ошибке контракта падает сразу."""
    return validate_stage(data_path=data_path, contract_path=contract_path, run_dir=run_dir)


from .preprocess import load_params
from .preprocess import preprocess as _run_preprocess


def preprocess_stage(
    params_path: str | Path,
    run_dir: str | Path,
    simulate_transient_failure: bool = False,
) -> dict[str, Any]:
    """Чистая функция preprocess с записью 02-preprocess.json."""
    out_dir = Path(run_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    marker_path = out_dir / ".retry-once"
    report_path = out_dir / "02-preprocess.json"

    if simulate_transient_failure and not marker_path.exists():
        marker_path.write_text(
            "simulated transient failure (first attempt); use a new run dir to re-demo",
            encoding="utf-8",
        )
        raise OSError(
            "Simulated transient failure. The next attempt will proceed "
            f"because marker {marker_path} exists."
        )

    params = load_params(params_path)
    output_path = _run_preprocess(params)
    features_cfg = params.get("features", {})
    report: dict[str, Any] = {
        "stage": "preprocess",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "params_path": str(params_path),
        "output_path": str(output_path),
        "features_config": features_cfg.get("config", "early"),
        "target_col": features_cfg.get("target_col"),
        "simulate_transient_failure": simulate_transient_failure,
        "passed": True,
        "errors": [],
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


@task(name="preprocess", retries=2)
def preprocess(
    params_path: str | Path,
    run_dir: str | Path,
    simulate_transient_failure: bool = False,
) -> dict[str, Any]:
    return preprocess_stage(
        params_path=params_path,
        run_dir=run_dir,
        simulate_transient_failure=simulate_transient_failure,
    )


@task(name="split", retries=0)
def split(params_path: str | Path) -> dict[str, str]:
    """Prefect task stratified train/test split without retries."""
    params = load_params(params_path)
    x_train, x_test, y_train, y_test = split_data(params)
    return {
        "X_train": str(x_train),
        "X_test": str(x_test),
        "y_train": str(y_train),
        "y_test": str(y_test),
    }


@task(name="train", retries=TRAIN_TASK_RETRIES)
def train(
    x_train_path: str | Path,
    y_train_path: str | Path,
    model_path: str | Path,
    run_dir: str | Path,
    *,
    c_param: float = 1.0,
    max_iter: int = 500,
    random_state: int = 42,
    features_config: str = "early",
) -> dict[str, Any]:
    """Prefect task обучения skops-модели без retries."""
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


@task(name="evaluate", retries=EVALUATE_TASK_RETRIES)
def evaluate(
    x_test_path: str | Path,
    y_test_path: str | Path,
    model_path: str | Path,
    run_dir: str | Path,
    minimum_macro_f1: float = 0.40,
) -> dict[str, Any]:
    """Prefect task оценки качества и quality gate без retries."""
    return evaluate_stage(
        x_test_path=x_test_path,
        y_test_path=y_test_path,
        model_path=model_path,
        run_dir=run_dir,
        minimum_macro_f1=minimum_macro_f1,
    )


def _write_run_params(
    run_dir: Path,
    data_path: Path,
    feature_config: str,
    test_size: float,
    random_state: int,
) -> Path:
    prepared_path = run_dir / "prepared.csv"
    split_dir = run_dir / "split"
    params = {
        "features": {
            "config": feature_config,
            "input_data": str(data_path),
            "output_data": str(prepared_path),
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
        },
    }
    params_path = run_dir / "params.yaml"
    params_path.write_text(
        yaml.safe_dump(params, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return params_path


@flow(name="student-dropout-training")
def student_dropout_training(
    data_path: str | Path = "data/students_sample.csv",
    contract_path: str | Path = "data/students_contract.json",
    run_dir: str | Path = "reports/prefect/lr9-success",
    model_path: str | Path = "students/models/lr9-model.skops",
    feature_config: str = "early",
    random_state: int = 42,
    test_size: float = 0.2,
    logreg_c: float = 1.0,
    max_iter: int = 500,
    minimum_macro_f1: float = 0.40,
    simulate_transient_failure: bool = False,
) -> dict[str, Any]:
    """Единый Prefect-flow: validate -> preprocess -> split -> train -> evaluate."""
    out_dir = Path(run_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    params_path = _write_run_params(
        run_dir=out_dir,
        data_path=Path(data_path),
        feature_config=feature_config,
        test_size=test_size,
        random_state=random_state,
    )

    validation_report: dict[str, Any] | None = None
    preprocess_report: dict[str, Any] | None = None
    training_report: dict[str, Any] | None = None
    evaluation_report: dict[str, Any] | None = None

    try:
        validation_report = validate(
            data_path=data_path,
            contract_path=contract_path,
            run_dir=out_dir,
        )
        preprocess_report = preprocess(
            params_path=params_path,
            run_dir=out_dir,
            simulate_transient_failure=simulate_transient_failure,
        )
        split_paths = split(params_path=params_path)
        training_report = train(
            x_train_path=split_paths["X_train"],
            y_train_path=split_paths["y_train"],
            model_path=model_path,
            run_dir=out_dir,
            c_param=logreg_c,
            max_iter=max_iter,
            random_state=random_state,
            features_config=feature_config,
        )
        evaluation_report = evaluate(
            x_test_path=split_paths["X_test"],
            y_test_path=split_paths["y_test"],
            model_path=model_path,
            run_dir=out_dir,
            minimum_macro_f1=minimum_macro_f1,
        )
    except Exception:
        eval_file = out_dir / "04-evaluation.json"
        if evaluation_report is None and eval_file.exists():
            evaluation_report = json.loads(eval_file.read_text(encoding="utf-8"))
        build_run_summary(
            out_dir,
            flow_name="student-dropout-training",
            status="failed",
            validation=validation_report,
            preprocess=preprocess_report,
            training=training_report,
            evaluation=evaluation_report,
        )
        raise

    return build_run_summary(
        out_dir,
        flow_name="student-dropout-training",
        status="completed",
        validation=validation_report,
        preprocess=preprocess_report,
        training=training_report,
        evaluation=evaluation_report,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Unified Prefect flow: student-dropout-training (Lab 9)"
    )
    parser.add_argument("--data", default="data/students_sample.csv", help="Input CSV path")
    parser.add_argument(
        "--contract",
        default="data/students_contract.json",
        help="Data contract JSON path",
    )
    parser.add_argument("--run-dir", required=True, help="Directory for stage reports & summary")
    parser.add_argument(
        "--model",
        default="students/models/lr9-model.skops",
        help="Output path for model.skops",
    )
    parser.add_argument(
        "--feature-config",
        choices=["early", "late"],
        default="early",
        help="Feature configuration",
    )
    parser.add_argument("--random-state", type=int, default=42, help="Random seed")
    parser.add_argument("--test-size", type=float, default=0.2, help="Test split ratio")
    parser.add_argument("--C", dest="logreg_c", type=float, default=1.0, help="LogReg C param")
    parser.add_argument("--max-iter", type=int, default=500, help="Max LogReg iterations")
    parser.add_argument(
        "--minimum-macro-f1",
        type=float,
        default=0.40,
        help="Minimum macro-F1 quality gate threshold",
    )
    parser.add_argument(
        "--simulate-transient-failure",
        action="store_true",
        help="Simulate one transient failure in preprocess to demonstrate retries",
    )
    args = parser.parse_args(argv)

    try:
        summary = student_dropout_training(
            data_path=args.data,
            contract_path=args.contract,
            run_dir=args.run_dir,
            model_path=args.model,
            feature_config=args.feature_config,
            random_state=args.random_state,
            test_size=args.test_size,
            logreg_c=args.logreg_c,
            max_iter=args.max_iter,
            minimum_macro_f1=args.minimum_macro_f1,
            simulate_transient_failure=args.simulate_transient_failure,
        )
    except (OSError, ValueError, TypeError, ImportError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    eval_info = summary["stages"]["evaluate"]
    print(
        f"Flow student-dropout-training COMPLETED: "
        f"macro_f1={eval_info['macro_f1']:.6f} -> {args.run_dir}/run-summary.json"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
