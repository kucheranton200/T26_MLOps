"""Delayed-label join, mature cohort, coverage gate, and segment metrics (Lab 12)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pandas as pd
from sklearn.metrics import f1_score


def _parse_ts(series: pd.Series) -> pd.Series:
    parsed = pd.to_datetime(series, utc=True, errors="coerce")
    if parsed.isna().any():
        raise ValueError("Invalid timestamp values found in time column")
    return parsed


def _parse_as_of(as_of: str | datetime) -> datetime:
    if isinstance(as_of, datetime):
        dt = as_of
    else:
        dt = datetime.fromisoformat(str(as_of).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_eligible_cutoff(
    as_of: str | datetime,
    expected_label_delay_hours: float = 24.0,
) -> datetime:
    """Return the latest prediction event_time eligible to have a mature label."""
    as_of_dt = _parse_as_of(as_of)
    return as_of_dt - timedelta(hours=float(expected_label_delay_hours))


def filter_mature_cohort(
    predictions_df: pd.DataFrame,
    as_of: str | datetime,
    expected_label_delay_hours: float = 24.0,
    event_time_col: str = "event_time",
) -> tuple[pd.DataFrame, datetime]:
    """Keep only predictions old enough to mature by cutoff."""
    cutoff = compute_eligible_cutoff(as_of, expected_label_delay_hours)
    if predictions_df.empty:
        return predictions_df.copy(), cutoff
    event_times = _parse_ts(predictions_df[event_time_col])
    mature = predictions_df.loc[event_times <= cutoff].copy()
    return mature, cutoff


def join_predictions_and_labels(
    mature_predictions_df: pd.DataFrame,
    labels_df: pd.DataFrame,
    *,
    request_id_col: str = "request_id",
    target_col: str = "Target",
    label_time_col: str = "label_time",
    as_of: str | datetime | None = None,
) -> pd.DataFrame:
    """Strict one-to-one join on request_id; fail loudly on duplicates."""
    preds = mature_predictions_df.copy()
    labels = labels_df.copy()

    if preds[request_id_col].duplicated().any():
        raise ValueError(f"Duplicate {request_id_col} found in predictions")
    if labels[request_id_col].duplicated().any():
        raise ValueError(f"Duplicate {request_id_col} found in labels")

    if as_of is not None and label_time_col in labels.columns and not labels.empty:
        as_of_dt = _parse_as_of(as_of)
        label_times = _parse_ts(labels[label_time_col])
        labels = labels.loc[label_times <= as_of_dt].copy()

    keep_cols = [request_id_col, target_col]
    if label_time_col in labels.columns:
        keep_cols.append(label_time_col)

    merged = preds.merge(
        labels[keep_cols],
        on=request_id_col,
        how="left",
        validate="one_to_one",
    )
    return merged


def _compute_f1_metrics(y_true: pd.Series, y_pred: pd.Series) -> dict[str, Any]:
    macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    dropout_true = (y_true.astype(str).isin({"0", "Dropout"})).astype(int)
    dropout_pred = (y_pred.astype(str).isin({"0", "Dropout"})).astype(int)
    f1_dropout = float(f1_score(dropout_true, dropout_pred, zero_division=0))
    return {
        "macro_f1": round(macro_f1, 6),
        "f1_dropout": round(f1_dropout, 6),
        "labeled_rows": int(len(y_true)),
    }


def evaluate_delayed_quality(
    predictions_df: pd.DataFrame,
    labels_df: pd.DataFrame,
    as_of: str | datetime,
    policy: dict[str, Any] | None = None,
    *,
    segment_cols: tuple[str, ...] = ("Scholarship", "DaytimeAttendance"),
    request_id_col: str = "request_id",
    event_time_col: str = "event_time",
    label_time_col: str = "label_time",
    pred_col: str = "predicted_class",
    target_col: str = "Target",
) -> dict[str, Any]:
    """Evaluate mature cohort coverage, delayed metrics, and segment breakdown."""
    cfg = policy or {}
    delay_hours = float(cfg.get("expected_label_delay_hours", 24.0))
    min_labeled_rows = int(cfg.get("minimum_labeled_rows", 20))
    min_coverage = float(cfg.get("minimum_label_coverage", 0.5))
    min_macro_f1 = float(cfg.get("minimum_macro_f1", 0.55))
    min_f1_dropout = float(cfg.get("minimum_f1_dropout", 0.50))

    mature_df, cutoff = filter_mature_cohort(
        predictions_df,
        as_of=as_of,
        expected_label_delay_hours=delay_hours,
        event_time_col=event_time_col,
    )
    joined_df = join_predictions_and_labels(
        mature_df,
        labels_df,
        request_id_col=request_id_col,
        target_col=target_col,
        label_time_col=label_time_col,
        as_of=as_of,
    )

    mature_count = int(len(mature_df))
    labeled_mask = joined_df[target_col].notna() if not joined_df.empty else pd.Series([], dtype=bool)
    labeled_df = joined_df.loc[labeled_mask].copy()
    labeled_count = int(len(labeled_df))
    coverage = float(labeled_count / mature_count) if mature_count > 0 else 0.0

    distinct_classes = int(labeled_df[target_col].nunique(dropna=True)) if labeled_count > 0 else 0

    segments: dict[str, dict[str, Any]] = {}
    for col in segment_cols:
        if col not in labeled_df.columns:
            continue
        col_breakdown: dict[str, Any] = {}
        for seg_val, grp in labeled_df.groupby(col, dropna=False):
            if grp[target_col].nunique(dropna=True) >= 2 and len(grp) >= 2:
                col_breakdown[str(seg_val)] = _compute_f1_metrics(grp[target_col], grp[pred_col])
            else:
                col_breakdown[str(seg_val)] = {
                    "status": "insufficient_evidence",
                    "labeled_rows": int(len(grp)),
                }
        segments[col] = col_breakdown

    if (
        mature_count == 0
        or labeled_count < min_labeled_rows
        or coverage < min_coverage
        or distinct_classes < 2
    ):
        return {
            "status": "insufficient_evidence",
            "decision": "hold",
            "as_of": _parse_as_of(as_of).isoformat(),
            "eligible_cutoff": cutoff.isoformat(),
            "mature_cohort_rows": mature_count,
            "labeled_rows": labeled_count,
            "label_coverage": round(coverage, 6),
            "minimum_labeled_rows": min_labeled_rows,
            "minimum_label_coverage": min_coverage,
            "distinct_classes": distinct_classes,
            "metrics": None,
            "segments": segments,
        }

    metrics = _compute_f1_metrics(labeled_df[target_col], labeled_df[pred_col])
    quality_ok = (
        metrics["macro_f1"] >= min_macro_f1
        and metrics["f1_dropout"] >= min_f1_dropout
    )

    return {
        "status": "ok" if quality_ok else "degraded",
        "decision": "no_action" if quality_ok else "retraining_review",
        "as_of": _parse_as_of(as_of).isoformat(),
        "eligible_cutoff": cutoff.isoformat(),
        "mature_cohort_rows": mature_count,
        "labeled_rows": labeled_count,
        "label_coverage": round(coverage, 6),
        "minimum_labeled_rows": min_labeled_rows,
        "minimum_label_coverage": min_coverage,
        "distinct_classes": distinct_classes,
        "metrics": metrics,
        "segments": segments,
    }

