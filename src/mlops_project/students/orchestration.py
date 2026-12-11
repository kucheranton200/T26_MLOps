import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from prefect import task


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
