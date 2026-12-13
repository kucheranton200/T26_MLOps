"""Monitoring decision gate, PSI, mature-cohort join, and quality evaluation (Lab 12).

Implements:
- Pre-drift schema/range validation (data quality incident detection)
- Numerical PSI (quantile bins built strictly on `reference`) and categorical PSI
- Mature cohort filtering (`as_of` / `eligible_cutoff`) and one-to-one `request_id` join
- Decision gate: `incident_review`, `hold`, `retraining_review`, `investigate`, `no_action`
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
from sklearn.metrics import f1_score

NUMERICAL_FEATURES = ("Age", "PrevGrade", "AdmissionGrade")
CATEGORICAL_FEATURES = ("Gender", "DaytimeAttendance", "Scholarship")
FEATURE_BOUNDS: dict[str, tuple[int, int]] = {
    "Age": (17, 60),
    "Gender": (0, 1),
    "DaytimeAttendance": (0, 1),
    "Scholarship": (0, 1),
    "PrevGrade": (0, 200),
    "AdmissionGrade": (0, 200),
}
_EPS = 1e-6


def validate_feature_window(rows: list[dict[str, Any]]) -> list[str]:
    """Validate required early features and bounds before computing drift."""
    errors: list[str] = []
    if not rows:
        return ["Feature window is empty"]
    for idx, row in enumerate(rows):
        for col, (lo, hi) in FEATURE_BOUNDS.items():
            if col not in row or row[col] is None or row[col] == "":
                errors.append(f"Row {idx}: missing {col}")
                continue
            val = int(row[col])
            if not (lo <= val <= hi):
                errors.append(f"Row {idx}: {col}={val} outside [{lo}, {hi}]")
    return errors


def compute_numerical_psi(
    ref_values: np.ndarray,
    cur_values: np.ndarray,
    n_bins: int = 5,
) -> float:
    """Compute PSI using quantile bin edges derived strictly from `ref_values`."""
    quantiles = np.linspace(0.0, 1.0, n_bins + 1)
    edges = np.unique(np.quantile(ref_values, quantiles))
    if len(edges) < 2:
        return 0.0
    edges[0] = -np.inf
    edges[-1] = np.inf

    ref_counts, _ = np.histogram(ref_values, bins=edges)
    cur_counts, _ = np.histogram(cur_values, bins=edges)

    ref_pct = np.clip(ref_counts / max(len(ref_values), 1), _EPS, None)
    cur_pct = np.clip(cur_counts / max(len(cur_values), 1), _EPS, None)
    ref_pct = ref_pct / ref_pct.sum()
    cur_pct = cur_pct / cur_pct.sum()

    return float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))


def compute_categorical_psi(ref_values: list[Any], cur_values: list[Any]) -> float:
    """Compute categorical PSI with zero-smoothing and unseen-category handling."""
    categories = sorted(set(ref_values) | set(cur_values), key=str)
    if not categories:
        return 0.0
    n_ref = max(len(ref_values), 1)
    n_cur = max(len(cur_values), 1)

    ref_pct = np.array([max(ref_values.count(c) / n_ref, _EPS) for c in categories], dtype=float)
    cur_pct = np.array([max(cur_values.count(c) / n_cur, _EPS) for c in categories], dtype=float)
    ref_pct = ref_pct / ref_pct.sum()
    cur_pct = cur_pct / cur_pct.sum()

    return float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))


def join_mature_cohort(
    predictions: list[dict[str, Any]],
    labels: list[dict[str, Any]],
    as_of: datetime,
    maturity_days: int = 7,
) -> tuple[list[dict[str, Any]], int]:
    """Filter mature predictions (`event_time <= eligible_cutoff`) and join one-to-one."""
    label_by_id: dict[str, dict[str, Any]] = {}
    for lbl in labels:
        req_id = str(lbl["request_id"])
        if req_id in label_by_id:
            raise ValueError(f"Duplicate request_id in labels: {req_id!r}")
        label_by_id[req_id] = lbl

    cutoff_ts = as_of.timestamp() - maturity_days * 86400
    mature_preds = [
        p
        for p in predictions
        if datetime.fromisoformat(str(p["event_time"])).timestamp() <= cutoff_ts
    ]

    joined: list[dict[str, Any]] = []
    for pred in mature_preds:
        req_id = str(pred["request_id"])
        if req_id in label_by_id:
            lbl = label_by_id[req_id]
            lbl_ts = datetime.fromisoformat(str(lbl["label_time"])).timestamp()
            if lbl_ts <= as_of.timestamp():
                joined.append(
                    {
                        "request_id": req_id,
                        "y_true": int(lbl["Target"]),
                        "y_pred": int(pred["predicted_class"]),
                    }
                )
    return joined, len(mature_preds)


def decide_monitoring_action(
    data_errors: list[str],
    max_psi: float,
    psi_threshold: float,
    joined_rows: list[dict[str, Any]],
    minimum_labeled_rows: int,
    minimum_macro_f1: float,
) -> dict[str, Any]:
    """Evaluate monitoring signals and return deterministic governance decision."""
    if data_errors:
        return {
            "decision": "incident_review",
            "reason": "data_quality_violation",
            "data_errors": data_errors,
        }

    labeled_count = len(joined_rows)
    distinct_classes = {r["y_true"] for r in joined_rows}
    if labeled_count < minimum_labeled_rows or len(distinct_classes) < 2:
        return {
            "decision": "hold",
            "reason": "insufficient_evidence",
            "labeled_rows": labeled_count,
            "max_psi": round(max_psi, 6),
        }

    y_true = np.array([r["y_true"] for r in joined_rows], dtype=int)
    y_pred = np.array([r["y_pred"] for r in joined_rows], dtype=int)
    macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))

    if macro_f1 < minimum_macro_f1:
        return {
            "decision": "retraining_review",
            "reason": "quality_degradation",
            "macro_f1": round(macro_f1, 6),
            "max_psi": round(max_psi, 6),
            "labeled_rows": labeled_count,
        }

    if max_psi >= psi_threshold:
        return {
            "decision": "investigate",
            "reason": "feature_drift_without_quality_drop",
            "macro_f1": round(macro_f1, 6),
            "max_psi": round(max_psi, 6),
            "labeled_rows": labeled_count,
        }

    return {
        "decision": "no_action",
        "reason": "healthy",
        "macro_f1": round(macro_f1, 6),
        "max_psi": round(max_psi, 6),
        "labeled_rows": labeled_count,
    }
