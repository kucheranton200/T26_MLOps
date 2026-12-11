"""Train stage, run-summary builder, and Prefect task wrapper (Lab 9, role @Z0rko32).

Provides pure stage functions independent of the Prefect runtime (matching
`evaluate_gate.py` so CI passes before `extra orchestration` is merged):
- `train_stage(...)`: trains a `StandardScaler + LogisticRegression` pipeline,
  persists it in `skops` format (pickle is forbidden), and writes `03-training.json`;
- `build_run_summary(...)`: aggregates stage reports into `run-summary.json`;
- `run_train_task(...)`: optional Prefect `@task(name="train", retries=0)` wrapper.

Usage:
    python -m mlops_project.students.train_orchestration \
        --x-train students/data/split/X_train.csv \
        --y-train students/data/split/y_train.csv \
        --model students/models/model.skops \
        --run-dir reports/prefect/lr9-success
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from mlops_project.students.evaluate import _read_xy

TRAIN_TASK_RETRIES = 0


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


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
        report_path.write_text(
            json.dumps(failed_report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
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
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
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
) -> dict[str, Any]:
    """Assemble and persist `run-summary.json` for an orchestrated run."""
    out_dir = Path(run_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    summary: dict[str, Any] = {
        "flow_name": flow_name,
        "status": status,
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "stages": {
            "validate": validation,
            "preprocess": preprocess,
            "train": training,
            "evaluate": evaluation,
        },
    }
    summary_path = out_dir / "run-summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return summary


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
    parser = argparse.ArgumentParser(description="Student dropout train stage & summary (Lab 9)")
    parser.add_argument("--x-train", required=True, help="Path to X_train.csv")
    parser.add_argument("--y-train", required=True, help="Path to y_train.csv")
    parser.add_argument("--model", required=True, help="Output path for model.skops")
    parser.add_argument("--run-dir", required=True, help="Run directory for 03-training.json")
    parser.add_argument("--C", dest="c_param", type=float, default=1.0, help="Inverse reg strength")
    parser.add_argument("--max-iter", type=int, default=500, help="Max LogisticRegression iters")
    parser.add_argument("--random-state", type=int, default=42, help="Random seed")
    parser.add_argument("--features-config", default="early", help="Feature config name")
    args = parser.parse_args(argv)

    try:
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
