"""Compare MLflow runs for student dropout experiments with bootstrap CIs.

Queries runs from MLflow using ``mlflow.search_runs``, downloads
``evaluation/test_predictions.csv`` artifacts, computes 1000-resample bootstrap
95% confidence intervals for ``macro_f1`` and ``f1_dropout``, and computes the
paired bootstrap difference (``late - early``). Outputs a Markdown report.

Usage:
    python scripts/compare_runs.py --experiment student-dropout
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import f1_score

DEFAULT_EXPERIMENT = "student-dropout"
DEFAULT_N_BOOTSTRAP = 1000
DEFAULT_SEED = 42

_FEATURE_SET_ORDER = {"none": 0, "early": 1, "late": 2}


def compute_run_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Compute macro-F1, per-class F1 (Dropout/Enrolled/Graduate), and weighted-F1."""
    macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_true, y_pred, average="weighted", zero_division=0))
    per_class = f1_score(
        y_true,
        y_pred,
        labels=[0, 1, 2],
        average=None,
        zero_division=0,
    )
    return {
        "macro_f1": macro_f1,
        "f1_dropout": float(per_class[0]),
        "f1_enrolled": float(per_class[1]),
        "f1_graduate": float(per_class[2]),
        "weighted_f1": weighted_f1,
    }


def bootstrap_ci(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    n_bootstrap: int = DEFAULT_N_BOOTSTRAP,
    seed: int = DEFAULT_SEED,
) -> dict[str, tuple[float, float, float]]:
    """Compute point estimate and 95% percentile bootstrap CI for macro_f1 and f1_dropout."""
    if len(y_true) == 0 or len(y_true) != len(y_pred):
        raise ValueError(f"Invalid prediction lengths: y_true={len(y_true)}, y_pred={len(y_pred)}")
    if n_bootstrap < 1:
        raise ValueError(f"n_bootstrap must be >= 1, got {n_bootstrap}")

    point = compute_run_metrics(y_true, y_pred)
    n = len(y_true)
    rng = np.random.default_rng(seed)

    macro_samples = np.empty(n_bootstrap, dtype=float)
    dropout_samples = np.empty(n_bootstrap, dtype=float)

    for b in range(n_bootstrap):
        idx = rng.integers(0, n, size=n)
        yt = y_true[idx]
        yp = y_pred[idx]
        macro_samples[b] = f1_score(yt, yp, average="macro", zero_division=0)
        per_cls = f1_score(yt, yp, labels=[0, 1, 2], average=None, zero_division=0)
        dropout_samples[b] = float(per_cls[0])

    return {
        "macro_f1": (
            point["macro_f1"],
            float(np.percentile(macro_samples, 2.5)),
            float(np.percentile(macro_samples, 97.5)),
        ),
        "f1_dropout": (
            point["f1_dropout"],
            float(np.percentile(dropout_samples, 2.5)),
            float(np.percentile(dropout_samples, 97.5)),
        ),
    }


def paired_bootstrap_diff(
    y_true: np.ndarray,
    y_pred_early: np.ndarray,
    y_pred_late: np.ndarray,
    n_bootstrap: int = DEFAULT_N_BOOTSTRAP,
    seed: int = DEFAULT_SEED,
) -> dict[str, dict[str, float | bool]]:
    """Compute paired bootstrap 95% CI for (late - early) on shared test labels."""
    if not (len(y_true) == len(y_pred_early) == len(y_pred_late)) or len(y_true) == 0:
        raise ValueError("y_true, y_pred_early, and y_pred_late must have equal non-zero length")
    if n_bootstrap < 1:
        raise ValueError(f"n_bootstrap must be >= 1, got {n_bootstrap}")

    m_early = compute_run_metrics(y_true, y_pred_early)
    m_late = compute_run_metrics(y_true, y_pred_late)

    n = len(y_true)
    rng = np.random.default_rng(seed)

    diff_macro = np.empty(n_bootstrap, dtype=float)
    diff_dropout = np.empty(n_bootstrap, dtype=float)

    for b in range(n_bootstrap):
        idx = rng.integers(0, n, size=n)
        yt = y_true[idx]
        yp_e = y_pred_early[idx]
        yp_l = y_pred_late[idx]

        macro_e = float(f1_score(yt, yp_e, average="macro", zero_division=0))
        macro_l = float(f1_score(yt, yp_l, average="macro", zero_division=0))
        diff_macro[b] = macro_l - macro_e

        drop_e = float(f1_score(yt, yp_e, labels=[0, 1, 2], average=None, zero_division=0)[0])
        drop_l = float(f1_score(yt, yp_l, labels=[0, 1, 2], average=None, zero_division=0)[0])
        diff_dropout[b] = drop_l - drop_e

    results: dict[str, dict[str, float | bool]] = {}
    for key, samples in (("macro_f1", diff_macro), ("f1_dropout", diff_dropout)):
        ci_low = float(np.percentile(samples, 2.5))
        ci_high = float(np.percentile(samples, 97.5))
        point_diff = m_late[key] - m_early[key]
        results[key] = {
            "early": m_early[key],
            "late": m_late[key],
            "diff": point_diff,
            "ci_low": ci_low,
            "ci_high": ci_high,
            "ci_width": ci_high - ci_low,
            "significant": bool(ci_low > 0.0 or ci_high < 0.0),
        }
    return results


def _read_predictions_csv(csv_path: Path) -> tuple[np.ndarray, np.ndarray]:
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    if not rows:
        raise ValueError(f"Empty predictions file: {csv_path}")
    y_true = np.array([int(r["y_true"]) for r in rows], dtype=int)
    y_pred = np.array([int(r["y_pred"]) for r in rows], dtype=int)
    return y_true, y_pred


def _download_predictions(run_id: str) -> tuple[np.ndarray, np.ndarray]:
    import mlflow
    from mlflow.exceptions import MlflowException

    last_exc: Exception | None = None
    for artifact_path in ("evaluation/test_predictions.csv", "test_predictions.csv"):
        try:
            local_path = Path(
                mlflow.artifacts.download_artifacts(run_id=run_id, artifact_path=artifact_path)
            )
            if local_path.exists():
                return _read_predictions_csv(local_path)
        except (MlflowException, OSError, ValueError) as exc:
            last_exc = exc
    raise FileNotFoundError(
        f"Artifact 'evaluation/test_predictions.csv' not found for run_id={run_id}"
    ) from last_exc


def format_markdown_report(
    run_results: list[dict[str, Any]],
    paired_diff: dict[str, dict[str, float | bool]] | None,
    n_bootstrap: int = DEFAULT_N_BOOTSTRAP,
) -> str:
    """Format run metrics and paired bootstrap differences as Markdown tables."""
    lines = [
        "### Сравнение запусков (MLflow + бутстреп по тесту)",
        "",
        (
            "| Run | feature_set | prediction_moment | macro-F1 (95% CI) | "
            "F1 Dropout (95% CI) | F1 Enrolled | F1 Graduate | weighted-F1 (ref) |"
        ),
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in run_results:
        m_val, m_lo, m_hi = r["ci"]["macro_f1"]
        d_val, d_lo, d_hi = r["ci"]["f1_dropout"]
        m = r["metrics"]
        lines.append(
            f"| `{r['run_name']}` | `{r['feature_set']}` | `{r['prediction_moment']}` | "
            f"{m_val:.3f} [{m_lo:.3f}; {m_hi:.3f}] | "
            f"{d_val:.3f} [{d_lo:.3f}; {d_hi:.3f}] | "
            f"{m['f1_enrolled']:.3f} | {m['f1_graduate']:.3f} | {m['weighted_f1']:.3f} |"
        )

    sha_values = {r["data_sha256"] for r in run_results if r.get("data_sha256")}
    lines.append("")
    if len(sha_values) == 1:
        lines.append(f"- `data_sha256` (совпадает для всех запусков): `{next(iter(sha_values))}`")
    elif len(sha_values) > 1:
        lines.append(f"- ВНИМАНИЕ: обнаружены разные `data_sha256`: {sorted(sha_values)}")
    lines.append(f"- Число бутстреп-повторов: `{n_bootstrap}`")

    if paired_diff is not None:
        lines.extend(
            [
                "",
                "### Парный бутстреп разности (`late - early`)",
                "",
                (
                    "| Метрика | Early | Late | Разность (Late - Early) | 95% CI разности | "
                    "Ширина CI | Значимо (0 вне CI) |"
                ),
                "|---|---|---|---|---|---|---|",
            ]
        )
        for metric_key, label in (("macro_f1", "macro-F1"), ("f1_dropout", "F1 Dropout")):
            d = paired_diff[metric_key]
            sig = "Да" if d["significant"] else "Нет"
            lines.append(
                f"| {label} | {d['early']:.3f} | {d['late']:.3f} | "
                f"{d['diff']:+.3f} | [{d['ci_low']:+.3f}; {d['ci_high']:+.3f}] | "
                f"{d['ci_width']:.3f} | {sig} |"
            )

    return "\n".join(lines) + "\n"


def compare_runs(
    experiment_name: str = DEFAULT_EXPERIMENT,
    tracking_uri: str | None = None,
    n_bootstrap: int = DEFAULT_N_BOOTSTRAP,
    seed: int = DEFAULT_SEED,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, float | bool]] | None, str]:
    """Query MLflow runs, compute bootstrap CIs and paired diff, return Markdown."""
    import mlflow

    if tracking_uri:
        mlflow.set_tracking_uri(tracking_uri)

    runs_df = mlflow.search_runs(experiment_names=[experiment_name])
    if runs_df is None or runs_df.empty:
        raise ValueError(f"No runs found in MLflow experiment {experiment_name!r}")

    run_results: list[dict[str, Any]] = []
    preds_by_feature_set: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    for _, row in runs_df.iterrows():
        run_id = str(row["run_id"])
        run_name = str(row.get("tags.mlflow.runName") or run_id)
        feature_set = str(row.get("tags.feature_set") or "unknown")
        prediction_moment = str(row.get("tags.prediction_moment") or "unknown")
        data_sha256 = str(row.get("tags.data_sha256") or "")

        y_true, y_pred = _download_predictions(run_id)
        metrics = compute_run_metrics(y_true, y_pred)
        ci = bootstrap_ci(y_true, y_pred, n_bootstrap=n_bootstrap, seed=seed)

        run_results.append(
            {
                "run_id": run_id,
                "run_name": run_name,
                "feature_set": feature_set,
                "prediction_moment": prediction_moment,
                "data_sha256": data_sha256,
                "metrics": metrics,
                "ci": ci,
            }
        )
        preds_by_feature_set[feature_set] = (y_true, y_pred)

    run_results.sort(
        key=lambda r: (_FEATURE_SET_ORDER.get(r["feature_set"], 99), r["run_name"])
    )

    paired_diff = None
    if "early" in preds_by_feature_set and "late" in preds_by_feature_set:
        yt_early, yp_early = preds_by_feature_set["early"]
        yt_late, yp_late = preds_by_feature_set["late"]
        if not np.array_equal(yt_early, yt_late):
            raise ValueError("Test labels (y_true) differ between 'early' and 'late' runs")
        paired_diff = paired_bootstrap_diff(
            y_true=yt_early,
            y_pred_early=yp_early,
            y_pred_late=yp_late,
            n_bootstrap=n_bootstrap,
            seed=seed,
        )

    markdown = format_markdown_report(run_results, paired_diff, n_bootstrap=n_bootstrap)
    return run_results, paired_diff, markdown


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare MLflow student-dropout runs")
    parser.add_argument(
        "--experiment",
        default=DEFAULT_EXPERIMENT,
        help="MLflow experiment name",
    )
    parser.add_argument(
        "--tracking-uri",
        default=None,
        help="Optional MLflow tracking URI (defaults to MLFLOW_TRACKING_URI)",
    )
    parser.add_argument(
        "--n-bootstrap",
        type=int,
        default=DEFAULT_N_BOOTSTRAP,
        help="Number of bootstrap resamples",
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Random seed")
    parser.add_argument("--output", default=None, help="Optional path to save Markdown report")
    args = parser.parse_args(argv)

    try:
        _, _, markdown = compare_runs(
            experiment_name=args.experiment,
            tracking_uri=args.tracking_uri,
            n_bootstrap=args.n_bootstrap,
            seed=args.seed,
        )
    except (OSError, ValueError, FileNotFoundError, ImportError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(markdown)
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(markdown, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
