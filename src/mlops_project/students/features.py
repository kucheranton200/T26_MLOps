"""Point-in-time feature join and leakage audit for student dropout (Lab 13).

Implements:
- `naive_latest_join`: intentionally leaky latest-by-student join for comparison
- `point_in_time_join`: strict as-of join enforcing
  `feature_time <= event_time`, `available_time <= event_time`, and `0 <= age <= TTL`
- `compute_leakage_audit`: quantifies leakage rows, coverage, and max feature age
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd

FEATURE_COLUMNS = ("prev_sem_approved_ratio", "prev_sem_avg_grade")


def _parse_utc(ts: str | datetime) -> datetime:
    dt = ts if isinstance(ts, datetime) else datetime.fromisoformat(str(ts))
    if dt.tzinfo is None:
        raise ValueError(f"Timestamp must be timezone-aware (UTC): {ts!r}")
    return dt


def _validate_inputs(
    entities: list[dict[str, Any]],
    history: list[dict[str, Any]],
) -> None:
    seen_requests: set[str] = set()
    for row in entities:
        req_id = str(row["request_id"])
        if req_id in seen_requests:
            raise ValueError(f"Duplicate request_id in entities: {req_id!r}")
        seen_requests.add(req_id)
        _parse_utc(row["event_time"])

    seen_hist: set[tuple[str, str]] = set()
    for row in history:
        key = (str(row["student_id"]), str(row["feature_time"]))
        if key in seen_hist:
            raise ValueError(f"Duplicate history record for {key!r}")
        seen_hist.add(key)
        _parse_utc(row["feature_time"])
        _parse_utc(row["available_time"])


def naive_latest_join(
    entities: list[dict[str, Any]],
    history: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Join each entity with the globally latest history row (leaky baseline)."""
    _validate_inputs(entities, history)
    latest_by_student: dict[str, dict[str, Any]] = {}
    for h in history:
        sid = str(h["student_id"])
        cur_ft = _parse_utc(h["feature_time"])
        prev = latest_by_student.get(sid)
        if prev is None or cur_ft > _parse_utc(prev["feature_time"]):
            latest_by_student[sid] = h

    joined: list[dict[str, Any]] = []
    for ent in entities:
        sid = str(ent["student_id"])
        match = latest_by_student.get(sid)
        out = {
            "request_id": str(ent["request_id"]),
            "student_id": sid,
            "event_time": str(ent["event_time"]),
            "feature_time": str(match["feature_time"]) if match else None,
            "available_time": str(match["available_time"]) if match else None,
        }
        for col in FEATURE_COLUMNS:
            out[col] = match[col] if match else None
        joined.append(out)
    return joined


def point_in_time_join(
    entities: list[dict[str, Any]],
    history: list[dict[str, Any]],
    ttl_hours: float = 48.0,
    enforce_feature_time: bool = True,
    enforce_available_time: bool = True,
) -> list[dict[str, Any]]:
    """Perform strict point-in-time join returning 1 row per `request_id`.

    Missing eligible history records are preserved as `None` (no silent imputation).
    """
    _validate_inputs(entities, history)
    if ttl_hours <= 0:
        raise ValueError(f"ttl_hours must be > 0, got {ttl_hours}")

    by_student: dict[str, list[dict[str, Any]]] = {}
    for h in history:
        by_student.setdefault(str(h["student_id"]), []).append(h)

    joined: list[dict[str, Any]] = []
    for ent in entities:
        sid = str(ent["student_id"])
        event_dt = _parse_utc(ent["event_time"])
        candidates: list[tuple[datetime, float, dict[str, Any]]] = []

        for h in by_student.get(sid, []):
            feat_dt = _parse_utc(h["feature_time"])
            avail_dt = _parse_utc(h["available_time"])
            if enforce_feature_time and feat_dt > event_dt:
                continue
            if enforce_available_time and avail_dt > event_dt:
                continue
            age_hours = (event_dt - feat_dt).total_seconds() / 3600.0
            if enforce_feature_time and age_hours > ttl_hours:
                continue
            candidates.append((feat_dt, age_hours, h))

        best: dict[str, Any] | None = None
        best_age: float | None = None
        if candidates:
            candidates.sort(key=lambda item: item[0], reverse=True)
            _, best_age, best = candidates[0]

        out: dict[str, Any] = {
            "request_id": str(ent["request_id"]),
            "student_id": sid,
            "event_time": str(ent["event_time"]),
            "feature_time": str(best["feature_time"]) if best else None,
            "available_time": str(best["available_time"]) if best else None,
            "feature_age_hours": round(best_age, 4) if best_age is not None else None,
        }
        for col in FEATURE_COLUMNS:
            out[col] = best[col] if best else None
        joined.append(out)
    return joined


def _count_leakage_rows(rows: list[dict[str, Any]]) -> int:
    leaks = 0
    for r in rows:
        if r.get("feature_time") is None:
            continue
        event_dt = _parse_utc(r["event_time"])
        feat_dt = _parse_utc(r["feature_time"])
        avail_dt = _parse_utc(r["available_time"])
        if feat_dt > event_dt or avail_dt > event_dt:
            leaks += 1
    return leaks


def compute_leakage_audit(
    entities: list[dict[str, Any]],
    naive_rows: list[dict[str, Any]],
    pit_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute leakage counts, feature coverage, and max feature age."""
    total = len(entities)
    covered = sum(1 for r in pit_rows if r.get("feature_time") is not None)
    ages = [
        float(r["feature_age_hours"]) for r in pit_rows if r.get("feature_age_hours") is not None
    ]
    return {
        "total_entities": total,
        "naive_leakage_rows": _count_leakage_rows(naive_rows),
        "point_in_time_leakage_rows": _count_leakage_rows(pit_rows),
        "coverage": round(covered / total, 6) if total else 0.0,
        "max_feature_age_hours": max(ages) if ages else None,
    }


# --- Entity contract and input quality checks before join (Lab 13, @Vikabh) ---


def parse_utc_series(series: pd.Series, col_name: str) -> pd.Series:
    raw = series.astype(str).str.strip()
    has_tz = raw.str.endswith("Z") | raw.str.contains(r"[+-]\d{2}:?\d{2}$", regex=True)
    if not has_tz.all():
        raise ValueError(f"Column '{col_name}' must contain explicit UTC timestamps")
    parsed = pd.to_datetime(raw, format="ISO8601", utc=True, errors="coerce")
    if parsed.isna().any():
        raise ValueError(f"Invalid timestamp values found in column '{col_name}'")
    return parsed


def validate_entities_df(
    entities_df: pd.DataFrame,
    *,
    request_id_col: str = "request_id",
    entity_key_col: str = "student_id",
    event_time_col: str = "event_time",
    min_rows: int = 1,
) -> pd.DataFrame:
    required = [request_id_col, entity_key_col, event_time_col]
    missing = [col for col in required if col not in entities_df.columns]
    if missing:
        raise ValueError(f"Missing required entity columns: {missing}")

    if len(entities_df) < min_rows:
        raise ValueError(f"Entities table must contain at least {min_rows} rows")

    df = entities_df.copy()
    if df[request_id_col].isna().any() or (df[request_id_col].astype(str).str.strip() == "").any():
        raise ValueError(f"Null or empty '{request_id_col}' found in entities")
    if df[request_id_col].duplicated().any():
        raise ValueError(f"Duplicate '{request_id_col}' found in entities")

    if df[entity_key_col].isna().any() or (df[entity_key_col].astype(str).str.strip() == "").any():
        raise ValueError(f"Null or empty '{entity_key_col}' found in entities")

    df[event_time_col] = parse_utc_series(df[event_time_col], event_time_col)
    return df


def validate_history_df(
    history_df: pd.DataFrame,
    *,
    entity_key_col: str = "student_id",
    feature_time_col: str = "feature_time",
    available_time_col: str = "available_time",
    feature_cols: tuple[str, ...] = ("prev_sem_approved_ratio", "prev_sem_avg_grade"),
) -> pd.DataFrame:
    required = [entity_key_col, feature_time_col, available_time_col, *feature_cols]
    missing = [col for col in required if col not in history_df.columns]
    if missing:
        raise ValueError(f"Missing required history columns: {missing}")

    df = history_df.copy()
    if df[entity_key_col].isna().any() or (df[entity_key_col].astype(str).str.strip() == "").any():
        raise ValueError(f"Null or empty '{entity_key_col}' found in history")

    df[feature_time_col] = parse_utc_series(df[feature_time_col], feature_time_col)
    df[available_time_col] = parse_utc_series(df[available_time_col], available_time_col)

    dup_mask = df.duplicated(
        subset=[entity_key_col, feature_time_col, available_time_col], keep=False
    )
    if dup_mask.any():
        raise ValueError(
            f"Duplicate history records found for ({entity_key_col}, {feature_time_col}, {available_time_col})"
        )

    return df


def validate_inputs_before_join(
    entities_df: pd.DataFrame,
    history_df: pd.DataFrame,
    contract: dict[str, Any] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    cfg = contract or {}
    entity_key = str(cfg.get("entity_key", "student_id"))
    request_id_col = str(cfg.get("request_id_col", "request_id"))
    ts_cfg = cfg.get("timestamps", {})
    event_time_col = str(ts_cfg.get("event_time", {}).get("column", "event_time"))
    feature_time_col = str(ts_cfg.get("feature_time", {}).get("column", "feature_time"))
    available_time_col = str(ts_cfg.get("available_time", {}).get("column", "available_time"))
    feature_cols = tuple(item["name"] for item in cfg.get("features", []) if "name" in item) or (
        "prev_sem_approved_ratio",
        "prev_sem_avg_grade",
    )

    clean_entities = validate_entities_df(
        entities_df,
        request_id_col=request_id_col,
        entity_key_col=entity_key,
        event_time_col=event_time_col,
    )
    clean_history = validate_history_df(
        history_df,
        entity_key_col=entity_key,
        feature_time_col=feature_time_col,
        available_time_col=available_time_col,
        feature_cols=feature_cols,
    )
    return clean_entities, clean_history
