"""Drift metrics (numeric and categorical PSI) for student dropout monitoring (Lab 12).

Numeric quantile bin edges are computed strictly on the `reference` window so
the bin definition never leaks information from `current`. Both numeric and
categorical PSI apply zero smoothing (`eps`) and account for unseen categories
appearing in `current`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

NUMERIC_FEATURES: tuple[str, ...] = ("Age", "PrevGrade", "AdmissionGrade")
CATEGORICAL_FEATURES: tuple[str, ...] = ("Gender", "DaytimeAttendance", "Scholarship")


def _psi_from_proportions(ref_props: np.ndarray, cur_props: np.ndarray, eps: float = 1e-6) -> float:
    ref_safe = np.clip(ref_props, eps, None)
    cur_safe = np.clip(cur_props, eps, None)
    ref_safe = ref_safe / ref_safe.sum()
    cur_safe = cur_safe / cur_safe.sum()
    psi = float(np.sum((cur_safe - ref_safe) * np.log(cur_safe / ref_safe)))
    return round(max(0.0, psi), 6)


def compute_numeric_psi(
    reference: Sequence[float],
    current: Sequence[float],
    n_bins: int = 10,
    eps: float = 1e-6,
) -> float:
    """Compute numeric PSI using quantile bins fit strictly on `reference`."""
    if len(reference) == 0 or len(current) == 0:
        raise ValueError("Both reference and current windows must be non-empty")
    if n_bins < 2:
        raise ValueError("n_bins must be >= 2")

    ref_arr = np.asarray(reference, dtype=float)
    cur_arr = np.asarray(current, dtype=float)

    quantiles = np.linspace(0.0, 1.0, n_bins + 1)
    raw_edges = np.quantile(ref_arr, quantiles)
    inner_edges = np.unique(raw_edges[1:-1])
    edges = np.concatenate(([-np.inf], inner_edges, [np.inf]))

    ref_counts, _ = np.histogram(ref_arr, bins=edges)
    cur_counts, _ = np.histogram(cur_arr, bins=edges)

    ref_props = ref_counts / float(len(ref_arr))
    cur_props = cur_counts / float(len(cur_arr))
    return _psi_from_proportions(ref_props, cur_props, eps=eps)


def compute_categorical_psi(
    reference: Sequence[Any],
    current: Sequence[Any],
    eps: float = 1e-6,
) -> float:
    """Compute categorical PSI across the union of reference and current categories."""
    if len(reference) == 0 or len(current) == 0:
        raise ValueError("Both reference and current windows must be non-empty")

    ref_counter = Counter(reference)
    cur_counter = Counter(current)
    categories = sorted(set(ref_counter.keys()) | set(cur_counter.keys()), key=str)

    n_ref = float(len(reference))
    n_cur = float(len(current))
    ref_props = np.array([ref_counter.get(cat, 0) / n_ref for cat in categories], dtype=float)
    cur_props = np.array([cur_counter.get(cat, 0) / n_cur for cat in categories], dtype=float)
    return _psi_from_proportions(ref_props, cur_props, eps=eps)


def compute_feature_drift(
    reference_rows: Sequence[Mapping[str, Any]],
    current_rows: Sequence[Mapping[str, Any]],
    n_bins: int = 10,
    eps: float = 1e-6,
    alert_threshold: float = 0.2,
) -> dict[str, Any]:
    """Compute numeric and categorical PSI for all 6 early features."""
    if not reference_rows or not current_rows:
        raise ValueError("reference_rows and current_rows must be non-empty")

    feature_psi: dict[str, float] = {}
    for col in NUMERIC_FEATURES:
        ref_vals = [float(row[col]) for row in reference_rows]
        cur_vals = [float(row[col]) for row in current_rows]
        feature_psi[col] = compute_numeric_psi(ref_vals, cur_vals, n_bins=n_bins, eps=eps)

    for col in CATEGORICAL_FEATURES:
        ref_vals = [row[col] for row in reference_rows]
        cur_vals = [row[col] for row in current_rows]
        feature_psi[col] = compute_categorical_psi(ref_vals, cur_vals, eps=eps)

    max_psi = max(feature_psi.values())
    drifted = [col for col, val in feature_psi.items() if val >= alert_threshold]
    return {
        "feature_psi": feature_psi,
        "max_psi": max_psi,
        "alert_threshold": alert_threshold,
        "drifted_features": drifted,
        "n_reference": len(reference_rows),
        "n_current": len(current_rows),
    }
